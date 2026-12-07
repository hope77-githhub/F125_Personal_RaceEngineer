"""The dashboard stream (state_mgmt/stream.py) must add up to exactly what get_frontend_payload() returns."""
import copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from state_mgmt.stream import DashboardStream  # noqa: E402


class FakeManager:
    """Only what DashboardStream reads from a StateManager."""

    def __init__(self):
        self.player_car_index = 0
        self.reference_track = [{"x": 0, "z": 0}]
        self.circuit_corners = [{"turn": 1}]
        self.telemetry_buffer = {0: [], 1: []}
        self.history = {0: [], 1: []}
        self.setup = {"front_wing": 30}
        self.radio_calls = 0

    def has_live_data(self):
        return True

    def car_rows(self, units):
        return [{"id": "p_1", "position": 1}, {"id": "p_0", "position": 2}]

    def _circuit_env(self, units):
        return {"track_name": "Test"}

    def load_voice_manifest(self):
        return [{"id": "radio_check"}]

    def car_sector_history(self, i):
        return [{"lap": 1, "lap_time_ms": 90000 + i}], {"best_lap_num": 1}

    def _car_setup_dict(self, i):
        return dict(self.setup)

    def car_strategy(self, i):
        return f"strategy {i}"

    def car_stint(self, i):
        return {"fuel_laps": 1.5, "tyre_age": 3}

    def car_live_corners(self, i):
        return [{"turn": 1, "passed": len(self.telemetry_buffer[i]) > 2}]

    def car_lap_history(self, i):
        return self.history[i]

    def sector_comparisons(self):
        return {"vs_ahead": [1, 2, 3]}

    def practice_setup_analysis(self):
        return None

    def radio_tick(self, radio, is_replay=False):
        self.radio_calls += 1
        return None


def merge(store, msg):
    """What frontend/src/streamStore.js does, in Python."""
    for key in ("reference_track", "circuit_corners", "sector_comparisons", "setup_analysis", "voice_clips"):
        if key in msg:
            store[key] = msg[key]
    if "watch" in msg:
        store["cars"] = {k: v for k, v in store.setdefault("cars", {}).items() if k in msg["watch"]}
    for car_id, delta in msg.get("detail", {}).items():
        car = store.setdefault("cars", {}).setdefault(car_id, {"laps": {}})
        for key, value in delta.items():
            if key == "lap_history":
                for lap in value["laps"]:
                    car["laps"][lap["lap"]] = lap
                car["laps"] = {n: car["laps"][n] for n in value["order"]}
                car["lap_history"] = [car["laps"][n] for n in value["order"]]
            elif key == "current_telemetry":
                car["current_telemetry"] = car.get("current_telemetry", [])[:value["from"]] + value["points"]
            else:
                car[key] = value
    return store


def point(d):
    return {"distance_m": d, "speed": 200}


def lap(n, ms=90000):
    return {"lap": n, "time_ms": ms, "delta": "---", "telemetry_points": [point(1)], "corners": [{"turn": 1}]}


def test_first_message_carries_everything_for_the_player():
    mgr, stream = FakeManager(), DashboardStream()
    mgr.history[0] = [lap(1)]
    mgr.telemetry_buffer[0] = [point(10), point(20)]
    msg = stream.message(mgr, now=0.0)
    assert msg["watch"] == ["p_0"]
    assert set(msg) >= {"reference_track", "circuit_corners", "voice_clips", "sector_comparisons", "detail"}
    car = merge({}, msg)["cars"]["p_0"]
    assert car["lap_history"] == mgr.history[0]
    assert car["current_telemetry"] == mgr.telemetry_buffer[0]
    assert car["car_setup"] == {"front_wing": 30}


def test_nothing_changed_sends_rows_only():
    mgr, stream = FakeManager(), DashboardStream()
    stream.message(mgr, now=0.0)
    msg = stream.message(mgr, now=1.0)
    assert "detail" not in msg and "reference_track" not in msg and "voice_clips" not in msg
    assert msg["players"] and msg["watch"] == ["p_0"]


