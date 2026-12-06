"""Race brief before the start (setup for today's track temperature and weather), tyre wear per lap and the
tyre strategy call. Rules: docs/SETUP_GUIDE.md sections 6-7, logic: engineer_brain.race_brief / tyre_report.
Numbers sit in the middle of each sentence: the engineer voice swallows a number at the very end."""
from ..words import decimal_words, int_words, value_key

FOLDER = "race"
TITLE = "레이스 브리핑·타이어 전략"

TRACK_TEMPS = range(10, 61)
WEAR_RATES = [round(t / 10, 1) for t in range(3, 61)] + [7.0, 8.0, 9.0, 10.0]   # % per lap: 0.3 .. 6.0, then whole

LINES = {
    "race_setup_hot": ("It is hot today. Take zero point four psi out of all four tyres and look after the rears in the first stint.",
                       "덥습니다. 타이어 공기압을 4바퀴 모두 0.4 psi 낮추고, 첫 스틴트에서는 뒤타이어를 아끼세요."),
    "race_setup_cool": ("It is cool today. Raise the tyre pressures by zero point four psi, and take care on the first laps.",
                        "쌀쌀합니다. 타이어 공기압을 0.4 psi 올리고, 첫 몇 랩은 조심하세요."),
    "race_setup_normal": ("Temperatures are normal today. Keep the tyre pressures as they are.",
                          "오늘 온도는 보통입니다. 타이어 공기압은 그대로 두세요."),
    # the engineer voice cannot say "wing" clearly: "downforce" instead
    "race_setup_rain_risk": ("There is a chance of showers later in the race. A bit more downforce will help if they come.",
                             "레이스 중 비가 올 가능성이 있습니다. 다운포스를 조금 올려 두면 비가 와도 대응하기 쉽습니다."),
    "race_setup_rain_expected": ("We expect a wet race. Add downforce, about five clicks front and rear, and raise the ride height a little.",
                                 "레이스 중 비가 예상됩니다. 앞뒤 윙을 5클릭 정도 올려 다운포스를 늘리고, 차고를 조금 높이세요."),
    "race_setup_wet_inters": ("The track is wet. Start on the intermediates, and run extra downforce with a higher ride height.",
                              "트랙이 젖어 있습니다. 인터미디어트로 시작하고, 다운포스를 올리고 차고를 높이세요."),
    "race_setup_wet_full": ("It is raining hard. Start on the full wets, with maximum downforce and soft suspension.",
                            "비가 많이 옵니다. 풀 웨트로 시작하고, 다운포스는 최대로, 서스펜션은 부드럽게 하세요."),
    "race_strategy_manage": ("At this rate the tyres will not reach the pit window. Look after them now: smooth on the throttle and lift a little before the big stops.",
                             "지금 마모 속도면 피트 윈도우까지 타이어가 못 버팁니다. 지금부터 관리하세요. 가속은 부드럽게, 큰 브레이킹 전에는 살짝 리프트하세요."),
    "race_strategy_box_early": ("At this rate the tyres will not make the pit window. We will box early.",
                                "지금 마모 속도면 피트 윈도우까지 타이어가 못 버팁니다. 일찍 피트인합니다."),
    "race_strategy_rears": ("The rears are going first. Be gentle on the throttle out of the slow corners.",
                            "뒤타이어가 먼저 닳고 있습니다. 저속 코너 탈출 때 가속을 부드럽게 하세요."),
    "race_strategy_fronts": ("The fronts are going first. Take it easy on them through the long turns.",
                             "앞타이어가 먼저 닳고 있습니다. 긴 코너에서는 앞타이어를 아끼세요."),
}
for _n in TRACK_TEMPS:
    LINES[f"race_track_temp_{_n}"] = (f"Track temperature is {int_words(_n)} degrees.", f"트랙 온도는 {_n}도입니다.")
for _r in WEAR_RATES:
    LINES[f"race_tyre_rate_{value_key(_r)}"] = (f"Tyre wear per lap is {decimal_words(_r)} percent on this set.",
                                                f"타이어 마모는 랩당 {_r:g}%입니다.")
