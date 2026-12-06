"""The car: contact and damage, fuel, battery and tyre temperatures."""
from ..calls import CRITICAL, IMPORTANT, NORMAL, URGENT, Situation

TOPIC = "car"
FRONT_LIGHT, FRONT_HEAVY = 10, 40     # % damage on the worse half of the front wing
REAR_DAMAGE, FLOOR_DAMAGE = 15, 20    # %
TYRE_DAMAGE, TYRE_DAMAGE_OVER_WEAR = 60, 30   # % damage, and at least this much more than plain wear
CONTACT_EVERY_S = 20.0
SPIN_KPH, SPIN_FROM_KPH, SPIN_WITHIN_S, SPIN_EVERY_S = 30, 120, 6.0, 30.0   # nearly stopped soon after going fast
FUEL_SAVE, FUEL_CRITICAL, FUEL_BACK, FUEL_PLENTY = -0.3, -1.0, 0.05, 1.0   # laps of fuel against the finish
FUEL_REPEAT_LAPS = 5
ERS_LOW, ERS_FULL, ERS_TRUST = 0.08, 0.95, 0.20
ERS_LOW_EVERY_LAPS, ERS_FULL_EVERY_LAPS = 3, 4
HOT_C, HOT_SPLIT_C, COLD_C = 103.0, 6.0, 80.0   # lap-average surface temperatures
TEMPS_EVERY_LAPS = 5

SITUATIONS = [
    Situation("contact", "Contact", "접촉", "레이스에서 게임이 내 차의 충돌(중간 이상)을 알릴 때(이벤트 패킷), 20초에 한 번",
              URGENT, ("dmg_contact",), ttl=6.0, badge="CONTACT"),
    Situation("spin", "Spin / stopped on track", "스핀·트랙 위 정지",
              "트랙 위에서 시속 120 km 이상으로 달리다 6초 안에 시속 30 km 아래로 떨어졌을 때(피트·SC·포메이션 랩 제외), 30초에 한 번",
              IMPORTANT, ("car_spin",), ttl=6.0, badge="INCIDENT", sessions=("practice", "qualifying", "race")),
    Situation("damage_front", "Front damage", "프런트 손상",
              "프런트 윙 손상이 10% 이상이 되면 '작은 손상', 40% 이상이 되면 '이번 랩 피트인, 노즈 교체'(모든 세션)",
              CRITICAL, ("dmg_front_heavy",), ttl=12.0, badge="DAMAGE", sessions=("practice", "qualifying", "race")),
    Situation("damage_rear", "Rear damage", "리어 손상", "리어 윙 손상이 15% 이상이 됐을 때",
              IMPORTANT, ("dmg_rear",), ttl=12.0, badge="DAMAGE", sessions=("practice", "qualifying", "race")),
    Situation("damage_floor", "Floor damage", "플로어 손상", "플로어·디퓨저·사이드포드 손상이 20% 이상이 됐을 때",
              IMPORTANT, ("dmg_floor",), ttl=12.0, badge="DAMAGE", sessions=("practice", "qualifying", "race")),
    Situation("damage_tyre", "Tyre damage", "타이어 손상",
              "레이스에서 타이어 손상이 60% 이상이고 마모보다 30%p 이상 클 때(펑처) 스틴트당 1회",
              CRITICAL, ("dmg_tyre",), ttl=12.0, badge="BOX THIS LAP"),
    Situation("fuel_short", "Fuel short", "연료 부족",
              "레이스 3랩 이후 연료가 완주 기준 0.3랩 넘게 모자라면 '리프트 앤 코스트', 1랩 넘게 모자라면 '위험'. "
              "모자란 동안 5랩마다 반복",
              NORMAL, ("fuel_save",), ttl=12.0, badge="FUEL"),
    Situation("fuel_ok", "Fuel on target", "연료 정상화", "연료 부족 무전 뒤 연료가 목표치로 돌아왔을 때",
              NORMAL, ("fuel_ok",), ttl=12.0, badge="FUEL"),
    Situation("fuel_plenty", "Fuel in hand", "연료 여유",
              "레이스 마지막 구간(남은 랩 5랩 또는 전체의 1/4 이하)에 연료가 1랩 이상 남을 때 1회",
              NORMAL, ("fuel_plenty",), ttl=12.0, badge="FUEL"),
    Situation("battery_low", "Battery low", "배터리 부족", "레이스에서 배터리가 8% 아래로 2초 이상 머물 때, 3랩에 한 번",
              NORMAL, ("ers_low",), ttl=6.0, badge="BATTERY"),
    Situation("battery_full", "Battery full", "배터리 가득", "레이스에서 배터리가 95% 이상이고 앞차가 1.5초 이내일 때, 4랩에 한 번",
              NORMAL, ("ers_full",), ttl=6.0, badge="BATTERY"),
    Situation("tyre_temps", "Tyre temperatures", "타이어 온도",
              "레이스에서 지난 랩 평균 표면 온도가 앞/뒤 한쪽만 103 °C 이상(6 °C 이상 차이)이면 그쪽 과열, "
              "앞뒤 모두 80 °C 미만이면 '차갑다'. SC·피트 랩 제외, 5랩에 한 번",
              NORMAL, ("tyres_rears_hot",), ttl=12.0, badge="TYRES"),
]


