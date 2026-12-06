"""The end of the race: the result at the chequered flag, the slow-down lap, a retirement."""
from ..calls import CRITICAL, IMPORTANT, NORMAL, Situation
from ..words import GRID

TOPIC = "finish"
COOLDOWN_AFTER_S = 14.0       # the slow-down lap line follows the result
GAINED_PLACES = 3             # places made up from the grid that earn a mention

SITUATIONS = [
    Situation("finish", "Chequered flag", "체커 플래그",
              "레이스를 완주하는 순간: 순위별 문장(우승 / 포디움 / 포인트 / 그 밖) + 패스티스트 랩을 가졌으면 그 안내, "
              "아니고 그리드보다 3계단 이상 올랐으면 그 안내",
              CRITICAL, ("finish_p3", "finish_gained"), ttl=20.0, badge="FINISH"),
    Situation("cooldown", "Slow-down lap", "쿨다운 랩", "체커 무전 14초 뒤 1회",
              NORMAL, ("finish_cooldown",), ttl=20.0, badge="FINISH"),
    Situation("retired", "Retirement", "리타이어", "레이스 중 내 차가 리타이어 / DNF 처리될 때",
              IMPORTANT, ("finish_dnf",), ttl=20.0, badge="FINISH"),
]


def detect(s, p, mem, say):
    if s.group != "race":
        return
    m = mem.setdefault("finish", {})
    if not m.get("done") and p.result_status == 2:
        if s.result_status == 3 and 1 <= s.position <= GRID:       # a sentence for every place of a 22-car grid
            m["done"], m["cooldown_at"] = True, s.t + COOLDOWN_AFTER_S
            extra = ("finish_fastest_lap" if s.fastest and s.fastest[0] == s.player else
                     "finish_gained" if s.position > 1 and s.grid - s.position >= GAINED_PLACES else None)
            say("finish", f"finish_p{s.position}", extra,
                details=[f"Finished P{s.position}" + (f" from P{s.grid} on the grid" if s.grid else "")])
        elif s.result_status in (4, 7):
            m["done"] = True
            say("retired", "finish_dnf")
    if m.get("cooldown_at") and s.t >= m["cooldown_at"]:
        m["cooldown_at"] = None
        say("cooldown", "finish_cooldown")
