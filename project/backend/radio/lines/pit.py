"""Pit stops in the race: the pit window, box calls, where you rejoin, the pit lane, the out lap and rivals'
stops. Urgent calls say the key word twice, as on real team radio."""
from ..words import GRID, int_words

FOLDER = "pit"
TITLE = "피트 전략·피트스톱"

LINES = {
    "pit_window_next": ("The pit window opens next lap. We are ready for you.",
                        "다음 랩에 피트 윈도우가 열립니다. 준비됐습니다."),
    "pit_window_open": ("We are in the pit window now. Box when the tyres start to go.",
                        "지금 피트 윈도우입니다. 타이어가 떨어지기 시작하면 들어오세요."),
    "pit_window_last": ("This is the last lap of the pit window. Box this lap, box this lap.",
                        "피트 윈도우 마지막 랩입니다. 이번 랩에 피트인하세요."),
    "pit_window_missed": ("We have missed the pit window. We still need to stop, box when you can.",
                          "피트 윈도우를 놓쳤습니다. 아직 스톱이 필요하니 가능할 때 들어오세요."),
    "pit_must_stop": ("We have not made our pit stop yet. Box this lap or the next.",
                      "아직 피트스톱을 하지 않았습니다. 이번 랩이나 다음 랩에 들어오세요."),
    "pit_wear_close": ("The tyres are getting close to the limit. Stand by for the pit call.",
                       "타이어가 한계에 가까워지고 있습니다. 피트 콜을 기다리세요."),
    "pit_box_v1": ("Box, box. Box this lap, the tyres are finished.",
                   "박스, 박스. 이번 랩에 피트인하세요. 타이어가 다 됐습니다."),
    "pit_box_v2": ("Box this lap, box this lap. The crew is ready for you.",
                   "이번 랩에 피트인하세요. 크루가 준비됐습니다."),
    "pit_tyres_to_flag": ("The tyres are past their best, but we stay out to the flag. Look after them.",
                          "타이어가 한계를 넘었지만 체커까지 그대로 갑니다. 잘 아껴 주세요."),
    "pit_entry": ("You are in the pit lane. Limiter on, hit your marks.",
                  "피트 레인입니다. 리미터를 켜고 정지 위치를 정확히 맞추세요."),
    "pit_exit_soft": ("Good stop. Fresh softs on. They come in quickly, use the grip.",
                      "좋은 피트스톱입니다. 새 소프트입니다. 금방 올라오니 그립을 쓰세요."),
    "pit_exit_medium": ("Good stop. Fresh mediums on. Build the temperature gently on the out lap.",
                        "좋은 피트스톱입니다. 새 미디엄입니다. 아웃랩에서 온도를 천천히 올리세요."),
    "pit_exit_hard": ("Good stop. Hards on. They need a lap or two to wake up, be patient.",
                      "좋은 피트스톱입니다. 하드입니다. 한두 랩은 걸리니 기다려 주세요."),
    "pit_exit_inter": ("Good stop. Intermediates on. Find the grip and stay off the white lines.",
                       "좋은 피트스톱입니다. 인터미디어트입니다. 그립을 찾고 흰 선은 피하세요."),
    "pit_exit_wet": ("Good stop. Full wets on. Take it steady on the out lap.",
                     "좋은 피트스톱입니다. 풀 웨트입니다. 아웃랩은 차분하게 가세요."),
    "pit_rival_behind": ("The car behind is in the pits. Push now, we have to cover the undercut.",
                         "뒤차가 피트인했습니다. 지금 밀어붙여 언더컷을 막아야 합니다."),
}
for _n in range(1, GRID + 1):
    LINES[f"pit_rejoin_{_n}"] = (("You will rejoin in the lead. Keep it tidy." if _n == 1 else
                                  f"You will rejoin in position {int_words(_n)}. Keep it tidy."),
                                 f"피트인하면 {_n}위로 복귀합니다. 깔끔하게 들어오세요.")
