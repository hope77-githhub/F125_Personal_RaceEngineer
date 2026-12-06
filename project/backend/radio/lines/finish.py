"""The end of the race: the result at the chequered flag, the slow-down lap, a retirement."""
from ..words import GRID, int_words

FOLDER = "finish"
TITLE = "레이스 종료"

LINES = {
    "finish_gained": ("You made up places from the grid today. Good racing.",
                      "오늘 그리드보다 순위를 끌어올렸습니다. 좋은 레이스였습니다."),
    "finish_fastest_lap": ("And you have the fastest lap of the race.",
                           "그리고 패스티스트 랩도 가져왔습니다."),
    "finish_cooldown": ("Slow down lap now. Pick up some rubber and bring the car home.",
                        "쿨다운 랩입니다. 고무를 묻히면서 차를 데려오세요."),
    "finish_dnf": ("That is the end of our race. Sorry about that, we will come back.",
                   "레이스는 여기까지입니다. 아쉽습니다. 다음에 다시 합시다."),
}
for _n in range(1, GRID + 1):
    if _n == 1:
        _en, _ko = ("Chequered flag! Position one, that is the victory! Brilliant drive, absolutely brilliant.",
                    "체커 플래그! 우승입니다! 정말 훌륭한 주행이었습니다.")
    elif _n <= 3:
        _en, _ko = (f"Chequered flag. Position {int_words(_n)}, that is a podium! Great drive, well done.",
                    f"체커 플래그. {_n}위, 포디움입니다! 훌륭한 주행이었습니다.")
    elif _n <= 10:
        _en, _ko = (f"Chequered flag. Position {int_words(_n)}, good points today. Well done.",
                    f"체커 플래그. {_n}위, 포인트를 가져왔습니다. 잘했습니다.")
    else:
        _en, _ko = (f"Chequered flag. Position {int_words(_n)} at the end. We will come back stronger.",
                    f"체커 플래그. {_n}위로 마쳤습니다. 다음에 더 강하게 돌아옵시다.")
    LINES[f"finish_p{_n}"] = (_en, _ko)
