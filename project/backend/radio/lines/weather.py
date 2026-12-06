"""Weather during a session: rain on the forecast, rain starting, the tyre change it forces, rain stopping."""
FOLDER = "weather"
TITLE = "날씨"

RAIN_IN_MIN = (5, 10, 15)      # forecast horizons (minutes) the engineer calls

LINES = {
    "wx_rain_in_5": ("Rain is expected in about five minutes. Stay out for now, we will call the tyres.",
                     "약 5분 뒤 비가 예상됩니다. 일단 그대로 가세요. 타이어는 저희가 부릅니다."),
    "wx_rain_in_10": ("We expect rain in about ten minutes. Keep it in mind.",
                      "약 10분 뒤 비가 예상됩니다. 염두에 두세요."),
    "wx_rain_in_15": ("The radar shows rain in about fifteen minutes.",
                      "레이더상 약 15분 뒤 비가 옵니다."),
    "wx_rain_start": ("It is starting to rain. Careful on the kerbs and the white lines.",
                      "비가 내리기 시작합니다. 연석과 흰 선에서 조심하세요."),
    "wx_box_inters": ("The track is too wet for slicks. Box this lap for intermediates.",
                      "슬릭으로는 트랙이 너무 젖었습니다. 이번 랩에 들어와 인터미디어트로 바꾸세요."),
    "wx_box_wets": ("It is heavy rain now. Box this lap for the full wets.",
                    "비가 많이 옵니다. 이번 랩에 들어와 풀 웨트로 바꾸세요."),
    "wx_rain_stopped": ("The rain has stopped. We are watching for the crossover to slicks.",
                        "비가 그쳤습니다. 슬릭으로 바꿀 시점을 보고 있습니다."),
}
