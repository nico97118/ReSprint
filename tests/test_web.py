import logging
from datetime import date

import pytest
import requests

import resprint.frontend.app as web_app
from resprint.config import Settings
from resprint.frontend.app import create_app
from resprint.models import (
    Board,
    Sprint,
    SprintReview,
    TempoTeam,
    TempoTeamMember,
    UserIdentity,
)
from resprint.report import ReportContext


class FakeJiraClient:
    def __init__(self) -> None:
        self.server_info_calls = 0
        self.board_calls: list[tuple[str, str | None]] = []
        self.sprint_calls: list[tuple[int, tuple[str, ...]]] = []
        self.get_sprint_calls: list[int] = []
        self.issue_summary_calls: list[str] = []

    def server_info(self) -> dict[str, str]:
        self.server_info_calls += 1
        return {"baseUrl": "https://jira.example.test"}

    def get_sprint(self, sprint_id: int) -> Sprint:
        self.get_sprint_calls.append(sprint_id)
        return Sprint(
            id=sprint_id,
            name="Sprint 42",
            start_date=date(2026, 5, 1),
            end_date=date(2026, 5, 15),
            state="closed",
        )

    def list_boards(
        self,
        project_key: str,
        board_type: str | None = None,
    ) -> list[Board]:
        self.board_calls.append((project_key, board_type))
        return [Board(id=123, name="Equipe ABC", type="scrum")]

    def list_board_sprints(
        self,
        board_id: int,
        states: tuple[str, ...] = ("active", "closed"),
    ) -> list[Sprint]:
        self.sprint_calls.append((board_id, states))
        return [
            Sprint(
                id=457,
                name="Sprint 43",
                start_date=date(2026, 5, 16),
                end_date=date(2026, 5, 30),
                state="active",
            ),
            Sprint(
                id=456,
                name="Sprint 42",
                start_date=date(2026, 5, 1),
                end_date=date(2026, 5, 15),
                state="closed",
            ),
        ]

    def search_issue_keys_and_types(self, jql: str) -> list[tuple[str, str | None]]:
        self.issue_summary_calls.append(jql)
        return [
            ("ABC-1", "Story"),
            ("ABC-2", "Story"),
            ("ABC-3", "Bug"),
        ]


class FakeSprintErrorJiraClient(FakeJiraClient):
    def list_boards(
        self,
        project_key: str,
        board_type: str | None = None,
    ) -> list[Board]:
        self.board_calls.append((project_key, board_type))
        return [Board(id=123, name="Kanban ABC", type="kanban")]

    def list_board_sprints(
        self,
        board_id: int,
        states: tuple[str, ...] = ("active", "closed"),
    ) -> list[Sprint]:
        self.sprint_calls.append((board_id, states))
        raise requests.HTTPError("The board does not support sprints")


class FakeBoardErrorJiraClient(FakeJiraClient):
    def list_boards(
        self,
        project_key: str,
        board_type: str | None = None,
    ) -> list[Board]:
        self.board_calls.append((project_key, board_type))
        raise requests.ConnectionError("Jira is unreachable")


class FakeServerInfoErrorJiraClient(FakeJiraClient):
    def server_info(self) -> dict[str, str]:
        self.server_info_calls += 1
        raise requests.ConnectionError("Jira serverInfo unavailable")


class FakeServerInfoTimeoutJiraClient(FakeJiraClient):
    def server_info(self) -> dict[str, str]:
        self.server_info_calls += 1
        raise requests.Timeout("Jira serverInfo timed out")


class FakeIssueSummaryErrorJiraClient(FakeJiraClient):
    def search_issue_keys_and_types(self, jql: str) -> list[tuple[str, str | None]]:
        self.issue_summary_calls.append(jql)
        raise requests.ConnectionError("Jira summary unavailable")


class FakeTempoClient:
    def __init__(self) -> None:
        self.team_calls = 0
        self.member_calls: list[int] = []

    def list_teams(self) -> list[TempoTeam]:
        self.team_calls += 1
        return [
            TempoTeam(id=10, name="Tempo Team ABC"),
            TempoTeam(id=20, name="Tempo Team DEF"),
        ]

    def list_team_members(self, team_id: int) -> list[TempoTeamMember]:
        self.member_calls.append(team_id)
        return [
            TempoTeamMember(
                identity=UserIdentity(
                    name="alice.tempo",
                    display_name="Alice Tempo",
                    key="JIRAUSER10000",
                )
            ),
            TempoTeamMember(
                identity=UserIdentity(
                    name="bob.tempo",
                    display_name="Bob Tempo",
                    key="JIRAUSER20000",
                )
            ),
        ]


class FakeTempoErrorClient(FakeTempoClient):
    def list_teams(self) -> list[TempoTeam]:
        self.team_calls += 1
        raise requests.ConnectionError("Tempo teams unavailable")


