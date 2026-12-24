"""Jenkins publish waits for a stable pde-refined production snapshot."""

from __future__ import annotations

import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "require_refined_ready",
    ROOT / "scripts" / "require_refined_ready.py",
)
gate = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(gate)


STATUS = {
    "ok": True,
    "check": {"ok": True, "finished_at": "2026-12-24T14:31:03+00:00"},
    "refine": {"ok": True, "finished_at": "2026-12-24T14:15:02+00:00"},
    "personnel": {"ok": True, "finished_at": "2026-12-24T14:18:46+00:00"},
    "refined": {
        "tables": [
            {"file": "lea.parquet", "rows": 10, "bytes": 100},
            {"file": "document.parquet", "rows": 4, "bytes": 40},
        ]
    },
}


class _Handler(BaseHTTPRequestHandler):
    status = STATUS
    listing = {"tables": ["lea.parquet", "document.parquet"]}

    def do_GET(self) -> None:
        if self.path == "/status.json":
            body = json.dumps(self.status).encode("utf-8")
        elif self.path in {"/refined", "/refined/"}:
            body = json.dumps(self.listing).encode("utf-8")
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:
        return


def _serve() -> tuple[ThreadingHTTPServer, str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, f"http://{host}:{port}"


def test_idle_wait_saves_a_stable_snapshot(tmp_path: Path, monkeypatch) -> None:
    server, root = _serve()
    snapshot = tmp_path / "snap.json"
    monkeypatch.setattr(gate, "STATUS_URL", f"{root}/status.json")
    monkeypatch.setattr(gate, "REFINED_URL", f"{root}/refined")
    monkeypatch.setattr(gate, "SNAPSHOT_PATH", snapshot)
    monkeypatch.setattr(gate, "IDLE_SECONDS", 0)
    try:
        assert gate.main(["--idle-wait"]) == 0
        saved = json.loads(snapshot.read_text(encoding="utf-8"))
        assert [item["file"] for item in saved["tables"]] == ["document.parquet", "lea.parquet"]
        assert gate.main(["--after-copy"]) == 0
    finally:
        server.shutdown()


def test_check_older_than_refine_fails(tmp_path: Path, monkeypatch) -> None:
    stale = json.loads(json.dumps(STATUS))
    stale["check"]["finished_at"] = "2026-12-24T14:00:00+00:00"
    server, root = _serve()
    monkeypatch.setattr(_Handler, "status", stale)
    monkeypatch.setattr(gate, "STATUS_URL", f"{root}/status.json")
    monkeypatch.setattr(gate, "REFINED_URL", f"{root}/refined")
    monkeypatch.setattr(gate, "SNAPSHOT_PATH", tmp_path / "snap.json")
    monkeypatch.setattr(gate, "IDLE_SECONDS", 0)
    try:
        try:
            gate.main(["--idle-wait"])
        except SystemExit as error:
            assert "older than" in str(error)
        else:
            raise AssertionError("stale check was accepted")
    finally:
        server.shutdown()
        monkeypatch.setattr(_Handler, "status", STATUS)


def test_after_copy_fails_when_inventory_changes(tmp_path: Path, monkeypatch) -> None:
    server, root = _serve()
    snapshot = tmp_path / "snap.json"
    monkeypatch.setattr(gate, "STATUS_URL", f"{root}/status.json")
    monkeypatch.setattr(gate, "REFINED_URL", f"{root}/refined")
    monkeypatch.setattr(gate, "SNAPSHOT_PATH", snapshot)
    monkeypatch.setattr(gate, "IDLE_SECONDS", 0)
    try:
        assert gate.main(["--idle-wait"]) == 0
        changed = json.loads(json.dumps(STATUS))
        changed["refined"]["tables"][0]["rows"] = 11
        monkeypatch.setattr(_Handler, "status", changed)
        try:
            gate.main(["--after-copy"])
        except SystemExit as error:
            assert "parquet copy" in str(error)
        else:
            raise AssertionError("changed inventory was accepted")
    finally:
        server.shutdown()
        monkeypatch.setattr(_Handler, "status", STATUS)


def test_daily_requires_todays_check_after_seven(tmp_path: Path, monkeypatch) -> None:
    server, root = _serve()
    monkeypatch.setattr(gate, "STATUS_URL", f"{root}/status.json")
    monkeypatch.setattr(gate, "REFINED_URL", f"{root}/refined")
    monkeypatch.setattr(gate, "SNAPSHOT_PATH", tmp_path / "snap.json")
    monkeypatch.setattr(gate, "IDLE_SECONDS", 0)
    yesterday = json.loads(json.dumps(STATUS))
    yesterday["check"]["finished_at"] = "2026-12-23T14:31:03+00:00"
    yesterday["refine"]["finished_at"] = "2026-12-23T14:15:02+00:00"
    yesterday["personnel"]["finished_at"] = "2026-12-23T14:18:46+00:00"
    monkeypatch.setattr(_Handler, "status", yesterday)
    try:
        try:
            gate.main(["--idle-wait", "--daily"])
        except SystemExit as error:
            assert "today's production check" in str(error)
        else:
            raise AssertionError("yesterday's check was accepted for a daily republish")
    finally:
        server.shutdown()
        monkeypatch.setattr(_Handler, "status", STATUS)


def test_timer_republishes_the_site_after_production() -> None:
    jenkins = (ROOT / "Jenkinsfile").read_text(encoding="utf-8")
    assert "cron('H 9 * * *')" in jenkins
    assert "http://192.168.10.116:8094/refined" in jenkins
    assert "--idle-wait${daily}" in jenkins
    assert "leave the previous UAT image" in jenkins
    assert "pdenumbers-install" not in jenkins
    assert "pde-data" not in jenkins
    assert "FORCE_DATA_REFRESH" not in jenkins
    assert "data-code-changed" not in jenkins
    assert "docker09-data" not in jenkins
    assert "refresh-data" not in jenkins
    assert "Dockerfile.data" not in jenkins
