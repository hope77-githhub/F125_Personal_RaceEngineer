"""Recording retention (state_mgmt/recordings.py) on lap files in the recorder's own line format."""
import json
import os
import sys
import threading
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from state_mgmt import sessions  # noqa: E402
from state_mgmt.recordings import Recordings, ReplayRunning  # noqa: E402

OLD, NEW, DEMO = "1111111111111111111", "2222222222222222222", "3333333333333333333"


def frame(uid, lap=1, pad=2000):
    hdr = {"m_packetFormat": 2026, "m_gameYear": 25, "m_packetId": 2, "m_sessionUID": int(uid),
           "m_frameIdentifier": 7, "m_playerCarIndex": 0}
    data = {"packet_id_1": {"m_header": {**hdr, "m_packetId": 1}, "m_sessionType": 15, "m_trackId": 17},
            "packet_id_2": {"m_header": hdr, "m_lapData": [{"m_currentLapNum": lap, "m_lapDistance": 12.5}]},
            "packet_id_6": {"m_header": {**hdr, "m_packetId": 6}, "pad": "x" * pad}}
    return data, json.dumps({"timestamp": 1.0, "data": data}, ensure_ascii=False) + "\n"


def setup_circuit(tmp_path, lines):
    folder = tmp_path / "circuit_Austria"
    folder.mkdir()
    with open(folder / "lap1.jsonl", "w", encoding="utf-8") as f:
        f.writelines(lines)
    for name in (f"_parsed_laps_cache_v3_{OLD}.json", f"_parsed_laps_cache_v3_{NEW}.json",
                 f"_parsed_laps_cache_v3_{DEMO}.json", "_parsed_laps_cache_v3.json", "_sessions_index_v1.json"):
        (folder / name).write_text("{}", encoding="utf-8")
    return folder


def uids_in(path):
    with open(path, encoding="utf-8") as f:
        return [str(json.loads(l)["data"]["packet_id_2"]["m_header"]["m_sessionUID"]) for l in f]


def test_new_session_removes_the_earlier_ones(tmp_path):
    folder = setup_circuit(tmp_path, [frame(OLD)[1]] * 30 + [frame(NEW)[1]] * 5)
    rec = Recordings(str(tmp_path))
    rec.note_frame("circuit_Austria", frame(OLD)[0])            # app was recording the old session
    rec.note_frame("circuit_Austria", frame(NEW)[0])            # a new session starts -> background cleanup
    for t in threading.enumerate():
        if t.name == "recordings-purge":
            t.join(10)
    assert uids_in(folder / "lap1.jsonl") == [NEW] * 5
    assert not (folder / f"_parsed_laps_cache_v3_{OLD}.json").exists()
    for kept in (f"_parsed_laps_cache_v3_{NEW}.json", f"_parsed_laps_cache_v3_{DEMO}.json",
                 "_parsed_laps_cache_v3.json", "_sessions_index_v1.json"):
        assert (folder / kept).exists(), kept
    assert OLD not in rec.sessions and NEW in rec.sessions


def test_app_close_removes_all_recordings(tmp_path):
    folder = setup_circuit(tmp_path, [frame(OLD)[1]] * 10 + [frame(NEW)[1]] * 10)
    (folder / "lap2.jsonl").write_text(frame(NEW, lap=2)[1] * 3, encoding="utf-8")
    rec = Recordings(str(tmp_path))
    freed = rec.purge()
    assert not list(folder.glob("lap*.jsonl"))
    assert freed > 0
    assert not (folder / f"_parsed_laps_cache_v3_{OLD}.json").exists()
    assert not (folder / f"_parsed_laps_cache_v3_{NEW}.json").exists()
    assert (folder / f"_parsed_laps_cache_v3_{DEMO}.json").exists()      # not one of the recorded sessions
    assert (folder / "_parsed_laps_cache_v3.json").exists()
    assert rec.status()["total_mb"] == 0


def test_keep_switch_keeps_everything(tmp_path):
    folder = setup_circuit(tmp_path, [frame(OLD)[1]] * 10)
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    assert Recordings(str(tmp_path)).keep is True                    # remembered
    assert rec.purge() == 0.0
    rec.note_frame("circuit_Austria", frame(OLD)[0])
    rec.note_frame("circuit_Austria", frame(NEW)[0])
    assert uids_in(folder / "lap1.jsonl") == [OLD] * 10


