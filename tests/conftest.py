from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest


class FakeHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    requests: list[dict[str, Any]]
    status: int
    response: dict[str, Any]

    def __init__(self, server_address: tuple[str, int], handler: type[BaseHTTPRequestHandler]):
        super().__init__(server_address, handler)
        self.requests = []
        self.status = 200
        self.response = {"choices": [{"message": {"content": "```\nA better blurb.\n```"}}]}


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length)
        server = self.server
        assert isinstance(server, FakeHTTPServer)
        server.requests.append(
            {
                "path": self.path,
                "headers": dict(self.headers),
                "body": json.loads(raw_body.decode("utf-8")),
            }
        )
        payload = json.dumps(server.response).encode("utf-8")
        self.send_response(server.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:
        return


@pytest.fixture
def fake_chat_server() -> Any:
    server = FakeHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    server.base_url = f"http://127.0.0.1:{server.server_port}/v1"  # type: ignore[attr-defined]
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
