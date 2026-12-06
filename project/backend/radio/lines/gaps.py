"""Gaps in the race: the car behind (the car ahead is in phrases.py), whether a gap is closing or opening, and
what to do in a fight. 2026 rules: overtake mode within one second, no DRS.
The trend follows the gap sentence ("Gap to car ahead is 1.3 seconds. That is zero point three seconds less than
last lap."), so one pair of lines serves the car ahead and the car behind."""
from ..words import decimal_words, secs_words, value_key

FOLDER = "gaps"
TITLE = "갭·배틀"

BEHIND_MAX = 4.0          # s: beyond this the engineer says "clear behind" instead of a number
TREND_TENTHS = range(1, 16)   # 0.1 .. 1.5 s a lap. "seconds", not "tenths": the voice slurs "tenths a lap"

LINES = {
    "attack_v1": ("You are in range. Get a good exit and use the overtake mode.",
                  "사정권입니다. 탈출을 잘 살리고 오버테이크 모드를 쓰세요."),
    "attack_v2": ("Keep the pressure on. He will make a mistake.",
                  "계속 압박하세요. 앞차가 실수할 겁니다."),
    "attack_v3": ("Be patient and pick your moment. The move will come.",
                  "서두르지 말고 기회를 고르세요. 기회는 옵니다."),
    "defend_v1": ("He has overtake mode. Cover the inside into the big stops.",
                  "뒤차가 오버테이크 모드를 씁니다. 큰 브레이킹 구간에서 안쪽을 막으세요."),
    "defend_v2": ("The car behind is in range. Use your battery on the exits and keep it clean.",
                  "뒤차가 사정권입니다. 탈출에서 배터리를 쓰고 깔끔하게 가세요."),
    "defend_v3": ("Pressure from behind. No mistakes, hit every apex.",
                  "뒤에서 압박이 옵니다. 실수 없이 모든 에이펙스를 지키세요."),
    # pre-2026 rules: the car within a second has DRS, not overtake mode ("DRS" sits mid-sentence on purpose)
    "attack_drs": ("You are in range. Get a good exit and open the DRS early.",
                   "사정권입니다. 탈출을 잘 살리고 DRS를 일찍 여세요."),
    "defend_drs": ("He has DRS on you. Cover the inside into the big stops.",
                   "뒤차가 DRS를 씁니다. 큰 브레이킹 구간에서 안쪽을 막으세요."),
    "gap_clear_behind": ("Clear behind. No pressure, focus on your own pace.",
                         "뒤는 비었습니다. 압박이 없으니 본인 페이스에 집중하세요."),
    "gap_free_air": ("You are in free air. Manage the tyres and hit your marks.",
                     "앞뒤가 비었습니다. 타이어를 관리하며 리듬을 유지하세요."),
}
for _t in range(2, int(BEHIND_MAX * 10) + 1):          # 0.2 s .. BEHIND_MAX
    _g = round(_t / 10, 1)
    LINES[f"gap_behind_{value_key(_g)}"] = (f"The car behind is {decimal_words(_g)} seconds back.",
                                           f"뒤차와의 갭은 {_g:g}초입니다.")
for _t in range(2, 10):                                # 0.2 .. 0.9 s: within DRS range
    _g = round(_t / 10, 1)
    LINES[f"gap_ahead_drs_{value_key(_g)}"] = (f"Gap to car ahead is {decimal_words(_g)} seconds. You have DRS, use it.",
                                              f"앞차와의 갭은 {_g:g}초입니다. DRS를 쓸 수 있습니다.")
for _n in TREND_TENTHS:
    LINES[f"gap_down_{_n}"] = (f"That is {secs_words(_n)} less than last lap.",
                               f"지난 랩보다 {_n / 10:.1f}초 줄었습니다.")
    # "one second more" comes out slurred; "one point zero seconds" does not
    LINES[f"gap_up_{_n}"] = (f"That is {'one point zero seconds' if _n == 10 else secs_words(_n)} more than last lap.",
                             f"지난 랩보다 {_n / 10:.1f}초 늘었습니다.")
