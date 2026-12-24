"""The requests single sign-on makes (IDN-013), against a real HTTP server on this machine: JSON read, a redirect refused, an error
and an answer too large or not JSON reported by kind, the discovery document's issuer checked, and http allowed on this machine only
outside production."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.core.config import get_settings
from app.modules.identity import oidc


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # quiet
        pass

    def do_GET(self):
        base = f"http://127.0.0.1:{self.server.server_address[1]}"
        routes = {
            "/.well-known/openid-configuration": (200, {"issuer": base, "authorization_endpoint": f"{base}/authorize", "token_endpoint": f"{base}/token",
                                                        "jwks_uri": f"{base}/jwks", "response_types_supported": ["code"]}),
            "/other/.well-known/openid-configuration": (200, {"issuer": "https://elsewhere.example"}),
            "/json": (200, {"ok": True}),
            "/list": (200, [1, 2]),
        }
        if self.path in routes:
            status, body = routes[self.path]
            data = json.dumps(body).encode()
        elif self.path == "/moved":
            self.send_response(302)
            self.send_header("Location", "/json")
            self.end_headers()
            return
        elif self.path == "/big":
            status, data = 200, b"[" + b"0," * 600_000 + b"0]"
        elif self.path == "/text":
            status, data = 200, b"<html>not json</html>"
        else:
            status, data = 404, b"{}"
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture()
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    oidc.clear_cache()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def test_json_is_read_and_everything_else_is_refused_by_kind(server):
    assert oidc._fetch(f"{server}/json") == {"ok": True}
    for path, detail in [("/moved", "answered HTTP 302"), ("/missing", "answered HTTP 404"), ("/big", "larger than a megabyte"),
                         ("/text", "not JSON"), ("/list", "not a JSON object")]:
        with pytest.raises(oidc.OidcError, match=detail) as e:
            oidc._fetch(f"{server}{path}")
        assert e.value.code == "provider"
    with pytest.raises(oidc.OidcError, match="could not be reached"):
        oidc._fetch("http://127.0.0.1:9/nothing-listens-here")


def test_discovery_checks_the_issuer_and_http_is_for_this_machine_outside_production(server, monkeypatch):
    doc = oidc.discover(server)
    assert doc["token_endpoint"] == f"{server}/token"
    with pytest.raises(oidc.OidcError, match="names the issuer 'https://elsewhere.example'"):
        oidc.discover(f"{server}/other")
    monkeypatch.setattr(get_settings(), "env", "production")
    oidc.clear_cache()
    with pytest.raises(oidc.OidcError, match="must start with https://"):
        oidc.discover(server)
