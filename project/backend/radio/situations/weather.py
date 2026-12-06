"""Weather: rain on the forecast, rain starting, the tyre change it forces, rain stopping."""
from ..calls import CRITICAL, IMPORTANT, URGENT, Situation
from ..lines.weather import RAIN_IN_MIN
from ..snapshot import SLICKS

TOPIC = "weather"
WET = 3                        # m_weather from here on is rain (3 light rain, 4 heavy rain, 5 storm)
INTERS_AFTER_S = 90.0          # light rain has to last this long before slicks are called in
WETS_AFTER_S = 30.0
FORECAST_AGAIN_S = 600.0       # the same forecast horizon is not repeated within this time
ANY = ("practice", "qualifying", "race")

SITUATIONS = [
    Situation("rain_forecast", "Rain on the way", "비 예보",
              "지금은 마른 상태인데 이 세션 예보에 비가 15·10·5분 안으로 들어올 때 각각 1회",
              IMPORTANT, ("wx_rain_in_10",), ttl=20.0, badge="WEATHER", sessions=ANY),
    Situation("rain_start", "Rain starting", "비 시작", "날씨가 비로 바뀌는 순간",
              URGENT, ("wx_rain_start",), ttl=15.0, badge="WEATHER", sessions=ANY),
    Situation("box_inters", "Box for intermediates", "인터미디어트 교체 콜",
              "레이스에서 약한 비가 90초 이상 이어지는데 슬릭을 끼고 있을 때 1회(남은 랩 2랩 이하면 생략)",
              CRITICAL, ("wx_box_inters",), ttl=15.0, badge="BOX THIS LAP"),
    Situation("box_wets", "Box for full wets", "풀 웨트 교체 콜",
              "레이스에서 폭우가 30초 이상 이어지는데 풀 웨트가 아닐 때 1회",
              CRITICAL, ("wx_box_wets",), ttl=15.0, badge="BOX THIS LAP"),
    Situation("rain_stopped", "Rain stopped", "비 그침", "비가 그치는 순간",
              IMPORTANT, ("wx_rain_stopped",), ttl=15.0, badge="WEATHER", sessions=ANY),
]


def detect(s, p, mem, say):
    m = mem.setdefault("weather", {})
    wet, was_wet = s.weather >= WET, p.weather >= WET
    if wet and not was_wet:
        m["rain_since"], m["box"] = s.t, None
        say("rain_start", "wx_rain_start")
    elif was_wet and not wet:
        m.pop("rain_since", None)
        say("rain_stopped", "wx_rain_stopped")

    if not wet:
        soon = min((mins for mins, weather, _pct in s.forecast if mins > 0 and weather >= WET), default=None)
        horizon = next((h for h in RAIN_IN_MIN if soon is not None and soon <= h), None)
        said = m.setdefault("forecast", {})
        if horizon and horizon < m.get("horizon", 99) and s.t - said.get(horizon, -FORECAST_AGAIN_S) >= FORECAST_AGAIN_S:
            said[horizon] = s.t
            say("rain_forecast", f"wx_rain_in_{horizon}", details=[f"Rain forecast in {soon} min"])
        m["horizon"] = horizon or 99
        return

    since = m.setdefault("rain_since", s.t)
    if s.group != "race" or not s.started or s.finished or s.in_pit or (s.laps_left or 9) <= 2:
        return
    if s.weather >= 4 and s.compound != "wet" and s.t - since >= WETS_AFTER_S and m.get("box") != "wet":
        m["box"] = "wet"
        say("box_wets", "wx_box_wets")
    elif s.weather == WET and s.compound in SLICKS and s.t - since >= INTERS_AFTER_S and m.get("box") is None:
        m["box"] = "inter"
        say("box_inters", "wx_box_inters")