def test_lines_recorded_during_cleanup_are_kept(tmp_path):
    folder = setup_circuit(tmp_path, [frame(OLD, pad=20000)[1]] * 1500)
    rec = Recordings(str(tmp_path))
    path = str(folder / "lap1.jsonl")
    line = frame(NEW)[1]
    done = threading.Event()

    def recorder():
        for _ in range(300):
            rec.append(path, line)
        done.set()

    rt = threading.Thread(target=recorder)
    rt.start()
    rec.purge(keep_uid=NEW)
    rt.join(10)
    assert done.is_set()
    got = uids_in(path)
    assert got.count(NEW) == 300 and OLD not in got


# ------------------------------------------------------------------ one session removed / the size limit
def stamped(uid, ts, lap=1, pad=2000):
    return frame(uid, lap, pad)[1].replace('"timestamp": 1.0', f'"timestamp": {ts}', 1)


def test_one_session_is_deleted_and_the_others_stay(tmp_path):
    folder = setup_circuit(tmp_path, [frame(OLD)[1]] * 10 + [frame(NEW)[1]] * 6)
    (folder / "lap2.jsonl").write_text(frame(OLD, lap=2)[1] * 4, encoding="utf-8")     # only the old session
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    rec.sessions = {OLD: ["circuit_Austria"], NEW: ["circuit_Austria"]}
    rec.delete_session("circuit_Austria", OLD)
    assert uids_in(folder / "lap1.jsonl") == [NEW] * 6
    assert not (folder / "lap2.jsonl").exists()
    assert not (folder / f"_parsed_laps_cache_v3_{OLD}.json").exists()
    assert (folder / f"_parsed_laps_cache_v3_{NEW}.json").exists()
    assert (folder / "_parsed_laps_cache_v3.json").exists()
    assert OLD not in rec.sessions and NEW in rec.sessions
    assert Recordings(str(tmp_path)).keep is True


def test_delete_refuses_the_session_being_recorded_and_unknown_places(tmp_path):
    folder = setup_circuit(tmp_path, [frame(NEW)[1]] * 6)
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    rec.note_frame("circuit_Austria", frame(NEW)[0])
    for bad in (lambda: rec.delete_session("circuit_Austria", NEW),           # recording now
                lambda: rec.delete_session("circuit_Nowhere", NEW),
                lambda: rec.delete_session("../circuit_Austria", NEW),
                lambda: rec.delete_session("circuit_Austria", "1 or 1")):
        try:
            bad()
        except (ValueError, LookupError):
            pass
        else:
            raise AssertionError("delete should have been refused")
    assert uids_in(folder / "lap1.jsonl") == [NEW] * 6


def test_sessions_are_listed_with_their_share_of_the_disk(tmp_path):
    folder = setup_circuit(tmp_path, [stamped(OLD, 100.0, pad=40_000)] * 90 + [stamped(NEW, 200.0, pad=40_000)] * 30)
    os.remove(folder / "_sessions_index_v1.json")          # the fixture's empty one
    rec = Recordings(str(tmp_path))
    rows = rec.list_sessions()
    assert [r["uid"] for r in rows] == [NEW, OLD]                    # newest first
    assert rows[0]["circuit"] == "circuit_Austria" and rows[0]["name"] == "Austria"
    assert abs(rows[1]["mb"] / rows[0]["mb"] - 3) < 0.2
    assert abs(sum(r["mb"] for r in rows) - rec.status()["total_mb"]) < 0.2
    assert rows[1]["first_ts"] == 100.0 and rows[1]["laps"] == 1
    rec.set_keep(True)
    rec.delete_session("circuit_Austria", NEW)
    assert [r["uid"] for r in rec.list_sessions()] == [OLD]          # the list follows the files
    rec.delete_session("circuit_Austria", OLD)
    assert rec.list_sessions() == [] and rec.status()["total_mb"] == 0


def test_over_the_limit_the_oldest_sessions_go_first(tmp_path):
    third = "4444444444444444444"
    folder = setup_circuit(tmp_path, [stamped(NEW, 200.0, pad=300_000)] * 4 + [stamped(OLD, 100.0, pad=300_000)] * 4
                           + [stamped(third, 300.0, pad=300_000)] * 4)
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    rec.limit_bytes = lambda: 2_600_000            # room for two of the three 1.2 MB sessions
    rec.current_uid = third                        # the newest one is being recorded
    freed = rec.enforce_limit()
    assert freed > 1.0
    assert sorted(set(uids_in(folder / "lap1.jsonl"))) == sorted({NEW, third})
    rec.limit_bytes = lambda: 100                  # nothing fits: everything but the session being recorded goes
    rec.enforce_limit()
    assert set(uids_in(folder / "lap1.jsonl")) == {third}


