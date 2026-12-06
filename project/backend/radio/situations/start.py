"""Race start: the formation lap, and how the start went once lap one is done."""
from ..calls import IMPORTANT, Situation
from ..words import GRID

TOPIC = "start"
MAX_PLACES = 10          # places won / lost on lap one that have a sentence
SITUATIONS = [
    Situation("formation_lap", "Formation lap", "포메이션 랩", "레이스에서 포메이션 랩이 시작될 때 1회",
              IMPORTANT, ("formation_lap",), ttl=20.0, badge="START"),
    Situation("start_summary", "Race start", "출발 결과",
              "1랩을 마치고 2랩에 들어설 때 1회: 그리드보다 몇 계단 올랐는지/밀렸는지 + 현재 순위",
              IMPORTANT, ("start_gained_2", "pos_now_5"), ttl=14.0, badge="START"),
]


def pos_key(position):
    """The sentence for this exact position, or None when there is none (the lines cover P1 .. P22): a position
    is never rounded to the nearest one that has a sentence."""
    return f"pos_now_{position}" if 1 <= position <= GRID else None


def detect(s, p, mem, say):
    if s.group != "race":
        return
    m = mem.setdefault("start", {})
    if s.sc == 3 and not m.get("formation"):
        m["formation"] = True
        say("formation_lap", "formation_lap")
    if p.lap == 1 and s.lap == 2 and s.grid > 0 and s.position > 0 and not m.get("summary"):
        m["summary"] = True
        gained = s.grid - s.position
        details = [f"Grid P{s.grid}, P{s.position} after lap 1"]
        if s.position == 1:
            say("start_summary", "start_lead", details=details)
        elif abs(gained) > MAX_PLACES:         # no sentence for that many places: the position only
            say("start_summary", pos_key(s.position), details=details)
        elif gained > 0:
            say("start_summary", f"start_gained_{gained}", pos_key(s.position), details=details)
        elif gained < 0:
            say("start_summary", f"start_lost_{-gained}", pos_key(s.position), details=details)
        else:
            say("start_summary", "start_held", pos_key(s.position), details=details)
