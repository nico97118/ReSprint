from __future__ import annotations

import os
from dataclasses import dataclass, field
from math import isfinite
from pathlib import Path
from stat import S_ISREG
from urllib.parse import urlsplit

import tomli
from dotenv.main import resolve_variables
from dotenv.parser import parse_stream
from platformdirs import user_config_path

from resprint.durations import DEFAULT_HOURS_PER_DAY, validate_hours_per_day
from resprint.logging import get_logger

logger = get_logger(__name__)


class ConfigurationError(ValueError):
    """An expected configuration failure safe to display."""


class ConfigurationNotFound(ConfigurationError):
    """No implicit user or historical profile was found."""


def _in_directory(directory: Path) -> Path | None:
    for name in ("settings.toml", "setting.toml"):
        path = directory / name
        try:
            path.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            raise ConfigurationError(f"Cannot access configuration: {path}") from None
        return path
    return None


def _config_path(explicit: str | Path | None) -> Path:
    if explicit is None:
        explicit = os.environ.get("RESPRINT_CONFIG")
    if explicit is not None:
        if not str(explicit).strip():
            raise ConfigurationError(
                "--config or RESPRINT_CONFIG must name a TOML file."
            )
        try:
            return Path(explicit).expanduser().absolute()
        except (OSError, RuntimeError, ValueError):
            raise ConfigurationError("Invalid configuration path.") from None

    user_directory = user_config_path("resprint", appauthor=False)
    if path := _in_directory(user_directory):
        return path
    if path := _in_directory(Path.cwd()):
        logger.warning(
            "Using configuration from the current directory. Use --config or "
            "RESPRINT_CONFIG to select it explicitly."
        )
        return path
    raise ConfigurationNotFound(
        f"Configuration not found. Create {user_directory / 'settings.toml'}.\n"
        "Required: jira.base_url and a Jira API token "
        "(jira.api_token, JIRA_API_TOKEN, or JIRA_API_TOKEN in the adjacent .env).\n"
        "Documentation: https://github.com/nico97118/ReSprint/blob/dev/docs/configuration.md\n"
        "Try ReSprint without configuration: resprint --demo"
    )


def _read_toml(path: Path) -> dict:
    try:
        # A configuration path must not be a directory or a blocking FIFO.
        regular = S_ISREG(path.stat().st_mode)
    except FileNotFoundError:
        raise ConfigurationError(f"Configuration file not found: {path}") from None
    except (OSError, ValueError):
        raise ConfigurationError(f"Cannot access configuration: {path}") from None
    if not regular:
        raise ConfigurationError(f"Configuration is not a regular file: {path}")
    try:
        with path.open("rb") as stream:
            return tomli.load(stream)
    except (tomli.TOMLDecodeError, UnicodeError):
        raise ConfigurationError(f"Invalid TOML configuration: {path}") from None
    except OSError:
        raise ConfigurationError(f"Cannot read configuration: {path}") from None


def _read_dotenv(path: Path) -> dict[str, str | None]:
    disabled = os.environ.get("PYTHON_DOTENV_DISABLED", "").lower()
    if disabled in {
        "1",
        "true",
        "t",
        "yes",
        "y",
    }:
        return {}
    try:
        if not S_ISREG(path.stat().st_mode):
            raise ConfigurationError(
                f"Dotenv configuration is not a regular file: {path}"
            )
        with path.open(encoding="utf-8") as stream:
            values = []
            for binding in parse_stream(stream):
                if binding.error:
                    raise ConfigurationError(
                        f"Invalid dotenv line {binding.original.line}: {path}"
                    )
                if binding.key is not None:
                    values.append((binding.key, binding.value))
            # Match load_dotenv(override=False) expansion without mutating os.environ.
            return dict(resolve_variables(values, override=False))
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeError):
        raise ConfigurationError(f"Cannot read dotenv configuration: {path}") from None


def _token(section: str, table: dict, dotenv: dict[str, str | None]) -> str | None:
    name = f"{section.upper()}_API_TOKEN"
    value = os.environ[name] if name in os.environ else dotenv.get(name)
    if value is None:
        value = table.get("api_token")
    if value is None or value == "":
        return None
    if (
        not isinstance(value, str)
        or value != value.strip()
        or any(ord(char) < 32 or ord(char) == 127 or ord(char) > 255 for char in value)
    ):
        raise ConfigurationError(
            f"Invalid API token for {section} ({name} or {section}.api_token)."
        )
    return value


