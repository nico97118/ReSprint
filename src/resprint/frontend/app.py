from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import date
from importlib.resources import files
from time import perf_counter
from urllib.parse import urlsplit

import requests
from flask import Flask, Response, abort, g, request, send_from_directory
from werkzeug.local import LocalProxy

from resprint.config import Settings
from resprint.frontend.i18n import configure_language, t
from resprint.frontend.report.page import render_html
from resprint.frontend.utils.page import asset_url, render_page
from resprint.frontend.utils.table import (
    DefaultSort,
    TableCell,
    TableColumn,
    TableRow,
    badge_cell,
    html_cell,
    render_table_section,
    table_css,
    table_script,
    text_cell,
)
from resprint.frontend.utils.templates import render_template
from resprint.helpers.jira import JiraClient
from resprint.helpers.tempo import TempoTeamWorklogClient
from resprint.http import log_request_error, request_error_summary
from resprint.logging import get_logger, log_failure
from resprint.models import Board, Sprint, TempoTeam, TempoTeamMember
from resprint.report import (
    ReportContext,
    build_report,
    create_jira_client,
)

logger = get_logger(__name__)

BuildReport = Callable[..., ReportContext]

_REPORT_SPRINT_PARAMS = frozenset({"sprint_id", "tempo_team_id", "tempo_worker"})
_REPORT_PERIOD_PARAMS = frozenset(
    {"jql", "start_date", "end_date", "sprint_name", "tempo_team_id", "tempo_worker"}
)
_PARTICIPANTS_SPRINT_PARAMS = frozenset({"sprint_id", "tempo_team_id"})
_PARTICIPANTS_PERIOD_PARAMS = frozenset(
    {"jql", "start_date", "end_date", "sprint_name", "tempo_team_id"}
)
_HOME_JIRA_REQUEST_TIMEOUT_SECONDS = 5.0


@dataclass(frozen=True)
class TempoWorkerOption:
    key: str
    label: str
    selected: bool


@dataclass(frozen=True)
class ReportScope:
    mode: str
    title: str
    period: str
    fields: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class ScopeIssueTypeCount:
    label: str
    count: int


@dataclass(frozen=True)
class ScopeIssueSummary:
    total: int
    issue_types: tuple[ScopeIssueTypeCount, ...]


class ReSprintApp(Flask):
    def log_exception(self, exc_info):
        if exc := exc_info[1]:
            log_failure(logger, "error", "Unhandled web request failure", exc)