def detect(s, p, mem, say):
    m = mem.setdefault("car", {})

    # ---- contact (the game's collision event) and damage
    if s.group == "race" and s.t - m.get("contact_t", -CONTACT_EVERY_S) >= CONTACT_EVERY_S:
        for code, d in s.events:
            if code == "COLL" and s.player in (d.get("vehicle1Idx"), d.get("vehicle2Idx")) and d.get("severity", 0) >= 1:
                m["contact_t"] = s.t
                say("contact", "dmg_contact")
                break
    # ---- a spin: nearly stopped on track right after going fast
    if s.speed is not None and s.started and not s.finished and not s.in_pit and s.sc == 0:
        if s.speed >= SPIN_FROM_KPH:
            m["fast_t"] = s.t
        elif (s.speed < SPIN_KPH and (p.speed or 0) >= SPIN_KPH and s.t - m.get("fast_t", -99.0) <= SPIN_WITHIN_S
              and s.t - m.get("spin_t", -SPIN_EVERY_S) >= SPIN_EVERY_S):
            m["spin_t"] = s.t
            say("spin", "car_spin", details=[f"{s.speed} km/h on track"])

    front = 2 if s.dmg_front >= FRONT_HEAVY else 1 if s.dmg_front >= FRONT_LIGHT else 0
    if front > m.get("front", 0):
        say("damage_front", "dmg_front_heavy" if front == 2 else "dmg_front_light",
            details=[f"Front wing damage {s.dmg_front}%"])
    m["front"] = front                       # back to 0 once repaired
    rear = s.dmg_rear >= REAR_DAMAGE
    if rear and not m.get("rear"):
        say("damage_rear", "dmg_rear", details=[f"Rear wing damage {s.dmg_rear}%"])
    m["rear"] = rear
    floor = s.dmg_floor >= FLOOR_DAMAGE
    if floor and not m.get("floor"):
        say("damage_floor", "dmg_floor", details=[f"Floor / diffuser / sidepod damage {s.dmg_floor}%"])
    m["floor"] = floor

    if s.group != "race" or not s.started or s.finished or s.in_pit:
        return
    if (s.tyre_damage >= TYRE_DAMAGE and s.tyre_damage - s.max_wear >= TYRE_DAMAGE_OVER_WEAR
            and m.get("tyre") != s.pit_stops):
        m["tyre"] = s.pit_stops
        say("damage_tyre", "dmg_tyre", details=[f"Tyre damage {s.tyre_damage}%"])
    if not s.racing:
        return

    # ---- fuel against the finish
    left = s.laps_left or 0
    if s.fuel_laps is not None and s.lap >= 3 and left >= 2:
        f, state = s.fuel_laps, m.get("fuel")
        details = [f"Fuel {f:+.2f} laps"]
        short = "critical" if f <= FUEL_CRITICAL else "save" if f <= FUEL_SAVE else None
        if short and (short != state or s.lap - m.get("fuel_lap", 0) >= FUEL_REPEAT_LAPS) \
                and not (state == "critical" and short == "save"):
            m["fuel"], m["fuel_lap"] = short, s.lap
            say("fuel_short", "fuel_critical" if short == "critical" else "fuel_save", details=details)
        elif state in ("save", "critical") and f >= FUEL_BACK:
            m["fuel"] = None
            say("fuel_ok", "fuel_ok", details=details)
        elif state is None and f >= FUEL_PLENTY and left <= max(5, s.total_laps // 4):
            m["fuel"] = "plenty"
            say("fuel_plenty", "fuel_plenty", details=details)

    # ---- battery (only once the store has been seen well charged: the 2026 value is not trusted blind)
    if s.ers is not None:
        if s.ers >= ERS_TRUST:
            m["ers_ok"] = True
        if m.get("ers_ok"):
            if s.ers < ERS_LOW:
                since = m.setdefault("ers_low_since", s.t)
                if s.t - since >= 2.0 and s.lap - m.get("ers_low_lap", -99) >= ERS_LOW_EVERY_LAPS:
                    m["ers_low_lap"] = s.lap
                    say("battery_low", "ers_low", details=[f"Battery {s.ers:.0%}"])
            else:
                m.pop("ers_low_since", None)
            if (s.ers >= ERS_FULL and s.gap_ahead is not None and s.gap_ahead < 1.5
                    and s.lap - m.get("ers_full_lap", -99) >= ERS_FULL_EVERY_LAPS):
                m["ers_full_lap"] = s.lap
                say("battery_full", "ers_full", details=[f"Battery {s.ers:.0%}, car ahead {s.gap_ahead:.1f}s"])

    # ---- tyre temperatures of the lap just finished
    if s.laps:
        last = s.laps[-1]
        seen, m["temps_lap"] = m.get("temps_lap"), last.get("lap")
        surf, flags = last.get("tyre_surface_avg"), last.get("flags") or {}
        if (seen is not None and seen != last.get("lap") and surf and len(surf) == 4 and not flags.get("sc")
                and not flags.get("pit") and s.lap - m.get("temps_said", -99) >= TEMPS_EVERY_LAPS):
            rear, front = (surf[0] + surf[1]) / 2, (surf[2] + surf[3]) / 2      # RL, RR, FL, FR
            key = ("tyres_fronts_hot" if front >= HOT_C and front - rear >= HOT_SPLIT_C else
                   "tyres_rears_hot" if rear >= HOT_C and rear - front >= HOT_SPLIT_C else
                   "tyres_cold" if max(front, rear) < COLD_C and s.tyre_age >= 2 else None)
            if key:
                m["temps_said"] = s.lap
                say("tyre_temps", key, details=[f"Lap average surface: front {front:.0f} °C, rear {rear:.0f} °C"])
