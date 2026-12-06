"""Race start: the formation lap and, once lap one is done, how the start went."""
from ..words import int_words

FOLDER = "start"
TITLE = "레이스 출발"

LINES = {
    "formation_lap": ("This is the formation lap. Get the tyres and the brakes up to temperature.",
                      "포메이션 랩입니다. 타이어와 브레이크 온도를 올리세요."),
    "start_held": ("Good clean start. You held your position.",
                   "깔끔한 출발입니다. 순위를 지켰습니다."),
    "start_lead": ("Great start, you lead the race. Build a gap and break the overtake range.",
                   "훌륭한 출발입니다. 선두입니다. 갭을 벌려 오버테이크 범위에서 벗어나세요."),
}
for _k in range(1, 11):
    _places = "one place" if _k == 1 else f"{int_words(_k)} places"
    LINES[f"start_gained_{_k}"] = (f"Good start. You made up {_places} on the opening lap.",
                                   f"좋은 출발입니다. 첫 랩에 {_k}계단 올라섰습니다.")
    LINES[f"start_lost_{_k}"] = (f"We lost {_places} on the opening lap. Stay calm, there is a long way to go.",
                                 f"첫 랩에 {_k}계단 밀렸습니다. 침착하세요. 아직 갈 길이 멉니다.")