def create_app(
    settings: Settings,
    jira_client: JiraClient | None = None,
    tempo_client: TempoTeamWorklogClient | None = None,
    build_report_func: BuildReport = build_report,
    *,
    local_hosts: Sequence[str] | None = None,
) -> Flask:
    logger.info("Creating Flask application")
    configure_language(settings.language)
    app = ReSprintApp(__name__)

    def new_jira():
        return create_jira_client(
            settings, request_timeout=_HOME_JIRA_REQUEST_TIMEOUT_SECONDS
        )

    def new_tempo():
        return TempoTeamWorklogClient(
            settings.jira_base_url, settings.jira_api_token, settings.jira_ca_bundle
        )

    if local_hosts is None:
        jira = jira_client or new_jira()
        tempo = tempo_client or new_tempo()
    else:
        app.config["TRUSTED_HOSTS"] = list(local_hosts)

        def request_client(key, factory):
            if key not in g:
                client = factory()
                g.client_sessions.callback(client.session.close)
                setattr(g, key, client)
            return getattr(g, key)

        # Waitress runs requests on multiple threads. Never share a Session.
        jira = jira_client or LocalProxy(lambda: request_client("jira", new_jira))
        tempo = tempo_client or LocalProxy(lambda: request_client("tempo", new_tempo))

        @app.teardown_request
        def close_local_sessions(_error):
            if sessions := g.pop("client_sessions", None):
                sessions.close()

    @app.before_request
    def start_request_log() -> None:
        g.request_started = perf_counter()
        if local_hosts is not None:
            _require_local_browser_request()
            g.client_sessions = ExitStack()

    @app.after_request
    def finish_request_log(response: Response) -> Response:
        if request.endpoint in {"index", "participants", "report"}:
            response.cache_control.no_store = True
            response.headers["Referrer-Policy"] = "no-referrer"
        if local_hosts is not None:
            response.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
            response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        level = (
            "info"
            if request.endpoint in {"index", "participants", "report"}
            else "debug"
        )
        getattr(logger, level)(
            "Web request completed endpoint=%s status=%s elapsed_ms=%.1f",
            request.endpoint,
            response.status_code,
            (perf_counter() - g.request_started) * 1000,
        )
        return response

    @app.get("/healthz")
    def healthz() -> Response:
        logger.debug("Healthcheck requested")
        return Response("ok", mimetype="text/plain")

    @app.get("/assets/<path:filename>")
    def assets(filename: str) -> Response:
        logger.debug("Serving frontend asset %s", filename)
        return send_from_directory(str(files("resprint.frontend.static")), filename)

    @app.get("/")
    def index() -> str | tuple[str, int]:
        logger.info("Rendering home page")
        try:
            _ensure_jira_available(jira)
        except requests.RequestException as exc:
            log_request_error(
                logger,
                "error",
                "Unable to contact Jira server info",
                exc,
            )
            return _render_report_error(
                t("home.jira_unreachable.title"),
                t("home.jira_unreachable.message", message=request_error_summary(exc)),
                502,
            )
        boards, board_error = _load_boards(jira, settings.jira_project_key)
        try:
            selected_board_id = _selected_board_id(boards, request.args.get("board_id"))
        except ValueError as exc:
            return _render_report_error(
                t("report.invalid_params.title"),
                t("report.invalid_params.message", message=exc),
                400,
            )
        sprints = []
        sprint_error = None
        if selected_board_id is not None:
            try:
                logger.info("Loading sprints for selected board %s", selected_board_id)
                sprints = jira.list_board_sprints(
                    selected_board_id,
                    states=("active", "closed"),
                )
            except requests.RequestException as exc:
                log_request_error(
                    logger,
                    "warning",
                    "Unable to load sprints for board %s",
                    exc,
                    selected_board_id,
                )
                sprint_error = t("home.sprint_load_error")
        content = render_template(
            "pages/home.html",
            project_key=settings.jira_project_key,
            board_error=board_error,
            boards=boards,
            selected_board_id=selected_board_id,
            sprints=sprints,
            sprint_table_html=_render_sprint_table(
                sprints,
                selected_board_id,
            ),
            sprint_error=sprint_error,
        )
        return render_page(
            t("app.brand"),
            content,
            stylesheets=(
                asset_url("min/common.min.css"),
                asset_url("min/home.min.css"),
                table_css(),
            ),
            head_scripts=(asset_url("min/theme.min.js"),),
            scripts=(
                table_script(),
                asset_url("min/home.min.js"),
            ),
        )

    @app.get("/participants")
    def participants() -> str | tuple[str, int]:
        logger.info("Rendering participants page")
        try:
            selected_tempo_team_id = _optional_int(request.args.get("tempo_team_id"))
            scope = _report_scope_from_query(jira, request.args)
        except requests.RequestException as exc:
            log_request_error(
                logger,
                "error",
                "Unable to resolve participants scope",
                exc,
            )
            return _render_report_error(
                t("report.external_error.title"),
                t("report.external_error.message", message=request_error_summary(exc)),
                502,
            )
        except ValueError as exc:
            return _render_report_error(
                t("report.invalid_params.title"),
                t("report.invalid_params.message", message=exc),
                400,
            )

        issue_summary = _safe_scope_issue_summary(jira, request.args)
        tempo_teams, tempo_team_error = _load_tempo_teams(tempo)
        tempo_workers, tempo_worker_error = _load_tempo_worker_options(
            tempo,
            selected_tempo_team_id,
        )
        content = render_template(
            "pages/participants.html",
            scope=scope,
            issue_summary=issue_summary,
            tempo_teams=tempo_teams,
            selected_tempo_team_id=selected_tempo_team_id,
            tempo_team_error=tempo_team_error,
            tempo_workers=tempo_workers,
            tempo_worker_error=tempo_worker_error,
        )
        return render_page(
            t("participants.title"),
            content,
            stylesheets=(
                asset_url("min/common.min.css"),
                asset_url("min/home.min.css"),
            ),
            head_scripts=(asset_url("min/theme.min.js"),),
            scripts=(asset_url("min/home.min.js"),),
        )

    @app.get("/report")
    def report() -> str | tuple[str, int]:
        logger.info("Generating web report")
        try:
            context = _build_report_context_from_query(
                settings,
                build_report_func,
                request.args,
                tempo,
            )
            return render_html(
                context.review,
                context.sprint,
                context.jira_base_url,
                context.jql,
                context.participants,
                code_reviews=context.code_reviews,
                hours_per_day=settings.hours_per_day,
            )
        except requests.RequestException as exc:
            log_request_error(
                logger,
                "error",
                "Unable to generate report from web UI",
                exc,
            )
            return _render_report_error(
                t("report.external_error.title"),
                t("report.external_error.message", message=request_error_summary(exc)),
                502,
            )
        except ValueError as exc:
            return _render_report_error(
                t("report.invalid_params.title"),
                t("report.invalid_params.message", message=exc),
                400,
            )

    return app


