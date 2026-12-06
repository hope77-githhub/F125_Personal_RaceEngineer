"""Gaps in the race, once a lap on the straight after the line: the car ahead, the car behind, whether the gap
is closing, what to do when one of them is within a second, and what tyres a nearby rival is on.
Under pre-2026 rules (snapshot.drs) the car within a second has DRS instead of overtake mode."""
from ..calls import COLOUR, NORMAL, Situation
from ..lines.gaps import BEHIND_MAX, TREND_TENTHS
from ..words import clamp, value_key

TOPIC = "gaps"
WINDOW_M = (150.0, 700.0)    # lap distance where the gap call is made
BATTLE_S = 1.0               # overtake-mode range: within this, the gap is called every lap
AHEAD_MAX = 9.9              # s: a bigger gap ahead is not called (lapped or unrelated cars)
GAP_MIN = 0.2                # s: the smallest gap there is a sentence for (closer than that is side by side)
EVERY_LAPS = 2               # outside a fight: a gap call every second lap
CLEAR_EVERY_LAPS = 6         # "clear behind" / "free air" at most this often
TYRES_NEAR_S = 3.0           # a rival's tyres are worth a word when he is this close
TYRE_AGE_GAP = 5             # laps older / fresher than ours that is worth a word
SECTOR_MIN = 0.05            # s: a sector difference to the car ahead smaller than this is not called
SECTOR_EVERY_LAPS = 4        # the same sector note about the same car at most this often
SECTOR_PAUSE_LAPS = 2        # ... and any sector note at most this often
ATTACK_TIPS = {False: ("attack_v1", "attack_v2", "attack_v3"), True: ("attack_drs", "attack_v2", "attack_v3")}
DEFEND_TIPS = {False: ("defend_v1", "defend_v2", "defend_v3"), True: ("defend_drs", "defend_v2", "defend_v3")}

SITUATIONS = [
    Situation("gap_attack", "Car ahead in range", "앞차 사정권 (공격)",
              "앞차가 1초 이내일 때 매 랩, 출발선 뒤 150~700 m: 갭(2026 규정이면 오버테이크 모드, 그 전 규정이면 DRS 안내 포함), "
              "두 랩에 한 번은 공격 조언(3가지 중 번갈아). 그 차의 타이어를 아직 말하지 않았으면 조언 대신 타이어 정보, "
              "그다음은 섹터 비교(직전에 둘 다 마친 랩 기준: 가장 많이 따라잡는 섹터 '거기가 기회', 따라잡는 곳이 없으면 가장 많이 잃는 "
              "섹터, 세 섹터 모두 빠르면 '모든 섹터에서 빠르다'. 0.05초 이상 차이 날 때만, 같은 내용은 4랩에 한 번)",
              NORMAL, ("gap_ahead_0_7", "attack"), badge="ATTACK"),
    Situation("gap_defend", "Car behind in range", "뒤차 사정권 (방어)",
              "뒤차가 1초 이내일 때 매 랩 같은 구간: 뒤차 갭 + 방어 조언(3가지 중 번갈아, 처음 한 번은 그 차의 타이어 정보). "
              "앞뒤 모두 1초 이내면 랩마다 번갈아",
              NORMAL, ("gap_behind_0_6", "defend"), badge="DEFEND"),
    Situation("gap_ahead", "Gap ahead", "앞차 갭",
              "배틀이 아닐 때 두 랩에 한 번 같은 구간: 앞차 갭(9.9초 이내) + 지난 랩보다 몇 초 줄었는지/늘었는지(0.1초 이상일 때). "
              "3초 이내인 차의 타이어(컴파운드가 다르면 컴파운드, 같으면 5랩 이상 오래됐는지/새것인지)를 아직 말하지 않았으면 "
              "추세 대신 그것을 말함(그 차의 스틴트마다 1회). 3초 이내면 섹터 비교도 같은 자리에 들어감(4랩에 한 번)",
              NORMAL, ("gap_ahead_2_4", "gap_down_3"), badge="GAP"),
    Situation("gap_behind", "Gap behind", "뒤차 갭",
              "배틀이 아닐 때 두 랩에 한 번, 뒤차가 앞차보다 가까우면(4초 이내): 뒤차 갭 + 지난 랩보다 몇 초 줄었는지/늘었는지",
              NORMAL, ("gap_behind_1_8", "gap_down_2"), badge="GAP"),
    Situation("gap_clear", "Clear track", "앞뒤 여유",
              "앞 10초·뒤 4초 안에 차가 없을 때 6랩에 한 번",
              COLOUR, ("gap_clear_behind",), badge="GAP"),
]


def _trend_key(change):
    """change: seconds the gap shrank since the last lap (+) or grew (-). Only a change there is a sentence
    for is said: a bigger jump (a stop, an incident) is left out rather than rounded down to the largest one."""
    if change is None:
        return None
    n = int(round(abs(change) * 10))
    if n not in TREND_TENTHS:
        return None
    return f"gap_down_{n}" if change > 0 else f"gap_up_{n}"


def _rival_tyres(s, m, who, gap):
    """Line about the tyres of the car ahead / behind, once per rival and stint; None when there is nothing
    worth saying (same compound, similar age) or he is not close."""
    idx = s.ahead if who == "ahead" else s.behind
    car = s.cars.get(idx) if idx is not None else None
    if not car or not car.get("compound") or gap is None or gap > TYRES_NEAR_S:
        return None
    told, stint = m.setdefault("tyres_told", {}), (idx, car["pit_stops"])
    if told.get(who) == stint:
        return None
    older = car.get("tyre_age", 0) - s.tyre_age
    key = (f"{who}_on_{car['compound']}" if car["compound"] != s.compound else
           f"{who}_tyres_older" if older >= TYRE_AGE_GAP else
           f"{who}_tyres_fresher" if older <= -TYRE_AGE_GAP else None)
    if key:
        told[who] = stint
    return key


