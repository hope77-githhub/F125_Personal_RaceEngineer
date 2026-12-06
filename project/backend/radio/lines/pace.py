"""Lap pace in the race: a quicker lap (with the real number), a best lap, the fastest lap, steady laps and a
lap that was well off."""
from ..words import secs_words

FOLDER = "pace"
TITLE = "레이스 페이스"

GAIN_TENTHS = range(2, 11)      # 0.2 .. 1.0 s quicker than the lap before

LINES = {
    "pace_race_best": ("That is your best lap of the race. Good job.",
                       "이번 레이스 본인 베스트 랩입니다. 좋습니다."),
    "pace_fastest_lap": ("That is the fastest lap of the race. Great pace.",
                         "레이스 패스티스트 랩입니다. 페이스가 훌륭합니다."),
    "pace_fastest_lost": ("We have lost the fastest lap. There is time to take it back.",
                          "패스티스트 랩을 빼앗겼습니다. 되찾을 시간은 있습니다."),
    "pace_consistent": ("Very consistent laps. That is exactly what we need.",
                        "랩 타임이 아주 일정합니다. 바로 이게 필요합니다."),
    "pace_reset": ("That lap was well off the pace. Reset and hit your marks.",
                   "그 랩은 페이스가 많이 떨어졌습니다. 가다듬고 리듬을 되찾으세요."),
}
for _n in GAIN_TENTHS:
    LINES[f"pace_gain_{_n}"] = (f"Good lap. That was {secs_words(_n)} quicker than your last lap.",
                                f"좋은 랩입니다. 지난 랩보다 {_n / 10:.1f}초 빨랐습니다.")
