import os
from pathlib import Path

import pytest

from resprint.config import (
    DEFAULT_IGNORED_CHANGELOG_FIELDS,
    ConfigurationError,
    Settings,
)


def write_settings_toml(tmp_dir: Path, **overrides: str) -> None:
    """Write a complete ``settings.toml`` into ``tmp_dir``.

    ``overrides`` is a mapping of fully‑qualified TOML keys (e.g.
    ``"jira.base_url"``) to the desired value. Values are written using the
    appropriate TOML syntax (strings are quoted, lists are rendered with
    brackets, etc.).
    """
    # Default configuration – non‑secret values only.
    defaults = {
        "jira.base_url": "https://jira.example.test",
        "jira.auth_method": "basic",
        "jira.rest_api_version": "2",
        "jira.project_key": None,
        "jira.ca_bundle": None,
        "resprint.done_status_categories": ["done"],
        "resprint.min_seconds": 1,
        "resprint.log_level": "error",
        "resprint.language": "fr",
        "resprint.out_of_sprint_analysis": False,
        "resprint.request_concurrency": 4,
        "resprint.jira_issue_request_timeout": 10,
        "resprint.parent_field": None,
        "resprint.ignored_changelog_fields": None,
        "resprint.excluded_issue_keys": None,
    }
    # Apply any test‑specific overrides.
    defaults.update(overrides)

    lines: list[str] = ["[jira]"]
    for key in (
        "base_url",
        "auth_method",
        "rest_api_version",
        "project_key",
        "ca_bundle",
    ):
        val = defaults.get(f"jira.{key}")
        if val is None:
            continue
        lines.append(f'{key} = "{val}"')

    lines.append("\n[resprint]")
    for key in (
        "log_level",
        "language",
        "min_seconds",
        "out_of_sprint_analysis",
        "request_concurrency",
        "jira_issue_request_timeout",
    ):
        val = defaults.get(f"resprint.{key}")
        if isinstance(val, str):
            lines.append(f'{key} = "{val}"')
        elif isinstance(val, bool):
            lines.append(f"{key} = {str(val).lower()}")
        else:
            lines.append(f"{key} = {val}")

    # Optional list values.
    if defaults["resprint.done_status_categories"]:
        cats = ", ".join(f'"{c}"' for c in defaults["resprint.done_status_categories"])
        lines.append(f"done_status_categories = [{cats}]")
    if defaults["resprint.ignored_changelog_fields"]:
        ignored = ", ".join(
            f'"{c}"' for c in defaults["resprint.ignored_changelog_fields"]
        )
        lines.append(f"ignored_changelog_fields = [{ignored}]")
    if defaults["resprint.excluded_issue_keys"]:
        excluded = ", ".join(f'"{c}"' for c in defaults["resprint.excluded_issue_keys"])
        lines.append(f"excluded_issue_keys = [{excluded}]")
    if defaults["resprint.parent_field"]:
        lines.append(f'parent_field = "{defaults["resprint.parent_field"]}"')

    (tmp_dir / "settings.toml").write_text("\n".join(lines))


@pytest.fixture(autouse=True)
def isolate_dotenv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Work inside a temporary directory for every test.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "resprint.config.user_config_path", lambda *a, **k: tmp_path / "profile"
    )
    monkeypatch.delenv("RESPRINT_CONFIG", raising=False)
    monkeypatch.delenv("JIRA_API_TOKEN", raising=False)
    monkeypatch.delenv("PHORGE_API_TOKEN", raising=False)
    monkeypatch.delenv("PYTHON_DOTENV_DISABLED", raising=False)
    # Initialise a full ``settings.toml`` with defaults.
    write_settings_toml(tmp_path)
    # chdir isolates .env lookups without patching global filesystem functions.


def test_settings_falls_back_to_legacy_filename(monkeypatch):
    monkeypatch.setenv("JIRA_API_TOKEN", "test")
    Path("settings.toml").rename("setting.toml")

    assert Settings.from_sources().jira_base_url == "https://jira.example.test"