def test_healthz_returns_ok() -> None:
    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=FakeTempoClient(),
    )

    response = app.test_client().get("/healthz")

    assert response.status_code == 200
    assert response.text == "ok"


def test_assets_serves_vendored_frontend_files() -> None:
    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=FakeTempoClient(),
    )
    client = app.test_client()

    mdi_css = client.get("/assets/vendor/mdi/css/materialdesignicons.min.css")
    chart_js = client.get("/assets/vendor/chartjs/chart.umd.js")
    mdi_font = client.get("/assets/vendor/mdi/fonts/materialdesignicons-webfont.woff2")
    favicon = client.get("/assets/favicon.svg")

    assert mdi_css.status_code == 200
    assert "Material Design Icons" in mdi_css.text
    assert chart_js.status_code == 200
    assert "Chart.js v4.4.9" in chart_js.text
    assert mdi_font.status_code == 200
    assert len(mdi_font.data) > 0
    assert favicon.status_code == 200
    assert 'fill="#0969da"' in favicon.text
    assert "M16.5,5.5A2,2" in favicon.text


def test_create_app_uses_short_home_jira_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_timeouts: list[float] = []
    jira = FakeJiraClient()

    def create_jira_client(
        settings: Settings,
        request_timeout: float = 30,
    ) -> FakeJiraClient:
        captured_timeouts.append(request_timeout)
        return jira

    monkeypatch.setattr(web_app, "create_jira_client", create_jira_client)
    app = create_app(
        _settings(),
        tempo_client=FakeTempoClient(),
    )

    response = app.test_client().get("/")

    assert response.status_code == 200
    assert captured_timeouts == [5.0]
    assert jira.server_info_calls == 1


def test_index_displays_boards_and_sprints() -> None:
    jira = FakeJiraClient()
    tempo = FakeTempoClient()
    app = create_app(_settings(), jira_client=jira, tempo_client=tempo)

    response = app.test_client().get("/")

    assert response.status_code == 200
    assert "Equipe ABC" in response.text
    assert "Analyse par sprint Jira" in response.text
    assert "Analyse par période et JQL" in response.text
    assert "data-auto-submit-on-change" in response.text
    assert '<details class="home-panel analysis-panel" open>' in response.text
    assert '<details class="home-panel analysis-panel">' in response.text
    assert '<summary class="analysis-summary">' in response.text
    assert "Usage principal" in response.text
    assert "Usage avancé" in response.text
    assert 'method="get" action="/participants"' in response.text
    assert 'name="report_mode"' not in response.text
    assert 'name="start_date" type="date"' in response.text
    assert 'name="end_date" type="date"' in response.text
    assert 'name="jql"' in response.text
    assert 'name="sprint_name"' in response.text
    assert "Sprint 42" in response.text
    assert "Sprint 43" in response.text
    assert "Tempo Team ABC" not in response.text
    assert "Tempo Team DEF" not in response.text
    assert "Charger les membres" not in response.text
    assert "Afficher les sprints" not in response.text
    assert "Valider les membres" not in response.text
    assert "2026-05-01" in response.text
    assert "2026-05-16" in response.text
    assert "/assets/vendor/mdi/css/materialdesignicons.min.css" in response.text
    assert '<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">' in (
        response.text
    )
    assert "/assets/min/common.min.css" in response.text
    assert "/assets/min/home.min.css" in response.text
    assert "/assets/min/table.min.css" in response.text
    assert "/assets/min/theme.min.js" in response.text
    assert "/assets/min/table.min.js" in response.text
    assert "/assets/min/home.min.js" in response.text
    assert "cdn.jsdelivr.net" not in response.text
    assert "app-navbar" in response.text
    assert "app-brand" in response.text
    assert "Navigation principale" in response.text
    assert "mdi-arrow-right" in response.text
    assert "data-theme-toggle" in response.text
    assert "theme-switch" in response.text
    assert 'role="switch"' in response.text
    assert "data-enhanced-table" in response.text
    assert "data-table-search" in response.text
    assert "data-report-generation-form" not in response.text
    assert "Continuer" in response.text
    assert "Génération en cours..." not in response.text
    assert 'data-default-sort-column="1"' in response.text
    assert 'data-default-sort-direction="desc"' in response.text
    assert 'aria-sort="descending"' in response.text
    assert "mdi-magnify" in response.text
    assert "mdi-arrow-down" in response.text
    assert "table-row-success" in response.text
    assert "badge-active" in response.text
    assert "Actif" in response.text
    assert "badge-closed" in response.text
    assert "Clos" in response.text
    assert jira.server_info_calls == 1
    assert jira.board_calls == [("ABC", "scrum")]
    assert jira.sprint_calls == [(123, ("active", "closed"))]
    assert tempo.team_calls == 0
    assert tempo.member_calls == []