def _require_local_browser_request() -> None:
    # Validate Host before any route can reach Jira, including for URLs with no route.
    origin = f"{request.scheme}://{request.host}"
    if request.headers.get("Sec-Fetch-Site") in {"cross-site", "same-site"}:
        abort(403)
    supplied_origin = request.headers.get("Origin")
    if supplied_origin is not None and supplied_origin != origin:
        abort(403)
    if referer := request.headers.get("Referer"):
        try:
            parsed = urlsplit(referer)
        except ValueError:
            abort(403)
        if f"{parsed.scheme}://{parsed.netloc}" != origin:
            abort(403)


def _load_boards(
    jira: JiraClient,
    project_key: str | None,
) -> tuple[list[Board], str | None]:
    if not project_key:
        logger.warning("Cannot load boards without JIRA_PROJECT_KEY")
        return [], t("home.project_key_required")
    try:
        logger.info("Loading Scrum boards for project %s", project_key)
        boards = jira.list_boards(project_key, board_type="scrum")
    except requests.RequestException as exc:
        log_request_error(logger, "warning", "Unable to load Jira boards", exc)
        return [], t("home.board_error")
    if not boards:
        logger.info("No Scrum board found for project %s", project_key)
        return [], t("home.board_empty", project_key=project_key)
    logger.info("Loaded %s Scrum boards for project %s", len(boards), project_key)
    return boards, None


def _ensure_jira_available(jira: JiraClient) -> None:
    logger.info("Checking Jira availability")
    jira.server_info()


def _selected_board_id(boards: list[Board], board_id: str | None) -> int | None:
    if board_id:
        logger.debug("Selected board from request: %s", board_id)
        return int(board_id)
    if len(boards) == 1:
        logger.debug("Auto-selecting only available board: %s", boards[0].id)
        return int(boards[0].id)
    logger.debug("No board selected")
    return None


def _optional_int(value: str | None) -> int | None:
    return int(value) if value else None


def _required_arg(args: Mapping[str, str], name: str) -> str:
    value = args.get(name)
    if value is None or value == "":
        raise ValueError(t("report.required_param", name=name))
    return value


