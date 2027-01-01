"""Laps driven live (state_mgmt/manager.py), fed with real game packets: every number on the lap page is measured.
What the game did not send stays empty instead of being made up."""
import logging
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.disable(logging.CRITICAL)
import app_paths  # noqa: E402
from state_mgmt.manager import TRACK_MAP, StateManager  # noqa: E402
from state_mgmt.recorder import Recorder  # noqa: E402
from telemetry.f1_types.car_damage import PacketCarDamageData  # noqa: E402
from telemetry.f1_types.car_telemetry import PacketCarTelemetryData  # noqa: E402
from telemetry.f1_types.lap_data import PacketLapData  # noqa: E402
from telemetry.f1_types.session import PacketSessionData  # noqa: E402

TRACK_LEN = 4657
ME, AHEAD = 0, 1


class Game:
    """Two cars going round: me (car 0, P2) and the leader (car 1, P1), 15 m between samples."""

    def __init__(self, track_id=4, rival=True, damage=True):
        self.m = StateManager(auto_preload=False)
        self.frame, self.uid = 0, 99
        self.rival, self.damage = rival, damage
        self.wear = {ME: 0.0, AHEAD: 0.0}
        self.track_id = track_id
        self.session()

    def session(self, safety_car=0, spectating=0):
        s = PacketSessionData()
        s.m_trackId, s.m_trackLength, s.m_sessionType, s.m_totalLaps = self.track_id, TRACK_LEN, 15, 50
        s.m_safetyCarStatus, s.m_isSpectating = safety_car, spectating
        self._send(1, s)

    def _send(self, pid, pkt):
        pkt.m_header.m_packetId, pkt.m_header.m_sessionUID = pid, self.uid
        pkt.m_header.m_frameIdentifier, pkt.m_header.m_playerCarIndex = self.frame, ME
        self.m.update(pid, pkt)

    def drive(self, lap, speed=200, rival_speed=180, last_ms=90000, wear=0.0, start=0, upto=TRACK_LEN):
        """Lap `lap`, from `start` to `upto` metres. last_ms: the time of the lap before it, as the game reports it."""
        for d in range(start, int(upto), 15):
            self.frame += 1
            tele, laps = PacketCarTelemetryData(), PacketLapData()
            for car, kph, pos in ((ME, speed, 2), (AHEAD, rival_speed, 1)):
                if car == AHEAD and not self.rival:
                    continue
                t, l = tele.m_carTelemetryData[car], laps.m_lapData[car]
                t.m_speed, t.m_gear, t.m_engineRPM, t.m_throttle = kph, 5, 9000, 0.5
                l.m_resultStatus, l.m_carPosition, l.m_currentLapNum = 2, pos, lap
                l.m_lapDistance, l.m_lastLapTimeInMS, l.m_currentLapTimeInMS = float(d), last_ms if lap > 1 else 0, 1 + d * 18
            self._send(6, tele)
            if self.damage:
                self.wear[ME] += wear * 15 / TRACK_LEN
                dmg = PacketCarDamageData()
                dmg.m_carDamageData[ME].m_tyresWear[:] = [self.wear[ME]] * 4
                self._send(10, dmg)
            self._send(2, laps)

    def laps(self, car=ME):
        return self.m.lap_history[car]


def passed(corners):
    return [c for c in corners if c["passed"]]


def test_a_live_lap_is_compared_with_what_the_rival_really_drove():
    g = Game()
    g.drive(1, speed=200, rival_speed=180)
    g.drive(2, upto=300)
    corners = passed(g.laps()[0]["corners"])
    assert len(corners) > 10
    for c in corners:
        assert (c["rival_entry_speed"], c["rival_apex_speed"], c["rival_exit_speed"]) == (180, 180, 180)
        assert c["leader_apex_speed"] == 180 and "Faster" in c["time_diff_to_rival"]