def test_index_ignores_tempo_member_selection() -> None:
    tempo = FakeTempoClient()
    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=tempo,
    )

    response = app.test_client().get(
        "/",
        query_string=[
            ("board_id", "123"),
            ("tempo_team_id", "10"),
            ("tempo_worker", "JIRAUSER10000"),
        ],
    )

    assert response.status_code == 200
    assert tempo.team_calls == 0
    assert tempo.member_calls == []
    assert "Analyse par sprint Jira" in response.text
    assert "Analyse par période et JQL" in response.text
    assert "Sprint 42" in response.text
    assert 'value="JIRAUSER10000"' not in response.text
    assert 'value="JIRAUSER20000"' not in response.text
    assert 'name="tempo_members_loaded"' not in response.text
    assert 'name="tempo_workers_validated"' not in response.text


def test_index_uses_configured_english_language() -> None:
    app = create_app(
        _settings(language="en"),
        jira_client=FakeJiraClient(),
        tempo_client=FakeTempoClient(),
    )

    response = app.test_client().get("/")

    assert response.status_code == 200
    assert '<html lang="en">' in response.text
    assert "Jira sprint analysis" in response.text
    assert "Period and JQL analysis" in response.text
    assert "Primary use" in response.text
    assert "Advanced use" in response.text
    assert "Continue" in response.text
    assert "Navigation principale" not in response.text


def test_index_fails_fast_when_jira_server_info_is_unreachable() -> None:
    jira = FakeServerInfoErrorJiraClient()
    app = create_app(
        _settings(),
        jira_client=jira,
        tempo_client=FakeTempoClient(),
    )

    response = app.test_client().get("/")

    assert response.status_code == 502
    assert "<h1>Jira inaccessible</h1>" in response.text
    assert (
        "Impossible de contacter Jira avec la configuration actuelle" in response.text
    )
    assert "Jira serverInfo unavailable" not in response.text
    assert "ConnectionError" in response.text
    assert 'class="error-panel"' in response.text
    assert 'href="/assets/min/common.min.css"' in response.text
    assert 'src="/assets/min/theme.min.js"' in response.text
    assert jira.server_info_calls == 1
    assert jira.board_calls == []
    assert jira.sprint_calls == []


def test_index_logs_jira_timeout_without_stacktrace(
    caplog: pytest.LogCaptureFixture,
) -> None:
    jira = FakeServerInfoTimeoutJiraClient()
    app = create_app(
        _settings(),
        jira_client=jira,
        tempo_client=FakeTempoClient(),
    )

    with caplog.at_level(logging.ERROR):
        response = app.test_client().get("/")

    assert response.status_code == 502
    assert "Unable to contact Jira server info: Timeout" in caplog.text
    assert "Jira serverInfo timed out" not in caplog.text
    assert "Traceback" not in caplog.text
    assert jira.server_info_calls == 1


def test_index_handles_jira_board_lookup_error(caplog) -> None:
    jira = FakeBoardErrorJiraClient()
    app = create_app(
        _settings(),
        jira_client=jira,
        tempo_client=FakeTempoClient(),
    )

    with caplog.at_level(logging.WARNING, logger="resprint"):
        response = app.test_client().get("/")
    assert len(caplog.records) == 1
    assert caplog.records[0].levelname == "WARNING"

    assert response.status_code == 200
    assert "Analyse par période et JQL" in response.text
    assert "Impossible de contacter Jira pour lister les boards" in response.text
    assert "Vérifie l&#39;URL, le token" in response.text
    assert jira.server_info_calls == 1
    assert jira.board_calls == [("ABC", "scrum")]
    assert jira.sprint_calls == []


def test_index_handles_board_without_sprints() -> None:
    jira = FakeSprintErrorJiraClient()
    app = create_app(
        _settings(),
        jira_client=jira,
        tempo_client=FakeTempoClient(),
    )

    response = app.test_client().get("/")

    assert response.status_code == 200
    assert "Kanban ABC" in response.text
    assert "Impossible de récupérer les sprints pour ce board" in response.text
    assert jira.sprint_calls == [(123, ("active", "closed"))]


def test_index_handles_tempo_team_lookup_error() -> None:
    tempo = FakeTempoErrorClient()
    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=tempo,
    )

    response = app.test_client().get("/")

    assert response.status_code == 200
    assert "Impossible de lister les équipes Tempo" not in response.text
    assert "Sprint 42" in response.text
    assert tempo.team_calls == 0


