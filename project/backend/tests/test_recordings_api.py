"""The recordings of the start screen over HTTP: the list, one session removed, the size limit."""
import json
import os
import urllib.error
import urllib.request

import pytest

from test_recordings import NEW, OLD, frame, setup_circuit, stamped, uids_in
from test_server import app_port, main, quiet  # noqa: F401  (fixtures)
from state_mgmt.recordings import Recordings


def call(port, method, path, body=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method,
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def test_list_delete_and_limit(monkeypatch, tmp_path, app_port):  # noqa: F811
    folder = setup_circuit(tmp_path, [stamped(OLD, 100.0, pad=40_000)] * 90 + [stamped(NEW, 200.0, pad=40_000)] * 30)
    os.remove(folder / "_sessions_index_v1.json")
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    monkeypatch.setattr(main, "recordings", rec)

    status, body = call(app_port, "GET", "/api/recordings/sessions")
    assert status == 200 and [s["uid"] for s in body["sessions"]] == [NEW, OLD]
    assert body["sessions"][0]["label"] == "Race" and body["sessions"][0]["mb"] > 1

    assert call(app_port, "DELETE", f"/api/recordings/circuit_Austria/{'7' * 19}")[0] == 404
    assert call(app_port, "DELETE", f"/api/recordings/circuit_Nowhere/{OLD}")[0] == 404
    rec.current_uid = NEW
    assert call(app_port, "DELETE", f"/api/recordings/circuit_Austria/{NEW}") == (409, {"error": "recording"})
    status, body = call(app_port, "DELETE", f"/api/recordings/circuit_Austria/{OLD}")
    assert status == 200 and body["keep"] is True and 1 < body["total_mb"] < 2
    assert uids_in(folder / "lap1.jsonl") == [NEW] * 30

    assert call(app_port, "POST", "/api/recordings", {"limit_gb": 3})[0] == 400
    status, body = call(app_port, "POST", "/api/recordings", {"limit_gb": 10})
    assert status == 200 and body["limit_gb"] == 10 and body["keep"] is True       # keep untouched
    assert call(app_port, "POST", "/api/recordings", {"keep": False})[1]["keep"] is False
    assert Recordings(str(tmp_path)).limit_gb == 10


def test_a_session_a_replay_is_reading_is_not_deleted(monkeypatch, tmp_path, app_port):  # noqa: F811
    folder = setup_circuit(tmp_path, [frame(OLD)[1]] * 10 + [frame(NEW)[1]] * 10)
    rec = Recordings(str(tmp_path))
    monkeypatch.setattr(main, "recordings", rec)

    monkeypatch.setattr("state_mgmt.recordings.RETRY_WAIT_S", 0.01)
    path = f"/api/recordings/circuit_Austria/{OLD}"
    with rec.replaying():
        assert call(app_port, "DELETE", path) == (409, {"error": "in_use"})
    with open(folder / "lap1.jsonl", encoding="utf-8"):
        assert call(app_port, "DELETE", path) == (409, {"error": "busy"})
    assert uids_in(folder / "lap1.jsonl") == [OLD] * 10 + [NEW] * 10
    assert not list(folder.glob("*.tmp"))
    request = urllib.request.Request(f"http://127.0.0.1:{app_port}{path}", method="DELETE",
                                     headers={"Origin": "https://example.com"})
    with pytest.raises(urllib.error.HTTPError) as refused:             # another website's page
        urllib.request.urlopen(request, timeout=5)
    assert refused.value.code == 403
