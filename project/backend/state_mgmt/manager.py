from circuit_data.manager import CircuitDataManager
from state_mgmt.sessions import (frame_session_uid, packet_session_uid, session_name, session_group,
                                 latest_recorded_circuit, circuit_folder)
from state_mgmt import engineer_brain, setup_analysis, lap_debrief
from radio import lines as radio_lines, situations as radio_situations, snapshot as radio_snapshot
from radio.calls import IMPORTANT as RADIO_IMPORTANT, URGENT as RADIO_URGENT
from radio.director import RadioDirector, speech_seconds
from telemetry.f1_types import event as game_event
import app_paths
import math
import logging
import os
import json
import re
import time

logger = logging.getLogger(__name__)

# Weather mapping based on F1 UDP spec
WEATHER_MAP = {
    0: "Clear", 1: "Light Cloud", 2: "Overcast",
    3: "Light Rain", 4: "Heavy Rain", 5: "Storm"
}

TYRE_VISUAL_MAP = {
    16: "Soft", 17: "Medium", 18: "Hard", 7: "Inter", 8: "Wet"
}

# Track ID to name mapping based on F1 26 spec
TRACK_MAP = {
    0: "Melbourne", 2: "Shanghai", 3: "Sakhir", 4: "Catalunya",
    5: "Monaco", 6: "Montreal", 7: "Silverstone", 9: "Hungaroring",
    10: "Spa", 11: "Monza", 12: "Singapore", 13: "Suzuka",
    14: "Abu Dhabi", 15: "Texas", 16: "Brazil", 17: "Austria",
    19: "Mexico", 20: "Baku", 26: "Zandvoort", 27: "Imola",
    29: "Jeddah", 30: "Miami", 31: "Las Vegas", 32: "Losail",
    39: "Silverstone (Reverse)", 40: "Austria (Reverse)",
    41: "Zandvoort (Reverse)", 42: "Madrid",
}

# recording folder (circuit_Las_Vegas) -> track ID, by the rule the recorder names the folders with
FOLDER_TO_TRACK_ID = {circuit_folder(v).lower(): k for k, v in TRACK_MAP.items()}

# Red Bull Engineer Voice Clips Configuration
ENGINEER_VOICE_CLIPS = [
    {
        "id": "engineer_voice1",
        "title": "Radio Check & Telemetry Link",
        "filename": "engineer_voice1.mp3",
        "url": "/voice/engineer_voice1.mp3",
        "category": "radio_check",
        "text": "Radio check. Telemetry stream is active, tyres looking good.",
        "text_ko": "라디오 체크 완료, 막스. 텔레메트리 연결 정상 작동 중이며 타이어 상태 양호합니다.",
        "scenario": "세션 시작 & 라디오 체크 (Session Start / Radio Check)",
    },
    {
        "id": "engineer_voice2",
        "title": "Tyre Degradation & Stint Care",
        "filename": "engineer_voice2.mp3",
        "url": "/voice/engineer_voice2.mp3",
        "category": "tyre_management",
        "text": "Tyres looking good. Keep an eye on surface temps through the high-speed sections.",
        "text_ko": "타이어 상태 양호합니다. 고속 코너 구간 통과 시 표면 온도 상승에 유의하세요.",
        "scenario": "타이어 마모 & 스틴트 관리 (Tyre Management / Surface Temp)",
    },
    {
        "id": "engineer_voice3",
        "title": "Turn Kinematics & Apex Feedback",
        "filename": "engineer_voice3.mp3",
        "url": "/voice/engineer_voice3.mp3",
        "category": "corner_feedback",
        "text": "Focus on entry stability into Turn 1, good exit traction on throttle.",
        "text_ko": "1번 코너 진입 시 차량 안정성에 집중하고, 탈출 시 스로틀 트랙션을 살려주세요.",
        "scenario": "코너 진입 및 정점 탈출 트랙션 피드백 (Apex Stability & Exit Traction)",
    },
    {
        "id": "engineer_voice4",
        "title": "Box Window & Pit Strategy",
        "filename": "engineer_voice4.mp3",
        "url": "/voice/engineer_voice4.mp3",
        "category": "box_window",
        "text": "Box this lap, box this lap. Confirm we are boxing.",
        "text_ko": "이번 랩에 피트인하세요, 박스 이번 랩입니다. 피트스톱 확인 바랍니다.",
        "scenario": "피트 스톱 윈도우 오픈 (Box Window Open)",
    },
    {
        "id": "engineer_voice5",
        "title": "Pace Delta & Sector Performance",
        "filename": "engineer_voice5.mp3",
        "url": "/voice/engineer_voice5.mp3",
        "category": "pace_delta",
        "text": "Pace is very strong, delta is positive. Keep this rhythm.",
        "text_ko": "페이스가 매우 좋습니다. 델타 타임 단축 중입니다. 이 템포를 유지하세요.",
        "scenario": "페이스 델타 및 섹터 기록 단축 (Pace Delta / Faster Sector)",
    },
]



def safe_float(val, default=0.0):
    """Safely convert a value to float, handling NaN and invalid values."""
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return default
        return f
    except (ValueError, TypeError):
        return default


def safe_int(val, default=0):
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return default
        return int(f)
    except (ValueError, TypeError):
        return default


def clamp_percent(raw_float, scale=100):
    """
    Clamp a float (expected 0.0~1.0) to an integer percentage (0~100).
    """
    f = safe_float(raw_float, 0.0)
    val = int(round(f * scale))
    return max(0, min(scale, val))


def speed_to_gear(spd_kph):
    if spd_kph < 60:
        return 1
    if spd_kph < 100:
        return 2
    if spd_kph < 135:
        return 3
    if spd_kph < 170:
        return 4
    if spd_kph < 205:
        return 5
    if spd_kph < 240:
        return 6
    if spd_kph < 280:
        return 7
    return 8


def speed_and_gear_to_rpm(spd_kph, gear):
    if spd_kph <= 5:
        return 4200
    gear_max_speeds = {1: 95, 2: 130, 3: 165, 4: 200, 5: 235, 6: 270, 7: 305, 8: 350}
    max_spd = gear_max_speeds.get(max(1, gear), 320)
    ratio = max(0.45, min(1.0, spd_kph / float(max_spd)))
    return int(round(7500 + ratio * 5500))


