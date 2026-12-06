"""Track limits warnings and penalties in the race."""
from ..calls import IMPORTANT, NORMAL, URGENT, Situation

TOPIC = "penalties"
SITUATIONS = [
    Situation("track_limits", "Track limits", "트랙 리밋 경고",
              "레이스에서 코너 커팅 경고가 늘 때마다: 1·2·3번째 경고 문장이 다르고 4번째부터는 '페널티는 안 된다'",
              IMPORTANT, ("limits_warn_2",), ttl=10.0, badge="TRACK LIMITS"),
    Situation("time_penalty", "Time penalty", "타임 페널티",
              "페널티 시간이 늘었을 때: 5초·10초는 전용 문장, 그 밖은 일반 문장",
              URGENT, ("pen_time_5",), ttl=12.0, badge="PENALTY"),
    Situation("drive_through", "Drive-through", "드라이브 스루 페널티", "드라이브 스루 페널티를 받았을 때",
              URGENT, ("pen_drive_through",), ttl=12.0, badge="PENALTY"),
    Situation("stop_go", "Stop-go", "스톱 앤 고 페널티", "스톱 앤 고 페널티를 받았을 때",
              URGENT, ("pen_stop_go",), ttl=12.0, badge="PENALTY"),
    Situation("penalty_served", "Penalty served", "페널티 이행", "드라이브 스루 / 스톱 앤 고를 이행했을 때",
              NORMAL, ("pen_served",), ttl=10.0, badge="PENALTY"),
]


def detect(s, p, mem, say):
    if s.group != "race" or not s.started or s.finished:
        return
    added = s.penalties_s - p.penalties_s
    if added > 0:
        say("time_penalty", {5: "pen_time_5", 10: "pen_time_10"}.get(added, "pen_time"),
            details=[f"+{added}s, {s.penalties_s}s in total"])
    elif s.corner_warnings > p.corner_warnings:        # a warning that came with a penalty is not said twice
        n = s.corner_warnings
        say("track_limits", f"limits_warn_{n}" if n <= 3 else "limits_warn_more", details=[f"Warning {n}"])
    if s.dt_pens > p.dt_pens:
        say("drive_through", "pen_drive_through")
    if s.sg_pens > p.sg_pens:
        say("stop_go", "pen_stop_go")
    if s.dt_pens < p.dt_pens or s.sg_pens < p.sg_pens:
        say("penalty_served", "pen_served")