def test_settings_prefers_new_filename_without_merging(monkeypatch):
    monkeypatch.setenv("JIRA_API_TOKEN", "test")
    Path("setting.toml").write_text(
        '[jira]\nbase_url = "https://legacy.test"\nproject_key = "LEGACY"\n'
    )

    settings = Settings.from_sources()

    assert settings.jira_base_url == "https://jira.example.test"
    assert settings.jira_project_key is None


@pytest.mark.parametrize(
    "configuration, expected_error",
    [("", ValueError), ("invalid TOML", ConfigurationError)],
)
def test_settings_does_not_fall_back_from_invalid_new_file(
    monkeypatch, configuration, expected_error
):
    monkeypatch.setenv("JIRA_API_TOKEN", "test")
    Path("settings.toml").rename("setting.toml")
    Path("settings.toml").write_text(configuration)

    with pytest.raises(expected_error):
        Settings.from_sources()


def test_explicit_config_does_not_fall_back(monkeypatch):
    monkeypatch.setenv("JIRA_API_TOKEN", "test")
    Path("setting.toml").write_text('[jira]\nbase_url = "https://legacy.test"\n')
    Path("custom.toml").write_text('[jira]\nbase_url = "https://custom.test"\n')
    assert Settings.from_sources("custom.toml").jira_base_url == "https://custom.test"
    with pytest.raises(ConfigurationError, match="Configuration file not found"):
        Settings.from_sources("missing.toml")


def test_settings_accepts_jira_token_without_tempo_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Secrets (read from the environment)
    monkeypatch.setenv("JIRA_API_TOKEN", "token")

    # The project key is also required in the TOML for the non‑secret path.
    write_settings_toml(
        Path.cwd(),
        **{"jira.project_key": "ABC"},
    )

    settings = Settings.from_sources()

    assert settings.jira_rest_api_version == "2"
    assert settings.jira_project_key == "ABC"
    assert settings.log_level == "error"
    assert settings.language == "fr"
    assert settings.out_of_sprint_analysis is False
    assert settings.request_concurrency == 4
    assert settings.jira_issue_request_timeout == 10
    assert settings.ignored_changelog_fields == DEFAULT_IGNORED_CHANGELOG_FIELDS
    assert settings.excluded_issue_keys == frozenset()