def test_detail_is_checked_five_times_a_second_but_rows_and_radio_every_tick():
    mgr, stream = FakeManager(), DashboardStream()
    stream.message(mgr, now=0.0)
    mgr.telemetry_buffer[0].append(point(30))
    assert "detail" not in stream.message(mgr, now=0.05) and "watch" not in stream.message(mgr, now=0.1)
    msg = stream.message(mgr, now=0.25)
    assert msg["detail"]["p_0"]["current_telemetry"] == {"from": 0, "points": [point(30)]} or \
        msg["detail"]["p_0"]["current_telemetry"]["points"] == [point(30)]
    assert mgr.radio_calls == 4


def test_lap_in_progress_is_sent_as_appended_points_and_restarts_on_a_new_lap():
    mgr, stream, store = FakeManager(), DashboardStream(), {}
    mgr.telemetry_buffer[0] = [point(10)]
    merge(store, stream.message(mgr, now=0.0))
    mgr.telemetry_buffer[0] += [point(20), point(30)]
    msg = stream.message(mgr, now=1.0)
    assert msg["detail"]["p_0"]["current_telemetry"] == {"from": 1, "points": [point(20), point(30)]}
    merge(store, msg)
    assert store["cars"]["p_0"]["current_telemetry"] == mgr.telemetry_buffer[0]
    mgr.telemetry_buffer[0] = [point(5)]            # new lap: the manager starts a new list
    merge(store, stream.message(mgr, now=2.0))
    assert store["cars"]["p_0"]["current_telemetry"] == [point(5)]


def test_lap_history_sends_only_new_and_changed_laps():
    mgr, stream, store = FakeManager(), DashboardStream(), {}
    mgr.history[0] = [lap(1), lap(2)]
    merge(store, stream.message(mgr, now=0.0))
    mgr.history[0].append(lap(3, 89000))
    mgr.history[0][0]["delta"] = "+1.000s"            # deltas are rewritten in place when a best lap is set
    msg = stream.message(mgr, now=1.0)
    assert [x["lap"] for x in msg["detail"]["p_0"]["lap_history"]["laps"]] == [1, 3]
    merge(store, msg)
    assert store["cars"]["p_0"]["lap_history"] == mgr.history[0]
    mgr.history[0].pop(0)                              # the live history keeps the last 12 laps
    merge(store, stream.message(mgr, now=2.0))
    assert store["cars"]["p_0"]["lap_history"] == mgr.history[0]


def test_focus_adds_a_car_and_sends_it_in_full_again_when_it_comes_back():
    mgr, stream, store = FakeManager(), DashboardStream(), {}
    mgr.history[1] = [lap(1)]
    merge(store, stream.message(mgr, now=0.0))
    stream.set_focus("p_1")
    msg = stream.message(mgr, now=0.01)                # at once, not after the 0.2 s wait
    assert msg["watch"] == ["p_0", "p_1"] and msg["detail"]["p_1"]["lap_history"]["laps"] == mgr.history[1]
    merge(store, msg)
    stream.set_focus(None)
    merge(store, stream.message(mgr, now=0.02))
    assert list(store["cars"]) == ["p_0"]
    stream.set_focus("p_1")
    msg = stream.message(mgr, now=0.03)
    assert msg["detail"]["p_1"]["car_setup"] == {"front_wing": 30}


def test_changed_setup_and_corners_are_sent_once():
    mgr, stream = FakeManager(), DashboardStream()
    stream.message(mgr, now=0.0)
    mgr.setup = {"front_wing": 31}
    assert stream.message(mgr, now=1.0)["detail"]["p_0"] == {"car_setup": {"front_wing": 31}}
    assert "detail" not in stream.message(mgr, now=2.0)


def test_bad_focus_is_ignored():
    stream = DashboardStream()
    for bad in ("p_x", "p_99", "", None, "7"):
        stream.set_focus(bad)
        assert stream.focus is None