def typed(uid, kind, ts=1.0):
    return stamped(uid, ts).replace('"m_sessionType": 15', f'"m_sessionType": {kind}', 1)


def test_a_race_that_starts_removes_practice_and_qualifying(tmp_path):
    practice, quali, old_race, trial, race = "51" * 9, "52" * 9, "53" * 9, "54" * 9, "55" * 9
    folder = setup_circuit(tmp_path, [typed(practice, 1)] * 5 + [typed(quali, 8)] * 5 + [typed(old_race, 15)] * 5
                           + [typed(trial, 18)] * 5 + [typed(race, 15)] * 2)
    other = tmp_path / "circuit_Monza"
    other.mkdir()
    (other / "lap1.jsonl").write_text(typed(practice, 3) * 4, encoding="utf-8")      # a practice somewhere else
    (folder / f"_parsed_laps_cache_v3_{quali}.json").write_text("{}", encoding="utf-8")
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    data = json.loads(typed(race, 15))["data"]
    stale = json.loads(typed(race, 15))["data"]
    stale["packet_id_1"] = json.loads(typed(quali, 8))["data"]["packet_id_1"]   # qualifying's session packet, still there
    rec.note_frame("circuit_Austria", stale)
    assert not [t for t in threading.enumerate() if t.name == "recordings-run-up"]      # type not known yet
    rec.note_frame("circuit_Austria", data)
    for t in threading.enumerate():
        if t.name in ("recordings-run-up", "recordings-limit"):
            t.join(10)
    assert uids_in(folder / "lap1.jsonl") == [old_race] * 5 + [trial] * 5 + [race] * 2
    assert not (other / "lap1.jsonl").exists()
    assert not (folder / f"_parsed_laps_cache_v3_{quali}.json").exists()
    rec.note_frame("circuit_Austria", data)
    assert not [t for t in threading.enumerate() if t.name == "recordings-run-up"]      # once per session


def test_practice_and_qualifying_keep_each_other(tmp_path):
    practice, quali = "51" * 9, "52" * 9
    folder = setup_circuit(tmp_path, [typed(practice, 1)] * 5 + [typed(quali, 5)] * 5)
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    rec.note_frame("circuit_Austria", json.loads(typed(practice, 1))["data"])
    rec.note_frame("circuit_Austria", json.loads(typed(quali, 5))["data"])
    for t in threading.enumerate():
        if t.name in ("recordings-run-up", "recordings-limit"):
            t.join(10)
    assert uids_in(folder / "lap1.jsonl") == [practice] * 5 + [quali] * 5


def test_a_lap_file_someone_has_open_stops_the_whole_change(tmp_path, monkeypatch):
    """All of a session goes or none of it: half of it gone would leave a stump in the list. And a session that
    cannot go now must not cost a newer one."""
    monkeypatch.setattr("state_mgmt.recordings.RETRY_WAIT_S", 0.01)
    folder = setup_circuit(tmp_path, [stamped(OLD, 100.0, pad=300_000)] * 3 + [stamped(NEW, 200.0, pad=300_000)] * 3)
    (folder / "lap2.jsonl").write_text(stamped(OLD, 101.0, 2, 300_000) * 3 + stamped(NEW, 201.0, 2, 300_000) * 3,
                                       encoding="utf-8")
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    rec.sessions = {OLD: ["circuit_Austria"], NEW: ["circuit_Austria"]}
    rec.limit_bytes = lambda: 2_500_000             # one of the two 1.8 MB sessions has to go
    with open(folder / "lap2.jsonl", encoding="utf-8"):
        with pytest.raises(PermissionError):
            rec.delete_session("circuit_Austria", OLD)
        assert rec.enforce_limit() == 0.0
        for lap in ("lap1.jsonl", "lap2.jsonl"):
            assert uids_in(folder / lap) == [OLD] * 3 + [NEW] * 3
        assert OLD in rec.sessions and (folder / f"_parsed_laps_cache_v3_{OLD}.json").exists()
    assert not list(folder.glob("*.tmp"))
    assert rec.enforce_limit() > 1.0
    for lap in ("lap1.jsonl", "lap2.jsonl"):
        assert uids_in(folder / lap) == [NEW] * 3


