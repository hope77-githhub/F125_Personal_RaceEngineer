"""Lap pace in the race, said as a new lap starts: the fastest lap of the race, our best lap, a clearly quicker
lap (with the real number) and steady laps. A slower lap is debriefed by the turn that cost the time
(StateManager._race_lap_loss_event)."""
from ..calls import COLOUR, NORMAL, Situation
from ..lines.pace import GAIN_TENTHS
from ..words import clamp

TOPIC = "pace"
GAIN_MIN, GAIN_MAX = 0.2, 1.0     # s quicker than the lap before that is worth a call (more is a recovery lap)
BEST_EVERY_LAPS = 3
STEADY_SPREAD = 0.25              # s between the quickest and slowest of three laps in a row
STEADY_EVERY_LAPS = 8

SITUATIONS = [
    Situation("fastest_lap", "Fastest lap", "패스티스트 랩", "레이스 3랩 이후 우리가 레이스 최고 랩을 기록했을 때",
              NORMAL, ("pace_fastest_lap",), ttl=12.0, badge="FASTEST LAP"),
    Situation("fastest_lap_lost", "Fastest lap lost", "패스티스트 랩 상실", "우리가 갖고 있던 최고 랩을 다른 차가 깼을 때",
              COLOUR, ("pace_fastest_lost",), ttl=12.0, badge="FASTEST LAP"),
    Situation("race_best", "Best lap of the race", "레이스 개인 베스트",
              "깨끗한 랩(SC·피트 제외)이 이번 레이스 본인 최고 기록일 때, 3랩에 한 번",
              COLOUR, ("pace_race_best",), ttl=10.0, badge="PACE"),
    Situation("pace_gain", "Quicker lap", "페이스 개선",
              "직전 랩보다 0.2~1.0초 빨랐을 때: 실제 차이를 말함(0.1초 단위)",
              COLOUR, ("pace_gain_3",), ttl=10.0, badge="PACE"),
    Situation("pace_steady", "Consistent laps", "일정한 페이스",
              "연속 3랩이 0.25초 이내일 때, 8랩에 한 번",
              COLOUR, ("pace_consistent",), ttl=10.0, badge="PACE"),
]


def _clean(h):
    f = h.get("flags") or {}
    return (h.get("time_ms") or 0) > 0 and not f.get("sc") and not f.get("pit")


def detect(s, p, mem, say):
    if s.group != "race" or not s.started or s.finished:
        return
    m = mem.setdefault("pace", {})

    holder = s.fastest[0] if s.fastest else None
    if "holder" in m and holder != m["holder"] and s.lap >= 3:
        if holder == s.player:
            m["fastest_said"] = s.lap
            say("fastest_lap", "pace_fastest_lap")
        elif m["holder"] == s.player:
            say("fastest_lap_lost", "pace_fastest_lost")
    m["holder"] = holder

    if not s.laps:
        return
    last = s.laps[-1]
    seen, m["lap"] = m.get("lap"), last.get("lap")
    if seen is None or seen == last.get("lap") or not s.racing or s.laps_left == 1:
        return                          # nothing new (the first sight of the lap list is only a baseline);
                                        # on the last lap only the last-lap call
    laps = [h for h in s.laps if _clean(h)]
    if len(laps) < 2 or laps[-1] is not last or m.get("fastest_said") == s.lap:
        return
    t = [h["time_ms"] / 1000.0 for h in laps]
    in_a_row = laps[-2].get("lap") == last.get("lap") - 1
    details = [f"Lap {last.get('lap')}: {t[-1]:.3f}s"]
    if len(laps) >= 3 and t[-1] < min(t[:-1]) - 0.05 and s.lap - m.get("best_said", -99) >= BEST_EVERY_LAPS:
        m["best_said"] = s.lap
        say("race_best", "pace_race_best", details=details)
    elif in_a_row and GAIN_MIN <= t[-2] - t[-1] <= GAIN_MAX:
        n = clamp(int(round((t[-2] - t[-1]) * 10)), GAIN_TENTHS.start, GAIN_TENTHS.stop - 1)
        say("pace_gain", f"pace_gain_{n}", details=details + [f"{t[-1] - t[-2]:+.3f}s vs the lap before"])
    elif (len(laps) >= 3 and laps[-3].get("lap") == last.get("lap") - 2 and max(t[-3:]) - min(t[-3:]) <= STEADY_SPREAD
          and s.lap - m.get("steady_said", -99) >= STEADY_EVERY_LAPS):
        m["steady_said"] = s.lap
        say("pace_steady", "pace_consistent", details=details)