def test_participants_displays_selected_sprint_scope() -> None:
    jira = FakeJiraClient()
    tempo = FakeTempoClient()
    app = create_app(
        _settings(),
        jira_client=jira,
        tempo_client=tempo,
    )

    response = app.test_client().get(
        "/participants",
        query_string={"sprint_id": "456"},
    )

    assert response.status_code == 200
    assert "<h1>Participants du sprint</h1>" in response.text
    assert "Périmètre du rapport" in response.text
    assert "Sprint 42" in response.text
    assert "2026-05-01 -&gt; 2026-05-15" in response.text
    assert "Tickets sélectionnés" in response.text
    assert "3 tickets" in response.text
    assert 'class="scope-issue-type-name">Story</span>' in response.text
    assert 'class="scope-issue-type-count">2</span>' in response.text
    assert 'class="scope-issue-type-name">Bug</span>' in response.text
    assert 'class="scope-issue-type-count">1</span>' in response.text
    assert "Modifier le périmètre" in response.text
    assert "Sélectionnez au moins un membre Tempo" in response.text
    assert "Tempo Team ABC" in response.text
    assert 'action="/report"' in response.text
    assert 'name="sprint_id" value="456"' in response.text
    assert "Générer le rapport" in response.text
    assert (
        '<button type="submit" data-loading-label="Génération en cours..." disabled>'
    ) in response.text
    assert jira.get_sprint_calls == [456]
    assert jira.issue_summary_calls == ["sprint = 456"]
    assert tempo.team_calls == 1
    assert tempo.member_calls == []


def test_participants_lists_selected_tempo_team_members() -> None:
    tempo = FakeTempoClient()
    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=tempo,
    )

    response = app.test_client().get(
        "/participants",
        query_string={
            "sprint_id": "456",
            "tempo_team_id": "10",
        },
    )

    assert response.status_code == 200
    assert tempo.member_calls == [10]
    assert 'name="sprint_id" value="456"' in response.text
    assert 'name="tempo_team_id"' in response.text
    assert "Alice Tempo" in response.text
    assert "Bob Tempo" in response.text
    assert 'name="tempo_worker"' in response.text
    assert 'value="JIRAUSER10000"' in response.text
    assert 'value="JIRAUSER20000"' in response.text
    assert (
        '<button type="submit" data-loading-label="Génération en cours..." disabled>'
    ) not in response.text


def test_participants_displays_period_scope() -> None:
    jira = FakeJiraClient()
    app = create_app(
        _settings(),
        jira_client=jira,
        tempo_client=FakeTempoClient(),
    )

    response = app.test_client().get(
        "/participants",
        query_string={
            "sprint_name": "Iteration mai",
            "start_date": "2026-05-01",
            "end_date": "2026-05-15",
            "jql": "project = ABC",
        },
    )

    assert response.status_code == 200
    assert "Iteration mai" in response.text
    assert "2026-05-01 -&gt; 2026-05-15" in response.text
    assert "Tickets sélectionnés" in response.text
    assert "3 tickets" in response.text
    assert 'action="/report"' in response.text
    assert 'name="start_date" value="2026-05-01"' in response.text
    assert 'name="end_date" value="2026-05-15"' in response.text
    assert 'name="jql" value="project = ABC"' in response.text
    assert jira.issue_summary_calls == ["project = ABC"]


def test_participants_keeps_page_usable_when_issue_summary_fails() -> None:
    jira = FakeIssueSummaryErrorJiraClient()
    app = create_app(
        _settings(),
        jira_client=jira,
        tempo_client=FakeTempoClient(),
    )

    response = app.test_client().get(
        "/participants",
        query_string={"sprint_id": "456"},
    )

    assert response.status_code == 200
    assert "Sprint 42" in response.text
    assert "Tickets sélectionnés" not in response.text
    assert "Tempo Team ABC" in response.text
    assert 'action="/report"' in response.text
    assert jira.issue_summary_calls == ["sprint = 456"]


def test_participants_rejects_invalid_scope_params() -> None:
    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=FakeTempoClient(),
    )

    response = app.test_client().get(
        "/participants",
        query_string={
            "sprint_id": "456",
            "tempo_worker": "alice",
        },
    )

    assert response.status_code == 400
    assert "<h1>Paramètres invalides</h1>" in response.text
    assert "Le paramètre &#39;tempo_worker&#39; n&#39;est pas autorisé" in response.text


