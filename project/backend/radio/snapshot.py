"""
The game state a situation detector sees.

`take(manager)` reads everything the radio needs from the StateManager once per tick into a plain Snapshot, so
detectors compare two snapshots (now and the tick before) instead of reaching into packets. Tests build
Snapshots directly: every field has a default.
"""
import time

TYRES = {16: "soft", 17: "medium", 18: "hard", 7: "inter", 8: "wet"}
SLICKS = ("soft", "medium", "hard")
ERS_MIN_CAPACITY_J = 4_000_000.0      # 2025 cars; a larger store seen in the session raises it (2026 cars)

DEFAULTS = dict(
    t=0.0,                    # wall clock of the tick (s)
    group="practice",         # practice | qualifying | race
    session_type=0,           # m_sessionType
    player=0,                 # the player's car index
    lap=0, lap_dist=-1.0, lap_time_ms=0, total_laps=0, track_len=0,
    total_dist=0.0,           # metres driven in the session (to tell a lapped car from a rival)
    sector=1,                 # the sector the player is in (1 .. 3)
    position=0, grid=0,
    pit_status=0,             # 0 on track, 1 pitting (pit lane), 2 in the pit area
    pit_stops=0,
    driver_status=4,          # 0 garage, 1 flying lap, 2 in lap, 3 out lap, 4 on track
    result_status=2,          # 2 active, 3 finished, 4 did not finish, 5 disqualified, 7 retired
    sc=0,                     # 0 none, 1 safety car, 2 virtual safety car, 3 formation lap
    fia_flag=0,               # the player's flag: 0 none, 1 green, 2 blue, 3 yellow
    red_flags=0,              # red flag periods so far
    yellow_sectors=(),        # sectors (1 .. 3) with a yellow flag on a marshal post
    drs=False,                # True: pre-2026 rules (DRS). False: 2026 rules (overtake mode) or unknown
    penalties_s=0, corner_warnings=0, dt_pens=0, sg_pens=0,
    gap_ahead=None, gap_behind=None,      # s to the car one place ahead / behind, None when there is none
    ahead=None, behind=None,              # their car indexes
    cars={},                  # {car index: {"position", "pit_status", "pit_stops", "result_status", "lap",
                              #              "penalties", "lap_dist", "total_dist", "compound", "tyre_age"}}
    active_cars=0,
    compound="medium", tyre_age=0, wear=(), tyre_damage=0,     # wear: RL, RR, FL, FR in %
    dmg_front=0, dmg_rear=0, dmg_floor=0,                      # % (floor: worst of floor, diffuser, sidepod)
    fuel_laps=None,           # laps of fuel beyond the finish (the MFD number), None when unknown
    ers=None,                 # battery charge 0 .. 1, None when unknown
    weather=0,                # 0 clear, 1 light cloud, 2 overcast, 3 light rain, 4 heavy rain, 5 storm
    forecast=(),              # ((minutes from now, weather, rain %), ...) for this session
    time_left=0, session_minutes=0,
    pit_ideal=0, pit_latest=0, pit_rejoin=0,
    speed=None, throttle=None, brake=None, steer=None,
    laps=(),                  # the player's completed laps (lap history rows: time_ms, flags, tyre temps ...)
    fastest=None,             # (car index, ms) of the session's fastest lap
    events=(),                # game events since the last tick: (code, {details})
    timesheet=None,           # callable -> (our timesheet position, gap to P1 in s); practice / qualifying
    sector_deltas=None,       # callable -> (s1, s2, s3) in s, our sector times minus the car ahead's on the last
                              # lap both finished (+ = we are slower), or None
)


class Snapshot:
    def __init__(self, **fields):
        unknown = set(fields) - set(DEFAULTS)
        if unknown:
            raise TypeError(f"unknown snapshot field(s): {sorted(unknown)}")
        self.__dict__.update(DEFAULTS)
        self.__dict__.update(fields)

    def but(self, **fields):
        """A copy with some fields changed."""
        return Snapshot(**{**self.__dict__, **fields})

    @property
    def laps_left(self):
        """Laps still to finish, the current one included; None outside a race or before the data is in."""
        return self.total_laps - self.lap + 1 if self.total_laps > 0 and self.lap > 0 else None

    @property
    def max_wear(self):
        return max(self.wear) if self.wear else 0.0

    @property
    def started(self):
        """The lap clock is running (in a race: the lights have gone out)."""
        return self.lap >= 2 or self.lap_time_ms > 1000

    @property
    def finished(self):
        return self.result_status >= 3

    @property
    def in_pit(self):
        """In the pit lane or the pit box / garage."""
        return self.pit_status != 0

    @property
    def racing(self):
        """In a race, under way, on track and not under a safety car."""
        return (self.group == "race" and self.started and not self.finished and not self.in_pit
                and self.sc == 0)

    @property
    def on_straight(self):
        """Flat out in a straight line: the moment an engineer picks to talk. True when unknown."""
        if self.throttle is None or self.steer is None:
            return True
        return self.throttle >= 0.9 and abs(self.steer) <= 0.08 and (self.brake or 0) < 0.05

    def event(self, code):
        """Details of the first game event with this code in this tick, or None."""
        return next((d for c, d in self.events if c == code), None)