class StateManager:
    SAMPLES_PER_LAP = 300
    RIVAL_LAPS_KEPT = 12     # laps kept of every other car (its best one always stays); the driver's are all kept
    LAP_START_M = 300.0      # the tyre wear at the start of a lap is read in its first metres only
    RIVAL_TRACE_GAP_M = 60.0 # a rival's trace covers a corner when it has a point this near its entry and its exit
    _manifest_cache = None   # voice manifest: {"checked", "mtime", "clips"}, shared by every manager

    def __init__(self, auto_preload=True):
        self.session = None
        self.participants = None
        self.lap_data = None
        self.car_setups = None
        self.car_telemetry = None
        self.car_telemetry2 = None       # packet 16: active aero / overtake mode, and which rules the car runs
        self.car_status = None
        self.car_damage = None
        self.motion = None
        self.track_corner_profile = None

        self.player_car_index = 0

        self.lap_history = {i: [] for i in range(24)}
        self.telemetry_buffer = {i: [] for i in range(24)}
        self.current_laps = {i: 0 for i in range(24)}
        self.last_recorded_distance = {i: -1.0 for i in range(24)}
        self._car_kinematics = {}

        # Session History data from Packet 11 (official game data per car)
        self.session_history = {}  # {car_idx: PacketSessionHistoryData or dict-like}

        # Circuit Data
        self.circuit_data_manager = CircuitDataManager()
        self.current_track_id = 4
        self.reference_track = self.circuit_data_manager.get_reference_track(4)
        self.circuit_corners = self.circuit_data_manager.get_corners(4)
        self._preloaded_track_ids = set()

        # Voice & Radio Briefing State
        self.voice_persona = 'redbull'
        self._last_voice_trigger_time = 0.0
        self._triggered_voice_conditions = set()
        self._current_voice_event = None
        self._debrief_prev_turn = None   # turn named by the last lap debrief (qualifying: "still costing us")
        self._radio = RadioDirector()    # situation calls: start, positions, gaps, pit, flags ... (backend/radio)
        self._race_pace_lap = -99        # lap of the last race call about a slower lap
        self._tyre_deg_lap = -99         # lap of the last high-wear call (the wear report then waits a lap)
        self._radio_events = []          # game events (packet 3) since the last radio tick: (code, details)
        self._radio_seq = 0              # counts the director's calls (part of their event id)

        # Session identity (m_sessionUID in every packet header, m_sessionType in the Session packet).
        # Lap history, references and radio state belong to ONE session; a new UID starts fresh.
        self.session_uid = None
        self._preloaded_session_uid = None

        # Per-lap extras for the player (live): safety car / pit flags, tyre temperature averages,
        # gaps at the end of the lap. Feed tyre-wear calls, pace calls and the Q&A answers.
        self._lap_flags = {}       # {lap: {"sc": bool, "pit": bool}}
        self._lap_tyre_acc = {}    # {lap: {"surf": [4], "inner": [4], "n": int}}
        self._lap_start_wear = {}  # {car_idx: average tyre wear at the start of its current lap}

        if auto_preload:
            try:
                # Whatever was recorded last and is still on disk (a deleted circuit folder is skipped).
                data_dir = app_paths.DATA_DIR
                self.preload_circuit_laps(latest_recorded_circuit(data_dir))
            except Exception as e:
                logger.warning(f"Initial preload skipped: {e}")

    def update(self, packet_id, packet):
        """
        Updates the internal state with the latest packet data.
        """
        if packet is None:
            return

        if hasattr(packet, "m_header") and hasattr(packet.m_header, "m_playerCarIndex"):
            p_idx = packet.m_header.m_playerCarIndex
            if 0 <= p_idx < 24:
                self.player_car_index = p_idx

        uid = getattr(getattr(packet, "m_header", None), "m_sessionUID", None)
        uid = str(uid) if uid else None
        if uid and uid != self.session_uid:
            # Keep laps preloaded for exactly this session (replay); anything else is another session.
            if self._preloaded_session_uid != uid:
                self._reset_session_state()
            logger.info(f"Session changed: {self.session_uid} -> {uid}")
            self.session_uid = uid

        if packet_id == 0:
            self.motion = packet
        elif packet_id == 1:
            self.session = packet
            t_id = safe_int(getattr(self.session, "m_trackId", -1), -1)
            if t_id != -1 and t_id != self.current_track_id:
                self.current_track_id = t_id
                self.reference_track = self.circuit_data_manager.get_reference_track(self.current_track_id)
                self.circuit_corners = self.circuit_data_manager.get_corners(self.current_track_id)
                logger.info(f"Track changed to {self.current_track_id}, loaded {len(self.circuit_corners)} corners and {len(self.reference_track)} reference points.")
                if t_id not in self._preloaded_track_ids:
                    t_name = TRACK_MAP.get(t_id, "")
                    if t_name:
                        # only laps already recorded in THIS session (e.g. after an app restart)
                        self.preload_circuit_laps(circuit_folder(t_name), player_idx=self.player_car_index,
                                                  session_uid=self.session_uid)
        elif packet_id == 2:
            self.lap_data = packet
            self._update_live_kinematics()
            self._track_lap_flags()
            self._process_lap_transitions()
            self._buffer_telemetry()
        elif packet_id == 3:
            code, details = game_event.decode(packet)
            if code == "FLBK":
                self._radio.reset()            # a flashback rewinds the session: the radio starts from a new baseline
                self._radio_events = []
            elif code in self.RADIO_EVENT_CODES:
                self._radio_events = (self._radio_events + [(code, details)])[-40:]
        elif packet_id == 4:
            self.participants = packet
        elif packet_id == 5:
            self.car_setups = packet
        elif packet_id == 6:
            self.car_telemetry = packet
            self._accumulate_tyre_temps()
            self._buffer_telemetry()
        elif packet_id == 7:
            self.car_status = packet
        elif packet_id == 10:
            self.car_damage = packet
        elif packet_id == 16:
            self.car_telemetry2 = packet
        elif packet_id == 11:
            car_idx = getattr(packet, "m_carIdx", None)
            if car_idx is not None:
                # Only overwrite preloaded session history if the incoming packet has at least as many valid laps
                existing = self.session_history.get(car_idx)
                new_valid = sum(1 for i in range(getattr(packet, "m_numLaps", 0)) if i < len(packet.m_lapHistoryData) and getattr(packet.m_lapHistoryData[i], "m_lapTimeInMS", 0) > 0)
                old_valid = sum(1 for i in range(getattr(existing, "m_numLaps", 0)) if i < len(existing.m_lapHistoryData) and getattr(existing.m_lapHistoryData[i], "m_lapTimeInMS", 0) > 0) if existing else -1
                if new_valid >= old_valid:
                    self.session_history[car_idx] = packet

    def _player_lap_num(self):
        try:
            return safe_int(self.lap_data.m_lapData[self.player_car_index].m_currentLapNum, 0)
        except Exception:
            return 0

    def _track_lap_flags(self):
        """Mark the player's current lap if a safety car / VSC is out or the car is in the pit lane."""
        lap_num = self._player_lap_num()
        if lap_num <= 0:
            return
        flags = self._lap_flags.setdefault(lap_num, {"sc": False, "pit": False})
        try:
            pl = self.lap_data.m_lapData[self.player_car_index]
            if safe_int(getattr(pl, "m_pitStatus", 0)) != 0 or safe_int(getattr(pl, "m_pitLaneTimerActive", 0)):
                flags["pit"] = True
        except Exception:
            pass
        if self.session is not None and safe_int(getattr(self.session, "m_safetyCarStatus", 0)) in (1, 2):
            flags["sc"] = True  # 1 = full safety car, 2 = virtual safety car
        try:
            if safe_int(getattr(self.lap_data.m_lapData[self.player_car_index], "m_currentLapInvalid", 0)):
                flags["invalid"] = True   # deleted lap (track limits): never a best or a reference
        except Exception:
            pass

    def _accumulate_tyre_temps(self):
        lap_num = self._player_lap_num()
        if lap_num <= 0 or not self.car_telemetry:
            return
        try:
            t = self.car_telemetry.m_carTelemetryData[self.player_car_index]
            surf = [safe_float(x) for x in t.m_tyresSurfaceTemperature]
            inner = [safe_float(x) for x in t.m_tyresInnerTemperature]
        except Exception:
            return
        if len(surf) != 4 or max(surf) <= 0:
            return
        acc = self._lap_tyre_acc.setdefault(lap_num, {"surf": [0.0] * 4, "inner": [0.0] * 4, "n": 0})
        acc["surf"] = [a + b for a, b in zip(acc["surf"], surf)]
        acc["inner"] = [a + b for a, b in zip(acc["inner"], inner)]
        acc["n"] += 1

    def _player_setup_dict(self):
        if not (self.car_setups and hasattr(self.car_setups, "m_carSetups")):
            return {}
        try:
            cs = self.car_setups.m_carSetups[self.player_car_index]
        except Exception:
            return {}
        names = [f[0] for f in getattr(cs, "_fields_", [])] or [k for k in vars(cs) if k.startswith("m_")]
        out = {}
        for n in names:
            v = getattr(cs, n, None)
            out[n] = round(v, 2) if isinstance(v, float) else v
        return out

    def _player_lap_extras(self, lap_num):
        """Extras stored on a completed player lap (tyre order everywhere: RL, RR, FL, FR)."""
        extras = {"flags": dict(self._lap_flags.get(lap_num, {"sc": False, "pit": False}))}
        acc = self._lap_tyre_acc.pop(lap_num, None)
        if acc and acc["n"] > 0:
            extras["tyre_surface_avg"] = [round(v / acc["n"], 1) for v in acc["surf"]]
            extras["tyre_inner_avg"] = [round(v / acc["n"], 1) for v in acc["inner"]]
        if self.car_damage and hasattr(self.car_damage, "m_carDamageData"):
            try:
                extras["tyres_wear"] = [round(safe_float(w), 2) for w in
                                        self.car_damage.m_carDamageData[self.player_car_index].m_tyresWear]
            except Exception:
                pass
        try:
            pl = self.lap_data.m_lapData[self.player_car_index]
            extras["gap_ahead_ms"] = (safe_int(getattr(pl, "m_deltaToCarInFrontMinutesPart", 0)) * 60000
                                      + safe_int(getattr(pl, "m_deltaToCarInFrontMSPart", 0)))
            extras["gap_leader_ms"] = (safe_int(getattr(pl, "m_deltaToRaceLeaderMinutesPart", 0)) * 60000
                                       + safe_int(getattr(pl, "m_deltaToRaceLeaderMSPart", 0)))
            extras["position"] = safe_int(getattr(pl, "m_carPosition", 0))
        except Exception:
            pass
        setup = self._player_setup_dict()
        if setup:
            extras["setup"] = setup
        return extras

    def _reset_session_state(self):
        """Forget everything that belongs to the previous session."""
        # its last packets too: the wear, the names and the safety car of the old session would be taken for the
        # new one's until the game sends them again (the names only every 5 s)
        self.session = self.participants = self.lap_data = self.car_setups = None
        self.car_telemetry = self.car_telemetry2 = self.car_status = self.car_damage = self.motion = None
        self._car_kinematics = {}
        self.lap_history = {i: [] for i in range(24)}
        self.telemetry_buffer = {i: [] for i in range(24)}
        self.current_laps = {i: 0 for i in range(24)}
        self.last_recorded_distance = {i: -1.0 for i in range(24)}
        self.session_history = {}
        self._triggered_voice_conditions = set()
        self._current_voice_event = None
        self._last_voice_trigger_time = 0.0
        self._debrief_prev_turn = None
        self._radio.reset()
        self._race_pace_lap = -99
        self._tyre_deg_lap = -99
        self._radio_events = []
        self._radio_ers_capacity = radio_snapshot.ERS_MIN_CAPACITY_J
        self._preloaded_session_uid = None
        self._lap_flags = {}
        self._lap_tyre_acc = {}
        self._lap_start_wear = {}

    @property
    def session_type(self):
        return safe_int(getattr(self.session, "m_sessionType", 0), 0) if self.session else 0

    def get_session_info(self):
        t = self.session_type
        return {"uid": self.session_uid, "type": t, "name": session_name(t), "group": session_group(t)}

    def _is_packet_fresh(self, pkt, ref_pkt, max_frame_diff=15):
        if not pkt or not ref_pkt:
            return False
        f1 = getattr(getattr(pkt, "m_header", None), "m_frameIdentifier", None)
        f2 = getattr(getattr(ref_pkt, "m_header", None), "m_frameIdentifier", None)
        if f1 is None or f2 is None:
            return True
        return abs(int(f1) - int(f2)) <= max_frame_diff

    def _update_live_kinematics(self):
        """
        Update derived kinematics from Packet 2 (LapData) + reference_track
        so if Packet 6 (CarTelemetry) or Packet 0 (Motion) had dropped frames in replay/UDP,
        live speed, gear, rpm, throttle, brake, and position remain accurate and dynamic.
        """
        if not self.lap_data:
            return
        now = time.time()
        p6_fresh = self._is_packet_fresh(self.car_telemetry, self.lap_data, max_frame_diff=15)
        p0_fresh = self._is_packet_fresh(self.motion, self.lap_data, max_frame_diff=15)

        for i in range(24):
            lap = self.lap_data.m_lapData[i]
            if lap.m_resultStatus < 2:
                continue
            curr_dist = safe_float(lap.m_lapDistance, -1.0)
            curr_lap_ms = safe_int(lap.m_currentLapTimeInMS, 0)
            if curr_dist < 0:
                continue

            prev = self._car_kinematics.get(i)
            ref_pt = self.circuit_data_manager.interpolate_point(self.current_track_id, curr_dist)
            curv = ref_pt.get("curv", 0.0)

            tele = self.car_telemetry.m_carTelemetryData[i] if self.car_telemetry else None
            mot = self.motion.m_carMotionData[i] if self.motion else None

            if p6_fresh and tele and safe_int(tele.m_speed, 0) > 5:
                spd = safe_int(tele.m_speed, 0)
                gear = safe_int(tele.m_gear, speed_to_gear(spd))
                rpm = safe_int(tele.m_engineRPM, speed_and_gear_to_rpm(spd, gear))
                thr = clamp_percent(tele.m_throttle)
                brk = clamp_percent(tele.m_brake)
                brk_est = False
                steer = round(safe_float(tele.m_steer, 0.0), 3)
            elif prev and abs(curr_dist - prev["dist"]) > 0.3 and curr_dist > prev["dist"]:
                dd = curr_dist - prev["dist"]
                dt_ms = curr_lap_ms - prev["lap_ms"]
                dt = (dt_ms / 1000.0) if 40 <= dt_ms <= 5000 else max(0.05, now - prev["ts"])
                raw_spd = (dd / dt) * 3.6 if dt > 0.02 else prev["speed"]
                raw_spd = max(45.0, min(352.0, raw_spd))
                spd = int(round(0.6 * raw_spd + 0.4 * prev["speed"]))
                dv_ms = (spd - prev["speed"]) / 3.6
                accel = dv_ms / max(0.08, dt)
                gear = speed_to_gear(spd)
                rpm = speed_and_gear_to_rpm(spd, gear)
                # No fresh CarTelemetry: brake is guessed from deceleration, which also fires on a
                # plain lift at high speed (drag), so it is flagged and never used for braking calls.
                brk_est = True
                if accel < -2.0:
                    brk = max(5, min(100, int(round((-accel - 1.5) / 28.0 * 100))))
                    thr = 0
                elif accel < -0.5:
                    brk = 0
                    thr = max(0, min(40, int(round((accel + 2.0) / 2.0 * 30))))
                else:
                    brk = 0
                    drag_factor = (spd / 320.0) ** 2
                    thr = max(15, min(100, int(round((accel / 8.0 + drag_factor) * 95))))
                steer = max(-1.0, min(1.0, round(curv * 35.0, 3)))
            elif prev:
                spd = prev["speed"]
                gear = prev["gear"]
                rpm = prev["rpm"]
                thr = prev["throttle"]
                brk = prev["brake"]
                brk_est = prev.get("brk_est", False)
                steer = prev["steer"]
            else:
                spd = safe_int(tele.m_speed, 0) if tele else 0
                gear = safe_int(tele.m_gear, 1) if tele else 1
                rpm = safe_int(tele.m_engineRPM, 4500) if tele else 4500
                thr = clamp_percent(tele.m_throttle) if tele else 0
                brk = clamp_percent(tele.m_brake) if tele else 0
                brk_est = False
                steer = round(safe_float(tele.m_steer, 0.0), 3) if tele else 0.0

            if p0_fresh and mot and (abs(safe_float(mot.m_worldPositionX)) > 1.0 or abs(safe_float(mot.m_worldPositionZ)) > 1.0):
                x = round(safe_float(mot.m_worldPositionX), 2)
                z = round(safe_float(mot.m_worldPositionZ), 2)
                g_lat = round(safe_float(mot.m_gForceLateral) / 1000.0, 2)
                g_lon = round(safe_float(mot.m_gForceLongitudinal) / 1000.0, 2)
            else:
                x = ref_pt["x"]
                z = ref_pt["z"]
                v_ms = spd / 3.6
                g_lat = round(max(-5.5, min(5.5, (v_ms * v_ms * curv) / 9.81)), 2)
                g_lon = 0.0

            if abs(g_lat) < 0.15 and abs(curv) > 0.002 and spd > 60:
                v_ms = spd / 3.6
                g_lat = round(max(-5.5, min(5.5, (v_ms * v_ms * curv) / 9.81)), 2)

            if not prev or abs(curr_dist - prev["dist"]) > 0.3 or p6_fresh:
                self._car_kinematics[i] = {
                    "dist": curr_dist,
                    "lap_ms": curr_lap_ms,
                    "ts": now,
                    "speed": spd,
                    "gear": gear,
                    "rpm": rpm,
                    "throttle": thr,
                    "brake": brk,
                    "brk_est": brk_est,
                    "steer": steer,
                    "x": x,
                    "z": z,
                    "g_lat": g_lat,
                    "g_lon": g_lon,
                }

    def _build_points_from_segment(self, seg, track_id):
        """Convert a contiguous list of raw frame dicts for a car into rich telemetry points."""
        if not seg:
            return []

        raw_spds = []
        for i, item in enumerate(seg):
            if item["p6_fresh"] and item["td"].get("m_speed", 0) > 5:
                raw_spds.append(float(item["td"]["m_speed"]))
            else:
                i0 = max(0, i - 1)
                i1 = min(len(seg) - 1, i + 1)
                dd = seg[i1]["dist"] - seg[i0]["dist"]
                dt_ms = seg[i1]["lap_time_ms"] - seg[i0]["lap_time_ms"]
                dt = (dt_ms / 1000.0) if 40 <= dt_ms <= 10000 else (seg[i1]["ts"] - seg[i0]["ts"])
                spd = (dd / dt) * 3.6 if dt > 0.04 and dd > 0 else (raw_spds[-1] if raw_spds else 185.0)
                raw_spds.append(max(45.0, min(352.0, spd)))

        # 3-point smoothing filter
        sm_spds = []
        for i in range(len(raw_spds)):
            w = raw_spds[max(0, i - 1):min(len(raw_spds), i + 2)]
            sm_spds.append(sum(w) / len(w))

        track_len = 4664 if track_id == 4 else (4318 if track_id == 17 else 3337)
        points = []
        for i, item in enumerate(seg):
            dist = item["dist"]
            ref_pt = self.circuit_data_manager.interpolate_point(track_id, dist)
            curv = ref_pt.get("curv", 0.0)
            spd = int(round(sm_spds[i]))

            i0 = max(0, i - 1)
            i1 = min(len(seg) - 1, i + 1)
            dv = (sm_spds[i1] - sm_spds[i0]) / 3.6
            dt_ms = seg[i1]["lap_time_ms"] - seg[i0]["lap_time_ms"]
            dt = (dt_ms / 1000.0) if 40 <= dt_ms <= 10000 else (seg[i1]["ts"] - seg[i0]["ts"])
            accel = dv / dt if dt > 0.04 else 0.0

            if item["p6_fresh"] and item["td"].get("m_speed", 0) > 5:
                gear = safe_int(item["td"].get("m_gear"), speed_to_gear(spd))
                if gear <= 0:
                    gear = speed_to_gear(spd)
                thr = clamp_percent(item["td"].get("m_throttle", 0))
                brk = clamp_percent(item["td"].get("m_brake", 0))
                brk_est = False
                steer = round(safe_float(item["td"].get("m_steer", 0)), 3)
            else:
                gear = speed_to_gear(spd)
                brk_est = True
                if accel < -2.0:
                    brk = max(5, min(100, int(round((-accel - 1.5) / 28.0 * 100))))
                    thr = 0
                elif accel < -0.5:
                    brk = 0
                    thr = max(0, min(40, int(round((accel + 2.0) / 2.0 * 30))))
                else:
                    brk = 0
                    drag_factor = (spd / 320.0) ** 2
                    thr = max(15, min(100, int(round((accel / 8.0 + drag_factor) * 95))))
                steer = max(-1.0, min(1.0, round(curv * 35.0, 3)))

            md = item.get("md", {})
            if item["p0_fresh"] and (abs(safe_float(md.get("m_worldPositionX", 0))) > 1.0 or abs(safe_float(md.get("m_worldPositionZ", 0))) > 1.0):
                x = round(safe_float(md.get("m_worldPositionX", 0)), 2)
                z = round(safe_float(md.get("m_worldPositionZ", 0)), 2)
                g_lat = round(safe_float(md.get("m_gForceLateral", 0)) / 1000.0, 2)
            else:
                x, z = ref_pt["x"], ref_pt["z"]
                v_ms = spd / 3.6
                g_lat = round(max(-5.5, min(5.5, (v_ms * v_ms * curv) / 9.81)), 2)

            if abs(g_lat) < 0.15 and abs(curv) > 0.002 and spd > 60:
                v_ms = spd / 3.6
                g_lat = round(max(-5.5, min(5.5, (v_ms * v_ms * curv) / 9.81)), 2)

            pt = {
                "distance_m": round(dist, 1),
                "sector": self._get_sector_name(dist, track_len),
                "speed": spd,
                "gear": gear,
                "throttle": thr,
                "brake": brk,
                "steer": steer,
                "x": x,
                "z": z,
                "g_lat": g_lat,
            }
            lap_clock = safe_int(item.get("lap_time_ms"), 0)      # the lap clock at this point: exact lap deltas
            if lap_clock > 0:
                pt["t"] = lap_clock
            if brk_est and brk > 0:
                pt["brk_est"] = True
            points.append(pt)
        return points

    def preload_circuit_laps(self, circuit_folder_or_name, player_idx=None, session_uid=None):
        """
        Preload completed lap telemetry, official session history, and corner analysis
        from recorded jsonl files (with disk caching for instant startup).
        With session_uid, only that session's frames are used and laps are keyed by the game's
        own lap number (recorded files can mix several sessions).
        """
        session_uid = str(session_uid) if session_uid else None
        self._preloaded_session_uid = session_uid
        if not circuit_folder_or_name:
            return

        base_dir = app_paths.BACKEND_DIR
        data_dir = os.path.join(base_dir, "data")

        folder = circuit_folder_or_name if circuit_folder_or_name.startswith("circuit_") else f"circuit_{circuit_folder_or_name}"
        circuit_path = os.path.join(data_dir, folder)
        if not os.path.exists(circuit_path):
            return

        track_id = FOLDER_TO_TRACK_ID.get(folder.lower(), -1)

        if track_id != -1:
            self.current_track_id = track_id
            self.circuit_corners = self.circuit_data_manager.get_corners(track_id)
            self.reference_track = self.circuit_data_manager.get_reference_track(track_id)
            self._preloaded_track_ids.add(track_id)

        # Discover lap files
        lap_files = []
        latest_mtime = 0.0
        for fname in os.listdir(circuit_path):
            if fname.startswith("lap") and fname.endswith(".jsonl"):
                fpath = os.path.join(circuit_path, fname)
                fsize = os.path.getsize(fpath)
                if fsize > 1000:
                    m = re.search(r'lap(\d+)\.jsonl', fname)
                    lap_num = int(m.group(1)) if m else 0
                    lap_files.append((lap_num, fpath))
                    latest_mtime = max(latest_mtime, os.path.getmtime(fpath))
        lap_files.sort(key=lambda x: x[0])

        cache_name = f"_parsed_laps_cache_v3_{session_uid}.json" if session_uid else "_parsed_laps_cache_v3.json"
        cache_path = os.path.join(circuit_path, cache_name)
        if os.path.exists(cache_path):
            try:
                if not lap_files or os.path.getmtime(cache_path) >= latest_mtime:
                    with open(cache_path, "r", encoding="utf-8") as cf:
                        cached = json.load(cf)
                    if self._cache_fits_track(cached, track_id):
                        self._apply_cached_preload(cached, player_idx)
                        logger.info(f"Loaded pre-parsed lap & corner cache from {cache_path}")
                        return
                    logger.info(f"{cache_path} was analysed with another track's corners: reading the laps again")
            except Exception as e:
                logger.warning(f"Failed to read cache {cache_path}: {e}")

        if not lap_files:
            return

        # Parse jsonl files
        session_hist_raw = {}  # {car_idx: dict}
        last_lap_ms_by_file_lap = {}  # {lap_num: ms}
        raw_segments_by_lap = {}  # {lap_num: {car_idx: best_seg}}
        wear_by_lap = {}  # {lap_num: float}
        detected_player = player_idx if player_idx is not None else self.player_car_index
        ahead_car_idx = 0
        leader_car_idx = 0

        # Parse units: legacy = one unit per lap file; session mode = one unit per game lap number
        # of that session, gathered across files in recording order.
        if session_uid:
            by_lap = {}
            for _, fpath in lap_files:
                with open(fpath, "r", encoding="utf-8") as f:
                    for line in f:
                        try:
                            ent = json.loads(line)
                        except Exception:
                            continue
                        d0 = ent.get("data", {})
                        if frame_session_uid(d0) != session_uid:
                            continue
                        try:
                            pidx = int(d0["packet_id_1"]["m_header"]["m_playerCarIndex"])
                            gl = int(d0["packet_id_2"]["m_lapData"][pidx]["m_currentLapNum"])
                        except Exception:
                            continue
                        if gl > 0:
                            by_lap.setdefault(gl, []).append(line)
            units = [(gl, None, by_lap[gl]) for gl in sorted(by_lap)]
        else:
            units = [(lap_num, fpath, None) for lap_num, fpath in lap_files]

        for lap_num, fpath, unit_lines in units:
            try:
                if unit_lines is not None:
                    lines = unit_lines
                else:
                    with open(fpath, "r", encoding="utf-8") as f:
                        lines = f.readlines()

                car_segments = {}  # {c_idx: [curr_seg, ...]}
                car_curr_seg = {}
                car_last_dist = {}
                wear_start, wear_end = None, None

                for line in lines:
                    entry = json.loads(line)
                    ts = safe_float(entry.get("timestamp", 0))
                    d = entry.get("data", {})
                    p1 = d.get("packet_id_1", {})
                    p2 = d.get("packet_id_2", {})
                    p6 = d.get("packet_id_6", {})
                    p0 = d.get("packet_id_0", {})
                    p10 = d.get("packet_id_10", {})
                    p11 = d.get("packet_id_11", {})

                    # Recorder snapshots can carry stale packets from a previous session
                    if session_uid and packet_session_uid(p11) not in (None, session_uid):
                        p11 = {}
                    if p11 and "m_carIdx" in p11:
                        c11 = p11["m_carIdx"]
                        old_p11 = session_hist_raw.get(c11)
                        new_v = sum(1 for h in p11.get("m_lapHistoryData", []) if h.get("m_lapTimeInMS", 0) > 0)
                        old_v = sum(1 for h in old_p11.get("m_lapHistoryData", []) if h.get("m_lapTimeInMS", 0) > 0) if old_p11 else -1
                        if new_v >= old_v:
                            session_hist_raw[c11] = p11

                    hdr_p = p1.get("m_header", {}).get("m_playerCarIndex")
                    if hdr_p is not None and 0 <= hdr_p < 24:
                        detected_player = hdr_p

                    p2_list = p2.get("m_lapData", [])
                    p6_list = p6.get("m_carTelemetryData", [])
                    p0_list = p0.get("m_carMotionData", [])
                    p10_list = p10.get("m_carDamageData", [])

                    if not p2_list or not p6_list:
                        continue

                    if detected_player < len(p2_list):
                        pld = p2_list[detected_player]
                        ms_prev = safe_int(pld.get("m_lastLapTimeInMS", 0))
                        if ms_prev > 0 and lap_num > 1:
                            last_lap_ms_by_file_lap[lap_num - 1] = ms_prev

                        p_pos = safe_int(pld.get("m_carPosition", 1), 1)
                        target_ahead_pos = 2 if p_pos == 1 else p_pos - 1
                        for ci, cld in enumerate(p2_list):
                            cpos = safe_int(cld.get("m_carPosition", 0))
                            if cpos == target_ahead_pos:
                                ahead_car_idx = ci
                            if cpos == 1:
                                leader_car_idx = ci
                        if leader_car_idx == detected_player:
                            leader_car_idx = ahead_car_idx

                    if detected_player < len(p10_list):
                        tw = p10_list[detected_player].get("m_tyresWear", [])
                        if tw and len(tw) == 4:
                            avg_w = sum(safe_float(x) for x in tw) / 4.0
                            if avg_w > 0:
                                if wear_start is None:
                                    wear_start = avg_w
                                wear_end = avg_w

                    p2_frame = p2.get("m_header", {}).get("m_frameIdentifier", 0)
                    p6_frame = p6.get("m_header", {}).get("m_frameIdentifier", -999)
                    p0_frame = p0.get("m_header", {}).get("m_frameIdentifier", -999)
                    p6_fresh = abs(int(p2_frame) - int(p6_frame)) <= 15
                    p0_fresh = abs(int(p2_frame) - int(p0_frame)) <= 15

                    for ci in {detected_player, ahead_car_idx, leader_car_idx}:
                        if ci >= len(p2_list) or ci >= len(p6_list):
                            continue
                        ld = p2_list[ci]
                        td = p6_list[ci]
                        md = p0_list[ci] if ci < len(p0_list) else {}
                        dist = safe_float(ld.get("m_lapDistance", -1.0), -1.0)
                        if dist < 0:
                            continue

                        prev_d = car_last_dist.get(ci, -9999.0)
                        c_seg = car_curr_seg.setdefault(ci, [])
                        if dist < prev_d - 500:
                            if len(c_seg) >= 30:
                                car_segments.setdefault(ci, []).append(c_seg)
                            c_seg = []
                            car_curr_seg[ci] = c_seg

                        if c_seg and dist <= c_seg[-1]["dist"] + 0.5:
                            continue

                        c_seg.append({
                            "ts": ts,
                            "dist": dist,
                            "lap_time_ms": safe_int(ld.get("m_currentLapTimeInMS", 0)),
                            "p6_fresh": p6_fresh,
                            "p0_fresh": p0_fresh,
                            "td": td,
                            "md": md,
                        })
                        car_last_dist[ci] = dist

                for ci, c_seg in car_curr_seg.items():
                    if len(c_seg) >= 30:
                        car_segments.setdefault(ci, []).append(c_seg)

                best_by_car = {}
                for ci, seg_list in car_segments.items():
                    if seg_list:
                        best_by_car[ci] = max(seg_list, key=lambda s: len(s))

                if detected_player in best_by_car and len(best_by_car[detected_player]) >= 40:
                    raw_segments_by_lap[lap_num] = best_by_car
                    if wear_start is not None and wear_end is not None and wear_end >= wear_start:
                        wear_by_lap[lap_num] = round(wear_end - wear_start, 2)
            except Exception as e:
                logger.error(f"Error parsing {fpath or f'lap {lap_num}'} in preload: {e}")

        # Build official lap times from session_history (packet_id_11) or fallback
        player_p11 = session_hist_raw.get(detected_player, {})
        p11_laps = player_p11.get("m_lapHistoryData", [])

        loaded_laps = []
        ahead_loaded_laps = []
        leader_loaded_laps = []
        best_time_ms = float("inf")

        for lap_num in sorted(raw_segments_by_lap.keys()):
            best_by_car = raw_segments_by_lap[lap_num]
            p_seg = best_by_car.get(detected_player, [])
            a_seg = best_by_car.get(ahead_car_idx, [])
            l_seg = best_by_car.get(leader_car_idx, [])

            p_points = self._build_points_from_segment(p_seg, self.current_track_id)
            a_points = self._build_points_from_segment(a_seg, self.current_track_id) if a_seg else []
            l_points = self._build_points_from_segment(l_seg, self.current_track_id) if l_seg else []

            if not p_points:
                continue

            # Determine official lap time & sector times
            lap_ms = 0
            s1_str, s2_str, s3_str = "-", "-", "-"
            if lap_num - 1 < len(p11_laps):
                lh = p11_laps[lap_num - 1]
                lap_ms = safe_int(lh.get("m_lapTimeInMS", 0))
                s1_ms = self._get_sector_time_ms(safe_int(lh.get("m_sector1TimeMSPart", 0)), safe_int(lh.get("m_sector1TimeMinutes", 0)))
                s2_ms = self._get_sector_time_ms(safe_int(lh.get("m_sector2TimeMSPart", 0)), safe_int(lh.get("m_sector2TimeMinutes", 0)))
                s3_ms = self._get_sector_time_ms(safe_int(lh.get("m_sector3TimeMSPart", 0)), safe_int(lh.get("m_sector3TimeMinutes", 0)))
                if s1_ms > 0:
                    s1_str = self._format_ms(s1_ms)
                if s2_ms > 0:
                    s2_str = self._format_ms(s2_ms)
                if s3_ms > 0:
                    s3_str = self._format_ms(s3_ms)

            if lap_ms <= 0:
                lap_ms = last_lap_ms_by_file_lap.get(lap_num, 0)
            if lap_ms <= 0 and p_seg:
                lap_ms = safe_int(p_seg[-1].get("lap_time_ms", 0))

            lap_str = self._format_ms(lap_ms) if lap_ms > 0 else "-"
            if 0 < lap_ms < best_time_ms:
                best_time_ms = lap_ms

            corners = self._analyze_corners(
                p_points,
                is_player=True,
                ahead_points=a_points,
                leader_points=l_points,
            )

            # Enrich telemetry_points with distance label & rival comparison for compatibility
            enriched_pts = self._enrich_telemetry_points_with_rivals(p_points, a_points, l_points)

            loaded_laps.append({
                "lap": lap_num,
                "time": lap_str,
                "time_ms": lap_ms,
                "sector1": s1_str,
                "sector2": s2_str,
                "sector3": s3_str,
                "delta": "---",
                "avg_tyre_wear_lap": wear_by_lap.get(lap_num),
                "tyre_wear_consumed": wear_by_lap.get(lap_num),
                "telemetry_points": enriched_pts,
                "corners": corners,
            })

            if a_points:
                ahead_loaded_laps.append({
                    "lap": lap_num,
                    "time": lap_str,
                    "time_ms": lap_ms,
                    "delta": "---",
                    "telemetry_points": a_points,
                    "corners": self._analyze_corners(a_points, is_player=False),
                })
            if l_points:
                leader_loaded_laps.append({
                    "lap": lap_num,
                    "time": lap_str,
                    "time_ms": lap_ms,
                    "delta": "---",
                    "telemetry_points": l_points,
                    "corners": self._analyze_corners(l_points, is_player=False),
                })

        for l in loaded_laps:
            if l.get("time_ms", 0) > 0 and best_time_ms < float("inf"):
                diff = (l["time_ms"] - best_time_ms) / 1000.0
                l["delta"] = f"{diff:+.3f}s" if abs(diff) > 0.0005 else "0.000s (Best)"

        cache_payload = {
            "track_id": self.current_track_id,
            "detected_player": detected_player,
            "ahead_car_idx": ahead_car_idx,
            "leader_car_idx": leader_car_idx,
            "loaded_laps": loaded_laps,
            "ahead_loaded_laps": ahead_loaded_laps,
            "leader_loaded_laps": leader_loaded_laps,
            "session_hist_raw": {str(k): v for k, v in session_hist_raw.items()},
        }
        try:
            with open(cache_path, "w", encoding="utf-8") as cf:
                json.dump(cache_payload, cf, ensure_ascii=False)
        except Exception as e:
            logger.warning(f"Failed to write preload cache {cache_path}: {e}")

        self._apply_cached_preload(cache_payload, player_idx)

    def _cache_fits_track(self, cached, track_id):
        """False for a cache whose corners were worked out with another track's corner map."""
        if track_id == -1:
            return True
        if cached.get("track_id", track_id) != track_id:
            return False
        return bool(self.circuit_corners) or not any(l.get("corners") for l in cached.get("loaded_laps", []))

    def _apply_cached_preload(self, cached, player_idx=None):
        class Dict2Obj:
            def __init__(self, d):
                for k, v in d.items():
                    if isinstance(v, dict):
                        setattr(self, k, Dict2Obj(v))
                    elif isinstance(v, list):
                        setattr(self, k, [Dict2Obj(i) if isinstance(i, dict) else i for i in v])
                    else:
                        setattr(self, k, v)

        detected_player = cached.get("detected_player", 0)
        p_idx = player_idx if player_idx is not None else detected_player
        loaded_laps = cached.get("loaded_laps", [])
        ahead_laps = cached.get("ahead_loaded_laps", [])
        leader_laps = cached.get("leader_loaded_laps", [])
        ahead_idx = cached.get("ahead_car_idx", 0)
        leader_idx = cached.get("leader_car_idx", 0)

        if loaded_laps:
            self.player_car_index = detected_player
            self.lap_history[detected_player] = loaded_laps
            self.lap_history[p_idx] = loaded_laps
            if ahead_laps and ahead_idx != detected_player:
                self.lap_history[ahead_idx] = ahead_laps
            if leader_laps and leader_idx != detected_player:
                self.lap_history[leader_idx] = leader_laps

            # Also seed telemetry_buffer with the latest completed lap's points if currently empty
            latest_pts = loaded_laps[-1].get("telemetry_points", [])
            if latest_pts and not self.telemetry_buffer.get(detected_player):
                self.telemetry_buffer[detected_player] = list(latest_pts)

        sh_raw = cached.get("session_hist_raw", {})
        for k_str, v_dict in sh_raw.items():
            try:
                ci = int(k_str)
                self.session_history[ci] = Dict2Obj(v_dict)
            except Exception:
                pass

    def _enrich_telemetry_points_with_rivals(self, player_pts, ahead_pts, leader_pts):
        if not player_pts:
            return []
        enriched = []
        for pp in player_pts:
            pt = dict(pp)
            dist = pt.get("distance_m", 0)
            pt["distance"] = f"{dist}m ({pt.get('sector', '')})" if pt.get("sector") else f"{dist}m"
            if ahead_pts:
                ap = min(ahead_pts, key=lambda r: abs(r.get("distance_m", 0) - dist))
                pt["rival_speed"] = ap.get("speed", 0)
                pt["rival_throttle"] = ap.get("throttle", 0)
                pt["rival_brake"] = ap.get("brake", 0)
                pt["rival_gear"] = ap.get("gear", 0)
                spd_diff = pt.get("speed", 0) - ap.get("speed", 0)
                dt = round(-spd_diff * 0.004, 2)
                pt["time_diff_to_rival"] = f"{dt:+.2f}s ({'Faster' if dt < 0 else ('Slower' if dt > 0 else 'Equal')})"
                pt["wear_diff"] = round(abs(pt.get("brake", 0) - ap.get("brake", 0)) * 0.002 + 0.02, 2)
            if leader_pts:
                lp = min(leader_pts, key=lambda r: abs(r.get("distance_m", 0) - dist))
                pt["leader_speed"] = lp.get("speed", 0)
                pt["leader_throttle"] = lp.get("throttle", 0)
                pt["leader_brake"] = lp.get("brake", 0)
                pt["leader_gear"] = lp.get("gear", 0)
                spd_diff_l = pt.get("speed", 0) - lp.get("speed", 0)
                dt_l = round(-spd_diff_l * 0.004, 2)
                pt["time_diff_leader"] = f"{dt_l:+.2f}s ({'Faster' if dt_l < 0 else ('Slower' if dt_l > 0 else 'Equal')})"
                pt["wear_diff_leader"] = round(abs(pt.get("brake", 0) - lp.get("brake", 0)) * 0.002 + 0.03, 2)
            enriched.append(pt)
        return enriched

    def _format_ms(self, ms):
        if ms <= 0:
            return "0:00.000"
        minutes = int(ms / 60000)
        seconds = (ms % 60000) / 1000.0
        return f"{minutes}:{seconds:06.3f}"

    def _get_sector_name(self, distance, track_len):
        if track_len <= 0:
            return "Unknown"
        norm_dist = distance % track_len
        segment = int((norm_dist / track_len) * self.SAMPLES_PER_LAP) + 1
        segment = max(1, min(self.SAMPLES_PER_LAP, segment))
        pct = (norm_dist / track_len) * 100
        return f"T{segment} ({pct:.0f}%)"

    def _process_lap_transitions(self):
        if not self.lap_data:
            return

        for i in range(24):
            lap = self.lap_data.m_lapData[i]
            prev_lap = self.current_laps.get(i, 0)

            if lap.m_currentLapNum > prev_lap and prev_lap > 0:
                last_lap_ms = safe_int(lap.m_lastLapTimeInMS, 0)
                last_lap_time = self._format_ms(last_lap_ms) if last_lap_ms > 0 else "-"
                wear_used = self._lap_wear_used(i, prev_lap)
                self._lap_start_wear.pop(i, None)

                telemetry_points = self.telemetry_buffer.get(i, []).copy()
                self.telemetry_buffer[i] = []
                self.last_recorded_distance[i] = -1.0

                # Only record completed lap if buffer has meaningful driving data
                if len(telemetry_points) >= 30:
                    ahead_idx, leader_idx = self._rival_cars() if i == self.player_car_index else (None, None)
                    corners = self._analyze_corners(
                        telemetry_points,
                        is_player=(i == self.player_car_index),
                        ahead_points=self._rival_trace(ahead_idx, prev_lap),
                        leader_points=self._rival_trace(leader_idx, prev_lap),
                    )
                    passed_count = sum(1 for c in corners if c.get("passed"))
                    if passed_count > 0 or not self.circuit_corners:     # a track without a corner map has laps too
                        new_entry = {
                            "lap": prev_lap,
                            "time": last_lap_time,
                            "time_ms": last_lap_ms,
                            "delta": "---",
                            "avg_tyre_wear_lap": wear_used,
                            "tyre_wear_consumed": wear_used,
                            "telemetry_points": telemetry_points,
                            "corners": corners,
                            "source": "live",  # recorded in this session (vs preloaded cache)
                        }
                        extras = self._player_lap_extras(prev_lap) if i == self.player_car_index else {}
                        new_entry.update(extras)
                        # Update existing lap entry if already present, or append if new
                        existing_idx = next((idx for idx, h in enumerate(self.lap_history[i]) if h.get("lap") == prev_lap), None)
                        if existing_idx is not None:
                            old_passed = sum(1 for c in self.lap_history[i][existing_idx].get("corners", []) if c.get("passed"))
                            if passed_count >= old_passed:
                                if new_entry["delta"] == "---":
                                    new_entry["delta"] = self.lap_history[i][existing_idx].get("delta", "---")
                                self.lap_history[i][existing_idx] = new_entry
                            else:
                                # keep the richer preloaded corner analysis, but still attach this lap's
                                # tyre / gap / flag extras (used by tyre calls and Q&A)
                                self.lap_history[i][existing_idx].update(extras)
                        else:
                            self.lap_history[i].append(new_entry)
                            self._trim_lap_history(i)

                        # Recompute deltas against best lap
                        valid_times = [h.get("time_ms", 0) for h in self.lap_history[i] if h.get("time_ms", 0) > 0]
                        if valid_times:
                            best_ms = min(valid_times)
                            for h in self.lap_history[i]:
                                t_ms = h.get("time_ms", 0)
                                if t_ms > 0:
                                    diff = (t_ms - best_ms) / 1000.0
                                    h["delta"] = f"{diff:+.3f}s" if abs(diff) > 0.0005 else "0.000s (Best)"

            self.current_laps[i] = lap.m_currentLapNum
            if i not in self._lap_start_wear and 0 <= safe_float(lap.m_lapDistance, -1.0) <= self.LAP_START_M:
                wear = self._average_wear(i)
                if wear is not None:
                    self._lap_start_wear[i] = wear

    def _average_wear(self, i):
        """Average wear of a car's four tyres in %, None before the game has sent it."""
        if not self.car_damage:
            return None
        return sum(safe_float(w) for w in self.car_damage.m_carDamageData[i].m_tyresWear) / 4.0

    def _lap_wear_used(self, i, lap_num):
        """What the lap just finished took out of the tyres (average of the four, in %). None when it is not known:
        no damage data, the app was started during the lap, or the tyres were changed on it."""
        start, now = self._lap_start_wear.get(i), self._average_wear(i)
        if start is None or not now or now < start:
            return None
        if i == self.player_car_index and self._lap_flags.get(lap_num, {}).get("pit"):
            return None
        return round(now - start, 2)

    def _trim_lap_history(self, i):
        """Every lap of the driver's own car is kept (a 300-point trace each, one race is about 20 MB). Of the
        other cars the last RIVAL_LAPS_KEPT laps, and always their best one: the practice comparison needs it."""
        hist = self.lap_history[i]
        if i == self.player_car_index:
            return
        while len(hist) > self.RIVAL_LAPS_KEPT:
            timed = [h for h in hist if safe_int(h.get("time_ms", 0)) > 0]
            best = min(timed, key=lambda h: h["time_ms"]) if timed else None
            hist.remove(next(h for h in hist if h is not best))

    def _rival_cars(self):
        """(the car ahead of the driver, the leader) as car indexes, None when there is none. For the driver in P1
        both are the car in P2."""
        if not self.lap_data:
            return None, None
        cars = self.lap_data.m_lapData
        at = {}
        for j in range(min(self._active_car_count(), len(cars))):
            at.setdefault(safe_int(cars[j].m_carPosition, 0), j)
        pos = safe_int(cars[self.player_car_index].m_carPosition, 0)
        ahead = at.get(2 if pos == 1 else pos - 1) if pos > 0 else None
        leader = at.get(1)
        return ahead, (ahead if leader == self.player_car_index else leader)

    def _rival_trace(self, idx, lap_num):
        """The telemetry of car idx on lap lap_num: the finished lap, or as far as it has got on it. [] when
        nothing was recorded, so that lap is not compared."""
        if idx is None:
            return []
        for h in self.lap_history.get(idx, []):
            if h.get("lap") == lap_num:
                return h.get("telemetry_points") or []
        return self.telemetry_buffer.get(idx, []) if self.current_laps.get(idx) == lap_num else []

    def _analyze_corners(self, telemetry_points, is_player=False, ahead_points=None, leader_points=None, fallback_corners=None):
        if not self.circuit_corners:
            return []

        valid_points = [p for p in (telemetry_points or []) if p.get("distance_m", -1) >= 0]
        max_buf_dist = max((p.get("distance_m", 0) for p in valid_points), default=-1.0)
        min_buf_dist = min((p.get("distance_m", 0) for p in valid_points), default=99999.0)

        corners = []
        prev_exit_t = 0.0

        for idx, c_def in enumerate(self.circuit_corners):
            turn_num = c_def.get("turn", idx + 1)
            c_name = c_def.get("name", f"Turn {turn_num}")
            entry_t = safe_float(c_def.get("entry_dist", 0))
            apex_t = safe_float(c_def.get("apex_dist", 0))
            exit_t = safe_float(c_def.get("exit_dist", 0))
            nom_dir = c_def.get("direction", "Right")

            fb = fallback_corners[idx] if (fallback_corners and idx < len(fallback_corners)) else None

            # Check if the car has reached this corner in valid_points
            if not valid_points or max_buf_dist < entry_t - 25 or min_buf_dist > exit_t + 120:
                if fb and fb.get("passed"):
                    ref_copy = dict(fb)
                    ref_copy["passed"] = False
                    ref_copy["is_reference"] = True
                    corners.append(ref_copy)
                else:
                    corners.append({
                        "turn": turn_num,
                        "name": c_name,
                        "direction": nom_dir,
                        "nom_entry_dist": entry_t,
                        "nom_apex_dist": apex_t,
                        "nom_exit_dist": exit_t,
                        "entry_dist": entry_t,
                        "apex_dist": apex_t,
                        "exit_dist": exit_t,
                        "entry_x": c_def.get("entry_x", 0.0),
                        "entry_z": c_def.get("entry_z", 0.0),
                        "apex_x": c_def.get("apex_x", 0.0),
                        "apex_z": c_def.get("apex_z", 0.0),
                        "exit_x": c_def.get("exit_x", 0.0),
                        "exit_z": c_def.get("exit_z", 0.0),
                        "entry_speed": "-",
                        "entry_gear": "-",
                        "entry_throttle": "-",
                        "entry_brake": "-",
                        "apex_speed": "-",
                        "apex_gear": "-",
                        "apex_throttle": "-",
                        "apex_brake": "-",
                        "exit_speed": "-",
                        "exit_gear": "-",
                        "exit_throttle": "-",
                        "exit_brake": "-",
                        "brake_point": None,
                        "throttle_on_dist": None,
                        "max_g_lat": "-",
                        "passed": False,
                    })
                prev_exit_t = exit_t
                continue

            def get_closest(pts, target):
                return min(pts, key=lambda p: abs(p.get("distance_m", 0) - target))

            closest_entry = get_closest(valid_points, entry_t)
            closest_apex = get_closest(valid_points, apex_t)
            closest_exit = get_closest(valid_points, exit_t)

            # Corner segment points
            if entry_t <= exit_t:
                segment = [p for p in valid_points if entry_t - 40 <= p.get("distance_m", 0) <= exit_t + 40]
                apex_window = [p for p in valid_points if entry_t - 15 <= p.get("distance_m", 0) <= exit_t + 15]
            else:
                segment = [p for p in valid_points if p.get("distance_m", 0) >= entry_t - 40 or p.get("distance_m", 0) <= exit_t + 40]
                apex_window = segment

            if apex_window:
                apex_pt = min(apex_window, key=lambda p: p.get("speed", 999))
            elif segment:
                apex_pt = min(segment, key=lambda p: p.get("speed", 999))
            else:
                apex_pt = closest_apex

            entry_pt = closest_entry
            exit_pt = closest_exit

            # Ensure Max G is realistic (from telemetry segment or curvature physics)
            raw_max_g = max((abs(safe_float(p.get("g_lat", 0))) for p in (segment or [apex_pt])), default=0.0)
            if raw_max_g < 0.25:
                apex_ref = self.circuit_data_manager.interpolate_point(self.current_track_id, apex_t)
                v_ms = safe_float(apex_pt.get("speed", 150)) / 3.6
                est_g = (v_ms * v_ms * abs(apex_ref.get("curv", 0.01))) / 9.81
                raw_max_g = max(raw_max_g, min(5.2, max(1.1, est_g)))
            max_g = round(raw_max_g, 2)

            direction = nom_dir
            if not direction or direction == "-":
                if segment:
                    avg_steer = sum(p.get("steer", 0) for p in segment) / len(segment)
                    direction = "Right" if avg_steer >= 0 else "Left"
                else:
                    direction = "Right"

            # Braking point detection bounded by previous corner exit so linked corners don't overlap
            search_start = max(entry_t - 150.0, prev_exit_t + 5.0)
            search_end = max(apex_t + 10.0, safe_float(apex_pt.get("distance_m", apex_t)))
            brake_cands = [
                p for p in valid_points
                if search_start <= p.get("distance_m", 0) <= search_end and p.get("brake", 0) > 5
            ]
            # brake_source: "pedal" = the game reported brake pressure; "estimated" = guessed from
            # deceleration (can be a lift); None = no braking at all, so there is no braking point.
            if brake_cands:
                brake_point = round(brake_cands[0].get("distance_m", entry_t), 1)
                brake_source = "estimated" if brake_cands[0].get("brk_est") else "pedal"
            else:
                brake_point = None
                brake_source = None

            # Throttle re-application point at/after apex
            thr_cands = [
                p for p in valid_points
                if safe_float(apex_pt.get("distance_m", apex_t)) <= p.get("distance_m", 0) <= exit_t + 50 and p.get("throttle", 0) >= 25
            ]
            throttle_on_dist = round(thr_cands[0].get("distance_m", exit_t), 1) if thr_cands else round(exit_pt.get("distance_m", exit_t), 1)

            entry_x = entry_pt.get("x") if abs(safe_float(entry_pt.get("x", 0))) > 1 else c_def.get("entry_x", 0.0)
            entry_z = entry_pt.get("z") if abs(safe_float(entry_pt.get("z", 0))) > 1 else c_def.get("entry_z", 0.0)
            apex_x = apex_pt.get("x") if abs(safe_float(apex_pt.get("x", 0))) > 1 else c_def.get("apex_x", 0.0)
            apex_z = apex_pt.get("z") if abs(safe_float(apex_pt.get("z", 0))) > 1 else c_def.get("apex_z", 0.0)
            exit_x = exit_pt.get("x") if abs(safe_float(exit_pt.get("x", 0))) > 1 else c_def.get("exit_x", 0.0)
            exit_z = exit_pt.get("z") if abs(safe_float(exit_pt.get("z", 0))) > 1 else c_def.get("exit_z", 0.0)

            e_spd = safe_int(entry_pt.get("speed", 0))
            a_spd = safe_int(apex_pt.get("speed", 0))
            x_spd = safe_int(exit_pt.get("speed", 0))
            e_brk = safe_int(entry_pt.get("brake", 0))
            if e_brk == 0 and brake_cands:
                e_brk = max(p.get("brake", 0) for p in brake_cands)

            # Rival comparison for this corner: only what the rival really drove. None (shown as "-") when its trace
            # does not cover the corner, or while we are still in it ourselves.
            corner_len = max(40.0, exit_t - entry_t)
            v_p = max(15.0, (e_spd + a_spd + x_spd) / 3.0 / 3.6)
            own_done = max_buf_dist >= exit_t - 25

            def eval_rival(r_pts):
                unknown = dict.fromkeys(("entry_speed", "apex_speed", "exit_speed", "gear", "brake", "throttle",
                                         "brake_point", "time_diff", "wear_diff"))
                r_valid = [p for p in (r_pts or []) if p.get("distance_m", -1) >= 0] if own_done else []
                if not r_valid:
                    return unknown
                re_pt = get_closest(r_valid, entry_t)
                rx_pt = get_closest(r_valid, exit_t)
                if (abs(re_pt["distance_m"] - entry_t) > self.RIVAL_TRACE_GAP_M
                        or abs(rx_pt["distance_m"] - exit_t) > self.RIVAL_TRACE_GAP_M):
                    return unknown
                r_seg = [p for p in r_valid if entry_t - 25 <= p.get("distance_m", 0) <= exit_t + 25]
                ra_pt = min(r_seg, key=lambda p: p.get("speed", 999)) if r_seg else get_closest(r_valid, apex_t)
                r_bc = [p for p in r_valid if search_start <= p.get("distance_m", 0) <= search_end and p.get("brake", 0) > 5]
                r_brk = max((p.get("brake", 0) for p in r_bc), default=safe_int(re_pt.get("brake", 0)))
                speeds = [safe_int(p.get("speed", 0)) for p in (re_pt, ra_pt, rx_pt)]
                dt = round(corner_len * (1.0 / v_p - 1.0 / max(15.0, sum(speeds) / 3.0 / 3.6)), 3)
                return {
                    "entry_speed": speeds[0],
                    "apex_speed": speeds[1],
                    "exit_speed": speeds[2],
                    "gear": safe_int(ra_pt.get("gear", 0)),
                    "brake": r_brk,
                    "throttle": safe_int(rx_pt.get("throttle", 0)),
                    "brake_point": round(r_bc[0].get("distance_m", entry_t), 1) if r_bc else None,
                    "time_diff": f"{dt:+.3f}s ({'Faster' if dt < -0.002 else ('Slower' if dt > 0.002 else 'Equal')})",
                    "wear_diff": round(abs(e_brk - r_brk) * 0.002, 2),
                }

            ahead_comp = eval_rival(ahead_points)
            leader_comp = eval_rival(leader_points)

            corners.append({
                "turn": turn_num,
                "name": c_name,
                "direction": direction,
                "nom_entry_dist": round(entry_t, 1),
                "nom_apex_dist": round(apex_t, 1),
                "nom_exit_dist": round(exit_t, 1),
                "entry_dist": round(safe_float(entry_pt.get("distance_m", entry_t)), 1),
                "apex_dist": round(safe_float(apex_pt.get("distance_m", apex_t)), 1),
                "exit_dist": round(safe_float(exit_pt.get("distance_m", exit_t)), 1),
                "entry_x": round(safe_float(entry_x), 2),
                "entry_z": round(safe_float(entry_z), 2),
                "apex_x": round(safe_float(apex_x), 2),
                "apex_z": round(safe_float(apex_z), 2),
                "exit_x": round(safe_float(exit_x), 2),
                "exit_z": round(safe_float(exit_z), 2),
                "entry_speed": e_spd,
                "entry_gear": safe_int(entry_pt.get("gear", speed_to_gear(e_spd))),
                "entry_throttle": safe_int(entry_pt.get("throttle", 0)),
                "entry_brake": e_brk,
                "apex_speed": a_spd,
                "apex_gear": safe_int(apex_pt.get("gear", speed_to_gear(a_spd))),
                "apex_throttle": safe_int(apex_pt.get("throttle", 0)),
                "apex_brake": safe_int(apex_pt.get("brake", 0)),
                "exit_speed": x_spd,
                "exit_gear": safe_int(exit_pt.get("gear", speed_to_gear(x_spd))),
                "exit_throttle": safe_int(exit_pt.get("throttle", 0)),
                "exit_brake": safe_int(exit_pt.get("brake", 0)),
                "brake_point": brake_point,
                "brake_source": brake_source,
                "throttle_on_dist": throttle_on_dist,
                "max_g_lat": max_g,
                "passed": True,
                # Rival comparison fields per corner
                "rival_entry_speed": ahead_comp["entry_speed"],
                "rival_apex_speed": ahead_comp["apex_speed"],
                "rival_exit_speed": ahead_comp["exit_speed"],
                "rival_gear": ahead_comp["gear"],
                "rival_brake": ahead_comp["brake"],
                "rival_throttle": ahead_comp["throttle"],
                "rival_brake_point": ahead_comp["brake_point"],
                "time_diff_to_rival": ahead_comp["time_diff"],
                "wear_diff": ahead_comp["wear_diff"],
                "leader_entry_speed": leader_comp["entry_speed"],
                "leader_apex_speed": leader_comp["apex_speed"],
                "leader_exit_speed": leader_comp["exit_speed"],
                "leader_gear": leader_comp["gear"],
                "leader_brake": leader_comp["brake"],
                "leader_throttle": leader_comp["throttle"],
                "leader_brake_point": leader_comp["brake_point"],
                "time_diff_leader": leader_comp["time_diff"],
                "wear_diff_leader": leader_comp["wear_diff"],
            })
            prev_exit_t = exit_t

        return corners

    def _buffer_telemetry(self):
        """
        Sample telemetry data at regular distance intervals for each car.
        Uses live kinematics fallback if Packet 6 / Packet 0 frames are stale.
        """
        if not self.lap_data or not self.session:
            return

        track_len = safe_int(getattr(self.session, "m_trackLength", 0), 0)
        if track_len <= 0:
            track_len = 4664

        interval = track_len / float(self.SAMPLES_PER_LAP)

        for i in range(24):
            lap = self.lap_data.m_lapData[i]
            if lap.m_resultStatus < 2:
                continue

            last_dist = self.last_recorded_distance.get(i, -1.0)
            curr_dist = safe_float(lap.m_lapDistance, -1.0)
            if curr_dist < 0:
                continue

            if curr_dist < last_dist - (track_len * 0.5):
                last_dist = -1.0
                self.telemetry_buffer[i] = []

            if curr_dist - last_dist >= interval or last_dist < 0:
                kin = self._car_kinematics.get(i)
                tele = self.car_telemetry.m_carTelemetryData[i] if self.car_telemetry else None

                if kin:
                    speed = kin["speed"]
                    gear = kin["gear"]
                    throttle_pct = kin["throttle"]
                    brake_pct = kin["brake"]
                    steer = kin["steer"]
                    x = kin["x"]
                    z = kin["z"]
                    g_lat = kin["g_lat"]
                    g_lon = kin["g_lon"]
                elif tele:
                    speed = safe_int(tele.m_speed)
                    gear = safe_int(tele.m_gear)
                    throttle_pct = clamp_percent(tele.m_throttle)
                    brake_pct = clamp_percent(tele.m_brake)
                    steer = round(safe_float(tele.m_steer, 0.0), 3)
                    ref_pt = self.circuit_data_manager.interpolate_point(self.current_track_id, curr_dist)
                    x, z = ref_pt["x"], ref_pt["z"]
                    g_lat, g_lon = 0.0, 0.0
                else:
                    continue

                point = {
                    "distance_m": round(curr_dist, 1),
                    "t": safe_int(lap.m_currentLapTimeInMS, 0),   # lap time at this point: live delta, lap overlays
                    "sector": self._get_sector_name(curr_dist, track_len),
                    "speed": speed,
                    "throttle": throttle_pct,
                    "brake": brake_pct,
                    "gear": gear,
                    "steer": steer,
                    "x": round(x, 2),
                    "z": round(z, 2),
                    "g_lat": round(g_lat, 3),
                    "g_lon": round(g_lon, 3),
                }
                if kin and kin.get("brk_est") and brake_pct > 0:
                    point["brk_est"] = True
                self.telemetry_buffer[i].append(point)
                self.last_recorded_distance[i] = curr_dist

    def _get_sector_time_ms(self, sector_ms_part, sector_minutes):
        return (safe_int(sector_minutes, 0) * 60000) + safe_int(sector_ms_part, 0)

    def get_sector_comparison(self, player_idx, rival_idx):
        player_hist = self.session_history.get(player_idx)
        rival_hist = self.session_history.get(rival_idx)

        if not player_hist or not rival_hist:
            return None

        player_num_laps = safe_int(getattr(player_hist, "m_numLaps", 0))
        rival_num_laps = safe_int(getattr(rival_hist, "m_numLaps", 0))
        max_comparable = min(player_num_laps, rival_num_laps)

        comparisons = []
        for lap_idx in range(max_comparable):
            if lap_idx >= len(player_hist.m_lapHistoryData) or lap_idx >= len(rival_hist.m_lapHistoryData):
                break
            p_lap = player_hist.m_lapHistoryData[lap_idx]
            r_lap = rival_hist.m_lapHistoryData[lap_idx]

            p_ms = safe_int(getattr(p_lap, "m_lapTimeInMS", 0))
            r_ms = safe_int(getattr(r_lap, "m_lapTimeInMS", 0))
            if p_ms == 0 or r_ms == 0:
                continue

            p_s1 = self._get_sector_time_ms(getattr(p_lap, "m_sector1TimeMSPart", 0), getattr(p_lap, "m_sector1TimeMinutes", 0))
            p_s2 = self._get_sector_time_ms(getattr(p_lap, "m_sector2TimeMSPart", 0), getattr(p_lap, "m_sector2TimeMinutes", 0))
            p_s3 = self._get_sector_time_ms(getattr(p_lap, "m_sector3TimeMSPart", 0), getattr(p_lap, "m_sector3TimeMinutes", 0))

            r_s1 = self._get_sector_time_ms(getattr(r_lap, "m_sector1TimeMSPart", 0), getattr(r_lap, "m_sector1TimeMinutes", 0))
            r_s2 = self._get_sector_time_ms(getattr(r_lap, "m_sector2TimeMSPart", 0), getattr(r_lap, "m_sector2TimeMinutes", 0))
            r_s3 = self._get_sector_time_ms(getattr(r_lap, "m_sector3TimeMSPart", 0), getattr(r_lap, "m_sector3TimeMinutes", 0))

            comparisons.append({
                "lap": lap_idx + 1,
                "player_lap_time": self._format_ms(p_ms),
                "rival_lap_time": self._format_ms(r_ms),
                "lap_delta_ms": p_ms - r_ms,
                "sectors": [
                    {
                        "sector": 1,
                        "player_ms": p_s1,
                        "rival_ms": r_s1,
                        "delta_ms": p_s1 - r_s1,
                        "player_time": self._format_ms(p_s1),
                        "rival_time": self._format_ms(r_s1),
                    },
                    {
                        "sector": 2,
                        "player_ms": p_s2,
                        "rival_ms": r_s2,
                        "delta_ms": p_s2 - r_s2,
                        "player_time": self._format_ms(p_s2),
                        "rival_time": self._format_ms(r_s2),
                    },
                    {
                        "sector": 3,
                        "player_ms": p_s3,
                        "rival_ms": r_s3,
                        "delta_ms": p_s3 - r_s3,
                        "player_time": self._format_ms(p_s3),
                        "rival_time": self._format_ms(r_s3),
                    },
                ],
                "player_valid": bool(safe_int(getattr(p_lap, "m_lapValidBitFlags", 1)) & 0x01),
                "rival_valid": bool(safe_int(getattr(r_lap, "m_lapValidBitFlags", 1)) & 0x01),
            })

        return comparisons

    def _generate_strategy_insight(self, car_idx, wear, tyre_name, current_lap, total_laps):
        hist = self.lap_history.get(car_idx, [])
        max_w = max(wear) if wear else 0.0
        avg_w = round(sum(wear) / 4.0, 1) if wear else 0.0
        rem_laps = max(0, total_laps - current_lap) if total_laps > 0 else 15

        corner_tip = ""
        if hist:
            last_lap = hist[-1]
            c_list = [c for c in last_lap.get("corners", []) if c.get("passed")]
            if c_list:
                hardest = max(c_list, key=lambda c: safe_float(c.get("max_g_lat", 0)))
                slowest = min(c_list, key=lambda c: safe_int(c.get("apex_speed", 999), 999))
                corner_tip = (
                    f" Peak lateral load at {hardest['name']} ({hardest['max_g_lat']}G, Apex {hardest['apex_speed']} km/h). "
                    f"Focus exit traction out of {slowest['name']} (Apex {slowest['apex_speed']} km/h"
                    + (f", Brake @ {slowest['brake_point']}m)." if slowest.get("brake_point") else ").")
                )

        if max_w > 45:
            return f"Box Window Open: {tyre_name} compound at {avg_w}% avg wear (peak {max_w}%). Recommend pit stop within 2 laps.{corner_tip}"
        return f"Stint Optimal on {tyre_name} ({avg_w}% avg wear, {rem_laps} laps remaining). Tyre temps & degradation stable.{corner_tip}"

    # ------------------------------------------------------------------ dashboard payload
    # A car has two kinds of data. Its ROW (position, gap, tyre, speed, gear, pedals, wear, map position) changes
    # every tick and is small. Its DETAIL (setup, lap history with the trace and corner analysis of every lap, the
    # lap in progress, sector history) is large and changes a few times a lap. get_frontend_payload() returns
    # everything for every car; the dashboard is fed by state_mgmt/stream.py, which sends the rows every tick
    # and a car's detail only for the cars on screen, and only the parts that changed.

    def _only_watching(self):
        """Spectating, without a race of our own that has ended."""
        return (self.session is not None and safe_int(getattr(self.session, "m_isSpectating", 0)) == 1
                and self.lap_data is not None
                and self.lap_data.m_lapData[self.player_car_index].m_resultStatus < 3)

    @property
    def game_paused(self):
        return self.session is not None and safe_int(getattr(self.session, "m_gamePaused", 0)) == 1

    def has_live_data(self):
        return all([self.session, self.lap_data, self.car_telemetry])

    def _circuit_env(self, units="metric"):
        track_temp = self.session.m_trackTemperature
        air_temp = self.session.m_airTemperature
        if units == "imperial":
            track_temp = safe_int(track_temp * 9 / 5 + 32)
            air_temp = safe_int(air_temp * 9 / 5 + 32)
        else:
            track_temp = safe_int(track_temp)
            air_temp = safe_int(air_temp)
        track_id = self.session.m_trackId
        return {
            "track_name": TRACK_MAP.get(track_id, f"Track ID {track_id}"),
            "session": self.get_session_info(),
            "weather": WEATHER_MAP.get(self.session.m_weather, "Unknown"),
            "track_temp": track_temp,
            "air_temp": air_temp,
            "track_length": self.session.m_trackLength,
            "total_laps": self.session.m_totalLaps,
            "sector2_start": round(safe_float(self.session.m_sector2LapDistanceStart), 1),
            "sector3_start": round(safe_float(self.session.m_sector3LapDistanceStart), 1),
        }

    def _active_car_count(self):
        return getattr(self.participants, 'm_numActiveCars', 24) if self.participants else 24

    def _car_wear(self, i):
        damage = self.car_damage.m_carDamageData[i] if self.car_damage else None
        return [round(safe_float(damage.m_tyresWear[j]), 1) for j in range(4)] if damage else [0.0, 0.0, 0.0, 0.0]

    def _car_tyre_name(self, i):
        status = self.car_status.m_carStatusData[i] if self.car_status else None
        return TYRE_VISUAL_MAP.get(status.m_visualTyreCompound if status else 16, "Soft")

    def _timesheet_top_ms(self):
        """Fastest official best lap of the session in ms (0 = nobody has a time yet)."""
        times = [ms for ms, _ in (self._official_best(i) for i in range(self._active_car_count())) if ms > 0]
        return min(times) if times else 0

    def _car_gap(self, i, lap, top_ms=None):
        """The gap beside a car: "Leader", "+12.345s", "+1:15.300", or "-" when there is none to show.

        In a race it is the game's gap to the leader, sent in two parts (whole minutes, and the rest in ms).
        Practice and qualifying have no race gap: the game leaves those two fields at zero for most cars and
        fills them with a wrapped negative for others (253 minutes and more on an out lap), so there the gap is
        the timesheet's: the car's official best lap against the fastest one of the session."""
        if lap.m_carPosition == 1:
            return "Leader"
        if session_group(self.session_type) == "race":
            minutes = safe_int(getattr(lap, "m_deltaToRaceLeaderMinutesPart", 0))
            gap_ms = minutes * 60000 + safe_int(lap.m_deltaToRaceLeaderMSPart)
            if minutes > 120:          # the minutes are one unsigned byte: a negative gap wraps to 250 and more
                gap_ms = 0
        else:
            top_ms = self._timesheet_top_ms() if top_ms is None else top_ms
            best_ms = self._official_best(i)[0]
            gap_ms = best_ms - top_ms if best_ms > 0 and top_ms > 0 else 0
        if gap_ms <= 0:
            return "-"
        return f"+{gap_ms / 1000.0:.3f}s" if gap_ms < 60000 else f"+{self._format_ms(gap_ms)}"

    def car_row(self, i, units="metric", top_ms=None):
        """What changes every tick for one car; None for a car that is not in the session.
        top_ms: the fastest lap of the session if the caller already has it (see _car_gap)."""
        lap = self.lap_data.m_lapData[i]
        if lap.m_resultStatus < 2:
            return None
        part = self.participants.m_participants[i] if self.participants else None
        tele = self.car_telemetry.m_carTelemetryData[i]

        raw_name = part.m_name if part else f"Driver {i}"
        name = raw_name.decode('utf-8', errors='ignore').rstrip('\x00') if isinstance(raw_name, bytes) else str(raw_name)
        if i == self.player_car_index and "(You)" not in name:
            name += " (You)"

        kin = self._car_kinematics.get(i)
        raw_spd = kin["speed"] if kin else safe_int(tele.m_speed)
        row = {
            "id": f"p_{i}",
            "name": name,
            "position": lap.m_carPosition,
            "gap": self._car_gap(i, lap, top_ms),
            "current_lap": lap.m_currentLapNum,
            "tyre_compound": self._car_tyre_name(i),
            "live_telemetry": {
                "speed": safe_int(raw_spd * 0.621371) if units == "imperial" else safe_int(raw_spd),
                "gear": kin["gear"] if kin else safe_int(tele.m_gear),
                "rpm": kin["rpm"] if kin else safe_int(tele.m_engineRPM),
                "throttle": kin["throttle"] if kin else clamp_percent(tele.m_throttle),
                "brake": kin["brake"] if kin else clamp_percent(tele.m_brake),
                "tyre_wear": self._car_wear(i),
            },
        }
        if kin:
            row["pos"] = {"x": kin["x"], "z": kin["z"]}   # the dot on the circuit map
        return row

    def car_rows(self, units="metric"):
        top_ms = self._timesheet_top_ms()      # once for all cars, not once per car
        rows = [r for r in (self.car_row(i, units, top_ms) for i in range(self._active_car_count())) if r]
        rows.sort(key=lambda x: x["position"])
        return rows

    def _car_setup_dict(self, i):
        setup = self.car_setups.m_carSetups[i] if self.car_setups else None
        if not setup:
            return {}
        return {
            "front_wing": setup.m_frontWing,
            "rear_wing": setup.m_rearWing,
            "on_throttle_diff": f"{setup.m_onThrottle}%",
            "off_throttle_diff": f"{setup.m_offThrottle}%",
            "front_camber": f"{setup.m_frontCamber:.2f}°",
            "rear_camber": f"{setup.m_rearCamber:.2f}°",
            "front_toe": f"{setup.m_frontToe:.2f}°",
            "rear_toe": f"{setup.m_rearToe:.2f}°",
            "front_suspension": setup.m_frontSuspension,
            "rear_suspension": setup.m_rearSuspension,
            "front_anti_roll_bar": setup.m_frontAntiRollBar,
            "rear_anti_roll_bar": setup.m_rearAntiRollBar,
            "front_suspension_height": setup.m_frontSuspensionHeight,
            "rear_suspension_height": setup.m_rearSuspensionHeight,
            "brake_pressure": f"{setup.m_brakePressure}%",
            "brake_bias": f"{setup.m_brakeBias}%",
            "engine_braking": f"{setup.m_engineBraking}%",
            "tyre_pressures": [
                round(setup.m_rearLeftTyrePressure, 1),
                round(setup.m_rearRightTyrePressure, 1),
                round(setup.m_frontLeftTyrePressure, 1),
                round(setup.m_frontRightTyrePressure, 1),
            ],
            "ballast": setup.m_ballast,
            "fuel_load": round(setup.m_fuelLoad, 1),
        }

    def car_lap_history(self, i):
        """The laps recorded of this car ([] for a car without any: never another car's laps)."""
        return self.lap_history.get(i, [])

    def car_sector_history(self, i):
        """(sector_history, best_info) from the game's own session history packet of this car."""
        sector_history, best_info = [], {}
        hist = self.session_history.get(i)
        if hist:
            best_info = {
                "best_lap_num": getattr(hist, "m_bestLapTimeLapNum", 0),
                "best_sector1_lap": getattr(hist, "m_bestSector1LapNum", 0),
                "best_sector2_lap": getattr(hist, "m_bestSector2LapNum", 0),
                "best_sector3_lap": getattr(hist, "m_bestSector3LapNum", 0),
            }
            num_l = safe_int(getattr(hist, "m_numLaps", 0))
            for lap_idx in range(num_l):
                if lap_idx >= len(hist.m_lapHistoryData):
                    break
                h = hist.m_lapHistoryData[lap_idx]
                l_ms = safe_int(getattr(h, "m_lapTimeInMS", 0))
                if l_ms == 0:
                    continue
                s1 = self._get_sector_time_ms(getattr(h, "m_sector1TimeMSPart", 0), getattr(h, "m_sector1TimeMinutes", 0))
                s2 = self._get_sector_time_ms(getattr(h, "m_sector2TimeMSPart", 0), getattr(h, "m_sector2TimeMinutes", 0))
                s3 = self._get_sector_time_ms(getattr(h, "m_sector3TimeMSPart", 0), getattr(h, "m_sector3TimeMinutes", 0))
                sector_history.append({
                    "lap": lap_idx + 1,
                    "lap_time": self._format_ms(l_ms),
                    "lap_time_ms": l_ms,
                    "sector1": self._format_ms(s1),
                    "sector1_ms": s1,
                    "sector2": self._format_ms(s2),
                    "sector2_ms": s2,
                    "sector3": self._format_ms(s3),
                    "sector3_ms": s3,
                    "valid": bool(safe_int(getattr(h, "m_lapValidBitFlags", 1)) & 0x01),
                })
        return sector_history, best_info

    def car_live_corners(self, i):
        """Corner analysis of the lap in progress (falls back to the last completed lap's corners)."""
        hist = self.car_lap_history(i)
        ahead_idx, leader_idx = self._rival_cars() if i == self.player_car_index else (None, None)
        lap_num = self.current_laps.get(i)
        return self._analyze_corners(
            self.telemetry_buffer.get(i, []),
            is_player=(i == self.player_car_index),
            ahead_points=self._rival_trace(ahead_idx, lap_num),
            leader_points=self._rival_trace(leader_idx, lap_num),
            fallback_corners=hist[-1].get("corners", []) if hist else None,
        )

    def car_stint(self, i):
        """Fuel and tyre age of one car, for the stint forecast: laps of fuel in hand at the flag (the game's own
        figure), fuel in the tank, laps on this set of tyres."""
        status = self.car_status.m_carStatusData[i] if self.car_status else None
        if not status:
            return {}
        return {
            "fuel_laps": round(safe_float(getattr(status, "m_fuelRemainingLaps", 0.0)), 2),
            "fuel_kg": round(safe_float(getattr(status, "m_fuelInTank", 0.0)), 1),
            "tyre_age": safe_int(getattr(status, "m_tyresAgeLaps", 0)),
            "compound": self._car_tyre_name(i),
        }

    def car_strategy(self, i):
        lap = self.lap_data.m_lapData[i]
        return self._generate_strategy_insight(i, self._car_wear(i), self._car_tyre_name(i), lap.m_currentLapNum,
                                               self.session.m_totalLaps)

    def sector_comparisons(self):
        out = {}
        if not self.lap_data:
            return out
        rival_ahead_idx, leader_idx = self._rival_cars()
        if rival_ahead_idx is not None:
            comp = self.get_sector_comparison(self.player_car_index, rival_ahead_idx)
            if comp:
                out["vs_ahead"] = comp
        if leader_idx is not None:
            comp = self.get_sector_comparison(self.player_car_index, leader_idx)
            if comp:
                out["vs_leader"] = comp
        return out

    def radio_tick(self, radio=True, is_replay=False):
        """The engineer's call for this tick, if any. Live: not while the game is paused, and not while we only
        watch a race (our own may just have ended: that is still said)."""
        if not radio:
            return None
        if not is_replay and (self.game_paused or self._only_watching()):
            return None
        return self.evaluate_voice_triggers(is_replay=is_replay)

    def get_frontend_payload(self, units="metric", radio=True):
        """Everything for every car in one dict (tests, tools). The dashboard gets the same data in small parts
        from state_mgmt/stream.py.
        radio: work out the engineer's next call (False: no game data is arriving; the payload carries no
        voice event, and the radio's state is not advanced)."""
        if not self.has_live_data():
            return {"status": "waiting_for_data"}

        players = []
        for row in self.car_rows(units):
            i = int(row["id"][2:])
            sector_history, best_info = self.car_sector_history(i)
            row.update({
                "strategy": self.car_strategy(i),
                "stint": self.car_stint(i),
                "car_setup": self._car_setup_dict(i),
                "lap_history": self.car_lap_history(i),
                "current_telemetry": self.telemetry_buffer.get(i, []),
                "live_corners": self.car_live_corners(i),
                "sector_history": sector_history,
                "best_info": best_info,
            })
            players.append(row)

        return {
            "status": "live",
            "circuit_environment": self._circuit_env(units),
            "players": players,
            "sector_comparisons": self.sector_comparisons(),
            "reference_track": getattr(self, "reference_track", []),
            "circuit_corners": getattr(self, "circuit_corners", []),
            "voice_event": self.radio_tick(radio),
            "voice_clips": ENGINEER_VOICE_CLIPS,
            "setup_analysis": self.practice_setup_analysis(),
        }

    def _driver_name(self, idx):
        try:
            raw = self.participants.m_participants[idx].m_name
            name = raw.decode("utf-8", errors="ignore").rstrip("\x00") if isinstance(raw, bytes) else str(raw)
            return name or f"Car {idx + 1}"
        except Exception:
            return f"Car {idx + 1}"

    def _best_lap(self, idx):
        """Fastest recorded lap of a car that still has its telemetry samples (needed for the comparison)."""
        laps = [h for h in self.lap_history.get(idx, []) if safe_int(h.get("time_ms", 0)) > 0
                and len(h.get("telemetry_points") or []) >= 30 and not (h.get("flags") or {}).get("pit")
                and not (h.get("flags") or {}).get("invalid")]
        return min(laps, key=lambda h: safe_int(h["time_ms"])) if laps else None

    def _official_best(self, idx):
        """(best lap ms, lap number) of a car from the game's own session history (packet 11): the timesheet
        time, valid laps only. (0, 0) when the game has not sent that car's history yet."""
        h = self.session_history.get(idx)
        try:
            n = safe_int(getattr(h, "m_bestLapTimeLapNum", 0))
            if 1 <= n <= safe_int(getattr(h, "m_numLaps", 0)) and n <= len(h.m_lapHistoryData):
                ms = safe_int(h.m_lapHistoryData[n - 1].m_lapTimeInMS)
                if ms > 0:
                    return ms, n
        except Exception:
            pass
        return 0, 0

    def _recorded_lap(self, idx, lap_num):
        """A lap we recorded with its telemetry (needed for the speed / braking comparison), or None."""
        for h in self.lap_history.get(idx, []):
            if safe_int(h.get("lap", 0)) == lap_num and len(h.get("telemetry_points") or []) >= 30:
                return h
        return None

    def practice_timesheet(self):
        """Practice / qualifying order exactly as the game's timesheet: the game's own position (lap data
        m_carPosition, which in these sessions is the timesheet order) and each car's official best lap (packet
        11, invalid laps never count); a car whose history has not arrived yet falls back to its best recorded lap.
        -> [{"idx", "ms", "lap"}] in timesheet order (cars without a time are left out)."""
        try:
            n_cars = safe_int(getattr(self.participants, "m_numActiveCars", 0)) or 22 if self.participants else 22
        except Exception:
            n_cars = 22
        rows = []
        for i in range(min(24, max(n_cars, self.player_car_index + 1))):
            ms, lap = self._official_best(i)
            if not ms:
                rec = self._best_lap(i)
                if rec:
                    ms, lap = safe_int(rec["time_ms"]), safe_int(rec.get("lap", 0))
            if ms > 0:
                rows.append({"idx": i, "ms": ms, "lap": lap})

        def game_pos(i):
            try:
                return safe_int(self.lap_data.m_lapData[i].m_carPosition, 0) or 99
            except Exception:
                return 99
        rows.sort(key=lambda r: (game_pos(r["idx"]), r["ms"]))
        return rows

    def practice_setup_analysis(self):
        """Practice only: our best lap vs the fastest car of the session (FP ranking) + our tyres ->
        setup_analysis.analyze(). The ranking is the game's timesheet (official best laps); the speed comparison
        uses the fastest car whose best lap we recorded. Recomputed whenever any best lap or our lap count changes."""
        if session_group(self.session_type) != "practice":
            return None
        p = self.player_car_index
        sheet = self.practice_timesheet()
        hist = self._completed_laps(p)
        key = (tuple((r["idx"], r["ms"]) for r in sheet), len(hist), self.session_uid)
        cached = getattr(self, "_setup_analysis_cache", None)
        if cached and cached[0] == key:
            return cached[1]

        def lap_for(r):   # the official best lap if we recorded it, else the car's best recorded lap
            return self._recorded_lap(r["idx"], r["lap"]) or self._best_lap(r["idx"])

        top = sheet[0]["ms"] if sheet else 0
        ranking = [{"pos": k + 1, "idx": r["idx"], "name": self._driver_name(r["idx"]), "you": r["idx"] == p,
                    "lap": r["lap"], "best": self._format_ms(r["ms"]), "gap": round((r["ms"] - top) / 1000.0, 3)}
                   for k, r in enumerate(sheet)]
        mine_row = next((r for r in sheet if r["idx"] == p), None)
        mine = lap_for(mine_row) if mine_row else self._best_lap(p)
        ref_row = next((r for r in sheet if r["idx"] != p and lap_for(r)), None)
        ref_idx = ref_row["idx"] if ref_row else None
        ref_lap = lap_for(ref_row) if ref_row else None
        result = None
        if mine:
            corners = [c for c in (mine.get("corners") or []) if c.get("nom_entry_dist") is not None]
            res = setup_analysis.analyze(mine, ref_lap, engineer_brain.tyre_state(hist),
                                         self._player_setup_dict(), corners, ranking)
            you = next((r for r in ranking if r["you"]), None)
            ref = next((r for r in ranking if r["idx"] == ref_idx), None)
            result = {**res, "you": you, "reference": ref, "cars_ranked": len(ranking)}
        self._setup_analysis_cache = (key, result)
        return result

    def load_voice_manifest(self):
        """
        Dynamically loads the voice manifest from backend/data/voice/manifest.json.
        Allows adding/updating clips without rebuilding or modifying code. The radio asks for it every tick, so
        the file is looked at once a second at most and parsed again only when it changed.
        """
        cache = StateManager._manifest_cache
        now = time.monotonic()
        if cache and now - cache["checked"] < 1.0:
            return cache["clips"]
        manifest_path = os.path.join(app_paths.BACKEND_DIR, "data", "voice", "manifest.json")
        try:
            mtime = os.path.getmtime(manifest_path)
        except OSError:
            mtime = None
        if cache and cache["mtime"] == mtime:
            cache["checked"] = now
            return cache["clips"]
        clips = ENGINEER_VOICE_CLIPS
        if mtime is not None:
            try:
                with open(manifest_path, "r", encoding="utf-8") as f:
                    clips = json.load(f).get("clips", ENGINEER_VOICE_CLIPS)
            except Exception as e:
                logger.warning(f"Failed to read manifest.json: {e}")
        StateManager._manifest_cache = {"checked": now, "mtime": mtime, "clips": clips}
        return clips

    def get_voice_clips(self):
        return self.load_voice_manifest()

    def trigger_voice_clip(self, clip_id):
        clips = self.load_voice_manifest()
        clip = next((c for c in clips if c["id"] == clip_id), None)
        if clip:
            self._current_voice_event = {
                **clip,
                "timestamp": time.time(),
                "event_id": f"{clip_id}_{int(time.time()*1000)}",
                "triggered_by": "manual_test"
            }
            return self._current_voice_event
        return None

    def _resolve_number_segment_file(self, num_key):
        """
        Safely resolves a number segment mp3 file on disk, avoiding 404s.
        """
        base_dir = app_paths.BACKEND_DIR
        num_dir = os.path.join(base_dir, "data", "voice", "segments", "numbers")
        candidate = f"{num_key}.mp3"
        if os.path.exists(os.path.join(num_dir, candidate)):
            return f"/voice/segments/numbers/{candidate}"
        
        # Fallbacks for decimals or integers
        safe_fallbacks = ["0_5.mp3", "1_0.mp3", "1_5.mp3", "1.mp3"]
        for fb in safe_fallbacks:
            if os.path.exists(os.path.join(num_dir, fb)):
                return f"/voice/segments/numbers/{fb}"
        return f"/voice/segments/numbers/1.mp3"

    def _phrase_url(self, key):
        """Full pre-baked sentence for a templated value (e.g. gap_ahead_1_4), or None if not baked.
        Preferred over prefix+number+suffix stitching because it keeps natural intonation."""
        base_dir = app_paths.BACKEND_DIR
        if os.path.exists(os.path.join(base_dir, "data", "voice", "phrases", f"{key}.mp3")):
            return f"/voice/phrases/{key}.mp3"
        return None

    def _completed_laps(self, player_idx):
        """Laps finished before the current one. In replay, lap_history is preloaded with every lap,
        so triggers must ignore laps the replay hasn't reached yet."""
        hist = self.lap_history.get(player_idx, [])
        cur_lap = 0
        if self.lap_data and hasattr(self.lap_data, "m_lapData"):
            try:
                cur_lap = safe_int(self.lap_data.m_lapData[player_idx].m_currentLapNum, 0)
            except Exception:
                cur_lap = 0
        if cur_lap <= 0:
            return hist
        return [h for h in hist if safe_int(h.get("lap", 0)) < cur_lap]

    def build_modular_stitched_event(self, event_type, value, extra=None):
        """
        Builds a modular audio stitching event with exact values and crossfade audio segments.
        Example: gap_ahead 1.4 -> "Gap to car ahead is 1.4 seconds." (pre-baked phrase, else prefix + number + suffix)
        """
        now = time.time()
        self._last_voice_trigger_time = now

        if event_type == "gap_ahead":
            gap_sec = max(0.2, safe_float(value))
            gap_rounded = round(gap_sec, 1)
            num_key = str(gap_rounded).replace(".", "_")
            num_file = self._resolve_number_segment_file(num_key)
            prefix = "/voice/segments/prefixes/gap_ahead.mp3"
            phrase = self._phrase_url(f"gap_ahead_{num_key}")

            if gap_rounded < 1.0:
                # 2026 rules: no DRS; overtake mode is available within one second of the car ahead
                suffix = "/voice/segments/suffixes/seconds_overtake.mp3"
                text = f"Gap to car ahead is {gap_rounded} seconds, overtake mode available."
                badge = f"AHEAD {gap_rounded}S (OVERTAKE)"
            else:
                suffix = "/voice/segments/suffixes/seconds.mp3"
                text = f"Gap to car ahead is {gap_rounded} seconds."
                badge = f"AHEAD {gap_rounded}S"

            return {
                "id": f"stitch_gap_ahead_{num_key}s",
                "type": "modular_stitched",
                "category": "rival_gap",
                "title": f"Gap Ahead ({gap_rounded}s)",
                "badge": badge,
                "text": text,
                "segments": [phrase] if phrase else [prefix, num_file, suffix],
                "fallback_url": "/voice/clips/radio_check.mp3",
                "measured_val": round(gap_sec, 2),
                "timestamp": now,
                "event_id": f"stitch_gap_{int(now*1000)}"
            }

        elif event_type == "pace_drop":
            delta_sec = safe_float(value)
            d_round = max(0.1, round(delta_sec, 1))
            num_key = str(d_round).replace(".", "_")
            num_file = self._resolve_number_segment_file(num_key)
            prefix = "/voice/segments/prefixes/pace_drop.mp3"
            phrase = self._phrase_url(f"pace_drop_{num_key}") if delta_sec >= 1.0 else None

            if delta_sec >= 1.0:
                suffix = "/voice/segments/suffixes/drop_box_this_lap.mp3"
                text = f"Pace dropped by {d_round} seconds. Tyres are finished, box this lap!"
                badge = f"PACE DROP {d_round}S (BOX)"
            else:
                suffix = "/voice/segments/suffixes/seconds.mp3"
                text = f"Pace dropped by {d_round} seconds."
                badge = f"PACE DROP {d_round}S"

            return {
                "id": f"stitch_pace_drop_{num_key}s",
                "type": "modular_stitched",
                "category": "pace_delta",
                "title": f"Pace Drop ({d_round}s)",
                "badge": badge,
                "text": text,
                "segments": [phrase] if phrase else [prefix, num_file, suffix],
                "fallback_url": "/voice/clips/radio_check.mp3",
                "priority": 100 if delta_sec >= 1.0 else 50,   # a box call cuts into the line on air
                "measured_val": round(delta_sec, 2),
                "timestamp": now,
                "event_id": f"stitch_pace_{int(now*1000)}"
            }

        return None

    def _brain_event(self, keys, text, text_ko, kind, title, badge, details=None, now=None, question=None,
                     category=None):
        """Radio event from engineer_brain line keys (only files that exist are played)."""
        now = now or time.time()
        base = app_paths.DATA_DIR
        urls = [engineer_brain.line_url(k) for k in (keys or [])]
        urls = [u for u in urls if os.path.exists(os.path.join(base, u.lstrip("/").replace("/", os.sep)))]
        return {
            "id": f"{kind}_{(keys or ['none'])[0]}",
            "type": kind,
            "category": category or ("qa" if kind == "qa_answer" else "setup"),
            "title": title,
            "badge": badge,
            "text": text,
            "text_ko": text_ko,
            "question": question,
            "scenario": " · ".join(details) if details else (question or ""),
            "details": details or [],
            "segments": urls,
            "keys": keys or [],
            "timestamp": now,
            "event_id": f"{kind}_{int(now * 1000)}",
        }

    def build_qa_snapshot(self):
        """Everything engineer_brain.answer() needs, read from the live state."""
        p = self.player_car_index
        snap = {"group": session_group(self.session_type), "laps": self._completed_laps(p),
                "setup": self._player_setup_dict(),
                "drs": radio_snapshot._drs_rules(self, self.session, p)}     # pre-2026 rules: DRS wording
        pl = None
        cur = 0
        try:
            pl = self.lap_data.m_lapData[p]
        except Exception:
            pass
        if pl is not None:
            pos = safe_int(getattr(pl, "m_carPosition", 0))
            snap["position"] = pos
            ga = safe_int(getattr(pl, "m_deltaToCarInFrontMinutesPart", 0)) * 60000 + safe_int(getattr(pl, "m_deltaToCarInFrontMSPart", 0))
            gl = safe_int(getattr(pl, "m_deltaToRaceLeaderMinutesPart", 0)) * 60000 + safe_int(getattr(pl, "m_deltaToRaceLeaderMSPart", 0))
            snap["gap_ahead_s"] = ga / 1000.0 if ga > 0 else None
            snap["gap_leader_s"] = gl / 1000.0 if gl > 0 else None
            total = safe_int(getattr(self.session, "m_totalLaps", 0)) if self.session else 0
            cur = safe_int(getattr(pl, "m_currentLapNum", 0))
            snap["laps_remaining"] = max(1, total - cur + 1) if total > 0 and cur > 0 else None
            ahead_idx = None
            try:
                for ci, cl in enumerate(self.lap_data.m_lapData):
                    if pos > 1 and safe_int(getattr(cl, "m_carPosition", 0)) == pos - 1:
                        ahead_idx = ci
                        break
            except Exception:
                ahead_idx = None
            if ahead_idx is not None:
                comp = [c for c in (self.get_sector_comparison(p, ahead_idx) or []) if c.get("lap", 0) < cur]
                if comp:
                    snap["sector_delta_vs_ahead"] = [sec["delta_ms"] for sec in comp[-1]["sectors"]]
                try:
                    snap["ahead_tyre_age"] = safe_int(self.car_status.m_carStatusData[ahead_idx].m_tyresAgeLaps)
                except Exception:
                    pass
        try:
            snap["my_tyre_age"] = safe_int(self.car_status.m_carStatusData[p].m_tyresAgeLaps)
        except Exception:
            pass
        try:
            snap["max_wear"] = max(safe_float(w) for w in self.car_damage.m_carDamageData[p].m_tyresWear)
        except Exception:
            snap["max_wear"] = None
        wear_laps = [h for h in snap["laps"] if h.get("tyres_wear") and not (h.get("flags") or {}).get("pit")]
        if len(wear_laps) >= 2:
            a, b = wear_laps[-2]["tyres_wear"], wear_laps[-1]["tyres_wear"]
            snap["worst_wear_rate"] = max(max(0.0, b[i] - a[i]) for i in range(4))
        gap_laps = [h for h in snap["laps"] if h.get("gap_ahead_ms")]
        if len(gap_laps) >= 2:
            snap["closing_s_per_lap"] = (gap_laps[-2]["gap_ahead_ms"] - gap_laps[-1]["gap_ahead_ms"]) / 1000.0
        # own sector times: last completed lap vs best lap (official session history)
        hist11 = self.session_history.get(p)
        cur_lap = self._player_lap_num()
        if hist11 is not None:
            rows = []
            for i in range(safe_int(getattr(hist11, "m_numLaps", 0))):
                if i >= len(hist11.m_lapHistoryData) or (cur_lap and i + 1 >= cur_lap):
                    break
                lh = hist11.m_lapHistoryData[i]
                lap_ms = safe_int(getattr(lh, "m_lapTimeInMS", 0))
                secs = [self._get_sector_time_ms(getattr(lh, f"m_sector{k}TimeMSPart", 0), getattr(lh, f"m_sector{k}TimeMinutes", 0)) for k in (1, 2, 3)]
                if lap_ms > 0 and all(x > 0 for x in secs):
                    rows.append((lap_ms, secs))
            if rows:
                snap["last_sectors_ms"] = rows[-1][1]
                snap["best_sectors_ms"] = min(rows, key=lambda r: r[0])[1]
        # the turn where the last lap lost the most time against the best lap, and why (lap_debrief)
        live = [h for h in snap["laps"] if self._clean_lap(h)]
        corners = self._debrief_corners()
        if len(live) >= 2 and corners:
            last = live[-1]
            best = min(live[:-1], key=lambda h: safe_int(h.get("time_ms", 0)))
            res = lap_debrief.analyze(last, best, corners, self._sector_starts())
            worst = res and res["worst"]
            if worst and worst["loss"] >= engineer_brain.NAMED_CORNER_LOSS:
                snap["worst_corner"] = worst
                snap["worst_corner_text"] = lap_debrief.describe(worst)
        return snap

    def answer_question(self, text):
        intent = engineer_brain.detect_intent(text)
        res = engineer_brain.answer(intent, self.build_qa_snapshot())
        ev = self._brain_event(res["keys"], res["text"], res["text_ko"], kind="qa_answer",
                               title=f"Q&A · {res['intent']}", badge="Q&A", details=res["details"], question=text)
        ev["intent"] = res["intent"]
        return ev

    # Which radio-call families of this class the engineer uses in each session type (no per-corner braking
    # metres: a real engineer names the turn that cost the time, after the lap). The situation calls of
    # backend/radio (start, positions, gaps, pit stops, flags, penalties, the car, weather, laps to go, the
    # finish, the qualifying cut) carry their own sessions and come on top of these.
    #  practice   : car and pace - a lap debrief when a lap loses a lot (how much, which turn, why), a new best
    #               with the timesheet position, setup calls (tyres, downforce, balance, traction), the long-run
    #               tyre life, high tyre wear
    #  qualifying : every push lap - off your best by how much, in which sector, at which turn and why, and
    #               "focus on that one" when the same turn costs time again
    #  race       : setup brief before the start, tyre wear per lap and strategy, pace: the turn and cause of a
    #               big lap loss
    SESSION_RADIO_PLAN = {
        "practice": {"lap_debrief", "setup", "stint", "tyre_deg"},
        "qualifying": {"lap_debrief"},
        "race": {"race_brief", "race_pace", "tyre_deg", "tyre_report"},
    }
    RADIO_MIN_GAP_S = 6.0          # between the starts of two radio calls ...
    RADIO_PAUSE_S = 1.0            # ... and at least this long after the line on air has ended
    RADIO_CUT_IN_S = 1.5           # an urgent call (safety car, box, flags) may cut in after this
    TYRE_REPORT_EVERY_LAPS = 3     # race: the wear-per-lap report comes every this many laps of a stint (1: every lap)
    PACE_DROP_TYRE_WEAR = 35.0     # % worn: only from here a lap 1 s slower is put down to the tyres (box call)
    RACE_PACE_TALK_M = 1500.0      # race: a slower lap is talked about in the first part of the next lap only
    RACE_PACE_EVERY_LAPS = 3       # ... and at most this often (an engineer does not nag every lap)
    RADIO_EVENT_CODES = {"SCAR", "RDFL", "COLL", "CHQF", "LGOT", "FTLP", "RTMT", "PENA", "DTSV", "SGSV"}
    DEBRIEF_WINDOW_M = (150.0, 1200.0)       # lap distance after the line where the lap debrief is given
    PRACTICE_TALK_M = (150.0, 3000.0)        # practice setup / long-run calls (after the debrief)

    def _sector_starts(self):
        try:
            return (safe_float(self.session.m_sector2LapDistanceStart), safe_float(self.session.m_sector3LapDistanceStart))
        except Exception:
            return None

    def _debrief_corners(self):
        """Corner map for naming turns: the official one (24 tracks), else a learned one (reverse layouts, Madrid).
        Never the fallback map of another track, which would name the wrong turn."""
        if self.circuit_corners and self.circuit_data_manager.has_corner_data(self.current_track_id):
            return self.circuit_corners
        return self._learned_corners()

    OVERLAY_TURN_DIR = os.path.join(app_paths.OVERLAY_DIR, "curvas")

    def _learned_corners(self):
        """Tracks without official corner data: the overlay's learned turn map when it has one (the same numbers
        as the halo's TURN box), else corners learned from our own best clean lap's steering (also written for the
        overlay). Cached per track and session; [] until there is a clean lap."""
        tid = self.current_track_id
        cache = getattr(self, "_learned_corner_cache", None)
        if cache and cache[0] == (tid, self.session_uid):
            return cache[1]
        corners = self._overlay_turn_map(tid)
        if not corners:
            laps = [h for h in self.lap_history.get(self.player_car_index, []) if self._clean_lap(h)]
            if not laps:
                return []
            corners = lap_debrief.learn_corners(min(laps, key=lambda h: safe_int(h["time_ms"]))["telemetry_points"])
            if corners:
                self._write_overlay_turn_map(tid, corners)
        if corners:
            self._learned_corner_cache = ((tid, self.session_uid), corners)
        return corners

    def _overlay_turn_map(self, tid):
        try:
            with open(os.path.join(self.OVERLAY_TURN_DIR, f"{tid}.json"), encoding="utf-8") as f:
                data = json.load(f)
            out = []
            for c in data.get("corners") or []:
                s, e = float(c["start"]), float(c["end"])
                out.append({"turn": int(c["n"]), "name": f"Turn {int(c['n'])}", "type": "corner", "entry_dist": s,
                            "apex_dist": (s + e) / 2, "exit_dist": e,
                            "direction": {"L": "Left", "R": "Right"}.get(c.get("dir"))})
            return out
        except Exception:
            return []

    def _write_overlay_turn_map(self, tid, corners):
        path = os.path.join(self.OVERLAY_TURN_DIR, f"{tid}.json")
        if os.path.exists(path) or not os.path.isdir(self.OVERLAY_TURN_DIR):
            return
        try:
            length = safe_int(getattr(self.session, "m_trackLength", 0)) if self.session else 0
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"trackId": tid, "trackLength": length, "learned": True,
                           "source": "f125-engineer learned from steering",
                           "corners": [{"n": c["turn"], "start": c["entry_dist"], "end": c["exit_dist"],
                                        "dir": c["direction"][0]} for c in corners]}, f, indent=1)
        except Exception as e:
            logger.warning(f"Learned turn map not written: {e}")

    @staticmethod
    def _clean_lap(h, allow_invalid=False):
        """A timed lap with telemetry, without a pit stop or safety car (and not deleted for track limits)."""
        f = h.get("flags") or {}
        return (safe_int(h.get("time_ms", 0)) > 0 and len(h.get("telemetry_points") or []) >= 30
                and not f.get("pit") and not f.get("sc") and (allow_invalid or not f.get("invalid")))

    def _timesheet_position(self):
        """(our timesheet position, gap to P1 in s) or (None, None) with fewer than 2 timed cars."""
        sheet = self.practice_timesheet()
        if len(sheet) < 2:
            return None, None
        k = next((k for k, r in enumerate(sheet) if r["idx"] == self.player_car_index), None)
        if k is None:
            return None, None
        return k + 1, round((sheet[k]["ms"] - sheet[0]["ms"]) / 1000.0, 3)

    def _set_event(self, ev, now):
        self._last_voice_trigger_time = now
        self._current_voice_event = ev
        return ev

    def _lap_debrief_event(self, group, hist, now):
        """Practice / qualifying / time trial: once after each clean lap, between 150 and 1200 m into the next."""
        last = hist[-1]
        lap_no = safe_int(last.get("lap", 0))
        cond_key = f"debrief_{lap_no}"
        if cond_key in self._triggered_voice_conditions:
            return None
        try:
            dist = safe_float(self.lap_data.m_lapData[self.player_car_index].m_lapDistance, -1.0)
        except Exception:
            dist = -1.0
        if not self.DEBRIEF_WINDOW_M[0] <= dist <= self.DEBRIEF_WINDOW_M[1]:
            return None
        self._triggered_voice_conditions.add(cond_key)
        if not self._clean_lap(last, allow_invalid=True):
            return None                      # out / in lap or safety car
        prev = [h for h in hist[:-1] if self._clean_lap(h)]
        best = min(prev, key=lambda h: safe_int(h["time_ms"])) if prev else None
        last_ms, best_ms = safe_int(last["time_ms"]), safe_int(best["time_ms"]) if best else 0
        if best and last_ms > best_ms * 1.07:
            return None                      # cool-down lap
        invalid = bool((last.get("flags") or {}).get("invalid"))
        is_pb = bool(best) and last_ms < best_ms
        if invalid and group == "practice" and not is_pb:
            return None                      # practice: only a deleted best lap is worth a call
        rank, gap_top = self._timesheet_position()
        analysis = None
        details = [f"Lap {lap_no} {self._format_ms(last_ms)}" + (" (deleted: track limits)" if invalid else "")
                   + (f" vs best lap {best.get('lap')} {self._format_ms(best_ms)}: {(last_ms - best_ms) / 1000.0:+.3f}s"
                      if best else " (first timed lap)")]
        if rank:
            details.append(f"Timesheet P{rank}, {gap_top:+.3f}s to P1")
        if best and not invalid:
            analysis = lap_debrief.analyze(last, best, self._debrief_corners(), self._sector_starts()) or {
                "lap_delta": round((last_ms - best_ms) / 1000.0, 3), "sectors": None, "corners": [], "worst": None}
            if analysis.get("sectors"):
                details.append("Sectors vs best: " + ", ".join(f"S{i + 1} {d:+.2f}s" for i, d in enumerate(analysis["sectors"])))
            details += [lap_debrief.describe(r) for r in analysis["corners"][:3] if r["loss"] >= 0.05]
        res = engineer_brain.lap_debrief(group, analysis, is_pb, self._debrief_prev_turn, rank, details,
                                         gap_top=gap_top, first=best is None, invalid=invalid)
        if not res:
            return None
        self._debrief_prev_turn = res.get("turn")
        ev = self._brain_event(res["keys"], res["text"], res["text_ko"], kind="lap_debrief",
                               title=f"Lap {lap_no} debrief", badge="DEBRIEF", details=res["details"], now=now)
        return self._set_event(ev, now)

    def _race_lap_loss_event(self, last, prev, now):
        """Race: a lap 0.45-1.0 s slower than the one before -> the turn that cost the time and why, or None."""
        if not (self._clean_lap(last, allow_invalid=True) and self._clean_lap(prev, allow_invalid=True)):
            return None
        analysis = lap_debrief.analyze(last, prev, self._debrief_corners(), self._sector_starts())
        details = [lap_debrief.describe(r) for r in (analysis or {}).get("corners", [])[:3] if r["loss"] >= 0.05]
        res = engineer_brain.lap_debrief("race", analysis, False, details=details)
        if not res:
            return None
        ev = self._brain_event(res["keys"], res["text"], res["text_ko"], kind="lap_debrief",
                               title=f"Lap {last.get('lap')}: time lost", badge="PACE", details=res["details"], now=now)
        return self._set_event(ev, now)

    def evaluate_voice_triggers(self, is_replay=False):
        """
        Intelligent F1 Race Engineer Voice Matching Engine.
        Quantizes real-time kinematics, tyre degradation rates, pace deltas, and rival intervals
        to dynamically trigger the most accurate English Red Bull engineer radio voice clip from manifest.json.
        """
        now = time.time()
        group = session_group(self.session_type)
        if safe_int(self.session_type) == 18:
            group = "qualifying"   # time trial: every lap is a push lap, no tyre wear or rivals to talk about
        plan = self.SESSION_RADIO_PLAN.get(group, self.SESSION_RADIO_PLAN["practice"])

        # The situation detectors (backend/radio) see every tick, also while a line is on air, so no change of
        # state is missed. Their calls wait with the director.
        events, self._radio_events = self._radio_events, []
        snap = radio_snapshot.take(self, now, events)
        self._radio.observe(snap)

        # Pause between calls: long enough for the line on air to end. Only an urgent call cuts in.
        on_air = self._current_voice_event or {}
        since = now - self._last_voice_trigger_time
        if since < max(self.RADIO_MIN_GAP_S, speech_seconds(on_air.get("text")) + self.RADIO_PAUSE_S):
            call = self._radio.take(now, min_priority=RADIO_URGENT) if since >= self.RADIO_CUT_IN_S else None
            return self._radio_call_event(call, now) if call else self._current_voice_event

        clips = self.load_voice_manifest()
        clip_map = {c["id"]: c for c in clips}

        def emit_event(clip_id, reason="telemetry_trigger"):
            target = clip_map.get(clip_id)
            if not target:
                return None
            self._last_voice_trigger_time = now
            self._current_voice_event = {
                **target,
                "timestamp": now,
                "event_id": f"{clip_id}_{int(now * 1000)}",
                "triggered_by": reason,
            }
            return self._current_voice_event

        # 1. Initial Radio Check (Session Start)
        if "session_start" not in self._triggered_voice_conditions:
            self._triggered_voice_conditions.add("session_start")
            return emit_event("radio_check", "session_start")

        # 1b. Race: setup brief for today's track temperature and weather, before the start only
        if "race_brief" in plan and "race_brief" not in self._triggered_voice_conditions:
            self._triggered_voice_conditions.add("race_brief")
            if self._race_not_started():
                ev = self._race_brief_event(now)
                if ev:
                    self._last_voice_trigger_time = now
                    self._current_voice_event = ev
                    return ev

        # 1c. Situation calls that matter now (places won and lost, pit lane, flags, penalties, damage ...)
        call = self._radio.take(now, min_priority=RADIO_IMPORTANT)
        if call:
            return self._radio_call_event(call, now)
        if snap.finished or snap.in_pit:
            call = self._radio.take(now)       # after the flag / in the pit lane: no lap-by-lap calls
            return self._radio_call_event(call, now) if call else self._current_voice_event

        # Extract player telemetry state
        player_idx = self.player_car_index
        wear = []
        if self.car_damage and hasattr(self.car_damage, "m_carDamageData"):
            try:
                p_dmg = self.car_damage.m_carDamageData[player_idx]
                wear = [round(safe_float(w), 1) for w in p_dmg.m_tyresWear]
            except Exception:
                wear = []

        max_wear = max(wear) if wear else 0.0
        avg_wear = sum(wear) / 4.0 if wear else 0.0

        # Tyre Compound determination
        tyre_name = "Medium"
        if self.car_status and hasattr(self.car_status, "m_carStatusData"):
            try:
                visual_compound = self.car_status.m_carStatusData[player_idx].m_visualTyreCompound
                tyre_name = TYRE_VISUAL_MAP.get(visual_compound, "Medium")
            except Exception:
                tyre_name = "Medium"

        hist = self._completed_laps(player_idx)
        num_completed_laps = len(hist)

        # 2. Tyre Wear Rate & Compound Degradation (per lap delta)
        wear_rate_per_lap = 0.0
        if num_completed_laps >= 2:
            prev_lap_wear = hist[-2].get("tyres_wear", [])
            curr_lap_wear = hist[-1].get("tyres_wear", [])
            if prev_lap_wear and curr_lap_wear:
                diffs = [c - p for c, p in zip(curr_lap_wear, prev_lap_wear) if c >= p]
                if diffs:
                    wear_rate_per_lap = sum(diffs) / len(diffs)

        # High deg check (>5% or >10% per lap): once per stint each, from the third lap on a set (both laps of the
        # rate are then on this set), and not on the last lap of a race
        last_lap = group == "race" and snap.laps_left == 1
        stint_id = snap.lap - snap.tyre_age          # the lap this set went on: the same for the whole stint
        if "tyre_deg" not in plan or snap.tyre_age < 2 or last_lap:
            wear_rate_per_lap = 0.0
        if wear_rate_per_lap >= 10.0:
            cond_key = f"tyre_crit_10_{stint_id}"
            if cond_key not in self._triggered_voice_conditions:
                self._triggered_voice_conditions.add(cond_key)
                self._tyre_deg_lap = snap.lap
                if tyre_name == "Soft":
                    return emit_event("tyre_soft_deg_10pct", "critical_wear_10")
                elif tyre_name == "Hard":
                    return emit_event("tyre_hard_deg_10pct", "critical_wear_10")
                elif tyre_name in ("Inter", "Wet"):
                    return emit_event(f"tyre_{tyre_name.lower()}_deg_10pct", "critical_wear_10")
                else:
                    return emit_event("tyre_med_deg_10pct", "critical_wear_10")
        elif wear_rate_per_lap >= 5.0:
            cond_key = f"tyre_high_5_{stint_id}"
            if cond_key not in self._triggered_voice_conditions:
                self._triggered_voice_conditions.add(cond_key)
                self._tyre_deg_lap = snap.lap
                if tyre_name == "Soft":
                    return emit_event("tyre_soft_deg_5pct", "high_wear_5")
                elif tyre_name == "Hard":
                    return emit_event("tyre_hard_deg_5pct", "high_wear_5")
                elif tyre_name in ("Inter", "Wet"):
                    return emit_event(f"tyre_{tyre_name.lower()}_deg_5pct", "high_wear_5")
                else:
                    return emit_event("tyre_med_deg_5pct", "high_wear_5")

        # 3. Box calls: radio/situations/pit.py (per stint, with the rejoin position)

        try:
            p_lap_now = self.lap_data.m_lapData[player_idx]
            lap_dist = safe_float(getattr(p_lap_now, "m_lapDistance", -1.0), -1.0)
            cur_lap = safe_int(getattr(p_lap_now, "m_currentLapNum", 0))
        except Exception:
            lap_dist, cur_lap = -1.0, 0

        # 4. Lap debrief (practice / qualifying): after each clean lap, how far off the best it was, where the
        #    time went and why (lap_debrief.py); a new best in practice adds the timesheet position
        if "lap_debrief" in plan and hist:
            ev = self._lap_debrief_event(group, hist, now)
            if ev:
                return ev

        # 5. Race pace vs the previous lap (SC / VSC and pit laps excluded): 1.0-3.0 s slower on worn tyres ->
        #    box call, on tyres that are still fine -> the turn that cost the time and why (else "reset");
        #    0.45-1.0 s slower -> the turn and why (nothing when no turn stands out: no invented causes).
        #    A quicker lap is called by radio/situations/pace.py with the real number.
        if (num_completed_laps >= 2 and "race_pace" in plan and 0.0 <= lap_dist <= self.RACE_PACE_TALK_M
                and cur_lap - self._race_pace_lap >= self.RACE_PACE_EVERY_LAPS and not last_lap):
            # lap_history entries store "time_ms" (older caches used "lap_time_ms")
            last_lap_ms = safe_int(hist[-1].get("time_ms", 0) or hist[-1].get("lap_time_ms", 0))
            prev_lap_ms = safe_int(hist[-2].get("time_ms", 0) or hist[-2].get("lap_time_ms", 0))
            disturbed = any((h.get("flags") or {}).get("sc") or (h.get("flags") or {}).get("pit")
                            for h in hist[-2:])
            if last_lap_ms > 0 and prev_lap_ms > 0 and not disturbed:
                pace_delta_sec = (last_lap_ms - prev_lap_ms) / 1000.0
                if 1.0 <= pace_delta_sec < 3.0:      # 3 s+ is an incident (spin, off, damage), not tyres
                    cond_key = f"pace_drop_1s_{cur_lap}"
                    if cond_key not in self._triggered_voice_conditions:
                        self._triggered_voice_conditions.add(cond_key)
                        self._race_pace_lap = cur_lap
                        left = snap.laps_left
                        if max_wear >= self.PACE_DROP_TYRE_WEAR and (left is None or left > 3):
                            stitched = self.build_modular_stitched_event("pace_drop", pace_delta_sec)
                            if stitched:
                                self._current_voice_event = stitched
                                return self._current_voice_event
                        else:
                            ev = self._race_lap_loss_event(hist[-1], hist[-2], now)
                            if ev:
                                return ev
                            en, ko = radio_lines.join(["pace_reset"])
                            ev = self._brain_event(["pace_reset"], en, ko, kind="race_pace",
                                                   title=f"Lap {hist[-1].get('lap')}: off the pace", badge="PACE",
                                                   details=[f"{pace_delta_sec:+.3f}s vs the lap before"], now=now,
                                                   category="pace")
                            return self._set_event(ev, now)
                elif 0.45 <= pace_delta_sec < 1.0:
                    cond_key = f"pace_drop_half_{cur_lap}"
                    if cond_key not in self._triggered_voice_conditions:
                        self._triggered_voice_conditions.add(cond_key)
                        ev = self._race_lap_loss_event(hist[-1], hist[-2], now)
                        if ev:
                            self._race_pace_lap = cur_lap
                            return ev

        # 6. Practice setup calls (after the debrief, 150-3000 m into the lap): at most one per lap, the same
        #    call at most once every 4 laps. Our tyres first (temperatures / wear, docs/SETUP_GUIDE.md §3), then
        #    the comparison with the fastest car (setup_analysis: downforce level, balance, traction).
        talk = self.PRACTICE_TALK_M[0] <= lap_dist <= self.PRACTICE_TALK_M[1]
        if "setup" in plan and num_completed_laps >= 2 and talk and f"setup_lap_{cur_lap}" not in self._triggered_voice_conditions:
            rec = engineer_brain.setup_recommendation(hist, self._player_setup_dict())
            for rule, key, details in engineer_brain.setup_radio(rec, self.practice_setup_analysis()):
                cond_key = f"setup_{rule}_{cur_lap // 4}"
                if cond_key in self._triggered_voice_conditions:
                    continue
                self._triggered_voice_conditions.update({cond_key, f"setup_lap_{cur_lap}"})
                en, ko = engineer_brain.SETUP_TEXT[key]
                ev = self._brain_event([key], en, ko, kind="setup_advice", title=f"Setup: {rule.replace('_', ' ')}",
                                       badge="SETUP", details=details, now=now)
                return self._set_event(ev, now)

        # 7a. Practice long run: every 3 laps on a set that is 3+ laps old, the wear per lap and how many laps
        #     the set would last
        if "stint" in plan and talk and wear and self.car_status:
            cond_key = f"stint_{cur_lap // 3}"
            try:
                age = safe_int(self.car_status.m_carStatusData[player_idx].m_tyresAgeLaps)
            except Exception:
                age = 0
            if age >= 3 and cond_key not in self._triggered_voice_conditions:
                self._triggered_voice_conditions.add(cond_key)
                res = engineer_brain.stint_projection(wear, age)
                if res:
                    ev = self._brain_event(res["keys"], res["text"], res["text_ko"], kind="stint",
                                           title="Long run: tyre life", badge="TYRES", details=res["details"], now=now)
                    return self._set_event(ev, now)

        # 7. Gaps to the cars ahead and behind: radio/situations/gaps.py

        # 8. Race: tyre wear per lap on this set, after the gap call (700-1500 m), every TYRE_REPORT_EVERY_LAPS
        #    laps of the stint; whenever that rate reaches the wear limit before the ideal pit lap a strategy call
        #    comes with it (at most every 3 laps). Not under a safety car.
        if ("tyre_report" in plan and self.lap_data and self.car_status and self.car_damage and snap.sc == 0
                and not last_lap):
            try:
                p_lap = self.lap_data.m_lapData[player_idx]
                lap_dist = safe_float(getattr(p_lap, "m_lapDistance", -1.0), -1.0)
                cur_lap = safe_int(getattr(p_lap, "m_currentLapNum", 0))
                cond_key = f"tyre_report_lap{cur_lap}"
                if 700.0 <= lap_dist <= 1500.0 and cond_key not in self._triggered_voice_conditions:
                    self._triggered_voice_conditions.add(cond_key)
                    age = safe_int(self.car_status.m_carStatusData[player_idx].m_tyresAgeLaps)
                    wear4 = [safe_float(w) for w in self.car_damage.m_carDamageData[player_idx].m_tyresWear]
                    strat_key = f"tyre_strategy_{cur_lap // 3}"
                    res = engineer_brain.tyre_report(
                        wear4, age, cur_lap,
                        safe_int(getattr(self.session, "m_pitStopWindowIdealLap", 0)) if self.session else 0,
                        safe_int(getattr(self.session, "m_pitStopWindowLatestLap", 0)) if self.session else 0,
                        with_strategy=strat_key not in self._triggered_voice_conditions)
                    due = (age >= self.TYRE_REPORT_EVERY_LAPS and age % self.TYRE_REPORT_EVERY_LAPS == 0
                           and self._tyre_deg_lap != cur_lap)       # one tyre call a lap
                    if res and (res["strategy"] or due):
                        if res["strategy"]:
                            self._triggered_voice_conditions.add(strat_key)
                        ev = self._brain_event(res["keys"], res["text"], res["text_ko"], kind="tyre_report",
                                               title="Tyre strategy" if res["strategy"] else "Tyre wear per lap",
                                               badge="STRATEGY" if res["strategy"] else "TYRES",
                                               details=res["details"], now=now)
                        self._last_voice_trigger_time = now
                        self._current_voice_event = ev
                        return ev
            except Exception:
                pass

        # 9. The other situation calls (gaps, laps to go, pace, fuel, battery ...)
        call = self._radio.take(now)
        if call:
            return self._radio_call_event(call, now)
        return self._current_voice_event

    def _radio_call_event(self, call, now):
        """A call of the radio director (backend/radio) as a voice event."""
        sit = call.situation
        en, ko = radio_lines.join(call.keys)
        ev = self._brain_event(call.keys, en, ko, kind="radio", title=sit.title, badge=sit.badge,
                               details=call.details, now=now, category=radio_situations.TOPIC_OF[sit.id])
        ev["situation"] = sit.id
        ev["priority"] = call.priority
        self._radio_seq += 1               # the dashboard plays an event once, by its id: never reuse one
        ev["event_id"] = f"radio_{sit.id}_{self._radio_seq}_{int(now * 1000)}"
        return self._set_event(ev, now)

    SECTOR_DELTA_MAX_MS = 1500     # a bigger sector difference is a stop or an incident, not pace

    def radio_sector_deltas_ahead(self):
        """(s1, s2, s3) in s: our sector times minus those of the car one place ahead, on the last lap both
        finished (+ = we are slower). None when there is no such lap, when our lap had a safety car or a pit
        stop, or when a sector differs by more than SECTOR_DELTA_MAX_MS (his stop, an incident)."""
        p = self.player_car_index
        try:
            laps = self.lap_data.m_lapData
            pos, cur = safe_int(laps[p].m_carPosition), safe_int(laps[p].m_currentLapNum)
            ahead = next((i for i, c in enumerate(laps) if pos > 1 and safe_int(getattr(c, "m_carPosition", 0)) == pos - 1), None)
        except Exception:
            return None
        if ahead is None:
            return None
        done = [c for c in (self.get_sector_comparison(p, ahead) or []) if c.get("lap", 0) < cur]
        if not done:
            return None
        last = done[-1]
        flags = self._lap_flags.get(last["lap"]) or {}
        deltas = [sec["delta_ms"] for sec in last["sectors"]]
        if (flags.get("sc") or flags.get("pit") or any(sec["player_ms"] <= 0 or sec["rival_ms"] <= 0 for sec in last["sectors"])
                or any(abs(d) > self.SECTOR_DELTA_MAX_MS for d in deltas)):
            return None
        return tuple(d / 1000.0 for d in deltas)

    def radio_sample_event(self, situation_id):
        """QA page: play an example call of a situation. None for an unknown id."""
        if situation_id not in radio_situations.SITUATIONS:
            return None
        return self._radio_call_event(self._radio.sample(situation_id), time.time())

    def _race_not_started(self):
        """On the grid / formation lap: lap 1 and the lap clock not running yet."""
        try:
            pl = self.lap_data.m_lapData[self.player_car_index]
            return (safe_int(getattr(pl, "m_currentLapNum", 0)) <= 1
                    and safe_int(getattr(pl, "m_currentLapTimeInMS", 0)) <= 1000)
        except Exception:
            return False

    def _race_rain_chance(self):
        """Highest rain % in the weather forecast samples for this (race) session."""
        s = self.session
        try:
            n = min(safe_int(s.m_numWeatherForecastSamples), len(s.m_weatherForecastSamples))
            vals = [safe_int(x.m_rainPercentage) for x in s.m_weatherForecastSamples[:n]
                    if safe_int(x.m_sessionType) == safe_int(self.session_type)]
            return max(vals) if vals else 0
        except Exception:
            return 0

    def _race_brief_event(self, now):
        s = self.session
        if s is None:
            return None
        res = engineer_brain.race_brief(safe_int(getattr(s, "m_weather", 0)), safe_int(getattr(s, "m_trackTemperature", 0)),
                                        safe_int(getattr(s, "m_airTemperature", 0)), self._race_rain_chance(),
                                        self._player_setup_dict())
        return self._brain_event(res["keys"], res["text"], res["text_ko"], kind="race_brief",
                                 title="Race brief: setup", badge="SETUP", details=res["details"], now=now)
