"""Lap debrief: after a lap, how far off the best it was, in which sector and at which turn the time went and why
(state_mgmt/lap_debrief.py), plus the practice timesheet position and stint length. Numbers sit early in each
sentence (the voice swallows a number at the very end)."""
from ..words import ONES, ORDINALS, int_words, secs_words

FOLDER = "debrief"
TITLE = "랩 디브리프"

TURN_MAX = 30                    # official numbers go up to 27 (Jeddah); learned turn maps can have a few more
STINT_LAPS = range(5, 41)
OFF_BEST_TENTHS = list(range(1, 31)) + [40, 50, 60, 70, 80]   # 0.1 .. 3.0 s, then whole seconds up to 8 s


def _lines():
    out = {
        "lap_best": ("That is a new personal best. Good lap.", "개인 베스트 랩입니다. 좋습니다."),
        "lap_matched": ("Right on your best pace, within a tenth.", "베스트 페이스와 0.1초 이내입니다."),
        "loss_cause_late": ("You were late on the brakes there.", "그 코너에서 브레이킹이 늦었습니다."),
        "loss_cause_early": ("You braked too early there.", "그 코너에서 브레이킹이 너무 일렀습니다."),
        "loss_cause_apex": ("You were too slow through the middle of that corner.", "코너 중간 속도가 너무 낮았습니다."),
        "loss_cause_exit": ("The exit was slow, get on the power earlier there.", "탈출이 느렸습니다. 가속을 더 일찍 시작하세요."),
        "lap_invalid": ("That lap was deleted for track limits.", "트랙 리밋으로 랩 타임이 삭제됐습니다."),
        "practice_stint_long": ("This set would last well over forty laps at this wear rate.",
                                "이 마모 속도면 이 타이어는 40랩 넘게 버팁니다."),
        "practice_stint_short": ("This set would not even last five laps at this wear rate.",
                                 "이 마모 속도면 이 타이어는 5랩도 못 버팁니다."),
    }
    for n in range(1, TURN_MAX + 1):
        out[f"loss_turn_{n}"] = (f"We lost the most time at turn {int_words(n)} on that lap.",
                                 f"가장 많이 잃은 곳은 {n}번 코너입니다.")
        out[f"quali_focus_{n}"] = (f"We keep losing time at turn {int_words(n)}, so focus on that one.",
                                   f"{n}번 코너에서 계속 시간을 잃고 있습니다. 그 코너에 집중하세요.")
    for s in (1, 2, 3):
        out[f"loss_sector_{s}"] = (f"Sector {ONES[s]} is where most of the time went.", f"섹터 {s}에서 가장 많이 잃었습니다.")
    for t in OFF_BEST_TENTHS:
        out[f"lap_off_best_{t}"] = (f"That lap was {secs_words(t)} off your best.", f"베스트 랩보다 {t / 10:.1f}초 느렸습니다.")
        out[f"gap_top_{t}"] = (f"That is {secs_words(t)} off the top time.", f"1위 기록보다 {t / 10:.1f}초 느립니다.")
    for n in range(1, len(ORDINALS)):
        out[f"practice_rank_{n}"] = ("You are the fastest so far." if n == 1 else f"You are {ORDINALS[n]} fastest so far.",
                                     f"현재 타임시트 {n}위입니다.")
    for n in STINT_LAPS:
        out[f"practice_stint_{n}"] = (f"This set would last about {int_words(n)} laps at this wear rate.",
                                      f"이 마모 속도면 이 타이어는 약 {n}랩 버팁니다.")
    return out


LINES = _lines()
