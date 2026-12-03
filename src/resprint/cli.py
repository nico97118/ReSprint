from __future__ import annotations

import argparse
import sys

from resprint import __version__
from resprint.config import ConfigurationNotFound, Settings
from resprint.frontend.i18n import configure_language
from resprint.frontend.local_server import loopback_address, run_local_server
from resprint.logging import configure_logging, get_logger, log_failure

logger = get_logger(__name__)


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    _validate_args(parser, args)

    if args.demo:
        from resprint.demo import run_demo

        return run_demo(args.port)

    try:
        settings = Settings.from_sources(args.config)
        configure_language(settings.language)
        configure_logging(settings.log_level)
        return run_local_server(settings, args.host, args.port)
    except ConfigurationNotFound as exc:
        print(f"ReSprint {__version__}\n{exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        log_failure(logger, "error", "Unable to start ReSprint", exc)
        print(f"Error: {type(exc).__name__}", file=sys.stderr)
        return 1
    except ValueError as exc:
        logger.error("ReSprint failed: %s", type(exc).__name__)
        print(f"Error: {exc}", file=sys.stderr)
        return 1


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Launch the local ReSprint web interface for Jira sprint reviews.",
    )
    parser.add_argument(
        "--version", action="version", version=f"ReSprint {__version__}"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--demo",
        action="store_true",
        help="Launch a local Jira/Tempo/Phorge demo without configuration.",
    )
    mode.add_argument(
        "--serve",
        action="store_true",
        help="Launch the local sprint selection web interface.",
    )
    parser.add_argument(
        "--host",
        help="Local web server loopback address (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        help="Local web server port (default: 5000).",
    )
    parser.add_argument("--config", help="Path to a ReSprint TOML profile.")
    return parser


def _validate_args(
    parser: argparse.ArgumentParser,
    args: argparse.Namespace,
) -> None:
    if args.demo and args.config is not None:
        parser.error("--demo uses its own configuration")
    if args.demo and args.host not in (None, "127.0.0.1"):
        parser.error("--demo only binds to 127.0.0.1")
    try:
        args.host = loopback_address(
            args.host if args.host is not None else "127.0.0.1"
        )
    except ValueError as exc:
        parser.error(str(exc))
    args.port = 5000 if args.port is None else args.port
    if not args.demo and not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
