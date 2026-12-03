from __future__ import annotations

from resprint.durations import seconds_per_day
from resprint.frontend.i18n import t
from resprint.models import IssueReviewItem, SprintReview


def item_to_json(item: IssueReviewItem) -> dict[str, object]:
    return {
        "key": item.issue.key,
        "summary": item.issue.summary,
        "issue_type": item.issue.issue_type,
        "parent": item.issue.parent,
        "priority": item.issue.priority,
        "fix_versions": list(item.issue.fix_versions),
        "status": item.issue.status,
        "status_category": item.issue.status_category,
        "assignee": item.issue.assignee,
        "original_estimate_seconds": item.issue.original_estimate_seconds,
        "remaining_estimate_seconds": item.issue.remaining_estimate_seconds,
        "is_over_original_estimate": item.is_over_original_estimate,
        "total_seconds": item.total_seconds,
        "total_hours": round(item.total_hours, 2),
        "tempo_seconds": item.tempo_seconds,
        "tempo_hours": round(item.tempo_hours, 2),
        "total_time_spent_by_user": [
            {
                "user": user_time.user,
                "seconds": user_time.seconds,
                "hours": round(user_time.hours, 2),
            }
            for user_time in item.total_time_spent_by_user
        ],
        "time_spent_by_user": [
            {
                "user": user_time.user,
                "seconds": user_time.seconds,
                "hours": round(user_time.hours, 2),
            }
            for user_time in item.time_spent_by_user
        ],
        "worklog_count": item.worklog_count,
        "authors": list(item.authors),
        "comments": [
            {
                "id": comment.id,
                "author": comment.author,
                "created_at": comment.created_at.isoformat(),
                "body": comment.body,
            }
            for comment in item.comments
        ],
        "changes": [
            {
                "author": change.author,
                "created_at": change.created_at.isoformat(),
                "field": change.field,
                "from_value": change.from_value,
                "to_value": change.to_value,
            }
            for change in item.changes
        ],
    }


def has_items(review: SprintReview) -> bool:
    return any(
        (
            review.completed,
            review.unfinished_with_time,
            review.not_started,
            review.out_of_sprint,
        )
    )


def escape_markdown_table(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def format_duration(seconds: int | None) -> str:
    if seconds is None:
        return "-"
    if seconds == 0:
        return "0m"
    sign = "-" if seconds < 0 else ""
    days, remainder = divmod(abs(seconds), seconds_per_day())
    hours, remainder = divmod(remainder, 3600)
    minutes = int(remainder // 60)
    parts = []
    if days:
        parts.append(f"{int(days)}{t('report.day_unit')}")
    if hours:
        parts.append(f"{int(hours)}h")
    if minutes:
        parts.append(f"{minutes}m")
    return sign + (" ".join(parts) if parts else "<1m")


def format_fix_versions(fix_versions: tuple[str, ...]) -> str:
    if not fix_versions:
        return "-"
    return ", ".join(fix_versions)


def format_bool(value: bool) -> str:
    return t("report.boolean_yes") if value else t("report.boolean_no")
