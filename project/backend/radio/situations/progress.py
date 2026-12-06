"""How far along the session is: laps to go in the race, minutes left in practice and qualifying."""
from ..calls import IMPORTANT, NORMAL, Situation

TOPIC = "progress"
CLOSE_S = 1.5        # a car this close on the last lap changes the last-lap call

SITUATIONS = [
    Situation("half_distance", "Half distance", "레이스 절반", "10랩 이상 레이스의 절반을 넘는 랩에 들어설 때 1회",
              NORMAL, ("laps_half",), ttl=14.0, badge="RACE"),
    Situation("laps_to_go", "Laps to go", "남은 랩",
              "랩이 바뀔 때: 10랩 남음(20랩 이상 레이스), 5랩 남음(9랩 이상), 2랩 남음(5랩 이상)",
              NORMAL, ("laps_5",), ttl=14.0, badge="RACE"),
    Situation("last_lap", "Last lap", "마지막 랩",
              "마지막 랩에 들어설 때: 뒤차가 1.5초 이내면 '실수 금지', 앞차가 1.5초 이내면 '전부 쏟아부어라', 아니면 기본 문장",
              IMPORTANT, ("laps_last",), ttl=14.0, badge="LAST LAP"),
    Situation("time_left", "Time left", "남은 시간",
              "프랙티스: 10분·5분 남았을 때, 퀄리파잉: 5분·2분 남았을 때(세션이 그 두 배보다 길 때만)",
              NORMAL, ("time_5",), ttl=20.0, badge="SESSION", sessions=("practice", "qualifying")),
    Situation("session_flag", "Chequered flag", "세션 종료 체커",
              "프랙티스·퀄리파잉 시간이 0이 됐는데 플라잉 랩 중일 때",
              IMPORTANT, ("time_flag",), ttl=10.0, badge="SESSION", sessions=("practice", "qualifying")),
]
TIME_CALLS = {"practice": ((600, "time_10"), (300, "time_5")), "qualifying": ((300, "time_5"), (120, "time_2"))}


def detect(s, p, mem, say):
    if s.group == "race":
        if not s.started or s.finished or s.total_laps <= 0 or not 0 < p.lap < s.lap:
            return
        left, total = s.laps_left, s.total_laps
        details = [f"Lap {s.lap} of {total}"]
        if s.in_pit and left != 1:
            return                         # in the pit lane the stop comes first
        if left == 1:
            key = ("last_lap_defend" if s.gap_behind is not None and s.gap_behind < CLOSE_S else
                   "last_lap_attack" if s.gap_ahead is not None and s.gap_ahead < CLOSE_S else "laps_last")
            say("last_lap", key, details=details)
        elif left == 2 and total >= 5:
            say("laps_to_go", "laps_2", details=details)
        elif left == 5 and total >= 9:
            say("laps_to_go", "laps_5", details=details)
        elif left == 10 and total >= 20:
            say("laps_to_go", "laps_10", details=details)
        elif s.lap == total // 2 + 1 and total >= 10:
            say("half_distance", "laps_half", details=details)
        return
    if s.session_type == 18 or p.time_left <= 0:      # time trial has no clock
        return
    for seconds, key in TIME_CALLS.get(s.group, ()):
        if p.time_left > seconds >= s.time_left and s.session_minutes * 60 >= seconds * 2:
            say("time_left", key)
    if s.time_left <= 0 and s.driver_status == 1:
        say("session_flag", "time_flag")
