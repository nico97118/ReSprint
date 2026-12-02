from __future__ import annotations

TRANSLATIONS = {
    "app.brand": "ReSprint",
    "nav.main": "Main navigation",
    "nav.theme": "Toggle theme",
    "error.back_home": "Back to home",
    "home.project": "Jira project",
    "home.project_not_configured": "Not configured",
    "home.project_key_required": "JIRA_PROJECT_KEY is required to list Jira boards.",
    "home.analysis_sprint.title": "Jira sprint analysis",
    "home.analysis_sprint.subtitle": "Primary use",
    "home.board": "Board",
    "home.board.select": "Select a board",
    "home.board_error": (
        "Unable to contact Jira to list boards. "
        "Check the URL, token and project access rights."
    ),
    "home.jira_unreachable.title": "Jira unreachable",
    "home.jira_unreachable.message": (
        "Unable to contact Jira with the current configuration: {message}"
    ),
    "home.board_empty": "No Scrum Jira board found for project {project_key}.",
    "home.tempo_team": "Tempo team",
    "home.tempo_team.none": "No Tempo team",
    "home.tempo_team_error": (
        "Unable to list Tempo teams. Report generation requires a Tempo team."
    ),
    "home.tempo_members": "Tracked Tempo members",
    "home.tempo_members_error": "Unable to list selected Tempo team members.",
    "home.sprint_load_error": (
        "Unable to fetch sprints for this board. "
        "This is probably a board that does not support sprints."
    ),
    "home.no_sprints": "No active or closed sprint for this board.",
    "home.select_board": "Select a board to show sprints.",
    "home.analysis_period.title": "Period and JQL analysis",
    "home.analysis_period.subtitle": "Advanced use",
    "home.report_name": "Report name",
    "home.report_name.placeholder": "May iteration",
    "home.start_date": "Start date",
    "home.end_date": "End date",
    "home.jql": "JQL query",
    "home.jql.placeholder": "project = ABC AND fixVersion = 2026.05",
    "home.generate_report": "Generate report",
    "home.generate": "Generate",
    "home.continue": "Continue",
    "home.generating": "Generating...",
    "home.sprints.title": "Active and closed sprints",
    "home.sprints.empty": "No sprint matches the search.",
    "participants.title": "Sprint participants",
    "participants.scope.label": "Report scope",
    "participants.scope.edit": "Edit scope",
    "participants.scope.period_value": "{start} -> {end}",
    "participants.issue_summary.label": "Selected issues",
    "participants.issue_summary.total": "{count} issues",
    "participants.worker_required": (
        "Select at least one Tempo member to compute sprint time "
        "and identify in-progress issues."
    ),
    "report.invalid_params.title": "Invalid parameters",
    "report.invalid_params.message": "Unable to generate the report: {message}",
    "report.required_param": "The parameter '{name}' is required",
    "report.unexpected_param": "The parameter '{name}' is not allowed",
    "report.mixed_params": ("Report parameters cannot mix sprint and period modes"),
    "report.missing_sprint_id_without_jql": (
        "A sprint_id is required without a JQL query"
    ),
    "report.incomplete_explicit_sprint_period": (
        "--sprint-start and --sprint-end must be provided together"
    ),
    "report.missing_sprint_id_without_explicit_dates": (
        "A sprint_id is required without explicit start and end dates"
    ),
    "report.missing_tempo_selection": (
        "At least one Tempo member or Tempo team is required to generate a report"
    ),
    "report.period_name": "Period {start} - {end}",
    "report.no_issues_in_review": "No issue to report for this sprint review.",
    "report.over_original_estimate": "Original estimate exceeded",
    "report.summary_aria_label": "Report sections",
    "report.time_ratio_label": "Sprint / out-of-sprint ratio",
    "report.boolean_yes": "Yes",
    "report.boolean_no": "No",
    "report.external_error.title": "Jira or Tempo error",
    "report.external_error.message": (
        "Unable to contact Jira or Tempo while generating the report: {message}"
    ),
    "report.period": "Period",
    "report.participants": "Participants",
    "report.jql": "JQL",
    "report.jql.copy": "Copy JQL query",
    "report.jql.copied": "JQL query copied",
    "report.jql.open": "Open the query in Jira",
    "report.issues": "Issues",
    "report.export": "Export",
    "report.export.json": "JSON",
    "report.export.markdown": "Markdown",
    "report.filename_fallback": "report",
    "report.kpis": "KPI",
    "report.empty_ticket": "No issue.",
    "report.no_time": "No time spent.",
    "report.no_estimation": "No usable estimate.",
    "report.consumed_time_label": "Time",
    "report.ticket_label": "Issues",
    "report.hours": "Hours",
    "report.sprint": "Sprint",
    "report.out_of_sprint": "Out of sprint",
    "report.original": "Original",
    "report.spent_before": "Already spent",
    "report.remaining_estimated": "Remaining estimate",
    "report.group.sprint_view": "Sprint view",
    "report.group.consumed_time": "Time spent",
    "report.group.estimates": "Estimates",
    "report.ticket_distribution": "Issue distribution",
    "report.ticket_progress_aria": "{count} issues distributed by progress",
    "report.issue_type_consumed_time": "Sprint vs out-of-sprint by type",
    "report.priority_consumed_time": "Consumed time by priority",
    "report.priority_consumed_time_label": (
        "Sprint and out-of-sprint time consumed by Jira priority"
    ),
    "report.sprint_consumed_time": "Sprint time spent",
    "report.out_of_sprint_consumed_time": "Out-of-sprint time spent",
    "report.estimate_projection_by_type": "Projection vs original estimate by type",
    "report.original_estimate": "Original estimate",
    "report.remaining_estimate": "Remaining estimate",
    "report.total_sprint_time": "Total time spent during the sprint",
    "report.total_out_of_sprint_time": "Total time spent out of sprint",
    "report.total_original_estimate": "Total original estimate",
    "report.total_remaining_estimate": "Total remaining estimate",
    "report.no_out_of_sprint_time": "No out-of-sprint time.",
    "report.no_original_estimate": "No original estimate.",
    "report.no_remaining_estimate": "No remaining estimate.",
    "report.consumed_time_comparison_label": (
        "Sprint and out-of-sprint time spent by issue type"
    ),
    "report.estimate_projection_label": (
        "Time spent and remaining compared to the original estimate"
    ),
    "report.completed_issues": "Completed issues",
    "report.unfinished_with_time_issues": "Incomplete issues with logged time",
    "report.not_started_issues": "Not started issues",
    "report.unfinished_with_time_short": "Incomplete with time",
    "report.not_started_short": "Not started",
    "report.completed_short": "Completed",
    "report.started_short": "Started",
    "report.time_progress": "Time progress",
    "report.current_projection": "Current projection",
    "report.original_estimated_short": "Original estimate",
    "report.remaining_short": "Remaining",
    "report.spent_during_sprint": "Spent during the sprint",
    "report.remaining_estimation": "Remaining estimate",
    "report.priority": "Priority",
    "report.fix_version": "FixVersion",
    "report.sprint_time_by_user": "Sprint time by user",
    "report.sprint_time_by_user_markdown": "Sprint time by user",
    "report.sprint_time_by_user_html": "Sprint time by user",
    "report.sprint_comments": "Sprint comments",
    "report.sprint_activity": "Sprint activity",
    "report.sprint_activity_markdown": "Sprint activity",
    "report.sprint_activity_html": "Sprint activity",
    "report.unknown_author": "Unknown author",
    "report.empty_comment": "(empty comment)",
    "report.unknown_field": "unknown field",
    "report.no_priority": "No priority",
    "report.no_issue_type": "No type",
    "table.sprint": "Sprint",
    "table.start_date": "Start date",
    "table.end_date": "End date",
    "table.status": "Status",
    "table.report": "Report",
    "table.issue_key": "Issue key",
    "table.project": "Project",
    "table.title": "Title",
    "table.type": "Type",
    "table.parent": "Parent",
    "table.assignee": "Assignee",
    "table.assignee_short": "Assignee",
    "table.original": "Original",
    "table.remaining": "Remaining",
    "table.total": "Total",
    "table.sprint_time": "Sprint time",
    "table.total_time": "Total time spent",
    "table.all": "All",
    "table.all_projects": "All projects",
    "table.all_types": "All types",
    "table.all_priorities": "All priorities",
    "table.all_statuses": "All statuses",
    "table.all_parents": "All parents",
    "table.all_assignees": "All assignees",
    "table.no_results": "No results.",
    "table.no_matching_issue": "No issue matches the search.",
    "table.details": "Details",
    "table.show_details": "Show details",
    "table.selected_count": "{count} selected",
    "table.search_in": "Search in {title}",
    "table.search_placeholder": "Search...",
    "status.active": "Active",
    "status.closed": "Closed",
}