def test_without_a_rival_there_is_no_comparison():
    g = Game(rival=False)
    g.drive(1)
    g.drive(2, upto=1500)
    for c in passed(g.laps()[0]["corners"]) + passed(g.m.car_live_corners(ME)):
        assert c["apex_speed"] == 200
        for who in ("rival", "leader"):
            assert all(c[f"{who}_{k}"] is None for k in
                       ("entry_speed", "apex_speed", "exit_speed", "gear", "brake", "throttle", "brake_point"))
        assert c["time_diff_to_rival"] is None and c["time_diff_leader"] is None


def test_the_lap_in_progress_is_compared_only_where_the_rival_has_been():
    g = Game()
    g.drive(1)
    g.drive(2, speed=200, rival_speed=150, upto=2000)
    live = passed(g.m.car_live_corners(ME))
    assert live and all(c["rival_apex_speed"] == 150 for c in live)


def test_tyre_wear_of_a_lap_is_measured():
    g = Game()
    g.drive(1, wear=2.0)
    g.drive(2, wear=3.0)
    g.drive(3, upto=300)
    assert [round(h["tyre_wear_consumed"], 1) for h in g.laps()] == [2.0, 3.0]


def test_tyre_wear_is_unknown_without_damage_data():
    g = Game(damage=False)
    g.drive(1)
    g.drive(2, upto=300)
    assert g.laps()[0]["tyre_wear_consumed"] is None and g.laps()[0]["avg_tyre_wear_lap"] is None


def test_fresh_tyres_do_not_give_a_negative_wear():
    g = Game()
    g.drive(1, wear=30.0)
    g.drive(2, wear=2.0, upto=2000)
    g.wear[ME] = 0.0                     # tyres changed during lap 2
    g.drive(2, wear=2.0, start=2000)
    g.drive(3, upto=300)
    assert g.laps()[1]["tyre_wear_consumed"] is None


def test_a_lap_without_an_official_time_has_no_time():
    g = Game()
    g.drive(1)
    g.drive(2, last_ms=0, upto=300)
    assert g.laps()[0]["time"] == "-" and g.laps()[0]["time_ms"] == 0


def test_a_long_race_keeps_every_lap_of_the_driver_and_the_best_of_the_others():
    g = Game()
    for lap in range(1, 16):
        g.drive(lap, last_ms=88000 if lap == 3 else 90000 + lap)       # the best lap is lap 2
    g.drive(16, upto=300)
    assert [h["lap"] for h in g.laps()] == list(range(1, 16))
    others = g.laps(AHEAD)
    assert len(others) == 12 and others[0]["lap"] == 2 and others[-1]["lap"] == 15
    assert [h["lap"] for h in g.laps() if "Best" in h["delta"]] == [2]


def test_gap_to_the_leader_counts_the_minutes():
    g = Game()
    g.drive(1, upto=300)
    me = g.m.lap_data.m_lapData[ME]
    me.m_deltaToRaceLeaderMinutesPart, me.m_deltaToRaceLeaderMSPart = 1, 15300
    assert g.m.car_row(ME)["gap"] == "+1:15.300"
    me.m_deltaToRaceLeaderMinutesPart = 0
    assert g.m.car_row(ME)["gap"] == "+15.300s"


def test_a_car_without_a_gap_shows_none():
    g = Game()
    g.drive(1, upto=300)
    me = g.m.lap_data.m_lapData[ME]
    assert g.m.car_row(ME)["gap"] == "-"                       # the game has not worked one out yet
    me.m_deltaToRaceLeaderMinutesPart, me.m_deltaToRaceLeaderMSPart = 253, 30982
    assert g.m.car_row(ME)["gap"] == "-"                       # one unsigned byte of minutes: a negative gap, wrapped
    assert g.m.car_row(AHEAD)["gap"] == "Leader"