def _base_url(value: object, key: str) -> str:
    if not isinstance(value, str):
        raise ConfigurationError(f"{key} must be a string")
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme in {"http", "https"}
            and parsed.hostname
            and parsed.username is None
            and parsed.password is None
            and "?" not in value
            and "#" not in value
            and (parsed.port is None or parsed.port > 0)
            and not any(char.isspace() or ord(char) < 32 for char in value)
            and "\\" not in value
        ):
            return value.rstrip("/")
    except ValueError:
        pass
    raise ConfigurationError(
        f"{key} must be an HTTP(S) URL without credentials, query or fragment"
    )


def _ca_bundle(value: object, key: str, directory: Path) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ConfigurationError(f"{key} must be a string")
    if not value.strip():
        raise ConfigurationError(f"{key} must name a readable certificate file")
    try:
        path = directory / Path(value).expanduser()
        if path.is_file():
            with path.open("rb"):
                return str(path)
    except (OSError, RuntimeError, ValueError):
        pass
    raise ConfigurationError(f"{key} must name a readable certificate file")


def _optional_string(value: object, key: str) -> str | None:
    if value is not None and not isinstance(value, str):
        raise ConfigurationError(f"{key} must be a string")
    return value


def _strings(value: object, key: str) -> list[str]:
    if isinstance(value, str):
        return [value]
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ConfigurationError(f"{key} must contain strings")
    return value


def _integer(value: object, key: str, minimum: int) -> int:
    if isinstance(value, str):
        try:
            value = int(value)
        except ValueError:
            pass
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ConfigurationError(f"{key} must be an integer of at least {minimum}")
    return value


DEFAULT_IGNORED_CHANGELOG_FIELDS = frozenset(
    {
        "worklogid",
        "timeestimate",
        "timespent",
    }
)


