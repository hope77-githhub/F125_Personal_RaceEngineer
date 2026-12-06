"""How far along the session is: laps to go in the race, minutes left in practice and qualifying."""
FOLDER = "progress"
TITLE = "남은 랩·남은 시간"

LINES = {
    "laps_half": ("Half distance. Keep this rhythm, you are doing a good job.",
                  "레이스 절반입니다. 이 리듬을 유지하세요. 잘하고 있습니다."),
    "laps_10": ("Ten laps to go. Keep it tidy.", "10랩 남았습니다. 깔끔하게 가세요."),
    "laps_5": ("Five laps to go. Bring it home.", "5랩 남았습니다. 끝까지 가져갑시다."),
    "laps_2": ("Two laps to go. Stay focused.", "2랩 남았습니다. 집중하세요."),
    "laps_last": ("Last lap, last lap. Bring it home.", "마지막 랩입니다. 끝까지 가져갑시다."),
    "last_lap_attack": ("Last lap. He is right there, give it everything.",
                        "마지막 랩입니다. 앞차가 바로 앞입니다. 전부 쏟아부으세요."),
    "last_lap_defend": ("Last lap. He is right behind you, no mistakes.",
                        "마지막 랩입니다. 뒤차가 바로 뒤입니다. 실수는 안 됩니다."),
    "time_10": ("There are ten minutes left in the session.", "세션 종료까지 10분 남았습니다."),
    "time_5": ("Five minutes left in the session. Time for one more run.",
               "세션 종료까지 5분 남았습니다. 한 번 더 달릴 시간입니다."),
    "time_2": ("Two minutes to go. This is your last lap, make it count.",
               "2분 남았습니다. 마지막 랩입니다. 꼭 살리세요."),
    "time_flag": ("The chequered flag is out. Finish this lap, it still counts.",
                  "체커기가 나왔습니다. 이번 랩은 유효하니 끝까지 달리세요."),
}