def _report_scope_from_query(jira: JiraClient, args: Mapping[str, str]) -> ReportScope:
    _validate_participants_query_args(args)
    if _is_period_report_request(args):
        start_date = date.fromisoformat(_required_arg(args, "start_date"))
        end_date = date.fromisoformat(_required_arg(args, "end_date"))
        sprint_name = args.get("sprint_name") or t(
            "report.period_name",
            start=start_date.isoformat(),
            end=end_date.isoformat(),
        )
        return ReportScope(
            mode="period",
            title=sprint_name,
            period=t(
                "participants.scope.period_value",
                start=start_date.isoformat(),
                end=end_date.isoformat(),
            ),
            fields=_scope_fields(args, _PARTICIPANTS_PERIOD_PARAMS),
        )

    sprint_id = int(_required_arg(args, "sprint_id"))
    sprint = jira.get_sprint(sprint_id)
    return ReportScope(
        mode="sprint",
        title=sprint.name,
        period=t(
            "participants.scope.period_value",
            start=sprint.start_date.isoformat(),
            end=sprint.end_date.isoformat(),
        ),
        fields=_scope_fields(args, _PARTICIPANTS_SPRINT_PARAMS),
    )


def _safe_scope_issue_summary(
    jira: JiraClient,
    args: Mapping[str, str],
) -> ScopeIssueSummary | None:
    try:
        return _scope_issue_summary(jira, args)
    except requests.RequestException as exc:
        log_request_error(
            logger,
            "warning",
            "Unable to load participants issue summary",
            exc,
        )
        return None


def _scope_issue_summary(
    jira: JiraClient,
    args: Mapping[str, str],
) -> ScopeIssueSummary:
    jql = _scope_issue_summary_jql(args)
    issues = jira.search_issue_keys_and_types(jql)
    counts: dict[str, int] = {}
    for _key, issue_type in issues:
        label = issue_type or t("report.no_issue_type")
        counts[label] = counts.get(label, 0) + 1
    logger.debug("Scope issue summary loaded count=%s", len(issues))
    return ScopeIssueSummary(
        total=len(issues),
        issue_types=tuple(
            ScopeIssueTypeCount(label=label, count=count)
            for label, count in sorted(
                counts.items(),
                key=lambda item: (-item[1], item[0]),
            )
        ),
    )


def _scope_issue_summary_jql(args: Mapping[str, str]) -> str:
    if _is_period_report_request(args):
        return _required_arg(args, "jql")
    return f"sprint = {int(_required_arg(args, 'sprint_id'))}"


def _scope_fields(
    args: Mapping[str, str],
    allowed_keys: frozenset[str],
) -> tuple[tuple[str, str], ...]:
    return tuple(
        (key, value)
        for key in sorted(allowed_keys - {"tempo_team_id"})
        if (value := args.get(key)) not in (None, "")
    )


def _tempo_worker_keys_from_args(args: Mapping[str, str]) -> tuple[str, ...]:
    values = (
        args.getlist("tempo_worker")
        if hasattr(args, "getlist")
        else [args.get("tempo_worker")]
    )
    return _dedupe_non_empty(value for value in values if value is not None)


def _tempo_worker_keys_from_team(
    tempo_client: TempoTeamWorklogClient,
    tempo_team_id: int,
) -> tuple[str, ...]:
    logger.info("Resolving Tempo team %s members for report generation", tempo_team_id)
    return _dedupe_non_empty(
        worker_key
        for member in tempo_client.list_team_members(tempo_team_id)
        if (worker_key := _tempo_worker_key(member))
    )


def _tempo_worker_key(member: TempoTeamMember) -> str | None:
    return member.key or member.name or member.display_name


def _dedupe_non_empty(values: Iterable[object]) -> tuple[str, ...]:
    deduped = []
    seen = set()
    for value in values:
        normalized = str(value).strip()
        if not normalized:
            continue
        cache_key = normalized.casefold()
        if cache_key in seen:
            continue
        seen.add(cache_key)
        deduped.append(normalized)
    return tuple(deduped)


