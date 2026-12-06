"""Safety car, virtual safety car and flags."""
from ..calls import CRITICAL, IMPORTANT, URGENT, Situation

TOPIC = "flags"
RED_EVERY_S = 60.0
YELLOW_EVERY_S = 30.0
BLUE_EVERY_S = 40.0
CLEAR_AFTER_S = 3.0          # the yellow has to be gone this long before "track is clear"
SC_BOX_WEAR = 20.0           # % worn: under a safety car a stop is worth it from here
SC_BOX_MIN_LAPS = 5          # ... with more than this many laps left

SITUATIONS = [
    Situation("red_flag", "Red flag", "레드 플래그", "레드 플래그가 나왔을 때(모든 세션)",
              CRITICAL, ("flag_red",), ttl=15.0, badge="RED FLAG", sessions=("practice", "qualifying", "race")),
    Situation("sc_deployed", "Safety car", "세이프티카 투입",
              "세이프티카가 나오는 즉시 + 피트 판단: 5랩 넘게 남았고 타이어가 20% 이상 닳았거나 아직 스톱 전이고 "
              "피트 윈도우 3랩 이내면 '이번 랩 피트인', 아니면 '스테이 아웃'",
              CRITICAL, ("sc_deployed", "sc_box"), ttl=15.0, badge="SAFETY CAR"),
    Situation("vsc_deployed", "Virtual safety car", "버추얼 세이프티카 투입", "VSC가 나오는 즉시",
              CRITICAL, ("vsc_deployed",), ttl=12.0, badge="VSC"),
    Situation("sc_in", "Safety car in this lap", "세이프티카 복귀 예고", "게임이 세이프티카 복귀를 알릴 때(이벤트 패킷)",
              URGENT, ("sc_in_this_lap",), ttl=12.0, badge="SAFETY CAR"),
    Situation("sc_restart", "Restart", "레이스 재개", "세이프티카가 끝나 그린 플래그가 되는 순간",
              CRITICAL, ("sc_restart",), ttl=6.0, badge="GREEN FLAG"),
    Situation("vsc_ending", "VSC ending", "VSC 종료 예고", "게임이 VSC 종료를 알릴 때(이벤트 패킷)",
              URGENT, ("vsc_ending",), ttl=6.0, badge="VSC"),
    Situation("vsc_ended", "VSC ended", "VSC 종료", "VSC가 끝나는 순간",
              CRITICAL, ("vsc_ended",), ttl=6.0, badge="GREEN FLAG"),
    Situation("yellow_flag", "Yellow flag", "옐로 플래그",
              "마셜 포스트에 옐로가 뜨면 그 섹터를 말함(내 위치에서 가장 먼저 만나는 섹터). 섹터를 알 수 없으면 내 차에 옐로가 "
              "표시될 때 일반 문장. SC 중 제외, 30초에 한 번. 퀄리파잉 푸시 랩 중이면 '이번 랩은 어렵다'",
              URGENT, ("flag_yellow_s2",), ttl=6.0, badge="YELLOW FLAG", sessions=("practice", "qualifying", "race")),
    Situation("flag_clear", "Track clear", "트랙 클리어", "옐로 플래그 무전 뒤 내 차와 모든 섹터에서 깃발이 3초 이상 사라졌을 때",
              IMPORTANT, ("flag_clear",), ttl=6.0, badge="GREEN FLAG", sessions=("practice", "qualifying", "race")),
    Situation("blue_flag", "Blue flag", "블루 플래그", "레이스에서 내 차에 블루 플래그가 표시될 때, 40초에 한 번",
              URGENT, ("flag_blue",), ttl=6.0, badge="BLUE FLAG"),
]


def detect(s, p, mem, say):
    m = mem.setdefault("flags", {})
    if s.red_flags > p.red_flags or s.event("RDFL") is not None:
        if s.t - m.get("red_t", -RED_EVERY_S) >= RED_EVERY_S:      # the event and the counter report the same flag
            m["red_t"] = s.t
            say("red_flag", "flag_red")
        return

    if s.group == "race" and s.started and not s.finished:
        if s.sc == 1 and p.sc != 1:
            cheap_stop = (not s.in_pit and (s.laps_left or 0) > SC_BOX_MIN_LAPS
                          and (s.max_wear >= SC_BOX_WEAR
                               or (s.pit_stops == 0 and s.pit_ideal > 0 and s.lap >= s.pit_ideal - 3 and s.tyre_age >= 3)))
            say("sc_deployed", "sc_deployed", "sc_box" if cheap_stop else "sc_stay_out",
                details=[f"Worst tyre {s.max_wear:.0f}% worn, {s.laps_left} laps left"])
        elif s.sc == 2 and p.sc != 2:
            say("vsc_deployed", "vsc_deployed")
        elif s.sc == 0 and p.sc == 1:
            say("sc_restart", "sc_restart")
        elif s.sc == 0 and p.sc == 2:
            say("vsc_ended", "vsc_ended")
        ev = s.event("SCAR")
        if ev and ev.get("eventType") == 1:           # returning
            if ev.get("safetyCarType") == 1:
                say("sc_in", "sc_in_this_lap")
            elif ev.get("safetyCarType") == 2:
                say("vsc_ending", "vsc_ending")

    if s.sc in (1, 2):
        m["yellow"] = False                           # the restart call says "green"
        m.pop("clear_since", None)
        return
    if s.in_pit or s.finished or not s.started:
        return
    if s.fia_flag == 3 or s.yellow_sectors:
        m.pop("clear_since", None)
        new = (s.fia_flag == 3 and p.fia_flag != 3) or (s.yellow_sectors and s.yellow_sectors != p.yellow_sectors)
        if new and s.t - m.get("yellow_t", -YELLOW_EVERY_S) >= YELLOW_EVERY_S:
            m["yellow_t"], m["yellow"] = s.t, True
            # the first yellow sector we reach from here
            sector = next((x for x in (s.sector, s.sector % 3 + 1, (s.sector + 1) % 3 + 1) if x in s.yellow_sectors), None)
            say("yellow_flag", "flag_yellow_quali" if s.group == "qualifying" and s.driver_status == 1 else
                f"flag_yellow_s{sector}" if sector else "flag_yellow",
                details=[f"Yellow in sector(s) {', '.join(map(str, s.yellow_sectors))}"] if s.yellow_sectors else None)
    elif m.get("yellow"):
        since = m.setdefault("clear_since", s.t)
        if s.t - since >= CLEAR_AFTER_S:
            m["yellow"] = False
            m.pop("clear_since", None)
            say("flag_clear", "flag_clear")
    if (s.group == "race" and s.fia_flag == 2 and p.fia_flag != 2
            and s.t - m.get("blue_t", -BLUE_EVERY_S) >= BLUE_EVERY_S):
        m["blue_t"] = s.t
        say("blue_flag", "flag_blue")