def test_report_get_builds_and_displays_report() -> None:
    calls: list[dict[str, object]] = []

    def build_report_func(
        settings: Settings,
        sprint_id: int,
        tempo_worker_keys: tuple[str, ...] = (),
        tempo_team_id: int | None = None,
    ) -> ReportContext:
        calls.append(
            {
                "settings": settings,
                "sprint_id": sprint_id,
                "tempo_worker_keys": tempo_worker_keys,
                "tempo_team_id": tempo_team_id,
            }
        )
        return ReportContext(
            review=SprintReview(
                completed=(),
                unfinished_with_time=(),
                not_started=(),
            ),
            sprint=Sprint(
                id=sprint_id,
                name="Sprint 42",
                start_date=date(2026, 5, 1),
                end_date=date(2026, 5, 15),
                state="closed",
            ),
            jira_base_url="https://jira.example.test",
            participants=("Alice Tempo", "Bob Tempo"),
        )

    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=FakeTempoClient(),
        build_report_func=build_report_func,
    )

    response = app.test_client().get(
        "/report",
        query_string={
            "sprint_id": "456",
            "tempo_team_id": "10",
        },
    )

    assert response.status_code == 200
    assert "<h1>Sprint 42</h1>" in response.text
    assert "Participants" in response.text
    assert "Alice Tempo" in response.text
    assert "Bob Tempo" in response.text
    assert "report-export" in response.text
    assert "Exporter" in response.text
    assert calls[0]["sprint_id"] == 456
    assert calls[0]["tempo_worker_keys"] == ("JIRAUSER10000", "JIRAUSER20000")
    assert calls[0]["tempo_team_id"] is None


def test_report_get_passes_tempo_workers_to_generator() -> None:
    calls: list[dict[str, object]] = []
    tempo = FakeTempoClient()

    def build_report_func(
        settings: Settings,
        sprint_id: int,
        tempo_worker_keys: tuple[str, ...] = (),
        tempo_team_id: int | None = None,
    ) -> ReportContext:
        calls.append(
            {
                "settings": settings,
                "sprint_id": sprint_id,
                "tempo_worker_keys": tempo_worker_keys,
                "tempo_team_id": tempo_team_id,
            }
        )
        return ReportContext(
            review=SprintReview(
                completed=(),
                unfinished_with_time=(),
                not_started=(),
            ),
            sprint=Sprint(
                id=sprint_id,
                name="Sprint 42",
                start_date=date(2026, 5, 1),
                end_date=date(2026, 5, 15),
                state="closed",
            ),
            jira_base_url="https://jira.example.test",
        )

    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=tempo,
        build_report_func=build_report_func,
    )

    response = app.test_client().get(
        "/report",
        query_string=[
            ("sprint_id", "456"),
            ("tempo_worker", "alice.tempo"),
            ("tempo_worker", "bob.tempo"),
            ("tempo_worker", "alice.tempo"),
        ],
    )

    assert response.status_code == 200
    assert calls[0]["tempo_worker_keys"] == ("alice.tempo", "bob.tempo")
    assert calls[0]["tempo_team_id"] is None
    assert tempo.member_calls == []


def test_report_get_rejects_missing_tempo_workers() -> None:
    def build_report_func(
        settings: Settings,
        sprint_id: int,
        tempo_worker_keys: tuple[str, ...] = (),
        tempo_team_id: int | None = None,
    ) -> ReportContext:
        raise AssertionError("build_report_func ne doit pas etre appele")

    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=FakeTempoClient(),
        build_report_func=build_report_func,
    )

    response = app.test_client().get(
        "/report",
        query_string={"sprint_id": "456"},
    )

    assert response.status_code == 400
    assert "<h1>Paramètres invalides</h1>" in response.text
    assert "Sélectionnez au moins un membre Tempo" in response.text


def test_report_get_builds_period_report_from_jql() -> None:
    calls: list[dict[str, object]] = []

    def build_report_func(
        settings: Settings,
        sprint_id: int | None = None,
        jql: str | None = None,
        sprint_start: date | None = None,
        sprint_end: date | None = None,
        sprint_name: str | None = None,
        tempo_worker_keys: tuple[str, ...] = (),
        tempo_team_id: int | None = None,
    ) -> ReportContext:
        calls.append(
            {
                "settings": settings,
                "sprint_id": sprint_id,
                "jql": jql,
                "sprint_start": sprint_start,
                "sprint_end": sprint_end,
                "sprint_name": sprint_name,
                "tempo_worker_keys": tempo_worker_keys,
                "tempo_team_id": tempo_team_id,
            }
        )
        return ReportContext(
            review=SprintReview(
                completed=(),
                unfinished_with_time=(),
                not_started=(),
            ),
            sprint=Sprint(
                id=0,
                name="Iteration mai",
                start_date=date(2026, 5, 1),
                end_date=date(2026, 5, 15),
            ),
            jira_base_url="https://jira.example.test",
            jql="project = ABC AND fixVersion = 2026.05",
        )

    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=FakeTempoClient(),
        build_report_func=build_report_func,
    )

    response = app.test_client().get(
        "/report",
        query_string={
            "sprint_name": "Iteration mai",
            "start_date": "2026-05-01",
            "end_date": "2026-05-15",
            "jql": "project = ABC AND fixVersion = 2026.05",
            "tempo_team_id": "10",
        },
    )

    assert response.status_code == 200
    assert "<h1>Iteration mai</h1>" in response.text
    assert "project = ABC AND fixVersion = 2026.05" in response.text
    assert calls[0]["sprint_id"] is None
    assert calls[0]["jql"] == "project = ABC AND fixVersion = 2026.05"
    assert calls[0]["sprint_start"] == date(2026, 5, 1)
    assert calls[0]["sprint_end"] == date(2026, 5, 15)
    assert calls[0]["sprint_name"] == "Iteration mai"
    assert calls[0]["tempo_worker_keys"] == ("JIRAUSER10000", "JIRAUSER20000")
    assert calls[0]["tempo_team_id"] is None