def test_practice_shows_the_gap_on_the_timesheet_not_a_race_gap():
    g = Game()
    g.m.session.m_sessionType = 1                              # Practice 1
    g.drive(1, upto=300)
    me = g.m.lap_data.m_lapData[ME]
    me.m_deltaToRaceLeaderMinutesPart, me.m_deltaToRaceLeaderMSPart = 253, 30982      # as recorded on an out lap at Monza
    assert g.m.car_row(ME)["gap"] == "-"                       # no lap time yet: nothing to show
    hist = lambda ms: SimpleNamespace(m_bestLapTimeLapNum=1, m_numLaps=1,  # noqa: E731
                                      m_lapHistoryData=[SimpleNamespace(m_lapTimeInMS=ms)])
    g.m.session_history = {ME: hist(81200), AHEAD: hist(80000)}
    assert [r["gap"] for r in g.m.car_rows()] == ["Leader", "+1.200s"]
    g.m.session_history = {ME: hist(81200)}                    # the fastest car's history has not arrived
    assert g.m.car_row(ME)["gap"] == "-"


# ------------------------------------------------------------------------------------- tracks
def test_a_recording_folder_leads_back_to_its_own_track(tmp_path, monkeypatch):
    monkeypatch.setattr(app_paths, "BACKEND_DIR", str(tmp_path))
    rec = Recorder(None, str(tmp_path), None, TRACK_MAP)
    for track_id in TRACK_MAP:
        folder = rec.folder_for(track_id)
        (tmp_path / "data" / folder).mkdir(parents=True)
        m = StateManager(auto_preload=False)
        m.preload_circuit_laps(folder)
        assert m.current_track_id == track_id, folder


def test_a_restart_looks_for_the_laps_where_the_recorder_put_them(monkeypatch):
    asked = []
    monkeypatch.setattr(StateManager, "preload_circuit_laps", lambda self, folder, **kw: asked.append(folder))
    Game(track_id=31)
    assert asked == ["circuit_Las_Vegas"]


def test_a_track_without_a_corner_map_does_not_borrow_another_tracks_corners():
    g = Game(track_id=39)                # Silverstone (Reverse): no official corner map
    assert g.m.circuit_corners == [] and g.m.reference_track == []
    g.drive(1)
    g.drive(2, upto=300)
    assert [h["lap"] for h in g.laps()] == [1]                     # the lap itself is still recorded
    assert g.laps()[0]["corners"] == []


def test_a_cached_analysis_made_with_the_wrong_track_is_not_used(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(app_paths, "BACKEND_DIR", str(tmp_path))
    folder = tmp_path / "data" / "circuit_Las_Vegas"
    folder.mkdir(parents=True)
    lap = {"lap": 1, "time": "1:30.000", "time_ms": 90000, "telemetry_points": [], "corners": []}
    for track_id, kept in ((4, 0), (31, 1)):
        (folder / "_parsed_laps_cache_v3.json").write_text(json.dumps({"track_id": track_id, "loaded_laps": [lap]}))
        m = StateManager(auto_preload=False)
        m.preload_circuit_laps("circuit_Las_Vegas")
        assert len(m.lap_history[0]) == kept


def test_a_new_race_does_not_start_with_the_state_of_the_last_one():
    """The game sends wear, names and the session a few times a second or every few seconds. Until they come, a new
    race must not be judged by those of the race before: the engineer called "box, the tyres are finished" on lap 1."""
    g = Game()
    g.drive(1, wear=70.0)
    g.session(safety_car=3)                       # the last thing the old session said: formation lap
    assert g.m.has_live_data()
    g.uid, g.damage = 100, False                  # restarted; the new wear has not come yet
    g.drive(1, upto=30)
    assert not g.m.has_live_data()                # the session itself is still the old one: nothing to show
    g.session()
    calls = []
    for d in range(30, 1500, 15):
        g.drive(1, start=d, upto=d + 15)
        call = g.m.radio_tick()
        if call:
            calls.append(call["text"])
    assert g.m._car_wear(ME) == [0.0] * 4
    assert not [c for c in calls if "ox" in c or "formation" in c.lower()], calls


def test_the_engineer_is_silent_while_we_only_watch_a_race():
    g = Game()
    g.session(spectating=1)
    calls = []
    for d in range(0, 3000, 15):
        g.drive(1, start=d, upto=d + 15)
        calls.append(g.m.radio_tick())
    assert not any(calls)
