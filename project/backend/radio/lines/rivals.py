"""The cars around us in the race: what tyres the car ahead and the car behind are on, backmarkers we are
about to lap, and time penalties our direct rivals carry."""
FOLDER = "rivals"
TITLE = "상대 차량 (타이어·백마커·페널티)"

COMPOUNDS = {"soft": ("the soft tyre", "소프트"), "medium": ("the medium tyre", "미디엄"), "hard": ("the hard tyre", "하드"),
             "inter": ("intermediates", "인터미디어트"), "wet": ("full wets", "풀 웨트")}

LINES = {
    "ahead_tyres_older": ("His tyres are older than yours. He will struggle before you do.",
                          "앞차 타이어가 더 오래됐습니다. 앞차가 먼저 힘들어질 겁니다."),
    "ahead_tyres_fresher": ("The car ahead has fresher tyres than you.",
                            "앞차 타이어가 더 새것입니다."),
    "behind_tyres_fresher": ("The car behind has fresher tyres. Expect him to attack.",
                             "뒤차 타이어가 더 새것입니다. 공격해 올 겁니다."),
    "behind_tyres_older": ("The car behind is on older tyres. He should drop away.",
                           "뒤차 타이어가 더 오래됐습니다. 곧 떨어질 겁니다."),
    "traffic_v1": ("There is traffic ahead, a backmarker. He has blue flags and will let you by.",
                   "앞에 백마커가 있습니다. 블루 플래그를 받았으니 비켜 줄 겁니다."),
    "traffic_v2": ("There is a backmarker ahead. Be patient, he will move over.",
                   "앞에 백마커입니다. 서두르지 마세요. 비켜 줄 겁니다."),
    "rival_pen_ahead_5": ("The car ahead has a five second penalty. Stay within five seconds of him.",
                          "앞차는 5초 페널티가 있습니다. 5초 이내만 유지하세요."),
    "rival_pen_ahead_10": ("The car ahead has a ten second penalty. Stay within ten seconds of him.",
                           "앞차는 10초 페널티가 있습니다. 10초 이내만 유지하세요."),
    "rival_pen_ahead": ("The car ahead has a time penalty. Stay close to him to the flag.",
                        "앞차는 타임 페널티가 있습니다. 체커까지 가까이 붙어 있으세요."),
    "rival_pen_behind": ("The car behind has a time penalty. No need to take risks defending.",
                         "뒤차는 타임 페널티가 있습니다. 무리해서 막을 필요 없습니다."),
}
# Against the car ahead, from the last lap both finished: the sector where we gain the most on him, or (when we
# gain nowhere) the one where we lose the most. "Faster in every sector" is qa_sector_faster.
for _n, _word in ((1, "one"), (2, "two"), (3, "three")):
    LINES[f"sector_best_{_n}"] = (f"You are quicker than him in sector {_word}. That is your chance.",
                                  f"섹터 {_n}에서 앞차보다 빠릅니다. 거기가 기회입니다.")
    LINES[f"sector_weak_{_n}"] = (f"You lose time to him in sector {_word}. Stay close through there.",
                                  f"섹터 {_n}에서 앞차에게 시간을 잃습니다. 그 구간에서 바짝 붙으세요.")

# Said only when his compound differs from ours. The tail keeps the compound away from the end of the sentence,
# where the voice slurs it ("the hard tyre." came out as "the hard toy").
for _c, (_en, _ko) in COMPOUNDS.items():
    LINES[f"ahead_on_{_c}"] = (f"The car ahead is on {_en}, a different compound to you.",
                               f"앞차는 {_ko} 타이어입니다. 우리와 다른 컴파운드입니다.")
    LINES[f"behind_on_{_c}"] = (f"The car behind is on {_en}, a different compound to you.",
                                f"뒤차는 {_ko} 타이어입니다. 우리와 다른 컴파운드입니다.")
