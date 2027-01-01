"""What one dashboard connection is sent.

The state of a session is large: every car has a lap history, and every lap in it carries a 300-point trace and
a corner analysis. Sending all of it on every tick (60 times a second) meant megabytes per message: the server
spent its time serialising, the browser parsing, and the app's event loop was blocked long enough to delay the
packets on their way to the TV overlay.

A DashboardStream sends, per connection:
  every tick    the session line and one small row per car (position, gap, tyre, speed, pedals, wear, map position)
  5 times a s   the DETAIL of the cars on screen - the driver's own car and the car the dashboard is looking at
                ("focus") - and of that detail only the parts that changed since they were last sent:
                  car_setup / strategy / sector_history / best_info / live_corners   the new value
                  lap_history         {"order": [lap numbers], "laps": [new or changed laps]}
                  current_telemetry   {"from": n, "points": [points n..]}  (the lap in progress only grows)
  when changed  reference_track, circuit_corners, sector_comparisons, setup_analysis; voice_clips once

The dashboard merges these into the same shape get_frontend_payload() returns (frontend/src/streamStore.js).
"""
import time

DETAIL_EVERY_S = 0.2
_UNSENT = object()


def _lap_signature(lap):
    """Cheap fingerprint of a lap entry: a new entry, a new trace / corner list, or a changed time, delta or
    wear figure all change it (entries are replaced or updated in place at lap transitions)."""
    return (id(lap), id(lap.get("telemetry_points")), id(lap.get("corners")), len(lap), lap.get("time_ms"),
            lap.get("delta"), lap.get("avg_tyre_wear_lap"), lap.get("tyre_wear_consumed"))


class DashboardStream:
    def __init__(self, units="metric"):
        self.units = units
        self.focus = None        # car index the dashboard is looking at; None = the driver's own car
        self._static = {}        # top-level part -> what was last sent
        self._cars = {}          # car index -> what was last sent of its detail
        self._detail_at = 0.0
        self._detail_now = True  # first message, or the focus changed: send the detail without waiting
        self.replay_manager = None   # the StateManager of the replay this connection plays (main.replay_telemetry_loop)
        self.background = False  # the dashboard window is hidden: the live loop slows down to 10 messages a second

    def set_focus(self, car_id):
        """car_id: "p_7" (the id of a row) or None."""
        try:
            idx = int(str(car_id)[2:]) if car_id else None
        except ValueError:
            idx = None
        if idx is not None and not 0 <= idx < 24:
            idx = None
        if idx != self.focus:
            self.focus = idx
            self._detail_now = True

    # ------------------------------------------------------------------ one car's detail
    def _car_delta(self, mgr, i):
        sent = self._cars.setdefault(i, {})
        out = {}

        sector_history, best_info = mgr.car_sector_history(i)
        for key, value in (("car_setup", mgr._car_setup_dict(i)), ("strategy", mgr.car_strategy(i)),
                           ("stint", mgr.car_stint(i)),
                           ("sector_history", sector_history), ("best_info", best_info),
                           ("live_corners", mgr.car_live_corners(i))):
            if sent.get(key, _UNSENT) != value:
                sent[key] = value
                out[key] = value

        # the lap in progress: the buffer is appended to, and replaced by a new list at the start of a lap
        buf = mgr.telemetry_buffer.get(i, [])
        n = sent.get("buf_n", 0)
        if sent.get("buf") is buf and len(buf) >= n:
            if len(buf) > n:
                out["current_telemetry"] = {"from": n, "points": buf[n:]}
        else:
            out["current_telemetry"] = {"from": 0, "points": list(buf)}
        sent["buf"], sent["buf_n"] = buf, len(buf)

        hist = mgr.car_lap_history(i)
        order = [h.get("lap") for h in hist]
        sigs = {h.get("lap"): _lap_signature(h) for h in hist}
        before = sent.get("laps", {})
        changed = [h for h in hist if before.get(h.get("lap")) != sigs[h.get("lap")]]
        if changed or order != sent.get("order"):
            out["lap_history"] = {"order": order, "laps": changed}
        # keep the entries themselves: an id() is only a fingerprint while its object is alive
        sent["laps"], sent["order"], sent["hist_refs"] = sigs, order, list(hist)
        return out

    # ------------------------------------------------------------------ one message
    def message(self, mgr, radio=True, is_replay=False, now=None):
        if not mgr.has_live_data():
            return {"status": "waiting_for_data"}
        now = time.monotonic() if now is None else now
        rows = mgr.car_rows(self.units)
        msg = {"status": "live", "circuit_environment": mgr._circuit_env(self.units), "players": rows}

        for key in ("reference_track", "circuit_corners"):
            value = getattr(mgr, key, None) or []
            if self._static.get(key, _UNSENT) is not value:
                self._static[key] = value
                msg[key] = value
        if "voice_clips" not in self._static:
            self._static["voice_clips"] = True
            msg["voice_clips"] = mgr.load_voice_manifest()

        if self._detail_now or now - self._detail_at >= DETAIL_EVERY_S:
            self._detail_now, self._detail_at = False, now
            in_session = {int(r["id"][2:]) for r in rows}
            watch = [i for i in dict.fromkeys((mgr.player_car_index, self.focus)) if i in in_session]
            for i in list(self._cars):
                if i not in watch:
                    del self._cars[i]      # no longer on screen: sent again in full when it comes back
            msg["watch"] = [f"p_{i}" for i in watch]
            detail = {}
            for i in watch:
                delta = self._car_delta(mgr, i)
                if delta:
                    detail[f"p_{i}"] = delta
            if detail:
                msg["detail"] = detail
            for key, value in (("sector_comparisons", mgr.sector_comparisons()),
                               ("setup_analysis", mgr.practice_setup_analysis())):
                if self._static.get(key, _UNSENT) != value:
                    self._static[key] = value
                    msg[key] = value

        msg["voice_event"] = mgr.radio_tick(radio, is_replay=is_replay)
        return msg
