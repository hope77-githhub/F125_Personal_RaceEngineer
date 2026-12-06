"""Qualifying: where we stand against the cut for the next part, after each lap."""
from ..calls import NORMAL, Situation

TOPIC = "qualifying"
FIRST_PARTS, SECOND_PARTS = (5, 10), (6, 11)    # session types: Q1 / sprint shootout 1, Q2 / sprint shootout 2
REPEAT_LAPS = 3                                 # still in the drop zone: say it again after this many laps

SITUATIONS = [
    Situation("quali_cut", "Qualifying cut", "퀄리파잉 컷",
              "Q1·Q2(스프린트 슛아웃 1·2 포함)에서 랩을 마칠 때마다 타임시트 순위를 컷과 비교: 탈락권이면 '탈락권', "
              "컷 라인과 그 바로 위면 '버블', 탈락권·버블에서 벗어나면 '통과할 것 같다'. 상태가 바뀔 때와, 탈락권이면 3랩마다",
              NORMAL, ("quali_drop_zone",), ttl=25.0, badge="QUALIFYING", sessions=("qualifying",)),
]


def cut_position(session_type, cars):
    """The last position that goes through: Q1 drops 5 of 20 cars (6 of 22), Q2 leaves the top ten."""
    if session_type in FIRST_PARTS:
        return cars - (5 if cars <= 20 else 6)
    if session_type in SECOND_PARTS:
        return 10
    return None


def detect(s, p, mem, say):
    if s.group != "qualifying" or s.timesheet is None or not s.laps:
        return
    cut = cut_position(s.session_type, s.active_cars or 20)
    if not cut:
        return
    m = mem.setdefault("qualifying", {})
    lap = s.laps[-1].get("lap")
    seen, m["lap"] = m.get("lap"), lap
    if seen is None or seen == lap:
        return
    rank, _gap = s.timesheet()
    if not rank:
        return
    zone = "out" if rank > cut else "bubble" if rank >= cut - 1 else "safe"
    before = m.get("zone")
    details = [f"Timesheet P{rank}, the top {cut} go through"]
    if zone == "out" and (before != "out" or lap - m.get("said_lap", -99) >= REPEAT_LAPS):
        m["said_lap"] = lap
        say("quali_cut", "quali_drop_zone", details=details)
    elif zone == "bubble" and before != "bubble":
        say("quali_cut", "quali_on_bubble", details=details)
    elif zone == "safe" and before in ("out", "bubble"):
        say("quali_cut", "quali_safe", details=details)
    m["zone"] = zone
