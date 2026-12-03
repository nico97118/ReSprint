import importlib.metadata
import runpy
from pathlib import Path

import pytest

import resprint
from resprint.cli import main
from resprint.config import Settings


def test_version_does_not_load_configuration(capsys, monkeypatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "settings.toml").write_text("invalid TOML", encoding="utf-8")

    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])

    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert captured.out == f"ReSprint {resprint.__version__}\n"
    assert captured.err == ""


def test_version_from_uninstalled_sources(monkeypatch) -> None:
    def missing_metadata(name):
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", missing_metadata)
    namespace = runpy.run_path(str(Path(resprint.__file__)))
    assert namespace["__version__"] == "uninstalled"


@pytest.mark.parametrize(
    "arguments",
    [
        ["--sprint-id", "456"],
        ["--sprint-start", "2026-05-01"],
        ["--sprint-end", "2026-05-15"],
        ["--sprint-name", "Sprint 42"],
        ["--jql", "project = ABC"],
        ["--tempo-team-id", "42"],
        ["--tempo-worker", "alice"],
        ["--min-hours", "2"],
        ["--format", "json"],
        ["--output", "report.json"],
    ],
)
def test_cli_rejects_removed_report_options(arguments, capsys, monkeypatch):
    def unexpected_configuration(_config):
        pytest.fail("Removed report options must fail before loading configuration")

    monkeypatch.setattr("resprint.cli.Settings.from_sources", unexpected_configuration)
    with pytest.raises(SystemExit) as exc_info:
        main(arguments)

    assert exc_info.value.code == 2
    assert f"unrecognized arguments: {arguments[0]}" in capsys.readouterr().err


@pytest.mark.parametrize("arguments", [[], ["--serve"], ["--port", "5000"]])
def test_cli_launches_local_server(monkeypatch, arguments) -> None:
    settings = Settings(
        jira_base_url="https://jira.example.test",
        jira_api_token="token",
        jira_rest_api_version="2",
        jira_project_key="ABC",
        jira_ca_bundle=None,
        done_status_categories=frozenset({"done"}),
        min_seconds=1,
        parent_field=None,
        log_level="error",
        ignored_changelog_fields=frozenset({"worklogid", "timeestimate", "timespent"}),
    )
    run_calls = []

    def serve(loaded, host, port):
        run_calls.append((loaded, host, port))
        return 0

    monkeypatch.setattr("resprint.cli.Settings.from_sources", lambda _config: settings)
    monkeypatch.setattr("resprint.cli.run_local_server", serve)

    assert main(arguments) == 0
    assert run_calls == [(settings, "127.0.0.1", 5000)]


def test_cli_configuration_failure_returns_actionable_error(monkeypatch, capsys):
    def invalid_settings(_config):
        raise ValueError("Missing JIRA_API_TOKEN")

    monkeypatch.setattr("resprint.cli.Settings.from_sources", invalid_settings)
    assert main([]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Error: Missing JIRA_API_TOKEN" in captured.err
    assert "Traceback" not in captured.err