def test_the_session_just_driven_can_be_removed_once_the_dashboard_is_closed(tmp_path):
    folder = setup_circuit(tmp_path, [typed(OLD, 15)] * 3 + [typed(NEW, 15)] * 3)
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    rec.note_frame("circuit_Austria", json.loads(typed(NEW, 15))["data"])
    with pytest.raises(ValueError):
        rec.delete_session("circuit_Austria", NEW)
    assert [r["uid"] for r in rec.list_sessions() if r["recording"]] == [NEW]
    rec.is_live = lambda: False                     # back on the start screen
    assert not any(r["recording"] for r in rec.list_sessions()) and rec.status()["recording_session"] is None
    rec.delete_session("circuit_Austria", NEW)
    assert uids_in(folder / "lap1.jsonl") == [OLD] * 3
    rec.note_frame("circuit_Austria", json.loads(typed(NEW, 15))["data"])       # driven on
    assert rec.current_uid == NEW and rec.sessions[NEW] == ["circuit_Austria"]


def test_frames_recorded_while_a_session_is_cut_out_are_kept(tmp_path, monkeypatch):
    folder = setup_circuit(tmp_path, [typed(OLD, 15)] * 3 + [typed(NEW, 15)] * 3)
    (folder / "lap2.jsonl").write_text(typed(OLD, 15) * 3, encoding="utf-8")          # nothing else in it ...
    (folder / "lap2.jsonl.tmp").write_text("left over from a crash\n", encoding="utf-8")
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    rec.list_sessions()
    real = Recordings._scan

    def scan_then_record(path):
        found = real(path)
        if rec._purge_lock.locked():
            rec.append(path, typed(NEW, 15))                                          # ... until now
        return found
    monkeypatch.setattr(rec, "_scan", scan_then_record)
    rec.delete_session("circuit_Austria", OLD)
    assert uids_in(folder / "lap1.jsonl") == [NEW] * 4 and uids_in(folder / "lap2.jsonl") == [NEW]
    assert rec.list_sessions()[0]["uid"] == NEW and not list(folder.glob("*.tmp"))


def test_a_full_disk_leaves_the_recordings_as_they_are(tmp_path, monkeypatch):
    folder = setup_circuit(tmp_path, [stamped(OLD, 100.0)] * 3 + [stamped(NEW, 200.0)] * 3)
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)

    def full(path, tmp, *_):
        open(tmp, "wb").close()
        raise OSError(28, "No space left on device")
    monkeypatch.setattr("state_mgmt.recordings._copy_without", full)
    with pytest.raises(OSError):
        rec.delete_session("circuit_Austria", OLD)
    assert uids_in(folder / "lap1.jsonl") == [OLD] * 3 + [NEW] * 3 and not list(folder.glob("*.tmp"))
    rec.limit_bytes = lambda: 100
    assert rec.enforce_limit() > 0                 # both go, and that needs no copy
    assert not (folder / "lap1.jsonl").exists()


def test_the_index_follows_a_deletion_without_reading_the_files_again(tmp_path, monkeypatch):
    mid = "2" * 18
    folder = setup_circuit(tmp_path, ([stamped(OLD, 100.0), "{broken\n"] + [stamped(mid, 150.0)] * 2
                                      + [stamped(NEW, 200.0)]) * 4)
    (folder / "lap2.jsonl").write_text(stamped(NEW, 201.0, 2) * 3, encoding="utf-8")
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    rec.list_sessions()
    read, real = [], sessions._index_file
    monkeypatch.setattr(sessions, "_index_file", lambda path: read.append(path) or real(path))
    rec.delete_session("circuit_Austria", mid)
    after = sessions.build_session_index(str(folder))
    assert read == [] and mid not in after                          # renumbered, not read again
    os.remove(folder / "_sessions_index_v1.json")
    assert after == sessions.build_session_index(str(folder)) and len(read) == 2
    assert len(after[NEW]["files"]["lap1.jsonl"]) == 4 and after[NEW]["laps"] == [1, 2]


