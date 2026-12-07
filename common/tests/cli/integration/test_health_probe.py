# ====== Code Summary ======
# HealthProbe against a real HTTP listener on the loopback: 200 is alive; another status, a closed
# port or a silent server is not.

# ====== Standard Library Imports ======
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

# ====== Third-Party Library Imports ======
import pytest
from mcp_server_base import HealthProbe


class _Handler(BaseHTTPRequestHandler):
    status = 200

    def do_GET(self):
        self.send_response(self.status if self.path == "/api/health" else 404)
        self.end_headers()

    def log_message(self, *args):
        pass


@pytest.fixture
def listener():
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()


def test_alive_on_200(listener):
    _Handler.status = 200
    assert HealthProbe().alive("0.0.0.0", listener.server_address[1]) is True


def test_not_alive_on_another_status(listener):
    _Handler.status = 503
    assert HealthProbe().alive("127.0.0.1", listener.server_address[1]) is False


def test_not_alive_on_a_closed_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    assert HealthProbe().alive("127.0.0.1", port) is False


class _Ipv6Server(HTTPServer):
    address_family = socket.AF_INET6


def test_an_ipv6_address_is_probed():
    _Handler.status = 200
    server = _Ipv6Server(("::1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert HealthProbe().alive("::1", server.server_address[1]) is True
    finally:
        server.shutdown()
        server.server_close()
