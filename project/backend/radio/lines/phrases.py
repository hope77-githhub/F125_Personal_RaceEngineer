"""The first number sentences that were baked whole (voice/phrases): the gap to the car ahead and the pace-drop
box call. 2026 rules: no DRS, overtake mode is available within one second of the car ahead."""
from ..words import value_key

FOLDER = "phrases"
TITLE = "앞차 갭·페이스 급락"

LINES = {}
for _t in range(2, 100):                      # 0.2 .. 9.9 s
    _g = round(_t / 10, 1)
    LINES[f"gap_ahead_{value_key(_g)}"] = (
        f"Gap to car ahead is {_g:g} seconds" + (", overtake mode available." if _g < 1.0 else "."),
        f"앞차와의 갭은 {_g:g}초입니다." + (" 오버테이크 모드를 쓸 수 있습니다." if _g < 1.0 else ""))
for _t in range(10, 51):                      # 1.0 .. 5.0 s
    _d = round(_t / 10, 1)
    LINES[f"pace_drop_{value_key(_d)}"] = (
        f"Pace dropped by {_d} seconds. Tyres are finished, box this lap!",
        f"페이스가 {_d:g}초 떨어졌습니다. 타이어가 다 됐습니다. 이번 랩에 피트인하세요!")
