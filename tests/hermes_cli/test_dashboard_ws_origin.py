import pytest
from fastapi.testclient import TestClient

from hermes_cli import web_server


def _client(monkeypatch):
    monkeypatch.setattr(web_server, "_DASHBOARD_EMBEDDED_CHAT_ENABLED", True)
    web_server.app.state.bound_host = "0.0.0.0"
    return TestClient(web_server.app)


def test_gateway_ws_rejects_cross_origin_even_with_valid_token(monkeypatch):
    client = _client(monkeypatch)
    channel = "origin-regression"
    url = f"/api/ws?token={web_server._SESSION_TOKEN}&channel={channel}"

    with pytest.raises(Exception):
        with client.websocket_connect(url, headers={"origin": "http://evil.example.invalid"}):
            pass


def test_gateway_ws_accepts_same_origin_with_valid_token(monkeypatch):
    client = _client(monkeypatch)
    channel = "same-origin-regression"
    url = f"/api/events?token={web_server._SESSION_TOKEN}&channel={channel}"

    with client.websocket_connect(url, headers={"origin": "http://localhost:3000"}) as ws:
        assert ws is not None