def test_report_get_renders_error_page_when_generation_request_is_invalid() -> None:
    def build_report_func(
        settings: Settings,
        sprint_id: int | None = None,
        jql: str | None = None,
        sprint_start: date | None = None,
        sprint_end: date | None = None,
        sprint_name: str | None = None,
        tempo_worker_keys: tuple[str, ...] = (),
        tempo_team_id: int | None = None,
    ) -> ReportContext:
        raise ValueError("JQL invalide")

    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=FakeTempoClient(),
        build_report_func=build_report_func,
    )

    response = app.test_client().get(
        "/report",
        query_string={
            "jql": "project = ABC",
            "start_date": "2026-05-01",
            "end_date": "2026-05-15",
            "tempo_worker": "alice.tempo",
        },
    )

    assert response.status_code == 400
    assert "<h1>Paramètres invalides</h1>" in response.text
    assert 'class="error-panel"' in response.text
    assert 'href="/assets/min/common.min.css"' in response.text
    assert 'src="/assets/min/theme.min.js"' in response.text
    assert "Retour à l&#39;accueil" in response.text
    assert "Impossible de générer le rapport: JQL invalide" in response.text
    assert "Traceback" not in response.text


def test_report_get_renders_error_page_when_required_params_are_missing() -> None:
    def build_report_func(
        settings: Settings,
        sprint_id: int,
        tempo_worker_keys: tuple[str, ...] = (),
        tempo_team_id: int | None = None,
    ) -> ReportContext:
        raise AssertionError("build_report_func ne doit pas etre appele")

    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=FakeTempoClient(),
        build_report_func=build_report_func,
    )

    response = app.test_client().get(
        "/report",
        query_string={},
    )

    assert response.status_code == 400
    assert "<h1>Paramètres invalides</h1>" in response.text
    assert "Le paramètre &#39;sprint_id&#39; est requis" in response.text
    assert "Traceback" not in response.text


def test_report_get_rejects_unexpected_params() -> None:
    def build_report_func(
        settings: Settings,
        sprint_id: int,
        tempo_worker_keys: tuple[str, ...] = (),
        tempo_team_id: int | None = None,
    ) -> ReportContext:
        raise AssertionError("build_report_func ne doit pas etre appele")

    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=FakeTempoClient(),
        build_report_func=build_report_func,
    )

    response = app.test_client().get(
        "/report",
        query_string={
            "sprint_id": "456",
            "board_id": "123",
        },
    )

    assert response.status_code == 400
    assert "<h1>Paramètres invalides</h1>" in response.text
    assert "Le paramètre &#39;board_id&#39; n&#39;est pas autorisé" in response.text
    assert "Traceback" not in response.text


def test_report_get_rejects_mixed_mode_params() -> None:
    def build_report_func(
        settings: Settings,
        sprint_id: int | None = None,
        jql: str | None = None,
        sprint_start: date | None = None,
        sprint_end: date | None = None,
        sprint_name: str | None = None,
        tempo_worker_keys: tuple[str, ...] = (),
        tempo_team_id: int | None = None,
    ) -> ReportContext:
        raise AssertionError("build_report_func ne doit pas etre appele")

    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=FakeTempoClient(),
        build_report_func=build_report_func,
    )

    response = app.test_client().get(
        "/report",
        query_string={
            "sprint_id": "456",
            "jql": "project = ABC",
            "start_date": "2026-05-01",
            "end_date": "2026-05-15",
        },
    )

    assert response.status_code == 400
    assert "<h1>Paramètres invalides</h1>" in response.text
    assert (
        "Les paramètres du rapport ne peuvent pas mélanger les modes sprint et période"
        in response.text
    )
    assert "Traceback" not in response.text


