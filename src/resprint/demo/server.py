"""Shared lifecycle utilities for local HTTP fixtures."""

import argparse
from collections.abc import Iterator
from contextlib import contextmanager
from socketserver import TCPServer
from threading import Thread

from flask import Flask
from werkzeug.serving import ThreadedWSGIServer, WSGIRequestHandler

from resprint.logging import get_logger

logger = get_logger(__name__)


class QuietHandler(WSGIRequestHandler):
    """Suppress fixture access noise while keeping the application logs visible."""

    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        pass


class LoopbackServer(ThreadedWSGIServer):
    def server_bind(self) -> None:
        # HTTPServer.server_bind performs a hostname lookup even for loopback.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def make_loopback_server(
    app: Flask, port: int, handler: type[WSGIRequestHandler] | None = None
) -> LoopbackServer:
    return LoopbackServer("127.0.0.1", port, app, handler)


@contextmanager
def serve_fixture(app: Flask) -> Iterator[str]:
    """Serve a fixture on a free loopback port and release it on every exit."""
    server = make_loopback_server(app, 0, QuietHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    logger.debug("Fixture server ready port=%s", server.server_port)
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()
        logger.debug("Fixture server closed port=%s", server.server_port)


def run_fixture(app: Flask) -> None:
    """Run a standalone fixture, including in the isolated Docker smoke network."""
    parser = argparse.ArgumentParser(description=app.name)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    logger.info("Starting standalone fixture port=%s", args.port)
    if args.host == "127.0.0.1":
        with make_loopback_server(app, args.port) as server:
            server.serve_forever()
    else:
        app.run(host=args.host, port=args.port, debug=False, use_reloader=False)
