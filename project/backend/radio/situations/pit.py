"""Pit stops in the race: box calls from tyre wear (once per stint), the game's pit window, where a stop would
put us, the pit lane, the out lap and the stop of the car behind."""
from ..calls import CRITICAL, IMPORTANT, NORMAL, URGENT, Situation
from ..snapshot import SLICKS
from ..words import GRID
from .start import pos_key

TOPIC = "pit"
WEAR_CLOSE, WEAR_LIMIT = 38.0, 45.0    # % on the worst tyre: "stand by" / "box this lap" (engineer_brain.TYRE_WEAR_LIMIT)
NO_STOP_LAPS = 3                       # with this few laps left the tyres stay on
BOX_REPEATS = 3                        # laps in a row the box call is repeated when the driver stays out
BOX_REPEAT_FROM = 0.6                  # ... in the last part of the lap (share of the track length)
WINDOW_M = (200.0, 1500.0)             # lap distance where the pit window calls are made
UNDERCUT_S = 4.0                       # the car behind pitting from within this gap is an undercut threat

SITUATIONS = [
    Situation("pit_wear_close", "Tyres near the limit", "타이어 한계 임박",
              "가장 많이 닳은 타이어가 38% 이상일 때 스틴트당 1회(남은 랩이 3랩 이하면 생략)",
              NORMAL, ("pit_wear_close",), ttl=12.0, badge="PIT WINDOW"),
    Situation("box_now", "Box this lap", "피트인 콜",
              "가장 많이 닳은 타이어가 45% 이상일 때 스틴트마다(피트 후 다시 닳으면 또 나옴). 들어오지 않으면 "
              "다음 랩 후반(트랙 60% 지점 이후)에 반복, 최대 3랩. 게임이 복귀 예상 순위를 주면 덧붙임",
              CRITICAL, ("pit_box", "pit_rejoin_8"), ttl=12.0, badge="BOX THIS LAP"),
    Situation("pit_stay_out", "Stay out to the flag", "체커까지 스테이 아웃",
              "45% 이상 닳았지만 남은 랩이 3랩 이하일 때 스틴트당 1회",
              IMPORTANT, ("pit_tyres_to_flag",), ttl=12.0, badge="STAY OUT"),
    Situation("pit_window_next", "Pit window next lap", "피트 윈도우 예고",
              "게임의 이상적 피트 랩 한 랩 전, 랩 초반 200~1500 m에서 1회",
              NORMAL, ("pit_window_next",), ttl=15.0, badge="PIT WINDOW"),
    Situation("pit_window_open", "Pit window open", "피트 윈도우 진입",
              "게임의 이상적 피트 랩에 들어섰을 때 1회 + 지금 피트인하면 복귀하는 순위",
              IMPORTANT, ("pit_window_open", "pit_rejoin_8"), ttl=15.0, badge="PIT WINDOW"),
    Situation("pit_window_last", "Last lap of the pit window", "피트 윈도우 마지막 랩",
              "게임의 피트 윈도우 마지막 랩에 아직 피트인하지 않았을 때 1회",
              URGENT, ("pit_window_last",), ttl=15.0, badge="BOX THIS LAP"),
    Situation("pit_window_missed", "Pit window missed", "피트 윈도우 놓침",
              "마른 레이스에서 게임이 스톱을 계획했는데(피트 윈도우 있음) 한 번도 피트인하지 않은 채 윈도우 마지막 랩을 넘겼을 때 1회",
              IMPORTANT, ("pit_window_missed",), ttl=15.0, badge="PIT WINDOW"),
    Situation("pit_must_stop", "Stop still to make", "미이행 피트스톱 경고",
              "위와 같은 조건에서 남은 랩이 3랩이 됐는데도 피트인하지 않았을 때 1회. 이때는 '체커까지 스테이 아웃'을 말하지 않음",
              CRITICAL, ("pit_must_stop",), ttl=15.0, badge="BOX THIS LAP"),
    Situation("pit_entry", "Pit lane", "피트 레인 진입",
              "레이스 중 피트 레인에 들어설 때. 이행할 타임 페널티가 있으면 '이번 스톱에서 페널티 이행'을 덧붙임",
              URGENT, ("pit_entry",), ttl=6.0, badge="PIT LANE"),
    Situation("pit_exit", "Out lap", "피트 아웃",
              "피트스톱을 마치고 트랙에 복귀할 때: 장착한 컴파운드별 아웃랩 조언 + 현재 순위",
              URGENT, ("pit_exit_medium", "pos_now_9"), ttl=12.0, badge="OUT LAP"),
    Situation("rival_pit_behind", "Car behind pitted", "뒤차 피트인 (언더컷 경계)",
              "4초 이내에 있던 뒤차가 피트 레인에 들어갔을 때 그 차의 스톱마다 1회",
              NORMAL, ("pit_rival_behind",), ttl=10.0, badge="UNDERCUT"),
]