def test_report_get_renders_error_page_when_jira_or_tempo_is_unreachable() -> None:
    def build_report_func(
        settings: Settings,
        sprint_id: int,
        tempo_worker_keys: tuple[str, ...] = (),
        tempo_team_id: int | None = None,
    ) -> ReportContext:
        raise requests.ConnectionError("Jira timeout")

    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=FakeTempoClient(),
        build_report_func=build_report_func,
    )

    response = app.test_client().get(
        "/report",
        query_string={
            "sprint_id": "456",
            "tempo_worker": "alice.tempo",
        },
    )

    assert response.status_code == 502
    assert "<h1>Erreur Jira ou Tempo</h1>" in response.text
    assert "Impossible de contacter Jira ou Tempo" in response.text
    assert "Jira timeout" not in response.text
    assert "ConnectionError" in response.text
    assert "Traceback" not in response.text


def _settings(language: str = "fr") -> Settings:
    return Settings(
        jira_base_url="https://jira.example.test",
        jira_api_token="token",
        jira_rest_api_version="2",
        jira_project_key="ABC",
        jira_ca_bundle=None,
        done_status_categories=frozenset({"done"}),
        min_seconds=1,
        parent_field=None,
        log_level="error",
        language=language,
    )


@pytest.mark.parametrize(
    "url",
    ["/?board_id=invalid", "/participants?sprint_id=456&tempo_team_id=invalid"],
)
def test_malformed_identifiers_return_400_without_server_error(url):
    jira = FakeJiraClient()
    app = create_app(_settings(), jira_client=jira, tempo_client=FakeTempoClient())
    app.testing = True
    response = app.test_client().get(url)
    assert response.status_code == 400
    assert "Paramètres invalides" in response.text
    assert "Traceback" not in response.text
    assert jira.sprint_calls == []


@pytest.mark.parametrize("failure", [requests.Timeout, requests.ConnectionError])
def test_participants_scope_failure_returns_502(monkeypatch, failure):
    jira = FakeJiraClient()

    def fail(*args):
        raise failure("Jira unavailable")

    monkeypatch.setattr(jira, "get_sprint", fail)
    app = create_app(_settings(), jira_client=jira, tempo_client=FakeTempoClient())
    response = app.test_client().get("/participants?sprint_id=456")
    assert response.status_code == 502
    assert "Jira unavailable" not in response.text
    assert failure.__name__ in response.text
    assert "Traceback" not in response.text


@pytest.mark.parametrize(
    "project_key, boards, expected",
    [
        (None, [], "JIRA_PROJECT_KEY est requis"),
        ("ABC", [], "Aucun board Scrum Jira pour le projet ABC"),
    ],
)
def test_home_explains_why_no_board_can_be_selected(
    monkeypatch, project_key, boards, expected
):
    from dataclasses import replace

    jira = FakeJiraClient()
    monkeypatch.setattr(jira, "list_boards", lambda *a, **kw: boards)
    app = create_app(
        replace(_settings(), jira_project_key=project_key),
        jira_client=jira,
        tempo_client=FakeTempoClient(),
    )
    response = app.test_client().get("/")
    assert response.status_code == 200
    assert expected in response.text
    assert jira.sprint_calls == []


@pytest.mark.parametrize(
    "method, message",
    [
        ("list_teams", "Impossible de lister les équipes Tempo"),
        ("list_team_members", "Impossible de lister les membres"),
    ],
)
def test_participants_remains_usable_when_tempo_lookups_fail(
    monkeypatch, method, message
):
    tempo = FakeTempoClient()

    def fail(*args):
        raise requests.Timeout("Tempo unavailable")

    monkeypatch.setattr(tempo, method, fail)
    app = create_app(_settings(), jira_client=FakeJiraClient(), tempo_client=tempo)
    response = app.test_client().get("/participants?sprint_id=456&tempo_team_id=10")
    assert response.status_code == 200
    assert message in response.text
    assert "Sprint 42" in response.text
    assert "Traceback" not in response.text
    if method == "list_team_members":
        assert "disabled" in response.text
        assert 'class="tempo-member-option"' not in response.text


def test_member_options_drop_unidentifiable_and_duplicate_users(monkeypatch):
    tempo = FakeTempoClient()
    monkeypatch.setattr(
        tempo,
        "list_team_members",
        lambda _: [
            TempoTeamMember(UserIdentity()),
            TempoTeamMember(UserIdentity(key="USER-1", display_name="Alice")),
            TempoTeamMember(UserIdentity(key="user-1", display_name="Duplicate Alice")),
            TempoTeamMember(UserIdentity(name="bob")),
        ],
    )
    app = create_app(_settings(), jira_client=FakeJiraClient(), tempo_client=tempo)
    response = app.test_client().get("/participants?sprint_id=456&tempo_team_id=10")
    assert response.status_code == 200
    assert response.text.count('class="tempo-member-option"') == 2
    assert 'value="USER-1"' in response.text
    assert 'value="bob"' in response.text
    assert "Duplicate Alice" not in response.text