@dataclass(frozen=True)
class Settings:
    jira_base_url: str
    jira_api_token: str = field(repr=False)
    jira_rest_api_version: str
    jira_project_key: str | None
    jira_ca_bundle: str | None
    done_status_categories: frozenset[str]
    min_seconds: int
    parent_field: str | None
    log_level: str
    language: str = "fr"
    out_of_sprint_analysis: bool = False
    request_concurrency: int = 4
    jira_issue_request_timeout: float = 10
    ignored_changelog_fields: frozenset[str] = DEFAULT_IGNORED_CHANGELOG_FIELDS
    excluded_issue_keys: frozenset[str] = frozenset()

    review_fields: tuple[str, ...] = ()
    phorge_base_url: str | None = None
    phorge_api_token: str | None = field(default=None, repr=False)
    phorge_ca_bundle: str | None = None
    phorge_enabled_in_config: bool = False
    review_min_validations: int = 2
    review_max_pending_required_approvals: int = 0
    hours_per_day: float = DEFAULT_HOURS_PER_DAY

    @property
    def reviews_enabled(self) -> bool:
        return bool(
            self.phorge_enabled_in_config
            and self.review_fields
            and self.phorge_base_url
            and self.phorge_api_token
        )

    @classmethod
    def from_sources(cls, config: str | Path | None = None) -> Settings:
        path = _config_path(config)
        cfg = _read_toml(path)
        dotenv = _read_dotenv(path.with_name(".env"))
        for section in ("jira", "resprint", "phorge"):
            if not isinstance(cfg.get(section, {}), dict):
                raise ConfigurationError(f"[{section}] must be a TOML section")

        jira = cfg.get("jira", {})
        report = cfg.get("resprint", {})
        phorge = cfg.get("phorge", {})

        if "base_url" not in jira:
            raise ConfigurationError("jira.base_url is required")
        jira_base_url = _base_url(jira["base_url"], "jira.base_url")
        jira_token = _token("jira", jira, dotenv)
        if jira_token is None:
            raise ConfigurationError(
                "Missing Jira API token (JIRA_API_TOKEN or jira.api_token)."
            )
        jira_rest_api_version = str(jira.get("rest_api_version", "2"))
        if jira_rest_api_version not in {"2", "3"}:
            raise ConfigurationError("JIRA_REST_API_VERSION must be '2' or '3'")

        done_status_categories = frozenset(
            item.strip().lower()
            for item in _strings(
                report.get("done_status_categories", ["done"]),
                "resprint.done_status_categories",
            )
            if item.strip()
        )
        log_level = str(report.get("log_level", "warning")).lower()
        if log_level not in {"debug", "info", "warning", "error", "critical"}:
            raise ConfigurationError(
                "RESPRINT_LOG_LEVEL must be "
                "'debug', 'info', 'warning', 'error' or 'critical'"
            )
        language = str(report.get("language", "fr")).lower()
        if language not in {"fr", "en"}:
            raise ConfigurationError("RESPRINT_LANGUAGE must be 'fr' or 'en'")

        try:
            hours_per_day = validate_hours_per_day(
                report.get("hours_per_day", DEFAULT_HOURS_PER_DAY)
            )
        except (OverflowError, ValueError):
            raise ConfigurationError(
                "[resprint] hours_per_day must be a positive finite number"
            ) from None

        enabled = _toml_bool(phorge.get("enabled", False), "PHORGE_ENABLED")
        fields = tuple(
            dict.fromkeys(
                item.strip()
                for item in _strings(phorge.get("jira_fields", []), "jira_fields")
                if item.strip()
            )
        )
        raw_url = _optional_string(phorge.get("base_url"), "phorge.base_url")
        url = _base_url(raw_url, "phorge.base_url") if raw_url else None
        token = _token("phorge", phorge, dotenv)
        settings = cls(
            jira_base_url=jira_base_url,
            jira_api_token=jira_token,
            jira_rest_api_version=jira_rest_api_version,
            jira_project_key=_optional_string(
                jira.get("project_key"), "jira.project_key"
            ),
            jira_ca_bundle=_ca_bundle(
                jira.get("ca_bundle"), "jira.ca_bundle", path.parent
            ),
            done_status_categories=done_status_categories,
            min_seconds=_integer(
                report.get("min_seconds", 1), "resprint.min_seconds", 0
            ),
            parent_field=_optional_string(
                report.get("parent_field"), "resprint.parent_field"
            ),
            log_level=log_level,
            language=language,
            out_of_sprint_analysis=_toml_bool(
                report.get("out_of_sprint_analysis", False),
                "RESPRINT_OUT_OF_SPRINT_ANALYSIS",
            ),
            request_concurrency=_integer(
                report.get("request_concurrency", 4), "RESPRINT_REQUEST_CONCURRENCY", 1
            ),
            jira_issue_request_timeout=_timeout(
                report.get("jira_issue_request_timeout", 10)
            ),
            ignored_changelog_fields=_csv_frozenset(
                report.get("ignored_changelog_fields"),
                "resprint.ignored_changelog_fields",
                DEFAULT_IGNORED_CHANGELOG_FIELDS,
            ),
            excluded_issue_keys=_csv_frozenset(
                report.get("excluded_issue_keys"),
                "resprint.excluded_issue_keys",
                frozenset(),
            ),
            review_fields=fields,
            phorge_base_url=url,
            phorge_api_token=token,
            phorge_ca_bundle=_ca_bundle(
                phorge.get("ca_bundle"), "phorge.ca_bundle", path.parent
            ),
            phorge_enabled_in_config=enabled,
            review_min_validations=_nonnegative_int(
                phorge.get("ready_to_close_min_validations", 2),
                "[phorge] ready_to_close_min_validations",
            ),
            review_max_pending_required_approvals=_nonnegative_int(
                phorge.get("ready_to_close_max_pending_required_approvals", 0),
                "[phorge] ready_to_close_max_pending_required_approvals",
            ),
            hours_per_day=hours_per_day,
        )
        if enabled and not settings.reviews_enabled:
            logger.warning(
                "Phorge disabled: missing jira_fields, base_url or API token"
            )
        logger.debug(
            "Settings validated language=%s concurrency=%s reviews_enabled=%s",
            settings.language,
            settings.request_concurrency,
            settings.reviews_enabled,
        )
        return settings


def _timeout(value: object) -> float:
    if isinstance(value, (str, int, float)) and not isinstance(value, bool):
        try:
            timeout = float(value)
        except (OverflowError, ValueError):
            pass
        else:
            if isfinite(timeout) and timeout > 0:
                return timeout
    raise ConfigurationError(
        "RESPRINT_JIRA_ISSUE_REQUEST_TIMEOUT must be a positive number"
    )


def _csv_frozenset(value: object, key: str, default: frozenset[str]) -> frozenset[str]:
    if value is None:
        return default
    return frozenset(
        item.strip().casefold()
        for entry in _strings(value, key)
        for item in entry.split(",")
        if item.strip()
    )


def _toml_bool(value: object, name: str) -> bool:
    if isinstance(value, bool):
        return value
    raise ConfigurationError(f"{name} must be a boolean")


def _nonnegative_int(value: object, name: str) -> int:
    """Validate a TOML integer threshold without coercing booleans or floats."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ConfigurationError(f"{name} must be a non-negative integer")
    return value
