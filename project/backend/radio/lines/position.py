"""Race position: where you are now, places won and lost on track, places handed over by a rival's stop or
retirement. `*_v1 .. _vN` are variants of one call; the director rotates through them.
The position sentence ends right after the number ("Position seven."): with a word after it ("seven now")
the voice runs the two together."""
from ..words import GRID, int_words

FOLDER = "position"
TITLE = "순위 변동"

LINES = {
    "pos_gain_v1": ("Good move, that is the place.", "좋은 추월입니다. 순위를 가져왔습니다."),
    "pos_gain_v2": ("Great overtake. Keep the momentum.", "멋진 추월입니다. 이 기세를 이어 가세요."),
    "pos_gain_v3": ("Nicely done. Now pull away from him.", "잘했습니다. 이제 갭을 벌리세요."),
    "pos_lost_v1": ("He is through. Stay with him and get it back.", "추월당했습니다. 붙어서 다시 가져오세요."),
    "pos_lost_v2": ("Lost the place. Head down, stay in his overtake range.", "순위를 내줬습니다. 집중해서 오버테이크 범위 안에 머무르세요."),
    "pos_lost_v3": ("Okay, he got by. Keep it clean, the race is long.", "추월당했습니다. 깔끔하게 가세요. 레이스는 깁니다."),
    "pos_lead_taken": ("You have the lead! Clear track ahead, control the pace from the front.",
                       "선두로 올라섰습니다! 앞이 비었습니다. 선두에서 페이스를 조절하세요."),
    "pos_gain_rival_pit": ("The car ahead is in the pits. You have clear air, use it.",
                           "앞차가 피트인했습니다. 앞이 비었으니 페이스를 올리세요."),
    "pos_gain_rival_out": ("The car ahead is out of the race. That is a free place.",
                           "앞차가 리타이어했습니다. 순위가 하나 올랐습니다."),
}
_AS_PLACE = {20: "twentieth", 21: "twenty first"}     # the voice slurs "Position twenty." and "twenty one."
for _n in range(1, GRID + 1):
    LINES[f"pos_now_{_n}"] = (("You are leading the race." if _n == 1 else
                               f"You are in {_AS_PLACE[_n]} place. Keep it going." if _n in _AS_PLACE else
                               f"Position {int_words(_n)}. Keep it going."),
                              ("현재 1위, 선두입니다." if _n == 1 else f"현재 {_n}위입니다."))