@pytest.mark.parametrize(
    "query",
    [
        {"sprint_id": "456", "sprint_name": "Unexpected"},
        {
            "sprint_id": "456",
            "jql": "project = ABC",
            "start_date": "2026-05-01",
            "end_date": "2026-05-15",
        },
    ],
)
@pytest.mark.parametrize("endpoint", ["/report", "/participants"])
def test_invalid_scope_combinations_are_rejected_before_report_generation(
    endpoint, query
):
    def unused(*args, **kwargs):
        raise AssertionError("Invalid input must not build a report")

    app = create_app(
        _settings(),
        jira_client=FakeJiraClient(),
        tempo_client=FakeTempoClient(),
        build_report_func=unused,
    )
    response = app.test_client().get(endpoint, query_string=query)
    assert response.status_code == 400
    assert "Paramètres invalides" in response.text
    assert "Traceback" not in response.text


def test_invalid_request_is_one_warning_without_traceback_or_raw_query(caplog):
    app = create_app(
        _settings(), jira_client=FakeJiraClient(), tempo_client=FakeTempoClient()
    )
    with caplog.at_level(logging.DEBUG, logger="resprint"):
        response = app.test_client().get("/participants?sprint_id=secret-value")
    assert response.status_code == 400
    failures = [
        record for record in caplog.records if record.levelno >= logging.WARNING
    ]
    assert len(failures) == 1
    assert failures[0].levelno == logging.WARNING
    assert "status=400" in failures[0].message
    assert all(record.exc_info is None for record in failures)
    assert "secret-value" not in caplog.text


def test_healthcheck_does_not_generate_info_or_warning_events(caplog):
    app = create_app(
        _settings(), jira_client=FakeJiraClient(), tempo_client=FakeTempoClient()
    )
    with caplog.at_level(logging.INFO, logger="resprint"):
        assert app.test_client().get("/healthz").status_code == 200
    assert not [
        record for record in caplog.records if record.name.startswith("resprint")
    ]


def test_fatal_upstream_error_is_logged_once_without_remote_content(
    monkeypatch, caplog
):
    jira = FakeJiraClient()

    def fail():
        raise requests.ConnectionError(
            "https://user:private-token@jira.test/?secret=body"
        )

    monkeypatch.setattr(jira, "server_info", fail)
    app = create_app(_settings(), jira_client=jira, tempo_client=FakeTempoClient())
    with caplog.at_level(logging.DEBUG, logger="resprint"):
        response = app.test_client().get("/")
    assert response.status_code == 502
    failures = [
        record for record in caplog.records if record.levelno >= logging.WARNING
    ]
    assert len(failures) == 1
    assert failures[0].levelno == logging.ERROR
    assert failures[0].funcName == "index"
    assert "ConnectionError" in failures[0].message
    assert "private-token" not in caplog.text
    assert "secret=body" not in caplog.text
    assert failures[0].exc_info is None


@pytest.mark.parametrize(
    "headers, status",
    [
        ({"Host": "invalid.example.test"}, 400),
        ({"Origin": "http://localhost:9000"}, 403),
        ({"Sec-Fetch-Site": "cross-site"}, 403),
        ({"Sec-Fetch-Site": "same-site"}, 403),
        ({"Referer": "https://example.test/"}, 403),
        ({"Referer": "http://[bad-url"}, 403),
    ],
)
def test_local_runtime_rejects_foreign_browser_requests_before_jira(headers, status):
    jira = FakeJiraClient()
    app = create_app(_settings(), jira_client=jira, local_hosts=["localhost"])
    response = app.test_client().get("/", headers=headers)
    assert response.status_code == status
    assert jira.server_info_calls == 0
    assert "Access-Control-Allow-Origin" not in response.headers


def test_local_responses_are_private_and_retain_same_origin_navigation():
    jira = FakeJiraClient()
    app = create_app(_settings(), jira_client=jira, local_hosts=["localhost"])
    response = app.test_client().get(
        "/", headers={"Sec-Fetch-Site": "same-origin", "Referer": "http://localhost/"}
    )
    assert response.status_code == 200
    assert jira.server_info_calls == 1
    assert response.cache_control.no_store
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["Content-Security-Policy"] == "frame-ancestors 'none'"
    assert response.headers["Cross-Origin-Resource-Policy"] == "same-origin"


def test_unhandled_failure_log_omits_raw_exception_and_url(caplog):
    jira = FakeJiraClient()

    def fail():
        raise RuntimeError("secret-in-exception")

    jira.server_info = fail
    app = create_app(_settings(), jira_client=jira)
    response = app.test_client().get("/?jql=private-query")
    assert response.status_code == 500
    assert "RuntimeError" in caplog.text
    for private in ("secret-in-exception", "private-query", "Traceback"):
        assert private not in caplog.text
        assert private not in response.text