def _int(obj, name, default=0):
    try:
        return int(getattr(obj, name))
    except (AttributeError, TypeError, ValueError):
        return default


def _float(obj, name, default=0.0):
    try:
        return float(getattr(obj, name))
    except (AttributeError, TypeError, ValueError):
        return default


def _at(seq_owner, name, idx):
    try:
        return getattr(seq_owner, name)[idx]
    except Exception:
        return None


def _yellow_sectors(ses, track_len):
    """Sectors with a yellow marshal zone. () when the sector limits are not known."""
    s2, s3 = _float(ses, "m_sector2LapDistanceStart"), _float(ses, "m_sector3LapDistanceStart")
    if track_len <= 0 or not 0 < s2 < s3:
        return ()
    out = set()
    try:
        for zone in ses.m_marshalZones[:min(_int(ses, "m_numMarshalZones"), len(ses.m_marshalZones))]:
            if _int(zone, "m_zoneFlag") == 3:
                d = _float(zone, "m_zoneStart") * track_len
                out.add(1 if d < s2 else 2 if d < s3 else 3)
    except Exception:
        return ()
    return tuple(sorted(out))


def _drs_rules(mgr, ses, player):
    """True when the player's car runs pre-2026 rules (DRS, no overtake mode)."""
    tel2 = _at(getattr(mgr, "car_telemetry2", None), "m_carTelemetry2Data", player)
    if tel2 is not None and hasattr(tel2, "m_2026Regulations"):
        return _int(tel2, "m_2026Regulations", 1) == 0
    if ses is not None:           # no packet 16: go by the zones the session lists
        return _int(ses, "m_numDRSZones") > 0 and _int(ses, "m_numActiveAeroZonesFull") == 0
    return False


def _gap_s(lap):
    ms = _int(lap, "m_deltaToCarInFrontMinutesPart") * 60000 + _int(lap, "m_deltaToCarInFrontMSPart")
    return ms / 1000.0 if ms > 0 else None


