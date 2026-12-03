from __future__ import annotations

from resprint.durations import duration_display
from resprint.exporters.common import (
    escape_markdown_table,
    format_duration,
    has_items,
)
from resprint.frontend.i18n import t
from resprint.logging import get_logger
from resprint.models import IssueReviewItem, Sprint, SprintReview

logger = get_logger(__name__)


def render_markdown(
    review: SprintReview,
    sprint: Sprint,
    jira_base_url: str,
    code_reviews: dict | None = None,
    hours_per_day: float | None = None,
) -> str:
    with duration_display(hours_per_day):
        return _render_markdown(review, sprint, jira_base_url, code_reviews)


def _render_markdown(
    review: SprintReview,
    sprint: Sprint,
    jira_base_url: str,
    code_reviews: dict | None = None,
) -> str:
    logger.info("Rendering Markdown report for sprint %s", sprint.name)
    lines = [
        f"# ReSprint - {sprint.name}",
        "",
        t(
            "report.period_name",
            start=sprint.start_date.isoformat(),
            end=sprint.end_date.isoformat(),
        ),
        "",
    ]

    if has_items(review):
        sections = [
            ("report.completed_issues", review.completed),
            ("report.unfinished_with_time_issues", review.unfinished_with_time),
            ("report.not_started_issues", review.not_started),
        ]
        if review.out_of_sprint:
            sections.append(("report.out_of_sprint", review.out_of_sprint))
        for title, items in sections:
            lines.extend(_render_section(t(title), items, jira_base_url))
    else:
        lines.extend([t("report.no_issues_in_review"), ""])

    if code_reviews is not None:
        from resprint.exporters.reviews import review_markdown

        lines.extend(review_markdown(code_reviews, jira_base_url))

    return "\n".join(lines) + "\n"


def _render_section(
    title: str,
    items: tuple[IssueReviewItem, ...],
    jira_base_url: str,
) -> list[str]:
    logger.debug("Rendering Markdown section '%s' with %s items", title, len(items))
    lines = [f"## {title}", ""]
    if not items:
        lines.extend([t("report.empty_ticket"), ""])
        return lines

    columns = (
        "table.issue_key",
        "table.title",
        "table.status",
        "report.priority",
        "report.original_estimate",
        "report.spent_during_sprint",
    )
    lines.extend(
        [
            "| " + " | ".join(t(column) for column in columns) + " |",
            "| --- | --- | --- | --- | ---: | ---: |",
        ]
    )
    for item in items:
        issue = item.issue
        issue_url = f"{jira_base_url}/browse/{issue.key}"
        lines.append(
            "| "
            f"[{issue.key}]({issue_url}) | "
            f"{escape_markdown_table(issue.summary or '-')} | "
            f"{escape_markdown_table(issue.status or '-')} | "
            f"{escape_markdown_table(issue.priority or '-')} | "
            f"{format_duration(issue.original_estimate_seconds)} | "
            f"{format_duration(item.tempo_seconds)} |"
        )

    lines.append("")
    return lines