TRANSLATIONS.update(
    {
        "reviews.title": "Reviews",
        "reviews.snapshot": "Current state checked at {date}",
        "reviews.ref": "Review",
        "reviews.title_column": "Title",
        "reviews.state": "State",
        "reviews.repository": "Repository",
        "reviews.age": "Age (days)",
        "reviews.issues": "Linked issues",
        "reviews.open": "Open",
        "reviews.closed": "Closed",
        "reviews.abandoned": "Abandoned",
        "reviews.unknown": "Unknown",
        "reviews.empty": "No referenced reviews",
        "reviews.unavailable": "Phorge API lookup failed: unknown review states.",
        "reviews.repositories_unavailable": "Repository names are unavailable.",
    }
)

TRANSLATIONS["reviews.status"] = "Phorge status"

TRANSLATIONS.update(
    {
        "reviews.inconsistent_done": (
            "Completed issue with reviews that are not closed."
        ),
        "reviews.inconsistent_closed": (
            "All reviews are closed: the issue can be completed."
        ),
        "reviews.inconsistent_ready": (
            "All reviews are closed or ready to close: "
            "close the reviews then complete the issue."
        ),
    }
)

TRANSLATIONS.update(
    {
        "reviews.ready_to_close": "Ready to close",
    }
)

TRANSLATIONS.update(
    {
        "reviews.details": "Details",
        "reviews.approved": "Approved",
        "reviews.changes_requested": "Changes requested",
        "reviews.required_pending": "Required approval pending",
        "reviews.reviewer_unavailable": "Reviewer unavailable",
    }
)

TRANSLATIONS["reviews.author"] = "Author"

TRANSLATIONS.update({"report.day_unit": "d", "report.days": "Days"})