def test_an_index_made_while_a_file_was_being_swapped_is_not_trusted(tmp_path, monkeypatch):
    folder = setup_circuit(tmp_path, [stamped(OLD, 100.0)] * 5 + [stamped(NEW, 200.0)] * 5)
    real = sessions._index_file

    def swapped_while_read(path):
        part = real(path)
        (folder / "lap1.jsonl").write_text(stamped(NEW, 200.0) * 5, encoding="utf-8")
        return part
    monkeypatch.setattr(sessions, "_index_file", swapped_while_read)
    sessions.build_session_index(str(folder))
    monkeypatch.setattr(sessions, "_index_file", real)
    assert set(sessions.build_session_index(str(folder))) == {NEW}


def test_nothing_is_removed_under_a_running_replay(tmp_path):
    practice, race = "51" * 9, "55" * 9
    folder = setup_circuit(tmp_path, [typed(practice, 1)] * 5 + [typed(race, 15)] * 5)
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    rec.limit_bytes = lambda: 100
    with rec.replaying():
        assert rec.enforce_limit() == 0.0 and rec.purge_run_up() == 0.0
        with pytest.raises(ReplayRunning):
            rec.delete_session("circuit_Austria", practice)
        rec.keep = False
        assert rec.purge(keep_uid=race) == 0.0
        rec.keep = True
        assert uids_in(folder / "lap1.jsonl") == [practice] * 5 + [race] * 5
    assert rec.purge_run_up() > 0
    assert uids_in(folder / "lap1.jsonl") == [race] * 5


def test_a_rule_put_off_by_a_replay_is_carried_out_after_it(tmp_path, monkeypatch):
    monkeypatch.setattr("state_mgmt.recordings.AGAIN_AFTER_S", 0.02)
    monkeypatch.setattr("state_mgmt.recordings.AGAIN_MAX", 3)
    practice, race = "51" * 9, "55" * 9
    folder = setup_circuit(tmp_path, [typed(practice, 1)] * 5 + [typed(race, 15)] * 5)
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    with rec.replaying():
        with rec.replaying():                       # two replays at once
            rec.note_frame("circuit_Austria", json.loads(typed(race, 15))["data"])
            time.sleep(0.2)
        time.sleep(0.1)
        assert uids_in(folder / "lap1.jsonl") == [practice] * 5 + [race] * 5
    for t in threading.enumerate():
        if t.name == "recordings-run-up":
            t.join(10)
    assert uids_in(folder / "lap1.jsonl") == [race] * 5


def test_practice_frames_filed_under_another_track_go_too(tmp_path):
    """The first frames of a session can land in the folder of the track before, without its session packet."""
    practice, race = "51" * 9, "55" * 9
    folder = setup_circuit(tmp_path, [typed(practice, 1)] * 5 + [typed(race, 15)] * 5)
    other = tmp_path / "circuit_Monza"
    other.mkdir()
    bare = json.loads(typed(practice, 1))
    del bare["data"]["packet_id_1"]
    (other / "lap1.jsonl").write_text((json.dumps(bare) + "\n") * 2 + typed(race, 15), encoding="utf-8")
    rec = Recordings(str(tmp_path))
    rec.set_keep(True)
    rows = [(r["name"], r["label"]) for r in rec.list_sessions()]
    assert sorted(rows) == [("Austria", "Practice 1"), ("Austria", "Race")]      # one row per session
    assert rec.purge_run_up() > 0
    assert uids_in(other / "lap1.jsonl") == [race] and uids_in(folder / "lap1.jsonl") == [race] * 5
    rec.delete_session("circuit_Austria", race)
    assert not (other / "lap1.jsonl").exists() and rec.list_sessions() == []


def test_limit_is_remembered_and_does_nothing_with_keep_off(tmp_path):
    folder = setup_circuit(tmp_path, [frame(OLD)[1]] * 10)
    rec = Recordings(str(tmp_path))
    assert rec.status()["limit_gb"] == 5
    rec.set_limit(2)
    assert Recordings(str(tmp_path)).status()["limit_gb"] == 2
    try:
        rec.set_limit(3)
    except ValueError:
        pass
    else:
        raise AssertionError("3 GB is not one of the choices")
    rec.limit_bytes = lambda: 100
    assert rec.enforce_limit() == 0.0              # keep is off: the ordinary clean-up owns these files
    assert uids_in(folder / "lap1.jsonl") == [OLD] * 10
