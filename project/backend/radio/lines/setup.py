"""Setup advice (practice radio and the "any setup changes?" answer). Rules: docs/SETUP_GUIDE.md."""
FOLDER = "setup"
TITLE = "셋업 조언"

LINES = {
    "setup_tyres_hot": ("Tyre temperatures are running high. Try dropping all four tyre pressures by zero point four psi.",
                        "타이어 온도가 높습니다. 4바퀴 공기압을 0.4 psi씩 낮춰 보세요."),
    "setup_tyres_cold": ("Tyres are running cold. Add zero point four psi to bring them into the window.",
                         "타이어가 차갑습니다. 공기압을 0.4 psi 올려 작동 온도로 맞추세요."),
    "setup_fronts_hot": ("The fronts are overheating. Drop the front pressures by zero point four psi and soften the front anti-roll bar by two.",
                         "앞타이어가 과열됩니다. 앞 공기압 −0.4 psi, 프런트 안티롤바 −2를 권장합니다."),
    "setup_rears_hot": ("The rears are overheating on exit. Drop the rear pressures by zero point four psi and take five percent off the on-throttle differential.",
                        "탈출 때 뒤타이어가 과열됩니다. 뒤 공기압 −0.4 psi, On-throttle 디퍼렌셜 −5%를 권장합니다."),
    "setup_front_limited": ("The car is front limited. Try two clicks more front wing, or soften the front anti-roll bar by two.",
                            "앞타이어가 먼저 닳는 앞 제한 상태입니다. 프런트 윙 +2 또는 프런트 안티롤바 −2를 권장합니다."),
    "setup_rear_limited": ("The rears are wearing faster than the fronts. Take five percent off the on-throttle differential and add one click of rear wing.",
                           "뒤타이어가 더 빨리 닳습니다. On-throttle 디퍼렌셜 −5%, 리어 윙 +1을 권장합니다."),
    "setup_balance_ok": ("The balance looks good. No setup change needed for now.",
                         "밸런스가 좋습니다. 지금은 셋업을 바꿀 필요가 없습니다."),
    # from the practice comparison with the fastest car (setup_analysis rules); "downforce": the voice
    # cannot say "wing" clearly
    "setup_understeer": ("The front is sliding wide in the medium speed corners. Add some front downforce and soften the front anti-roll bar.",
                         "중속 코너에서 언더스티어가 납니다. 프런트 윙을 올리고 프런트 안티롤바를 부드럽게 하세요."),
    "setup_oversteer": ("The rear is stepping out on us. Add a little rear downforce and soften the rear anti-roll bar.",
                        "리어가 미끄러집니다. 리어 윙을 조금 올리고 리어 안티롤바를 부드럽게 하세요."),
    "setup_traction": ("We are losing traction out of the slow corners. Take five percent off the on-throttle differential.",
                       "저속 코너 탈출에서 트랙션이 부족합니다. On-throttle 디퍼렌셜을 5% 낮추세요."),
    "setup_more_downforce": ("We are quick on the straights but slow through the fast corners. Add two clicks of downforce, front and rear.",
                             "직선은 빠른데 고속 코너에서 느립니다. 앞뒤 윙을 2클릭씩 올리세요."),
    "setup_less_downforce": ("We are losing time on the straights. Take two clicks of downforce off, front and rear.",
                             "직선에서 시간을 잃고 있습니다. 앞뒤 윙을 2클릭씩 내리세요."),
}
