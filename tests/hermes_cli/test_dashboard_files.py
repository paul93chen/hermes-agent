"""Dashboard file upload/download API regression tests."""

from __future__ import annotations

from pathlib import Path

import base64
import pytest


def _client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    try:
        from starlette.testclient import TestClient
    except ImportError:
        pytest.skip("fastapi/starlette not installed")

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))

    import hermes_cli.config as config
    import hermes_cli.web_server as web_server

    monkeypatch.setattr(config, "get_hermes_home", lambda: tmp_path)
    monkeypatch.setattr(web_server, "get_hermes_home", lambda: tmp_path)

    client = TestClient(web_server.app)
    client.headers[web_server._SESSION_HEADER_NAME] = web_server._SESSION_TOKEN
    return client


def test_dashboard_upload_sanitizes_dedupes_and_lists(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)

    first = client.post(
        "/api/files/upload",
        content=b"alpha",
        headers={"X-Hermes-Filename": "../bad name!!.txt"},
    )
    second = client.post(
        "/api/files/upload",
        content=b"beta",
        headers={"X-Hermes-Filename": "../bad name!!.txt"},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["file"]["name"] == "bad-name.txt"
    assert second.json()["file"]["name"] == "bad-name-1.txt"
    assert first.json()["file"]["path"] == str(tmp_path / "uploads" / "bad-name.txt")
    assert (tmp_path / "uploads" / "bad-name.txt").read_bytes() == b"alpha"
    assert (tmp_path / "uploads" / "bad-name-1.txt").read_bytes() == b"beta"

    listed = client.get("/api/files/list", params={"area": "uploads"})
    assert listed.status_code == 200
    names = [item["name"] for item in listed.json()["files"]]
    assert set(names) == {"bad-name-1.txt", "bad-name.txt"}
    paths = {item["name"]: item["path"] for item in listed.json()["files"]}
    assert paths["bad-name.txt"] == str(tmp_path / "uploads" / "bad-name.txt")


def test_dashboard_upload_accepts_utf8_base64_filename(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    name = "螢幕擷取畫面 測試.png"
    encoded = base64.b64encode(name.encode("utf-8")).decode("ascii")

    response = client.post(
        "/api/files/upload",
        content=b"png-data",
        headers={"X-Hermes-Filename-B64": encoded},
    )

    safe_name = "螢幕擷取畫面-測試.png"
    assert response.status_code == 200
    assert response.json()["file"]["name"] == safe_name
    assert response.json()["file"]["path"] == str(tmp_path / "uploads" / safe_name)
    assert (tmp_path / "uploads" / safe_name).read_bytes() == b"png-data"

    invalid = client.post(
        "/api/files/upload",
        content=b"bad",
        headers={"X-Hermes-Filename-B64": "not valid base64"},
    )
    assert invalid.status_code == 400


def test_dashboard_files_download_and_reject_path_traversal(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    results = tmp_path / "results"
    results.mkdir(parents=True)
    (results / "answer.md").write_text("done", encoding="utf-8")

    shortcut = client.get("/api/files/results")
    assert shortcut.status_code == 200
    assert shortcut.json()["files"][0]["name"] == "answer.md"

    downloaded = client.get("/api/files/download", params={"area": "results", "name": "answer.md"})
    assert downloaded.status_code == 200
    assert downloaded.content == b"done"
    assert "attachment" in downloaded.headers["content-disposition"]

    # Direct <a href=...> downloads cannot attach the dashboard auth header, so
    # /api/files/download alone may accept the ephemeral token as a query param.
    import hermes_cli.web_server as web_server

    client.headers.pop(web_server._SESSION_HEADER_NAME, None)
    direct = client.get(
        "/api/files/download",
        params={
            "area": "results",
            "name": "answer.md",
            "token": web_server._SESSION_TOKEN,
        },
    )
    assert direct.status_code == 200
    assert direct.content == b"done"
    assert "attachment" in direct.headers["content-disposition"]

    traversal = client.get(
        "/api/files/download",
        params={
            "area": "results",
            "name": "../config.yaml",
            "token": web_server._SESSION_TOKEN,
        },
    )
    assert traversal.status_code == 400


def test_dashboard_upload_limit_is_enforced(monkeypatch, tmp_path):
    monkeypatch.setenv("HERMES_DASHBOARD_MAX_UPLOAD_BYTES", "4")
    client = _client(monkeypatch, tmp_path)

    response = client.post(
        "/api/files/upload",
        content=b"12345",
        headers={"X-Hermes-Filename": "too-large.txt"},
    )

    assert response.status_code == 413
    assert not (tmp_path / "uploads" / "too-large.txt").exists()
