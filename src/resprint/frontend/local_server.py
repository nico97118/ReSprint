"""Run the configured web application on a local Waitress listener."""

import errno
import os
import signal
import socket
import sys
from ipaddress import ip_address

from waitress import create_server

from resprint import __version__
from resprint.config import Settings
from resprint.frontend.app import create_app


def loopback_address(value: str) -> str:
    if value.lower() == "localhost":
        return "127.0.0.1"
    try:
        address = ip_address(value)
    except ValueError:
        pass
    else:
        if address.is_loopback and "%" not in value:
            return str(address)
    raise ValueError(
        "--host must be a loopback address. For shared hosting use Docker."
    )


def run_local_server(settings: Settings, host: str, port: int) -> int:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    authority = f"[{host}]" if family == socket.AF_INET6 else host
    try:
        listener = socket.create_server((host, port), family=family)
    except OSError as exc:
        if exc.errno in {errno.EADDRINUSE, 10048}:
            print(
                f"Error: Port {port} is already in use. Try --port with a free port.",
                file=sys.stderr,
            )
        else:
            print(
                f"Error: Cannot listen on {authority}:{port} ({type(exc).__name__}).",
                file=sys.stderr,
            )
        return 1

    signum = None
    signals = [signal.SIGINT, signal.SIGTERM]
    if hasattr(signal, "SIGBREAK"):
        signals.append(signal.SIGBREAK)
    handlers = {sig: signal.getsignal(sig) for sig in signals}

    def stop(received, _frame):
        nonlocal signum
        if signum is None:
            signum = received
            # Waitress stops its workers with a bounded wait on interrupt.
            raise KeyboardInterrupt

    with listener:
        app = create_app(settings, local_hosts=[authority, "localhost"])
        connections = {}
        server = create_server(
            app,
            map=connections,
            sockets=[listener],
            clear_untrusted_proxy_headers=True,
            expose_tracebacks=False,
            max_request_body_size=64 * 1024,
        )
        try:
            for sig in handlers:
                signal.signal(sig, stop)
            print(
                f"ReSprint {__version__}\nConfiguration loaded.\n"
                f"Listening at http://{authority}:{port}/\nPress Ctrl+C to stop.",
                file=sys.stderr,
                flush=True,
            )
            server.run()
        except KeyboardInterrupt:
            if signum is None:
                signum = signal.SIGINT
            server.task_dispatcher.shutdown()
        finally:
            if signum is None:
                server.task_dispatcher.shutdown()
            for connection in list(connections.values()):
                connection.close()
            for sig, previous in handlers.items():
                signal.signal(sig, previous)

    if signum is None:
        return 0
    status = 128 + signum
    if server.task_dispatcher.threads:
        # Waitress has already allowed five seconds. A report's executor can
        # otherwise keep Python alive while waiting for an upstream response.
        print(
            "ReSprint stopped with requests still running.", file=sys.stderr, flush=True
        )
        os._exit(status)
    return status