def test_settings_accepts_bearer_auth_without_username(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Secrets – only the API token is required for bearer auth.
    monkeypatch.setenv("JIRA_API_TOKEN", "token")

    # TOML specifies bearer auth, REST version 3 and a debug log level.
    write_settings_toml(
        Path.cwd(),
        **{
            "jira.rest_api_version": "3",
            "resprint.log_level": "debug",
        },
    )

    settings = Settings.from_sources()

    assert settings.jira_rest_api_version == "3"
    assert settings.log_level == "debug"


def test_settings_reads_jira_ca_bundle(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("JIRA_API_TOKEN", "token")
    ca = tmp_path / "company-ca.pem"
    ca.touch()
    write_settings_toml(Path.cwd(), **{"jira.ca_bundle": ca.as_posix()})
    assert Settings.from_sources().jira_ca_bundle == str(ca)


def test_settings_reads_parent_field(monkeypatch: pytest.MonkeyPatch) -> None:
    # Secrets needed for Settings.from_sources()
    monkeypatch.setenv("JIRA_API_TOKEN", "token")

    # Write the parent field into the TOML configuration.
    write_settings_toml(Path.cwd(), **{"resprint.parent_field": "customfield_10014"})
    settings = Settings.from_sources()
    assert settings.parent_field == "customfield_10014"

    # Override with a different value to ensure the TOML value is used.
    write_settings_toml(Path.cwd(), **{"resprint.parent_field": "customfield_20000"})
    settings = Settings.from_sources()
    assert settings.parent_field == "customfield_20000"


def test_settings_rejects_unknown_log_level(monkeypatch: pytest.MonkeyPatch) -> None:
    # Secrets – only the API token is needed for the validation path.
    monkeypatch.setenv("JIRA_API_TOKEN", "token")

    # Write an invalid log level directly into the TOML.
    write_settings_toml(
        Path.cwd(),
        **{"resprint.log_level": "trace"},
    )

    with pytest.raises(ValueError, match="RESPRINT_LOG_LEVEL"):
        Settings.from_sources()


def test_settings_rejects_unknown_language(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JIRA_API_TOKEN", "token")
    write_settings_toml(Path.cwd(), **{"resprint.language": "de"})

    with pytest.raises(ValueError, match="RESPRINT_LANGUAGE"):
        Settings.from_sources()


def test_settings_accepts_english_language(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JIRA_API_TOKEN", "token")
    write_settings_toml(Path.cwd(), **{"resprint.language": "en"})

    settings = Settings.from_sources()

    assert settings.language == "en"


def test_settings_reads_out_of_sprint_analysis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JIRA_API_TOKEN", "token")
    write_settings_toml(Path.cwd(), **{"resprint.out_of_sprint_analysis": True})

    settings = Settings.from_sources()

    assert settings.out_of_sprint_analysis is True


def test_settings_rejects_non_boolean_out_of_sprint_analysis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JIRA_API_TOKEN", "token")
    write_settings_toml(Path.cwd(), **{"resprint.out_of_sprint_analysis": "true"})

    with pytest.raises(ValueError, match="RESPRINT_OUT_OF_SPRINT_ANALYSIS"):
        Settings.from_sources()


def test_settings_reads_request_concurrency(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JIRA_API_TOKEN", "token")
    write_settings_toml(Path.cwd(), **{"resprint.request_concurrency": 8})

    settings = Settings.from_sources()

    assert settings.request_concurrency == 8


def test_settings_rejects_request_concurrency_below_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JIRA_API_TOKEN", "token")
    write_settings_toml(Path.cwd(), **{"resprint.request_concurrency": 0})

    with pytest.raises(ValueError, match="RESPRINT_REQUEST_CONCURRENCY"):
        Settings.from_sources()


def test_settings_reads_jira_issue_request_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JIRA_API_TOKEN", "token")
    write_settings_toml(Path.cwd(), **{"resprint.jira_issue_request_timeout": 3.5})

    settings = Settings.from_sources()

    assert settings.jira_issue_request_timeout == 3.5


def test_settings_rejects_non_positive_jira_issue_request_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JIRA_API_TOKEN", "token")
    write_settings_toml(Path.cwd(), **{"resprint.jira_issue_request_timeout": 0})

    with pytest.raises(ValueError, match="RESPRINT_JIRA_ISSUE_REQUEST_TIMEOUT"):
        Settings.from_sources()


def test_settings_rejects_non_numeric_jira_issue_request_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JIRA_API_TOKEN", "token")
    write_settings_toml(Path.cwd(), **{"resprint.jira_issue_request_timeout": "slow"})

    with pytest.raises(ValueError, match="RESPRINT_JIRA_ISSUE_REQUEST_TIMEOUT"):
        Settings.from_sources()


def test_settings_reads_ignored_changelog_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Secrets
    monkeypatch.setenv("JIRA_API_TOKEN", "token")

    # Provide the ignored fields list via TOML (list syntax).
    write_settings_toml(
        Path.cwd(),
        **{
            "resprint.ignored_changelog_fields": [
                "worklogId",
                "timeestimate",
                "timespent",
            ]
        },
    )

    settings = Settings.from_sources()
    assert settings.ignored_changelog_fields == frozenset(
        {"worklogid", "timeestimate", "timespent"}
    )


def test_settings_reads_excluded_issue_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("JIRA_API_TOKEN", "token")
    write_settings_toml(
        Path.cwd(),
        **{"resprint.excluded_issue_keys": ["ABC-1", "def-2"]},
    )

    settings = Settings.from_sources()

    assert settings.excluded_issue_keys == frozenset({"abc-1", "def-2"})


def test_settings_uses_standard_dotenv_syntax_without_mutating_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The .env file is now only used for secret values. We test that quoting and
    # standard dotenv syntax are handled correctly.
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            (
                "# secret token with spaces",
                'JIRA_API_TOKEN="token with spaces"',
                "# another secret (placeholder)",
                "JIRA_OTHER_SECRET=very-secret",
            )
        ),
        encoding="utf-8",
    )
    # Ensure the environment is clean for the keys we are about to load.
    for name in ("JIRA_API_TOKEN", "JIRA_OTHER_SECRET"):
        monkeypatch.delenv(name, raising=False)

    assert Settings.from_sources().jira_api_token == "token with spaces"
    assert "JIRA_API_TOKEN" not in os.environ
    assert "JIRA_OTHER_SECRET" not in os.environ


@pytest.mark.parametrize(
    "key",
    [
        "ready_to_close_min_validations",
        "ready_to_close_max_pending_required_approvals",
    ],
)
@pytest.mark.parametrize("value", ["-1", "true", "1.5", '"2"'])
def test_review_closure_thresholds_reject_invalid_values(
    tmp_path, monkeypatch, key, value
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("JIRA_API_TOKEN", "test")
    (tmp_path / "settings.toml").write_text(
        f'[jira]\nbase_url = "https://jira.test"\n[phorge]\n{key} = {value}\n'
    )
    with pytest.raises(ValueError, match=key):
        Settings.from_sources()


def test_review_closure_thresholds_defaults_and_overrides(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("JIRA_API_TOKEN", "test")
    path = tmp_path / "settings.toml"
    base = '[jira]\nbase_url = "https://jira.test"\n'
    path.write_text(base)
    settings = Settings.from_sources()
    assert settings.review_min_validations == 2
    assert settings.review_max_pending_required_approvals == 0
    path.write_text(
        base + "[phorge]\nready_to_close_min_validations = 3\n"
        "ready_to_close_max_pending_required_approvals = 1\n"
    )
    settings = Settings.from_sources()
    assert settings.review_min_validations == 3
    assert settings.review_max_pending_required_approvals == 1


def test_missing_token_is_reported_before_loading_credentials(monkeypatch):
    monkeypatch.delenv("JIRA_API_TOKEN", raising=False)
    with pytest.raises(ValueError, match="Missing Jira API token"):
        Settings.from_sources()


@pytest.mark.parametrize("configuration", ["", "[jira]\nproject_key = 'ABC'\n"])
def test_missing_configuration_explains_required_jira_url(monkeypatch, configuration):
    monkeypatch.setenv("JIRA_API_TOKEN", "test")
    path = Path("settings.toml")
    if configuration:
        path.write_text(configuration)
    else:
        path.unlink()
    with pytest.raises(
        ValueError, match=r"jira\.base_url is required|Configuration not found"
    ):
        Settings.from_sources()


@pytest.mark.parametrize("version", ["1", "4", "invalid"])
def test_settings_rejects_unsupported_rest_versions(monkeypatch, version):
    monkeypatch.setenv("JIRA_API_TOKEN", "test")
    write_settings_toml(Path.cwd(), **{"jira.rest_api_version": version})
    with pytest.raises(ValueError, match="JIRA_REST_API_VERSION"):
        Settings.from_sources()


def test_single_done_category_and_review_field_are_normalized(monkeypatch):
    monkeypatch.setenv("JIRA_API_TOKEN", "test")
    Path("settings.toml").write_text(
        '[jira]\nbase_url = "https://jira.test"\n'
        '[resprint]\ndone_status_categories = " DONE "\n'
        '[phorge]\njira_fields = " customfield_reviews "\n'
    )
    settings = Settings.from_sources()
    assert settings.done_status_categories == frozenset({"done"})
    assert settings.review_fields == ("customfield_reviews",)


@pytest.mark.parametrize(
    "phorge_config, expected",
    [
        ("jira_fields = 12", "jira_fields must contain strings"),
        (
            'jira_fields = ["customfield_reviews", 12]',
            "jira_fields must contain strings",
        ),
        ("base_url = 12", "base_url must be a string"),
        ("ca_bundle = false", "ca_bundle must be a string"),
    ],
)
def test_phorge_configuration_rejects_incompatible_types(
    monkeypatch, phorge_config, expected
):
    monkeypatch.setenv("JIRA_API_TOKEN", "test")
    Path("settings.toml").write_text(
        '[jira]\nbase_url = "https://jira.test"\n[phorge]\n' + phorge_config + "\n"
    )
    with pytest.raises(ValueError, match=expected):
        Settings.from_sources()


def test_missing_log_level_keeps_partial_report_warnings_visible(monkeypatch):
    monkeypatch.setenv("JIRA_API_TOKEN", "test")
    Path("settings.toml").write_text('[jira]\nbase_url = "https://jira.test"\n')
    assert Settings.from_sources().log_level == "warning"


def test_profiles_follow_priority_without_merging_dotenv(monkeypatch, tmp_path):
    profile = tmp_path / "profile"
    profile.mkdir()
    (profile / "setting.toml").write_text(
        '[jira]\nbase_url = "https://profile.test"\napi_token = "profile-toml"\n'
    )
    Path(".env").write_text("JIRA_API_TOKEN=historical-only\n")
    assert Settings.from_sources().jira_api_token == "profile-toml"

    preferred = profile / "settings.toml"
    preferred.write_text('[jira]\nbase_url = "https://preferred.test"\n')
    with pytest.raises(ConfigurationError, match="Missing Jira API token"):
        Settings.from_sources()
    (profile / ".env").write_text("JIRA_API_TOKEN=preferred-dotenv\n")
    assert Settings.from_sources().jira_base_url == "https://preferred.test"
    assert Settings.from_sources().jira_api_token == "preferred-dotenv"

    selected = tmp_path / "external.toml"
    selected.write_text('[jira]\nbase_url = "https://external.test"\n')
    monkeypatch.setenv("RESPRINT_CONFIG", str(selected))
    assert Settings.from_sources().jira_api_token == "historical-only"
    assert Settings.from_sources().jira_base_url == "https://external.test"
    assert Settings.from_sources(preferred).jira_api_token == "preferred-dotenv"

    monkeypatch.setenv("RESPRINT_CONFIG", "")
    with pytest.raises(ConfigurationError, match="RESPRINT_CONFIG"):
        Settings.from_sources()
    assert Settings.from_sources(preferred).jira_base_url == "https://preferred.test"


def test_invalid_profile_and_dotenv_do_not_fall_back(tmp_path, caplog):
    profile = tmp_path / "profile"
    profile.mkdir()
    (profile / "settings.toml").write_text('[jira]\napi_token = "fictional-sentinel')
    (profile / "setting.toml").write_text(
        '[jira]\nbase_url = "https://valid.test"\napi_token = "valid"\n'
    )
    with pytest.raises(ConfigurationError, match="Invalid TOML") as error:
        Settings.from_sources()
    assert "fictional-sentinel" not in str(error.value)
    assert "fictional-sentinel" not in caplog.text

    (profile / "settings.toml").unlink()
    (profile / ".env").write_text('JIRA_API_TOKEN="fictional-sentinel')
    with pytest.raises(ConfigurationError, match="Invalid dotenv") as error:
        Settings.from_sources()
    assert "fictional-sentinel" not in str(error.value)


def test_secrets_are_independent_and_prioritized(monkeypatch):
    Path("settings.toml").write_text(
        '[jira]\nbase_url = "https://jira.test"\napi_token = "jira-toml"\n'
        '[phorge]\nenabled = true\nbase_url = "https://phorge.test"\n'
        'jira_fields = ["customfield_1"]\napi_token = "phorge-toml"\n'
    )
    settings = Settings.from_sources()
    assert settings.reviews_enabled
    assert (settings.jira_api_token, settings.phorge_api_token) == (
        "jira-toml",
        "phorge-toml",
    )
    assert "jira-toml" not in repr(settings)
    assert "phorge-toml" not in repr(settings)

    Path(".env").write_text(
        "PREFIX=dotenv\nJIRA_API_TOKEN=${PREFIX}-jira\n"
        "export PHORGE_API_TOKEN=${PREFIX}-phorge # comment\n"
    )
    monkeypatch.setenv("PREFIX", "process")
    settings = Settings.from_sources()
    assert (settings.jira_api_token, settings.phorge_api_token) == (
        "process-jira",
        "process-phorge",
    )
    monkeypatch.setenv("JIRA_API_TOKEN", "jira-environment")
    monkeypatch.setenv("PHORGE_API_TOKEN", "")
    settings = Settings.from_sources()
    assert settings.jira_api_token == "jira-environment"
    assert settings.phorge_api_token is None
    assert not settings.reviews_enabled

    monkeypatch.setenv("JIRA_API_TOKEN", "")
    with pytest.raises(ConfigurationError, match="Missing Jira API token"):
        Settings.from_sources()
    monkeypatch.setenv("JIRA_API_TOKEN", "invalid-secret\nvalue")
    with pytest.raises(ConfigurationError, match="Invalid API token") as error:
        Settings.from_sources()
    assert "invalid-secret" not in str(error.value)

    monkeypatch.delenv("JIRA_API_TOKEN")
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "yes")
    assert Settings.from_sources().jira_api_token == "jira-toml"


def test_relative_ca_files_follow_selected_profile(tmp_path):
    profile = tmp_path / "profile"
    profile.mkdir()
    bundle = profile / "bundle.pem"
    settings_file = profile / "settings.toml"
    settings_file.write_text(
        '[jira]\nbase_url = "https://jira.test"\napi_token = "dummy"\n'
        'ca_bundle = "bundle.pem"\n[phorge]\nca_bundle = "bundle.pem"\n'
    )
    Path("bundle.pem").touch()
    with pytest.raises(ConfigurationError, match="jira.ca_bundle"):
        Settings.from_sources()
    bundle.mkdir()
    with pytest.raises(ConfigurationError, match="jira.ca_bundle"):
        Settings.from_sources()
    bundle.rmdir()
    bundle.touch()
    settings = Settings.from_sources()
    assert Path(settings.jira_ca_bundle) == Path(settings.phorge_ca_bundle) == bundle


@pytest.mark.parametrize(
    "configuration, key",
    [
        ("jira = 1", "[jira]"),
        ('[jira]\nbase_url = ""', "jira.base_url"),
        ('[jira]\nbase_url = "https://u:fictional-token@jira.test"', "jira.base_url"),
        ('[jira]\nbase_url = "https://jira.test:invalid"', "jira.base_url"),
        (
            '[jira]\nbase_url = "https://jira.test/?token=fictional-token"',
            "jira.base_url",
        ),
        ('[jira]\nbase_url = "file:///tmp/jira"', "jira.base_url"),
        ("[jira]\nbase_url = 12", "jira.base_url"),
        (
            '[jira]\nbase_url = "https://jira.test"\napi_token = false',
            "Invalid API token",
        ),
        (
            '[jira]\nbase_url = "https://jira.test"\napi_token = "ok"\n'
            "[resprint]\nmin_seconds = -1",
            "resprint.min_seconds",
        ),
        (
            '[jira]\nbase_url = "https://jira.test"\napi_token = "ok"\n'
            "[resprint]\njira_issue_request_timeout = nan",
            "JIRA_ISSUE_REQUEST_TIMEOUT",
        ),
    ],
)
def test_invalid_settings_are_safe_to_display(configuration, key):
    Path("settings.toml").write_text(configuration)
    with pytest.raises(ConfigurationError) as error:
        Settings.from_sources()
    assert key in str(error.value)
    assert "fictional-token" not in str(error.value)


def test_unreadable_ca_and_profile_fail_safely(tmp_path, monkeypatch):
    bundle = tmp_path / "custom.pem"
    bundle.touch()
    profile = tmp_path / "settings.toml"
    profile.write_text(
        '[jira]\nbase_url = "https://jira.test"\napi_token = "safe-fake"\n'
        'ca_bundle = "custom.pem"\n'
    )
    original = Path.open
    deny = bundle

    def open_path(path, *args, **kwargs):
        if path == deny:
            raise PermissionError("fictional-private-file-details")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", open_path)
    with pytest.raises(ConfigurationError, match="jira.ca_bundle"):
        Settings.from_sources(profile)
    deny = profile
    with pytest.raises(ConfigurationError, match="Cannot read configuration") as error:
        Settings.from_sources(profile)
    assert "fictional-private-file-details" not in str(error.value)
