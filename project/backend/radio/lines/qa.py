"""Answers to the driver's questions ("Ask the engineer"). Logic: state_mgmt/engineer_brain.answer()."""
from ..words import ONES, int_words, tenths_words, value_key

FOLDER = "qa"
TITLE = "질문 답변"

FIXED = {
    "qa_say_again": ("Say again, I did not copy. Ask me about pace, tyres, the gap or the setup.",
                     "잘 못 들었습니다. 페이스, 타이어, 갭, 셋업에 대해 물어봐 주세요."),
    "qa_no_data": ("Give me one more lap of data and I will have an answer for you.",
                   "한 랩만 더 데이터를 주시면 답해 드리겠습니다."),
    "qa_not_race": ("That one is for the race. In this session, focus on your own laps.",
                    "그건 레이스에서 의미 있는 질문입니다. 이번 세션은 본인 랩에 집중하세요."),
    "qa_leading": ("You are leading the race. Keep this rhythm and manage the tyres to the flag.",
                   "레이스를 리드하고 있습니다. 이 리듬을 유지하며 타이어를 관리하세요."),
    "qa_no_car_ahead": ("There is no car ahead of you. You are leading.",
                        "앞차가 없습니다. 선두입니다."),
    "qa_win_unrealistic": ("Winning is not realistic from here. Focus on the car ahead, one place at a time.",
                           "현재로선 우승이 어렵습니다. 한 계단씩, 앞차에 집중하세요."),
    "qa_catch_never": ("At this rate we will not catch him before the flag. We need more pace.",
                       "지금 페이스로는 체커 전까지 따라잡기 어렵습니다. 페이스가 더 필요합니다."),
    "qa_sector_faster": ("You are faster than him in every sector.",
                         "모든 섹터에서 앞차보다 빠릅니다."),
    "qa_tip_overtake": ("Stay within one second at the detection point for overtake mode, and push on the exit of the last corner.",
                        "감지 지점에서 1초 이내를 유지해 오버테이크 모드를 쓰고, 마지막 코너 탈출에 집중하세요."),
    "qa_tip_drs": ("Stay within one second at the detection point for DRS, and push on the exit of the last corner.",
                   "감지 지점에서 1초 이내를 유지해 DRS를 쓰고, 마지막 코너 탈출에 집중하세요."),
    "qa_tip_older_tyres": ("He is on older tyres. Push now while he is struggling.",
                           "앞차 타이어가 더 오래됐습니다. 지금 밀어붙이세요."),
    "qa_lost_nothing": ("Last lap was your best lap. Keep doing exactly that.",
                        "지난 랩이 베스트 랩입니다. 그대로 유지하세요."),
    "qa_temps_ok": ("Tyre temperatures are in the window.",
                    "타이어 온도는 적정 범위입니다."),
    "qa_temps_fronts_hot": ("The fronts are running hot.", "앞타이어 온도가 높습니다."),
    "qa_temps_rears_hot": ("The rears are running hot.", "뒤타이어 온도가 높습니다."),
    "qa_temps_cold": ("The tyres are running cold.", "타이어가 차갑습니다."),
    "qa_tyres_to_end": ("The tyres will make it to the end. No stop needed.",
                        "타이어가 끝까지 버팁니다. 피트스톱이 필요 없습니다."),
    "qa_box_now": ("Box this lap, box this lap. The tyres are done.",
                   "이번 랩에 피트인하세요. 타이어가 다 됐습니다."),
}


def _numbered():
    """{key: (english, korean)} for every value-specific answer sentence."""
    out = {}
    for n in range(1, 31):
        out[f"qa_need_tenths_{n}"] = (f"To win, you need to find {tenths_words(n)} a lap on the leader.",
                                      f"우승하려면 선두보다 랩당 {n / 10:.1f}초 빨라야 합니다.")
        out[f"qa_catch_laps_{n}"] = (("At this rate you will be on him next lap." if n == 1 else
                                      f"At this rate you will catch him in {int_words(n)} laps."),
                                     f"지금 페이스면 {n}랩 안에 따라잡습니다.")
        out[f"qa_box_in_{n}"] = (("We are looking at boxing next lap." if n == 1 else
                                  f"We are looking at boxing in {int_words(n)} laps."),
                                 f"{n}랩 뒤 피트인을 예상합니다.")
    for n in range(1, 21):
        out[f"qa_closing_{n}"] = (f"You are closing by {tenths_words(n)} a lap.",
                                  f"랩당 {n / 10:.1f}초씩 좁히고 있습니다.")
        out[f"qa_pulling_{n}"] = (f"He is pulling away by {tenths_words(n)} a lap.",
                                  f"앞차가 랩당 {n / 10:.1f}초씩 멀어지고 있습니다.")
        for s in (1, 2, 3):
            out[f"qa_lost_s{s}_{n}"] = (f"Last lap you lost {tenths_words(n)} in sector {ONES[s]}.",
                                        f"지난 랩 섹터 {s}에서 {n / 10:.1f}초 잃었습니다.")
    for s in (1, 2, 3):
        out[f"qa_sector_lose_{s}"] = (f"You are losing most time to him in sector {ONES[s]}.",
                                      f"앞차에게 섹터 {s}에서 가장 많이 잃고 있습니다.")
    for n in range(5, 100, 5):
        out[f"qa_tyre_wear_{n}"] = (f"Tyre wear is {int_words(n)} percent on the worst tyre.",
                                    f"가장 많이 닳은 타이어 마모는 {n}%입니다.")
    leader_values = [round(t / 10, 1) for t in range(2, 100)] + [float(v) for v in range(10, 41)]
    for g in leader_values:
        spoken = (int_words(int(g)) if g >= 10 else
                  (f"{ONES[int(g)]} point {ONES[int(round(g * 10)) % 10]}" if round(g * 10) % 10 else ONES[int(g)]))
        out[f"gap_leader_{value_key(g)}"] = (f"Gap to the leader is {spoken} seconds.",
                                             f"선두와의 갭은 {g:g}초입니다.")
    return out


NUMBERED = _numbered()
LINES = {**FIXED, **NUMBERED}
