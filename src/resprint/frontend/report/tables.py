from __future__ import annotations

from resprint.frontend.i18n import t
from resprint.frontend.report.formatters import (
    duration_cell,
    priority_cell,
    render_issue_detail,
    status_cell,
)
from resprint.frontend.report.reviews import issue_review_count, render_issue_reviews
from resprint.frontend.utils.table import (
    DefaultSort,
    TableColumn,
    TableFilter,
    TableRow,
    link_cell,
    render_table_section,
    text_cell,
)
from resprint.frontend.utils.templates import render_template
from resprint.frontend.view_models.report.tables import (
    IssueRowView,
    ReportTableView,
)
from resprint.logging import get_logger

logger = get_logger(__name__)


def render_report_sections(
    tables: tuple[ReportTableView, ...], code_reviews: dict | None = None
) -> str:
    logger.debug(
        "HTML report sections: %s",
        [(table.title, len(table.rows)) for table in tables],
    )
    return "\n".join(_render_html_section(table, code_reviews) for table in tables)


def render_report_summary(tables: tuple[ReportTableView, ...]) -> str:
    return render_template("components/report/summary.html", tables=tables)


def _render_html_section(
    table: ReportTableView,
    code_reviews: dict | None = None,
) -> str:
    if not table.rows:
        logger.debug("Rendering empty HTML report section '%s'", table.title)
        return render_template(
            "components/report/empty_section.html",
            table=table,
        )

    logger.debug(
        "Rendering HTML report section '%s' with %s items",
        table.title,
        len(table.rows),
    )
    rows = [
        _html_row(
            row,
            code_reviews,
            outside=table.variant == "out-of-sprint",
            is_done=table.variant == "completed",
        )
        for row in table.rows
    ]
    return render_table_section(
        section_id=table.section_id,
        title=table.title,
        columns=_report_table_columns(code_reviews is not None),
        rows=rows,
        searchable=True,
        sortable=True,
        default_sort=DefaultSort("key"),
        filters=[
            TableFilter("project_key", t("table.project"), t("table.all_projects")),
            TableFilter("issue_type", t("table.type"), t("table.all_types")),
            TableFilter("priority", t("report.priority"), t("table.all_priorities")),
            TableFilter("status", t("table.status"), t("table.all_statuses")),
            TableFilter("parent", t("table.parent"), t("table.all_parents")),
            TableFilter("assignee", t("table.assignee"), t("table.all_assignees")),
        ],
        empty_message=t("table.no_matching_issue"),
        section_attributes={
            "data-report-table": "",
            "data-report-panel": "",
            "role": "tabpanel",
            "aria-labelledby": table.tab_id,
            "tabindex": "0",
        },
    )


def _html_row(
    row: IssueRowView,
    code_reviews: dict | None = None,
    outside: bool = False,
    is_done: bool | None = None,
) -> TableRow:
    return TableRow(
        cells={
            "key": link_cell(row.key, row.issue_url),
            "project_key": text_cell(row.project_key),
            "summary": text_cell(row.summary),
            "issue_type": text_cell(row.issue_type),
            "priority": priority_cell(row.priority),
            "status": status_cell(row.status),
            "reviews": text_cell("—", sort_value=-1)
            if outside
            else issue_review_count(code_reviews, row.key, is_done),
            "parent": text_cell(row.parent),
            "assignee": text_cell(row.assignee),
            "original_estimate": duration_cell(row.original_estimate),
            "remaining_estimate": duration_cell(row.remaining_estimate),
            "total_time": duration_cell(row.total_time),
            "sprint_time": duration_cell(row.sprint_time),
        },
        search_text=row.search_text,
        style=row.row_style,
        details_html=render_issue_detail(
            row.detail,
            render_issue_reviews(code_reviews, row.key) if not outside else "",
        ),
    )


def _report_table_columns(reviews_enabled: bool = False) -> list[TableColumn]:
    return [
        TableColumn("key", t("table.issue_key")),
        TableColumn(
            "project_key",
            t("table.project"),
            hidden=True,
            sortable=False,
        ),
        TableColumn("summary", t("table.title")),
        TableColumn("issue_type", t("table.type")),
        TableColumn("priority", t("report.priority"), sort_type="number"),
        TableColumn("status", t("table.status")),
        *(
            [
                TableColumn(
                    "reviews", t("reviews.title"), numeric=True, sort_type="number"
                )
            ]
            if reviews_enabled
            else []
        ),
        TableColumn("parent", t("table.parent")),
        TableColumn(
            "assignee",
            t("table.assignee"),
            short_label=t("table.assignee_short"),
        ),
        TableColumn(
            "original_estimate",
            t("report.original_estimate"),
            short_label=t("table.original"),
            numeric=True,
            totalable=True,
            sort_type="number",
        ),
        TableColumn(
            "remaining_estimate",
            t("report.remaining_estimate"),
            short_label=t("table.remaining"),
            numeric=True,
            totalable=True,
            sort_type="number",
        ),
        TableColumn(
            "total_time",
            t("table.total_time"),
            short_label=t("table.total"),
            numeric=True,
            totalable=True,
            sort_type="number",
        ),
        TableColumn(
            "sprint_time",
            t("table.sprint_time"),
            short_label=t("table.sprint"),
            numeric=True,
            totalable=True,
            sort_type="number",
        ),
    ]