def _build_report_context_from_query(
    settings: Settings,
    build_report_func: BuildReport,
    args: Mapping[str, str],
    tempo_client: TempoTeamWorklogClient | None = None,
) -> ReportContext:
    _validate_report_query_args(args)
    tempo_team_id = _optional_int(args.get("tempo_team_id"))
    tempo_worker_keys = _tempo_worker_keys_from_args(args)
    if not tempo_worker_keys and tempo_team_id is not None and tempo_client is not None:
        tempo_worker_keys = _tempo_worker_keys_from_team(tempo_client, tempo_team_id)
    if _is_period_report_request(args):
        logger.info("Generating period/JQL report from web UI")
        sprint_name = args.get("sprint_name") or None
        jql = _required_arg(args, "jql")
        sprint_start = date.fromisoformat(_required_arg(args, "start_date"))
        sprint_end = date.fromisoformat(_required_arg(args, "end_date"))
        _require_tempo_worker_keys(tempo_worker_keys)
        context = build_report_func(
            settings,
            jql=jql,
            sprint_start=sprint_start,
            sprint_end=sprint_end,
            sprint_name=sprint_name,
            tempo_worker_keys=tempo_worker_keys,
        )
        return context

    sprint_id = int(_required_arg(args, "sprint_id"))
    _require_tempo_worker_keys(tempo_worker_keys)
    logger.info("Generating sprint report from web UI sprint=%s", sprint_id)
    return build_report_func(
        settings,
        sprint_id=sprint_id,
        tempo_worker_keys=tempo_worker_keys,
    )


def _require_tempo_worker_keys(tempo_worker_keys: tuple[str, ...]) -> None:
    if not tempo_worker_keys:
        raise ValueError(t("participants.worker_required"))


def _validate_report_query_args(args: Mapping[str, str]) -> None:
    keys = set(args.keys())
    unexpected_keys = keys - (_REPORT_SPRINT_PARAMS | _REPORT_PERIOD_PARAMS)
    if unexpected_keys:
        raise ValueError(t("report.unexpected_param", name=sorted(unexpected_keys)[0]))

    has_sprint_mode = "sprint_id" in keys
    has_period_mode = _is_period_report_request(args)
    if has_sprint_mode and has_period_mode:
        raise ValueError(t("report.mixed_params"))
    if has_sprint_mode and "sprint_name" in keys and not has_period_mode:
        raise ValueError(t("report.unexpected_param", name="sprint_name"))


def _validate_participants_query_args(args: Mapping[str, str]) -> None:
    keys = {key for key in args if args.get(key) not in (None, "")}
    has_sprint_mode = "sprint_id" in keys
    has_period_mode = _is_period_report_request(args)
    allowed_keys = (
        _PARTICIPANTS_PERIOD_PARAMS if has_period_mode else _PARTICIPANTS_SPRINT_PARAMS
    )
    unexpected_keys = keys - allowed_keys
    if unexpected_keys:
        raise ValueError(t("report.unexpected_param", name=sorted(unexpected_keys)[0]))
    if has_sprint_mode and has_period_mode:
        raise ValueError(t("report.mixed_params"))
    if has_sprint_mode and "sprint_name" in keys and not has_period_mode:
        raise ValueError(t("report.unexpected_param", name="sprint_name"))


def _is_period_report_request(args: Mapping[str, str]) -> bool:
    return any(key in args for key in ("jql", "start_date", "end_date"))


def _load_tempo_teams(
    tempo_client: TempoTeamWorklogClient,
) -> tuple[list[TempoTeam], str | None]:
    try:
        logger.info("Loading Tempo teams for home page")
        teams = tempo_client.list_teams()
        return teams, None
    except requests.RequestException as exc:
        log_request_error(logger, "warning", "Unable to list Tempo teams", exc)
        return [], t("home.tempo_team_error")