def _sector_note(s, m, gap):
    """Where we are quicker or slower than the car ahead, from the last lap both finished (snapshot.sector_deltas):
    the sector we gain the most in, else the one we lose the most in. None when he is not close, the data is not
    there, nothing stands out, or it was said recently."""
    if s.sector_deltas is None or gap is None or gap > TYRES_NEAR_S or s.ahead is None:
        return None
    told = m.get("sector_told")          # (car, line, lap)
    if told and s.lap - told[2] < SECTOR_PAUSE_LAPS:
        return None
    d = s.sector_deltas()
    if not d or len(d) != 3:
        return None
    best, worst = min(range(3), key=lambda i: d[i]), max(range(3), key=lambda i: d[i])
    key = ("qa_sector_faster" if all(x <= -SECTOR_MIN for x in d) else
           f"sector_best_{best + 1}" if d[best] <= -SECTOR_MIN else
           f"sector_weak_{worst + 1}" if d[worst] >= SECTOR_MIN else None)
    if not key or (told and told[:2] == (s.ahead, key) and s.lap - told[2] < SECTOR_EVERY_LAPS):
        return None
    m["sector_told"] = (s.ahead, key, s.lap)
    return key


def _tip(m, kind, options):
    n = m[kind] = m.get(kind, 0) + 1
    return options[(n - 1) % len(options)]


def detect(s, p, mem, say):
    m = mem.setdefault("gaps", {})
    if not s.racing or s.lap < 2 or s.laps_left == 1:      # the last lap has its own call (progress.py)
        return
    if not WINDOW_M[0] <= s.lap_dist <= WINDOW_M[1] or m.get("lap") == s.lap:
        return
    m["lap"] = s.lap
    # gaps as they are said: to a tenth, and only inside the range that has sentences (0.2 s .. the maximum)
    ahead = round(s.gap_ahead, 1) if s.gap_ahead and GAP_MIN <= round(s.gap_ahead, 1) <= AHEAD_MAX else None
    behind = round(s.gap_behind, 1) if s.gap_behind and GAP_MIN <= round(s.gap_behind, 1) <= BEHIND_MAX else None

    # change against the same rival at this point one lap ago
    last = m.get("seen") or {}

    def change(kind, gap, rival):
        old = last.get(kind)
        return old[1] - gap if gap is not None and old and old[0] == s.lap - 1 and old[2] == rival else None
    ahead_change, behind_change = change("ahead", ahead, s.ahead), change("behind", behind, s.behind)
    m["seen"] = {"ahead": (s.lap, ahead, s.ahead) if ahead is not None else None,
                 "behind": (s.lap, behind, s.behind) if behind is not None else None}

    ahead_key = f"gap_ahead_{value_key(clamp(ahead, 0.2, AHEAD_MAX))}" if ahead is not None else None
    if s.drs and ahead is not None and ahead < BATTLE_S:
        ahead_key = f"gap_ahead_drs_{value_key(clamp(ahead, 0.2, 0.9))}"
    behind_key = f"gap_behind_{value_key(clamp(behind, 0.2, BEHIND_MAX))}" if behind is not None else None
    # closer than the smallest gap sentence: still a fight, called with the tip and no number
    ahead_touching = bool(s.gap_ahead) and round(s.gap_ahead, 1) < GAP_MIN
    behind_touching = bool(s.gap_behind) and round(s.gap_behind, 1) < GAP_MIN
    attack = (ahead is not None and ahead < BATTLE_S) or ahead_touching
    threat = (behind is not None and behind < BATTLE_S) or behind_touching
    details = ([f"Ahead {ahead:.1f}s"] if ahead is not None else []) + ([f"Behind {behind:.1f}s"] if behind is not None else [])

    if attack and (not threat or s.lap % 2 == 0):
        second = _rival_tyres(s, m, "ahead", ahead) or _sector_note(s, m, ahead if ahead is not None else GAP_MIN) or (
            _tip(m, "attack_n", ATTACK_TIPS[s.drs]) if s.lap % 2 == 0 or threat or ahead_touching else None)
        say("gap_attack", ahead_key, second, details=details)
        m["spoke"] = s.lap
    elif threat:
        say("gap_defend", behind_key, _rival_tyres(s, m, "behind", behind) or _tip(m, "defend_n", DEFEND_TIPS[s.drs]),
            details=details)
        m["spoke"] = s.lap
    elif s.lap - m.get("spoke", -EVERY_LAPS) >= EVERY_LAPS:
        if behind is not None and (ahead is None or behind < ahead):
            say("gap_behind", behind_key, _rival_tyres(s, m, "behind", behind) or _trend_key(behind_change),
                details=details)
            m["spoke"] = s.lap
        elif ahead is not None:
            say("gap_ahead", ahead_key,
                _rival_tyres(s, m, "ahead", ahead) or _sector_note(s, m, ahead) or _trend_key(ahead_change), details=details)
            m["spoke"] = s.lap
        elif s.lap - m.get("clear", -CLEAR_EVERY_LAPS) >= CLEAR_EVERY_LAPS:
            m["clear"] = m["spoke"] = s.lap
            say("gap_clear", "gap_clear_behind" if s.position == 1 else "gap_free_air")
