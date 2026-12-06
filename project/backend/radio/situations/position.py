"""Race position: places won and lost on track, and places a rival's stop or retirement hands over."""
from ..calls import IMPORTANT, Situation
from .start import pos_key

TOPIC = "position"
HOLD_S = 4.0         # a new position has to hold this long before it is called (side by side, it flips)
MIN_GAP_S = 15.0     # between two position calls
OUT = (4, 5, 6, 7)   # result status of a car that is no longer racing

SITUATIONS = [
    Situation("pos_gained", "Place gained", "추월 성공",
              "트랙에서 순위가 올라 4초 이상 유지됐을 때: 칭찬(3가지 중 번갈아) + 현재 순위",
              IMPORTANT, ("pos_gain", "pos_now_4"), ttl=10.0, badge="POSITION"),
    Situation("pos_lost", "Place lost", "추월당함",
              "트랙에서 순위가 내려가 4초 이상 유지됐을 때: 격려(3가지 중 번갈아) + 현재 순위",
              IMPORTANT, ("pos_lost", "pos_now_6"), ttl=10.0, badge="POSITION"),
    Situation("pos_lead", "Race lead", "선두 등극", "트랙에서 추월해 1위가 됐을 때",
              IMPORTANT, ("pos_lead_taken",), ttl=10.0, badge="P1"),
    Situation("pos_rival_pit", "Rival pitted", "앞차 피트인으로 순위 상승",
              "앞에 있던 차가 피트인해서 순위가 올랐을 때: 앞이 비었다는 안내 + 현재 순위",
              IMPORTANT, ("pos_gain_rival_pit", "pos_now_3"), ttl=10.0, badge="POSITION"),
    Situation("pos_rival_out", "Rival out", "앞차 리타이어로 순위 상승",
              "앞에 있던 차가 리타이어해서 순위가 올랐을 때 + 현재 순위",
              IMPORTANT, ("pos_gain_rival_out", "pos_now_3"), ttl=10.0, badge="POSITION"),
    Situation("pos_update", "Position", "순위 안내",
              "세이프티카 중 순위가 바뀌었을 때(피트·언랩): 현재 순위만",
              IMPORTANT, ("pos_now_7",), ttl=10.0, badge="POSITION"),
]


def _baseline(s):
    return {"pos": s.position, "stops": s.pit_stops,
            "order": {i: (c["position"], c["pit_stops"]) for i, c in s.cars.items()}}


def detect(s, p, mem, say):
    m = mem.setdefault("position", {})
    if s.group != "race" or not s.started or s.finished or s.position <= 0 or s.lap < 2:
        m.clear()                    # lap one belongs to the start summary
        return
    base = m.get("base")
    if base is None or s.in_pit or s.pit_stops != base["stops"]:
        # first sight, or our own stop: the order shuffles and the out-lap call says where we are
        m["base"] = _baseline(s)
        m.pop("pending", None)
        return
    if s.position == base["pos"]:
        m.pop("pending", None)
        return
    pending = m.get("pending")
    if not pending or pending[0] != s.position:
        m["pending"] = (s.position, s.t)
        return
    if s.t - pending[1] < HOLD_S or s.t - m.get("last", -MIN_GAP_S) < MIN_GAP_S:
        return

    was = base["pos"]
    here = pos_key(s.position)
    details = [f"P{was} -> P{s.position}"]
    if s.position < was:
        # cars that were ahead of us and are now behind
        passed = [i for i, c in s.cars.items() if i != s.player and i in base["order"]
                  and base["order"][i][0] < was and c["position"] > s.position]
        pitted = any(s.cars[i]["pit_status"] != 0 or s.cars[i]["pit_stops"] > base["order"][i][1] for i in passed)
        out = any(s.cars[i]["result_status"] in OUT for i in passed)
        if pitted:
            say("pos_rival_pit", "pos_gain_rival_pit", here, details=details)
        elif out:
            say("pos_rival_out", "pos_gain_rival_out", here, details=details)
        elif s.sc in (1, 2):
            say("pos_update", here, details=details)
        elif s.position == 1:
            say("pos_lead", "pos_lead_taken", details=details)
        else:
            say("pos_gained", "pos_gain", here, details=details)
    elif s.sc in (1, 2):
        say("pos_update", here, details=details)
    else:
        say("pos_lost", "pos_lost", here, details=details)
    m["last"] = s.t
    m["base"] = _baseline(s)
    m.pop("pending", None)