def _load_tempo_worker_options(
    tempo_client: TempoTeamWorklogClient,
    tempo_team_id: int | None,
) -> tuple[list[TempoWorkerOption], str | None]:
    if tempo_team_id is None:
        return [], None
    try:
        logger.info("Loading Tempo members for team %s", tempo_team_id)
        members = tempo_client.list_team_members(tempo_team_id)
    except requests.RequestException as exc:
        log_request_error(
            logger,
            "warning",
            "Unable to list Tempo team members",
            exc,
        )
        return [], t("home.tempo_members_error")
    return _tempo_worker_options(members), None


def _tempo_worker_options(members: list[TempoTeamMember]) -> list[TempoWorkerOption]:
    options = []
    seen = set()
    for member in members:
        key = _tempo_worker_key(member)
        if not key:
            continue
        cache_key = key.casefold()
        if cache_key in seen:
            continue
        seen.add(cache_key)
        options.append(
            TempoWorkerOption(
                key=key,
                label=member.display_name or member.name or key,
                selected=True,
            )
        )
    return options


def _render_report_error(
    title: str,
    message: str,
    status_code: int,
) -> tuple[str, int]:
    if status_code == 400:
        logger.warning("Rejected web request endpoint=%s status=400", request.endpoint)
    return _render_error_page(title, message), status_code


def _render_error_page(title: str, message: str) -> str:
    logger.debug("Rendering error page")
    content = render_template("pages/error.html", title=title, message=message)
    return render_page(
        title,
        content,
        stylesheets=(asset_url("min/common.min.css"),),
        head_scripts=(asset_url("min/theme.min.js"),),
    )


def _render_sprint_table(
    sprints: list[Sprint],
    selected_board_id: int | None,
) -> str:
    if not selected_board_id or not sprints:
        logger.debug(
            "Skipping sprint table render selected_board_id=%s sprint_count=%s",
            selected_board_id,
            len(sprints),
        )
        return ""

    logger.debug("Rendering sprint table with %s sprints", len(sprints))
    return render_table_section(
        section_id="sprints",
        title=t("home.sprints.title"),
        columns=_sprint_table_columns(),
        rows=[_sprint_row(sprint) for sprint in sprints],
        searchable=True,
        sortable=True,
        default_sort=DefaultSort("start_date", "desc"),
        empty_message=t("home.sprints.empty"),
    )


def _sprint_row(sprint: Sprint) -> TableRow:
    state = sprint.state or ""
    return TableRow(
        cells={
            "name": text_cell(sprint.name),
            "start_date": text_cell(
                sprint.start_date.isoformat(),
                sort_value=sprint.start_date.isoformat(),
            ),
            "end_date": text_cell(
                sprint.end_date.isoformat(),
                sort_value=sprint.end_date.isoformat(),
            ),
            "state": _state_cell(state),
            "report": html_cell(
                _report_form(sprint.id),
            ),
        },
        search_text=" ".join(
            (
                sprint.name,
                sprint.start_date.isoformat(),
                sprint.end_date.isoformat(),
                state,
            )
        ),
        style="success" if state == "active" else None,
    )


def _state_cell(state: str) -> TableCell:
    if state == "active":
        return badge_cell(t("status.active"), "active")
    if state == "closed":
        return badge_cell(t("status.closed"), "closed")
    return badge_cell(state or "-")


def _report_form(sprint_id: int) -> str:
    return render_template(
        "components/home/sprint_report_form.html",
        sprint_id=sprint_id,
    )


def _sprint_table_columns() -> list[TableColumn]:
    return [
        TableColumn("name", t("table.sprint")),
        TableColumn("start_date", t("table.start_date")),
        TableColumn("end_date", t("table.end_date")),
        TableColumn("state", t("table.status")),
        TableColumn("report", t("table.report"), sortable=False),
    ]
