"""The cars around us: backmarkers we are about to lap and time penalties of the car ahead / behind.
(What tyres a rival is on is said with the gap call: situations/gaps.py.)"""
from ..calls import NORMAL, Situation

TOPIC = "rivals"
TRAFFIC_M = 150.0           # a lapped car this close ahead on track is traffic
TRAFFIC_LAP_SHARE = 0.9     # he has driven at least this share of a lap less than us
TRAFFIC_EVERY_S = 30.0      # between two traffic calls
TRAFFIC_SAME_CAR_S = 120.0  # the same backmarker is not called again within this time
PENALTY_REACH_S = 5.0       # a rival's penalty matters while we are within the penalty + this of him

SITUATIONS = [
    Situation("traffic", "Backmarker ahead", "백마커 접근",
              "레이스에서 한 랩 이상 뒤진 차가 트랙 위 150 m 안 앞에 있을 때. 30초에 한 번, 같은 차는 2분에 한 번(2가지 문장 번갈아)",
              NORMAL, ("traffic",), ttl=6.0, badge="TRAFFIC"),
    Situation("rival_penalty_ahead", "Car ahead has a penalty", "앞차 페널티",
              "바로 앞차에 타임 페널티가 있고 그 차와의 갭이 페널티 + 5초 이내일 때(5초·10초는 전용 문장). 차량·페널티마다 1회",
              NORMAL, ("rival_pen_ahead_5",), ttl=12.0, badge="PENALTY"),
    Situation("rival_penalty_behind", "Car behind has a penalty", "뒤차 페널티",
              "바로 뒤차에 타임 페널티가 있고 5초 이내일 때. 차량·페널티마다 1회",
              NORMAL, ("rival_pen_behind",), ttl=12.0, badge="PENALTY"),
]


def detect(s, p, mem, say):
    if not s.racing:
        return
    m = mem.setdefault("rivals", {})

    # ---- a lapped car just ahead on track
    if s.track_len > 0 and s.lap_dist >= 0 and s.t - m.get("traffic_t", -TRAFFIC_EVERY_S) >= TRAFFIC_EVERY_S:
        told = m.setdefault("traffic_cars", {})
        for i, c in s.cars.items():
            if i == s.player or c["result_status"] != 2 or c["pit_status"] != 0 or c["position"] <= s.position:
                continue
            ahead_m = (c.get("lap_dist", -1.0) - s.lap_dist) % s.track_len
            lapped = s.total_dist - c.get("total_dist", s.total_dist) >= TRAFFIC_LAP_SHARE * s.track_len
            if c.get("lap_dist", -1.0) >= 0 and 5.0 < ahead_m <= TRAFFIC_M and lapped \
                    and s.t - told.get(i, -TRAFFIC_SAME_CAR_S) >= TRAFFIC_SAME_CAR_S:
                told[i] = m["traffic_t"] = s.t
                say("traffic", "traffic", details=[f"Car {i} is {ahead_m:.0f} m ahead on track, a lap down"])
                break

    # ---- a time penalty on the car ahead / behind
    ahead = s.cars.get(s.ahead) if s.ahead is not None else None
    if ahead and ahead.get("penalties", 0) > 0 and s.gap_ahead is not None \
            and s.gap_ahead <= ahead["penalties"] + PENALTY_REACH_S and m.get("pen_ahead") != (s.ahead, ahead["penalties"]):
        m["pen_ahead"] = (s.ahead, ahead["penalties"])
        say("rival_penalty_ahead", {5: "rival_pen_ahead_5", 10: "rival_pen_ahead_10"}.get(ahead["penalties"], "rival_pen_ahead"),
            details=[f"Car ahead: {ahead['penalties']}s penalty, gap {s.gap_ahead:.1f}s"])
    behind = s.cars.get(s.behind) if s.behind is not None else None
    if behind and behind.get("penalties", 0) > 0 and s.gap_behind is not None and s.gap_behind <= PENALTY_REACH_S \
            and m.get("pen_behind") != (s.behind, behind["penalties"]):
        m["pen_behind"] = (s.behind, behind["penalties"])
        say("rival_penalty_behind", "rival_pen_behind",
            details=[f"Car behind: {behind['penalties']}s penalty, gap {s.gap_behind:.1f}s"])