def take(mgr, now=None, events=()):
    """Snapshot of a StateManager. `events`: game events (packet 3) since the last tick."""
    from state_mgmt.sessions import session_group

    s = Snapshot(t=time.time() if now is None else now, events=tuple(events))
    p = s.player = mgr.player_car_index
    st = _int(mgr.session, "m_sessionType") if mgr.session is not None else 0
    s.session_type = st
    s.group = "qualifying" if st == 18 else session_group(st)     # time trial: every lap is a push lap

    ses = mgr.session
    if ses is not None:
        s.total_laps = _int(ses, "m_totalLaps")
        s.track_len = _int(ses, "m_trackLength")
        s.sc = _int(ses, "m_safetyCarStatus")
        s.red_flags = _int(ses, "m_numRedFlagPeriods")
        s.weather = _int(ses, "m_weather")
        s.time_left = _int(ses, "m_sessionTimeLeft")
        s.session_minutes = _int(ses, "m_sessionDuration") // 60
        s.pit_ideal = _int(ses, "m_pitStopWindowIdealLap")
        s.pit_latest = _int(ses, "m_pitStopWindowLatestLap")
        s.pit_rejoin = _int(ses, "m_pitStopRejoinPosition")
        s.yellow_sectors = _yellow_sectors(ses, s.track_len)
    s.drs = _drs_rules(mgr, ses, p)
    if ses is not None:
        try:
            n = min(_int(ses, "m_numWeatherForecastSamples"), len(ses.m_weatherForecastSamples))
            s.forecast = tuple((_int(x, "m_timeOffset"), _int(x, "m_weather"), _int(x, "m_rainPercentage"))
                               for x in ses.m_weatherForecastSamples[:n] if _int(x, "m_sessionType") == st)
        except Exception:
            s.forecast = ()

    laps = getattr(mgr.lap_data, "m_lapData", None) if mgr.lap_data is not None else None
    me = None
    if laps is not None:
        try:
            me = laps[p]
        except Exception:
            me = None
    if me is not None:
        s.lap = _int(me, "m_currentLapNum")
        s.lap_dist = _float(me, "m_lapDistance", -1.0)
        s.lap_time_ms = _int(me, "m_currentLapTimeInMS")
        s.total_dist = _float(me, "m_totalDistance")
        s.sector = _int(me, "m_sector") + 1
        s.position = _int(me, "m_carPosition")
        s.grid = _int(me, "m_gridPosition")
        s.pit_status = _int(me, "m_pitStatus")
        s.pit_stops = _int(me, "m_numPitStops")
        s.driver_status = _int(me, "m_driverStatus", 4)
        s.result_status = _int(me, "m_resultStatus", 2)
        s.penalties_s = _int(me, "m_penalties")
        s.corner_warnings = _int(me, "m_cornerCuttingWarnings")
        s.dt_pens = _int(me, "m_numUnservedDriveThroughPens")
        s.sg_pens = _int(me, "m_numUnservedStopGoPens")
        s.gap_ahead = _gap_s(me) if s.position > 1 else None
        cars = {}
        try:
            for i, c in enumerate(laps):
                pos = _int(c, "m_carPosition")
                if pos <= 0:
                    continue
                status = _at(mgr.car_status, "m_carStatusData", i) if mgr.car_status is not None else None
                cars[i] = {"position": pos, "pit_status": _int(c, "m_pitStatus"), "pit_stops": _int(c, "m_numPitStops"),
                           "result_status": _int(c, "m_resultStatus", 2), "lap": _int(c, "m_currentLapNum"),
                           "penalties": _int(c, "m_penalties"), "lap_dist": _float(c, "m_lapDistance", -1.0),
                           "total_dist": _float(c, "m_totalDistance"),
                           "compound": TYRES.get(_int(status, "m_visualTyreCompound")) if status is not None else None,
                           "tyre_age": _int(status, "m_tyresAgeLaps") if status is not None else 0}
                if i != p and s.position > 0:
                    if pos == s.position - 1:
                        s.ahead = i
                    elif pos == s.position + 1:
                        s.behind = i
                        s.gap_behind = _gap_s(c)
        except Exception:
            pass
        s.cars = cars
        s.active_cars = (_int(mgr.participants, "m_numActiveCars") if mgr.participants is not None else 0) or len(cars)

    cs = _at(mgr.car_status, "m_carStatusData", p) if mgr.car_status is not None else None
    if cs is not None:
        s.compound = TYRES.get(_int(cs, "m_visualTyreCompound"), "medium")
        s.tyre_age = _int(cs, "m_tyresAgeLaps")
        s.fia_flag = _int(cs, "m_vehicleFiaFlags")
        if _float(cs, "m_fuelInTank") > 0:
            s.fuel_laps = _float(cs, "m_fuelRemainingLaps")
        store = _float(cs, "m_ersStoreEnergy", -1.0)
        if store >= 0 and hasattr(cs, "m_ersStoreEnergy"):
            mgr._radio_ers_capacity = max(getattr(mgr, "_radio_ers_capacity", ERS_MIN_CAPACITY_J), store)
            s.ers = store / mgr._radio_ers_capacity

    dmg = _at(mgr.car_damage, "m_carDamageData", p) if mgr.car_damage is not None else None
    if dmg is not None:
        try:
            s.wear = tuple(float(w) for w in dmg.m_tyresWear)
        except Exception:
            s.wear = ()
        try:
            s.tyre_damage = max(int(x) for x in dmg.m_tyresDamage)
        except Exception:
            s.tyre_damage = 0
        s.dmg_front = max(_int(dmg, "m_frontLeftWingDamage"), _int(dmg, "m_frontRightWingDamage"))
        s.dmg_rear = _int(dmg, "m_rearWingDamage")
        s.dmg_floor = max(_int(dmg, "m_floorDamage"), _int(dmg, "m_diffuserDamage"), _int(dmg, "m_sidepodDamage"))

    tel = _at(mgr.car_telemetry, "m_carTelemetryData", p) if mgr.car_telemetry is not None else None
    if tel is not None and hasattr(tel, "m_throttle"):
        s.speed = _int(tel, "m_speed")
        s.throttle = _float(tel, "m_throttle")
        s.brake = _float(tel, "m_brake")
        s.steer = _float(tel, "m_steer")

    try:
        s.laps = tuple(mgr._completed_laps(p))
    except Exception:
        s.laps = ()
    best = None
    for idx in list(getattr(mgr, "session_history", {}) or {}):
        ms, _lap = mgr._official_best(idx)
        if ms and (best is None or ms < best[1]):
            best = (idx, ms)
    s.fastest = best
    s.timesheet = mgr._timesheet_position
    s.sector_deltas = getattr(mgr, "radio_sector_deltas_ahead", None)
    return s
