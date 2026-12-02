from __future__ import annotations

TRANSLATIONS = {
    "app.brand": "ReSprint",
    "nav.main": "Navigation principale",
    "nav.theme": "Changer le thème",
    "error.back_home": "Retour à l'accueil",
    "home.project": "Projet Jira",
    "home.project_not_configured": "Non configuré",
    "home.project_key_required": (
        "JIRA_PROJECT_KEY est requis pour lister les boards Jira."
    ),
    "home.analysis_sprint.title": "Analyse par sprint Jira",
    "home.analysis_sprint.subtitle": "Usage principal",
    "home.board": "Board",
    "home.board.select": "Sélectionner un board",
    "home.board_error": (
        "Impossible de contacter Jira pour lister les boards. "
        "Vérifie l'URL, le token et les droits d'accès au projet."
    ),
    "home.jira_unreachable.title": "Jira inaccessible",
    "home.jira_unreachable.message": (
        "Impossible de contacter Jira avec la configuration actuelle: {message}"
    ),
    "home.board_empty": "Aucun board Scrum Jira pour le projet {project_key}.",
    "home.tempo_team": "Équipe Tempo",
    "home.tempo_team.none": "Aucune équipe Tempo",
    "home.tempo_team_error": (
        "Impossible de lister les équipes Tempo. "
        "La génération du rapport nécessite une équipe Tempo."
    ),
    "home.tempo_members": "Membres Tempo suivis",
    "home.tempo_members_error": (
        "Impossible de lister les membres de l'équipe Tempo sélectionnée."
    ),
    "home.sprint_load_error": (
        "Impossible de récupérer les sprints pour ce board. "
        "Il s'agit probablement d'un board qui ne supporte pas les sprints."
    ),
    "home.no_sprints": "Aucun sprint actif ou clos pour ce board.",
    "home.select_board": "Sélectionnez un board pour afficher les sprints.",
    "home.analysis_period.title": "Analyse par période et JQL",
    "home.analysis_period.subtitle": "Usage avancé",
    "home.report_name": "Nom du rapport",
    "home.report_name.placeholder": "Itération mai",
    "home.start_date": "Date de début",
    "home.end_date": "Date de fin",
    "home.jql": "Requête JQL",
    "home.jql.placeholder": "project = ABC AND fixVersion = 2026.05",
    "home.generate_report": "Générer le rapport",
    "home.generate": "Générer",
    "home.continue": "Continuer",
    "home.generating": "Génération en cours...",
    "home.sprints.title": "Sprints actifs et clos",
    "home.sprints.empty": "Aucun sprint ne correspond à la recherche.",
    "participants.title": "Participants du sprint",
    "participants.scope.label": "Périmètre du rapport",
    "participants.scope.edit": "Modifier le périmètre",
    "participants.scope.period_value": "{start} -> {end}",
    "participants.issue_summary.label": "Tickets sélectionnés",
    "participants.issue_summary.total": "{count} tickets",
    "participants.worker_required": (
        "Sélectionnez au moins un membre Tempo pour calculer le temps sprint "
        "et identifier les tickets en cours."
    ),
    "report.invalid_params.title": "Paramètres invalides",
    "report.invalid_params.message": "Impossible de générer le rapport: {message}",
    "report.required_param": "Le paramètre '{name}' est requis",
    "report.unexpected_param": "Le paramètre '{name}' n'est pas autorisé",
    "report.mixed_params": (
        "Les paramètres du rapport ne peuvent pas mélanger les modes sprint et période"
    ),
    "report.missing_sprint_id_without_jql": (
        "Un sprint_id est requis sans requête JQL"
    ),
    "report.incomplete_explicit_sprint_period": (
        "--sprint-start et --sprint-end doivent être fournis ensemble"
    ),
    "report.missing_sprint_id_without_explicit_dates": (
        "Un sprint_id est requis sans dates de début et de fin explicites"
    ),
    "report.missing_tempo_selection": (
        "Au moins un membre Tempo ou une équipe Tempo est requis pour générer "
        "un rapport"
    ),
    "report.period_name": "Période {start} - {end}",
    "report.no_issues_in_review": "Aucune issue à signaler pour ce sprint review.",
    "report.over_original_estimate": "Temps original dépassé",
    "report.summary_aria_label": "Sections du rapport",
    "report.time_ratio_label": "Ratio sprint / hors sprint",
    "report.boolean_yes": "Oui",
    "report.boolean_no": "Non",
    "report.external_error.title": "Erreur Jira ou Tempo",
    "report.external_error.message": (
        "Impossible de contacter Jira ou Tempo pendant la génération du rapport: "
        "{message}"
    ),
    "report.period": "Période",
    "report.participants": "Participants",
    "report.jql": "JQL",
    "report.jql.copy": "Copier la requête JQL",
    "report.jql.copied": "Requête JQL copiée",
    "report.jql.open": "Ouvrir la requête dans Jira",
    "report.issues": "Tickets",
    "report.export": "Exporter",
    "report.export.json": "JSON",
    "report.export.markdown": "Markdown",
    "report.filename_fallback": "rapport",
    "report.kpis": "KPI",
    "report.empty_ticket": "Aucun ticket.",
    "report.no_time": "Aucun temps consommé.",
    "report.no_estimation": "Aucune estimation exploitable.",
    "report.consumed_time_label": "Temps",
    "report.ticket_label": "Tickets",
    "report.hours": "Heures",
    "report.sprint": "Sprint",
    "report.out_of_sprint": "Hors sprint",
    "report.original": "Original",
    "report.spent_before": "Déjà consommé",
    "report.remaining_estimated": "Restant estimé",
    "report.group.sprint_view": "Vue sprint",
    "report.group.consumed_time": "Temps consommé",
    "report.group.estimates": "Estimations",
    "report.ticket_distribution": "Répartition des tickets",
    "report.ticket_progress_aria": "{count} tickets répartis par avancement",
    "report.issue_type_consumed_time": "Sprint vs hors sprint par type",
    "report.priority_consumed_time": "Temps consommé par priorité",
    "report.priority_consumed_time_label": (
        "Temps consommé sprint et hors sprint par priorité Jira"
    ),
    "report.sprint_consumed_time": "Temps sprint consommé",
    "report.out_of_sprint_consumed_time": "Temps hors sprint consommé",
    "report.estimate_projection_by_type": "Projection vs estimation originale par type",
    "report.original_estimate": "Temps original estimé",
    "report.remaining_estimate": "Temps restant estimé",
    "report.total_sprint_time": "Temps total consommé durant le sprint",
    "report.total_out_of_sprint_time": "Temps total consommé hors sprint",
    "report.total_original_estimate": "Temps original estimé total",
    "report.total_remaining_estimate": "Temps restant estimé total",
    "report.no_out_of_sprint_time": "Aucun temps hors sprint.",
    "report.no_original_estimate": "Aucune estimation originale.",
    "report.no_remaining_estimate": "Aucune estimation restante.",
    "report.consumed_time_comparison_label": (
        "Temps consommé sprint et hors sprint par type de ticket"
    ),
    "report.estimate_projection_label": (
        "Progression du temps consommé et du restant comparée à l'estimation originale"
    ),
    "report.completed_issues": "Tickets terminés",
    "report.unfinished_with_time_issues": (
        "Tickets non terminés avec du temps consommé"
    ),
    "report.not_started_issues": "Tickets non commencés",
    "report.unfinished_with_time_short": "Non terminés avec temps",
    "report.not_started_short": "Non commencés",
    "report.completed_short": "Terminés",
    "report.started_short": "Commencés",
    "report.time_progress": "Progression du temps",
    "report.current_projection": "Projection actuelle",
    "report.original_estimated_short": "Estimé d'origine",
    "report.remaining_short": "Restant",
    "report.spent_during_sprint": "Consommé durant le sprint",
    "report.remaining_estimation": "Estimation restante",
    "report.priority": "Priorité",
    "report.fix_version": "FixVersion",
    "report.sprint_time_by_user": "Temps consommé par utilisateur",
    "report.sprint_time_by_user_markdown": "Temps consommé par utilisateur",
    "report.sprint_time_by_user_html": "Temps sprint par utilisateur",
    "report.sprint_comments": "Commentaires du sprint",
    "report.sprint_activity": "Activité du sprint",
    "report.sprint_activity_markdown": "Activité durant le sprint",
    "report.sprint_activity_html": "Activité du sprint",
    "report.unknown_author": "Auteur inconnu",
    "report.empty_comment": "(commentaire vide)",
    "report.unknown_field": "champ inconnu",
    "report.no_priority": "Sans priorité",
    "report.no_issue_type": "Sans type",
    "table.sprint": "Sprint",
    "table.start_date": "Date de début",
    "table.end_date": "Date de fin",
    "table.status": "Statut",
    "table.report": "Rapport",
    "table.issue_key": "Clé du ticket",
    "table.project": "Projet",
    "table.title": "Titre",
    "table.type": "Type",
    "table.parent": "Parent",
    "table.assignee": "Responsable",
    "table.assignee_short": "Resp",
    "table.original": "Original",
    "table.remaining": "Restant",
    "table.total": "Total",
    "table.sprint_time": "Temps sprint",
    "table.total_time": "Temps total consommé",
    "table.all": "Tous",
    "table.all_projects": "Tous les projets",
    "table.all_types": "Tous les types",
    "table.all_priorities": "Toutes les priorités",
    "table.all_statuses": "Tous les statuts",
    "table.all_parents": "Tous les parents",
    "table.all_assignees": "Tous les responsables",
    "table.no_results": "Aucun résultat.",
    "table.no_matching_issue": "Aucun ticket ne correspond à la recherche.",
    "table.details": "Détails",
    "table.show_details": "Afficher les détails",
    "table.selected_count": "{count} sélectionnés",
    "table.search_in": "Rechercher dans {title}",
    "table.search_placeholder": "Rechercher...",
    "status.active": "Actif",
    "status.closed": "Clos",
}