def _rejoin(s):
    return f"pit_rejoin_{s.pit_rejoin}" if 1 <= s.pit_rejoin <= GRID else None


def detect(s, p, mem, say):
    if s.group != "race":
        return
    m = mem.setdefault("pit", {})

    # ---- pit lane: in and out
    if p.pit_status == 0 and s.pit_status != 0 and s.started and not s.finished:
        m["entry"] = {"stops": s.pit_stops, "age": s.tyre_age, "lap": s.lap}
        say("pit_entry", "pit_entry", "pen_serve_stop" if s.penalties_s > 0 else None,
            details=[f"{s.penalties_s}s of time penalties to serve"] if s.penalties_s > 0 else None)
    if p.pit_status != 0 and s.pit_status == 0 and m.get("entry") and not s.finished:
        entry = m.pop("entry")
        m["last_stop_lap"] = s.lap
        if s.pit_stops > entry["stops"] or s.tyre_age < entry["age"]:      # tyres were changed (not a drive-through)
            say("pit_exit", f"pit_exit_{s.compound}", pos_key(s.position) if s.position > 0 else None,
                details=[f"Stop {s.pit_stops}, {s.compound} tyres"])

    if not s.started or s.finished or s.in_pit:
        return
    stint, left = s.pit_stops, s.laps_left
    stops_possible = left is None or left > NO_STOP_LAPS

    # ---- the stop the game planned has not been made (dry race, never pitted)
    owed = s.pit_ideal > 0 and s.pit_stops == 0 and s.compound in SLICKS and s.weather < 3 and left is not None
    if owed and left == NO_STOP_LAPS and not m.get("must_stop"):
        m["must_stop"] = True
        say("pit_must_stop", "pit_must_stop", details=[f"No stop yet, {left} laps left"])
    elif (owed and stops_possible and s.pit_latest > 0 and s.lap == s.pit_latest + 1 and not m.get("missed")
          and WINDOW_M[0] <= s.lap_dist <= WINDOW_M[1]):
        m["missed"] = True
        say("pit_window_missed", "pit_window_missed", details=[f"Pit window was laps {s.pit_ideal}-{s.pit_latest}"])

    # ---- box calls from tyre wear, per stint
    if s.max_wear >= WEAR_LIMIT:
        details = [f"Worst tyre {s.max_wear:.0f}% worn, stint {stint + 1}"]
        if not stops_possible:
            if m.get("to_flag") != stint and left >= 2 and not owed:    # nothing to say about tyres on the last lap
                m["to_flag"] = stint
                say("pit_stay_out", "pit_tyres_to_flag", details=details)
        else:
            box = m.get("box")           # (stint, lap of the last call, calls so far)
            first = not box or box[0] != stint
            again = (not first and box[1] != s.lap and box[2] < BOX_REPEATS and s.track_len > 0
                     and s.lap_dist >= BOX_REPEAT_FROM * s.track_len)
            if first or again:
                m["box"] = (stint, s.lap, 1 if first else box[2] + 1)
                say("box_now", "pit_box", _rejoin(s), details=details)
    elif s.max_wear >= WEAR_CLOSE and stops_possible and m.get("close") != stint:
        m["close"] = stint
        say("pit_wear_close", "pit_wear_close", details=[f"Worst tyre {s.max_wear:.0f}% worn"])

    # ---- the game's pit window for the stop still to make
    ideal, latest = s.pit_ideal, s.pit_latest
    if (ideal > 0 and stops_possible and s.sc == 0 and s.tyre_age >= 3 and ideal > m.get("last_stop_lap", 0) + 1
            and WINDOW_M[0] <= s.lap_dist <= WINDOW_M[1]):
        said = m.setdefault("window", set())
        if s.lap == ideal - 1 and (ideal, "next") not in said:
            said.add((ideal, "next"))
            say("pit_window_next", "pit_window_next", details=[f"Ideal pit lap {ideal}"])
        elif s.lap == ideal and (ideal, "open") not in said:
            said.add((ideal, "open"))
            say("pit_window_open", "pit_window_open", _rejoin(s),
                details=[f"Pit window laps {ideal}-{latest or ideal}"])
        elif latest > ideal and s.lap == latest and (ideal, "last") not in said:
            said.add((ideal, "last"))
            say("pit_window_last", "pit_window_last", details=[f"Pit window laps {ideal}-{latest}"])

    # ---- the car behind stops: undercut threat
    b = p.behind
    if (b is not None and s.sc == 0 and b in s.cars and b in p.cars and p.cars[b]["pit_status"] == 0
            and s.cars[b]["pit_status"] != 0 and (p.gap_behind or 99.0) <= UNDERCUT_S):
        key = (b, s.cars[b]["pit_stops"])
        if m.get("undercut") != key:
            m["undercut"] = key
            say("rival_pit_behind", "pit_rival_behind")