TRANSLATIONS.update(
    {
        "reviews.title": "Reviews",
        "reviews.snapshot": "État actuel consulté le {date}",
        "reviews.ref": "Review",
        "reviews.title_column": "Titre",
        "reviews.state": "État",
        "reviews.repository": "Dépôt",
        "reviews.age": "Ancienneté (jours)",
        "reviews.issues": "Fiches liées",
        "reviews.open": "Ouverte",
        "reviews.closed": "Fermée",
        "reviews.abandoned": "Abandonnée",
        "reviews.unknown": "Inconnue",
        "reviews.empty": "Aucune review référencée",
        "reviews.unavailable": ("Lecture API Phorge impossible : états inconnus."),
        "reviews.repositories_unavailable": "Les noms de dépôts sont indisponibles.",
    }
)

TRANSLATIONS["reviews.status"] = "Statut Phorge"

TRANSLATIONS.update(
    {
        "reviews.inconsistent_done": "Fiche terminée avec des reviews non fermées.",
        "reviews.inconsistent_closed": (
            "Toutes les reviews sont fermées : la fiche peut être terminée."
        ),
        "reviews.inconsistent_ready": (
            "Toutes les reviews sont fermées ou à clôturer : "
            "terminer les reviews puis la fiche."
        ),
    }
)

TRANSLATIONS.update(
    {
        "reviews.ready_to_close": "À clôturer",
    }
)

TRANSLATIONS.update(
    {
        "reviews.details": "Détails",
        "reviews.approved": "Validation",
        "reviews.changes_requested": "Changements demandés",
        "reviews.required_pending": "Approbation obligatoire en attente",
        "reviews.reviewer_unavailable": "Reviewer inaccessible",
    }
)

TRANSLATIONS["reviews.author"] = "Auteur"

TRANSLATIONS.update({"report.day_unit": "j", "report.days": "Jours"})
