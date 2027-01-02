import asyncio
import logging
import time
import json
import re
import os
import socket
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from telemetry.listener import F1UDPListener
from telemetry.f1_types.router import parse_packet, packet_format, PACKET_FORMAT
from state_mgmt.manager import StateManager, TRACK_MAP, ENGINEER_VOICE_CLIPS
from state_mgmt.sessions import (list_sessions, session_frame_refs, frame_session_uid, packet_session_uid,
                                 recorded_circuits, latest_recorded_circuit)
from state_mgmt import engineer_brain
from state_mgmt.recordings import Recordings, ReplayRunning
from state_mgmt.recorder import Recorder
from state_mgmt.stream import DashboardStream
from typing import Optional
from pydantic import BaseModel
from overlay_manager import OverlayManager, _port_busy_tcp
from telemetry.encoder import encode_packet
import app_paths
import support
import app_window
import bug_log
from presence import Presence

app = FastAPI()
# Our own page is served by this server, so it needs no CORS. Only the Vite dev server is another origin.
DEV_ORIGINS = [f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (5173, 5174)]
app.add_middleware(
    CORSMiddleware,
    allow_origins=DEV_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@app.middleware("http")
async def _always_revalidate_html(request, call_next):
    """The web UI's index.html names the current build's hashed JS bundle. Without this header a browser may
    reuse a cached index.html after a rebuild and keep running the old app (old sounds, old UI)."""
    response = await call_next(request)
    if response.headers.get("content-type", "").startswith("text/html"):
        response.headers["Cache-Control"] = "no-cache"
    return response


def _own_page(headers):
    """True for our own page, the dev server, and programs (they send no Origin). A browser always names the page
    a request comes from, so a website open in another tab cannot press this app's buttons."""
    origin = headers.get("origin")
    return not origin or origin in DEV_ORIGINS or origin.split("://", 1)[-1] == headers.get("host")


@app.middleware("http")
async def _only_from_our_own_page(request, call_next):
    if request.method in ("POST", "DELETE") and not _own_page(request.headers):
        return JSONResponse({"error": "not allowed from another website"}, status_code=403)
    return await call_next(request)

BASE_DIR = app_paths.PROJECT_DIR   # project/ from source, the .exe's folder in the cx_Freeze build
DEBUG_FILE_PATH = os.path.join(BASE_DIR, "docs", "debug_payload.json")
VOICE_DIR = os.path.join(BASE_DIR, "backend", "data", "voice")
if os.path.exists(VOICE_DIR):
    app.mount("/voice", StaticFiles(directory=VOICE_DIR), name="voice")
    logger.info(f"Mounted static voice directory from {VOICE_DIR}")



class Dict2Obj:
    def __init__(self, d):
        for k, v in d.items():
            if isinstance(v, dict):
                setattr(self, k, Dict2Obj(v))
            elif isinstance(v, list):
                setattr(self, k, [Dict2Obj(i) if isinstance(i, dict) else i for i in v])
            else:
                setattr(self, k, v)


udp_listener = None
state_manager = StateManager(auto_preload=True)
# TV overlay (project/overlay): separate Node/Electron program fed by our UDP stream
overlay_manager = OverlayManager(BASE_DIR)

# Seed state_manager with debug_payload.json snapshot so live mode has immediate valid session state
if os.path.exists(DEBUG_FILE_PATH):
    try:
        with open(DEBUG_FILE_PATH, "r", encoding="utf-8") as f:
            seed_data = json.load(f)
        for key, pkt_dict in seed_data.items():
            if key.startswith("packet_id_") and isinstance(pkt_dict, dict):
                pid = int(key.replace("packet_id_", ""))
                state_manager.update(pid, Dict2Obj(pkt_dict))
        _seed_circuit = latest_recorded_circuit(os.path.join(BASE_DIR, "backend", "data"))
        state_manager.preload_circuit_laps(_seed_circuit)
        logger.info(f"Seeded state_manager from debug_payload.json and preloaded {_seed_circuit or 'no'} laps.")
    except Exception as e:
        logger.warning(f"Failed to seed state_manager from debug_payload.json: {e}")

latest_raw_packet_objs = {}
_raw_session_uid = None      # the session those packets belong to
_last_raw_dump_time = 0.0
_live_clients = 0   # open live dashboards; raw packets are recorded to lapN.jsonl only while one is open
# Recording retention: a session's recording is kept only while it is the one being recorded (unless the
# "keep recordings" setting is on); see state_mgmt/recordings.py
recordings = Recordings(os.path.join(BASE_DIR, "backend", "data"))
recordings.is_live = lambda: _live_clients > 0
# The snapshots are converted to JSON and written on the recorder's own thread, never on the event loop
recorder = Recorder(recordings, os.path.join(BASE_DIR, "backend", "data"), DEBUG_FILE_PATH, TRACK_MAP)


def ensure_udp_listener(port=20777, update_rate=60):
    """One app-wide listener for the game's UDP stream, started at launch, so the TV overlay can come up on
    the first game packet even before a dashboard is opened. Dashboards reuse it; it is not stopped when a
    dashboard closes."""
    global udp_listener, _udp_error
    if udp_listener is not None and udp_listener.port == port and udp_listener.is_listening:
        return udp_listener
    if udp_listener:
        udp_listener.stop()
    udp_listener = F1UDPListener(port=port, update_rate=update_rate, on_raw=overlay_manager.forward)
    try:
        udp_listener.start()
    except OSError as e:
        if _udp_error != port:
            logger.warning(f"UDP {port} not available: {e}")
        udp_listener, _udp_error = None, port
        return None
    _udp_error = None
    asyncio.create_task(udp_listener.listen(on_udp_packet_received))
    return udp_listener


_no_dashboard_since = None   # game data has been flowing since then with no LIVE dashboard connected
_radio_hint_at = 0.0         # when the "engineer radio off" notice was last shown on the TV overlay
_last_game_packet_at = 0.0
_udp_error = None            # the UDP port we could not open (another program has it), None when it is open
_other_format = None         # (UDP format, when) of the last packet in a format this app does not read
_ui_port = 8080              # port of the web UI, set by run()
LIVE_PAGE = "/?start=live"   # the page the app opens with: straight to the analysis screen (frontend App.jsx)
RADIO_HINT_AFTER_S, RADIO_HINT_EVERY_S = 15.0, 600.0


RADIO_NEEDS_DATA_WITHIN_S = 3.0


def game_data_live(now=None):
    """The game has sent a packet in the last few seconds (live UDP, not the seeded snapshot)."""
    now = time.time() if now is None else now
    return _last_game_packet_at > 0 and now - _last_game_packet_at < RADIO_NEEDS_DATA_WITHIN_S


def game_status(now=None):
    """Sent to the dashboard with every live message. live: the game is sending now (False: what is on screen is
    the last session). seen: it has sent something since the app started (False: what is on screen is the sample race
    of docs/debug_payload.json, nothing of the user's). When nothing arrives, the reason if we know it: the game sends
    another UDP format, or another program holds the UDP port."""
    now = time.time() if now is None else now
    other = _other_format[0] if _other_format and now - _other_format[1] < 10.0 else None
    return {"live": game_data_live(now), "seen": _last_game_packet_at > 0, "format": other, "udp_error": _udp_error}


def radio_off_hint(now=None):
    """The engineer radio is worked out and played by a LIVE dashboard (get_frontend_payload ->
    evaluate_voice_triggers -> the browser). Driving with only the TV overlay keeps the radio silent, so
    after 15 s of game data without a LIVE dashboard the overlay says so (again at most every 10 min)."""
    global _no_dashboard_since, _radio_hint_at, _last_game_packet_at
    now = time.time() if now is None else now
    gap = now - _last_game_packet_at
    _last_game_packet_at = now
    if _live_clients > 0:
        _no_dashboard_since = None
        return False
    if _no_dashboard_since is None or gap > 30.0:   # first packet, or the game came back after a break
        _no_dashboard_since = now
        return False
    if now - _no_dashboard_since >= RADIO_HINT_AFTER_S and now - _radio_hint_at >= RADIO_HINT_EVERY_S:
        if overlay_manager.toast(f"ENGINEER RADIO OFF - open localhost:{_ui_port} and start in LIVE mode"):
            _radio_hint_at = now
            return True
    return False


def on_udp_packet_received(data: bytes):
    """Callback function when UDP listener receives a packet."""
    global _last_raw_dump_time, _other_format, _raw_session_uid
    # (the TV overlay already has this packet: the listener's receive thread forwards it on arrival)
    packet_id, parsed_packet = parse_packet(data)
    fmt = packet_format(data)
    if fmt not in (None, PACKET_FORMAT):
        _other_format = (fmt, time.time())               # the dashboard asks for the right setting (game_status)
        if fmt == 2025:
            overlay_manager.on_game_packet(live=True)    # the TV overlay reads this format too
        return
    if parsed_packet:
        _other_format = None
        overlay_manager.on_game_packet(live=True)   # TV overlay switch ON: starts the overlay on the first game packet
        radio_off_hint()
        state_manager.update(packet_id, parsed_packet)
        if parsed_packet.m_header.m_sessionUID != _raw_session_uid:     # a recording never mixes two sessions
            _raw_session_uid = parsed_packet.m_header.m_sessionUID
            latest_raw_packet_objs.clear()
        if packet_id != 3:      # events (button presses, speed traps ...) are not part of the recorded state
            latest_raw_packet_objs[f"packet_id_{packet_id}"] = parsed_packet

        current_time = time.time()
        # record at 5Hz max, dashboard open, not the same moment over and over while the game is paused
        if _live_clients > 0 and current_time - _last_raw_dump_time > 0.2 and not state_manager.game_paused:
            _last_raw_dump_time = current_time
            current_lap = 1
            try:
                if getattr(state_manager, 'lap_data', None):
                    player_idx = parsed_packet.m_header.m_playerCarIndex
                    current_lap = state_manager.lap_data.m_lapData[player_idx].m_currentLapNum
            except Exception:
                pass
            # only hand the packets over: the recorder thread turns them into JSON and writes them
            recorder.submit(current_time, dict(latest_raw_packet_objs),
                            getattr(state_manager, 'current_track_id', -1), current_lap)


def get_available_replays():
    """Scan backend/data directory for available circuits and valid lap files."""
    data_dir = os.path.join(BASE_DIR, "backend", "data")
    if not os.path.exists(data_dir):
        return []

    circuits = []
    # most recently recorded circuit first, so the setup page defaults to the latest data on disk
    for item in recorded_circuits(data_dir):
        item_path = os.path.join(data_dir, item)
        if os.path.isdir(item_path):
            raw_circuit_name = item.replace("circuit_", "")
            # Check if pre-parsed cache exists to know which laps are complete
            valid_lap_nums = None
            cache_file = os.path.join(item_path, "_parsed_laps_cache_v3.json")
            if os.path.exists(cache_file):
                try:
                    with open(cache_file, "r", encoding="utf-8") as cf:
                        c_data = json.load(cf)
                    valid_lap_nums = {l["lap"] for l in c_data.get("loaded_laps", [])}
                except Exception:
                    valid_lap_nums = None

            laps = []
            files = []
            for fname in sorted(os.listdir(item_path)):
                if fname.startswith("lap") and fname.endswith(".jsonl"):
                    fpath = os.path.join(item_path, fname)
                    fsize = os.path.getsize(fpath)
                    if fsize > 1_000_000:  # Only full lap files (> 1MB)
                        match = re.search(r'lap(\d+)\.jsonl', fname)
                        lap_num = int(match.group(1)) if match else 0
                        if valid_lap_nums is not None and lap_num not in valid_lap_nums:
                            continue
                        laps.append(lap_num)
                        files.append({
                            "lap": lap_num,
                            "filename": fname,
                            "rel_path": f"{item}/{fname}",
                            "size_mb": round(fsize / (1024 * 1024), 2),
                        })
            if files:
                files.sort(key=lambda x: x["lap"])
                laps.sort()
                try:
                    sessions = list_sessions(item_path)
                except Exception as e:
                    logger.warning(f"Session index failed for {item}: {e}")
                    sessions = []
                circuits.append({
                    "id": item,
                    "name": raw_circuit_name,
                    "laps": laps,
                    "files": files,
                    # recorded files can mix sessions; replay one session at a time
                    "sessions": sessions,
                })
    return circuits


@app.get("/api/replays")
def get_replays_endpoint():
    return {"circuits": get_available_replays()}
@app.get("/api/corner_map/tracks")
def corner_map_tracks_endpoint():
    """Tracks that have a corner definition file in backend/circuit_data."""
    cdm = state_manager.circuit_data_manager
    return {"tracks": [
        {"track_id": tid, "name": TRACK_MAP.get(tid, f"Track {tid}"),
         "corners": len(cdm.get_corners(tid)), "file": cdm.corner_file_map[tid]}
        for tid in cdm.corner_track_ids()
    ]}


@app.get("/api/corner_map/{track_id}")
def corner_map_endpoint(track_id: int):
    data = state_manager.circuit_data_manager.get_corner_map(track_id)
    if data is None:
        return {"error": f"No corner data for track {track_id}"}
    data["name"] = TRACK_MAP.get(track_id, f"Track {track_id}")
    return data


@app.get("/api/voice/clips")
def get_voice_clips_endpoint():
    return {
        "persona": "redbull",
        "name": "Red Bull Engineer",
        "team": "Red Bull Racing",
        "clips": state_manager.load_voice_manifest()
    }


@app.post("/api/voice/test_trigger/{clip_id}")
def test_voice_trigger_endpoint(clip_id: str):
    event = state_manager.trigger_voice_clip(clip_id)
    return {"status": "triggered", "event": event}


# The manager the driver is currently looking at: a running replay, otherwise the live UDP state.
_active_replay_manager = None


@app.get("/api/radio/catalog")
def radio_catalog_endpoint():
    """Every situation the engineer calls (backend/radio/situations), by topic, with an example call and whether
    its lines have a baked voice file. The QA page lists and plays them."""
    from radio import lines as radio_lines, situations as radio_situations, voices as radio_voices
    titles = {m.FOLDER: m.TITLE for m in radio_lines.MODULES}
    topics = []
    for mod in radio_situations.MODULES:
        sits = []
        for sit in mod.SITUATIONS:
            keys = [radio_lines.variants(k)[0] for k in sit.sample]
            en, ko = radio_lines.join(keys)
            sits.append({"id": sit.id, "title": sit.title, "ko": sit.ko, "when": sit.when, "priority": sit.priority,
                         "badge": sit.badge, "sessions": list(sit.sessions),
                         "sample": {"keys": keys, "text": en, "text_ko": ko,
                                    "urls": [radio_voices.line_url(k) for k in keys],
                                    "baked": all(radio_voices.is_baked(k) for k in keys)}})
        own = [k for k, folder in radio_lines.FOLDER_OF.items() if folder == mod.TOPIC]
        topics.append({"topic": mod.TOPIC, "title": titles.get(mod.TOPIC, mod.TOPIC), "situations": sits,
                       "lines": len(own), "missing": sum(not radio_voices.is_baked(k) for k in own)})
    return {"voice": radio_voices.DEFAULT, "voices": radio_voices.VOICES, "topics": topics,
            "lines": len(radio_lines.TEXT), "missing": len(radio_voices.missing())}


@app.post("/api/radio/test/{situation_id}")
async def radio_test_endpoint(situation_id: str):
    """Play an example call of a situation: a connected dashboard hears it like a real radio call."""
    mgr = _active_replay_manager or state_manager
    event = mgr.radio_sample_event(situation_id)
    return {"status": "triggered" if event else "unknown situation", "event": event}


class AskBody(BaseModel):
    text: str



class QaDemoBody(BaseModel):
    mode: str = "off"        # race / quali / off


class QaUiBody(BaseModel):
    source: str = "demo"     # demo / live
    key: str = ""            # all, tower, lap, onboard, halo, cards, flags, fastest, radio, boxHide, gapCycle, car, compact, pauseHide
    value: bool = True
    mode: str = ""           # auto / quali / race
    toast: str = ""


@app.get("/api/qa/overlay")
def qa_overlay_endpoint(source: str = "live"):
    """QA tab: what the TV overlay has received from the game and what it shows ('live'), or the demo."""
    return overlay_manager.qa_snapshot("demo" if source == "demo" else "live")


@app.post("/api/qa/overlay/demo")
def qa_overlay_demo_endpoint(body: QaDemoBody):
    """QA tab: start a simulated race / qualifying overlay (own ports) or stop it."""
    return overlay_manager.start_demo(body.mode) if body.mode in ("race", "quali") else overlay_manager.stop_demo()


@app.post("/api/qa/overlay/ui")
def qa_overlay_ui_endpoint(body: QaUiBody):
    """QA tab: switch one HUD on/off, the layout mode, or show a test toast on the chosen overlay."""
    source = "demo" if body.source == "demo" else "live"
    if body.key in ("all", "tower", "lap", "onboard", "halo", "cards", "flags", "fastest", "radio", "boxHide", "gapCycle",
                    "car", "compact", "pauseHide"):
        action = {"set": body.key, "value": body.value}
    elif body.mode in ("auto", "quali", "race"):
        action = {"mode": body.mode}
    elif body.toast:
        action = {"toast": body.toast[:90]}
    else:
        return {"ok": False}
    ui = overlay_manager.post_ui(action, source=source)
    return {"ok": ui is not None, "ui": ui}


class OverlayStartBody(BaseModel):
    window: bool = True
    halo: bool = True   # TV-pod halo HUD (off upstream by default; the game doesn't report the camera)


@app.get("/api/overlay/status")
def overlay_status_endpoint():
    return overlay_manager.status()


class OverlayEnableBody(BaseModel):
    enabled: bool


@app.post("/api/overlay/enable")
async def overlay_enable_endpoint(body: OverlayEnableBody):
    """The TV overlay ON/OFF switch (remembered). ON = armed: the overlay starts by itself on the first game
    packet and only draws while game data flows. OFF = stopped."""
    if body.enabled:
        ensure_udp_listener()
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, overlay_manager.set_enabled, body.enabled)


@app.post("/api/overlay/install")
def overlay_install_endpoint():
    """One-time Electron download for the overlay window (only on an explicit click)."""
    overlay_manager.install_window(wait=False)
    return overlay_manager.status()


@app.post("/api/overlay/start")
async def overlay_start_endpoint(body: OverlayStartBody = OverlayStartBody()):
    """Switch ON and start right now, without waiting for game data (e.g. to place HUDs in edit mode)."""
    ensure_udp_listener()
    overlay_manager.enabled = True
    overlay_manager._save_enabled()
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, overlay_manager.start, body.window, body.halo)


@app.post("/api/overlay/stop")
def overlay_stop_endpoint():
    return overlay_manager.set_enabled(False)


class OverlayRadioBody(BaseModel):
    action: str             # "start" | "end"
    id: str = ""
    text: str = ""
    delay_ms: int = 0       # radio chime before the voice
    duration_ms: int = 0    # length of the voice (0: unknown, the overlay estimates it from the words)
    driver: str = ""        # the driver's words before it (a question to the engineer), shown in the team colour


@app.post("/api/overlay/radio")
def overlay_radio_endpoint(body: OverlayRadioBody):
    """The web app plays the engineer's lines; it reports each line here as it starts and ends, and the TV overlay
    shows its team radio card (player, team colour, number, logo, the words) for that time."""
    return {"sent": overlay_manager.radio(body.action, body.id, body.text, body.delay_ms, body.duration_ms, body.driver)}


class RecordingsBody(BaseModel):
    keep: Optional[bool] = None
    limit_gb: Optional[int] = None


@app.get("/api/recordings")
def recordings_status_endpoint():
    """Recorded telemetry on disk and the "keep recordings" setting."""
    return recordings.status()


@app.post("/api/recordings")
def recordings_keep_endpoint(body: RecordingsBody):
    """keep = false (default): a session's recording is deleted when the next session starts recording and
    when the app closes. keep = true: recordings stay, for replays, up to limit_gb of disk; over it the oldest
    sessions are removed (state_mgmt/recordings.py)."""
    if body.limit_gb is not None:
        try:
            recordings.set_limit(body.limit_gb)
        except ValueError as e:
            return JSONResponse({"error": str(e)}, status_code=400)
    if body.keep is not None:
        recordings.set_keep(body.keep)
    recordings.enforce_limit()          # small when nothing is over the limit; the page shows the new total
    return recordings.status()


@app.get("/api/recordings/sessions")
def recordings_sessions_endpoint():
    """Every recorded session with its size, newest first (the setup page's list)."""
    return {"sessions": recordings.list_sessions()}


@app.delete("/api/recordings/{circuit}/{uid}")
def recordings_delete_endpoint(circuit: str, uid: str):
    """Remove one recorded session, all of it or nothing. 404: not there; 409: it is being recorded, a replay is
    playing, or a lap file is being read this moment; 507: no room for the copy without it."""
    try:
        return recordings.delete_session(circuit, uid)
    except LookupError as e:
        return JSONResponse({"error": str(e)}, status_code=404)
    except ValueError:
        return JSONResponse({"error": "recording"}, status_code=409)
    except ReplayRunning:
        return JSONResponse({"error": "in_use"}, status_code=409)
    except PermissionError:
        return JSONResponse({"error": "busy"}, status_code=409)
    except OSError as e:
        logger.warning(f"Could not remove session {uid} in {circuit}: {e}")
        return JSONResponse({"error": "disk"}, status_code=507)


@app.get("/api/support")
def support_endpoint():
    """The account number of the coffee support notice, "" for no notice (project/support.txt)."""
    return {"account": support.account()}


# --------------------------------------------------------------------------- the app's window
APP_ID = "f1-race-engineer"
PORTS = range(8080, 8090)        # the first free one is used when none is chosen (--port)
presence = Presence()
_started_at = time.time()


@app.get("/api/app")
def app_endpoint():
    """Tells a second start of the app that this one is running (run)."""
    return {"app": APP_ID, "version": bug_log.VERSION, "up_s": round(time.time() - _started_at, 1)}


@app.websocket("/ws/page")
async def page_endpoint(websocket: WebSocket, id: str = ""):
    """Every page of the app holds this connection while it is open (frontend/src/presence.js)."""
    if not _own_page(websocket.headers):
        await websocket.close(code=1008)
        return
    await websocket.accept()
    presence.came(id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        presence.left(id)


@app.post("/api/page/closed")
def page_closed_endpoint(id: str = ""):
    presence.said_goodbye(id)
    return {}


class BugBody(BaseModel):
    where: str = ""
    message: str = ""
    stack: str = ""


@app.post("/api/bug")
def bug_endpoint(body: BugBody):
    """An error in a page (frontend/src/bugs.js) goes to the bug log."""
    logger.error(f"Web page ({body.where[:60]}): {body.message[:600]}\n{body.stack[:4000]}")
    return {}


@app.on_event("startup")
async def _listen_for_game_on_launch():
    ensure_udp_listener()
    recordings.purge_in_background()   # recordings left by a run that did not close normally
    recordings.enforce_limit_in_background()    # keep on: the oldest sessions over the size limit


@app.on_event("shutdown")
def _stop_overlay_on_shutdown():
    overlay_manager.stop()
    overlay_manager.stop_demo()
    recorder.close()                   # write what is still queued before the recordings are cleaned up
    try:
        recordings.purge()             # the session just played is not needed once the app closes
        recordings.enforce_limit()     # keep on: what this run recorded may have gone over the limit
    except Exception as e:
        logger.warning(f"Could not remove recordings on exit: {e}")


@app.get("/api/qa/presets")
def qa_presets_endpoint():
    """Suggested driver questions (Korean / English) the engineer understands."""
    return {"presets": engineer_brain.PRESET_QUESTIONS}


@app.post("/api/ask")
async def ask_engineer_endpoint(body: AskBody):
    """Driver question -> spoken answer event (same shape as a radio voice_event).
    async so it runs on the event loop between replay frames, never concurrently with them."""
    mgr = _active_replay_manager or state_manager
    return {"event": mgr.answer_question(body.text)}



def _overlay_car_telemetry(template, car_idx, kin, frame_id):
    """A car-telemetry packet (id 6) for the TV overlay: the recorded packet with the viewed car's speed, gear,
    RPM, pedals and steering replaced by the replay manager's kinematics for this frame (the same numbers the
    dashboard shows). Only the one car is copied; the template is not modified."""
    try:
        cars = template["m_carTelemetryData"]
        if not kin or car_idx is None or not (0 <= int(car_idx) < len(cars)):
            return None
        car_idx = int(car_idx)
        car = dict(cars[car_idx])
        car.update({
            "m_speed": int(max(0, min(400, kin.get("speed", 0)))),
            "m_gear": int(max(-1, min(8, kin.get("gear", 0)))),
            "m_engineRPM": int(max(0, min(20000, kin.get("rpm", 0)))),
            "m_throttle": max(0.0, min(1.0, kin.get("throttle", 0) / 100.0)),
            "m_brake": max(0.0, min(1.0, kin.get("brake", 0) / 100.0)),
            "m_steer": max(-1.0, min(1.0, float(kin.get("steer", 0.0)))),
        })
        cars = list(cars)
        cars[car_idx] = car
        header = dict(template["m_header"])
        if frame_id is not None:
            header["m_frameIdentifier"] = frame_id
            header["m_overallFrameIdentifier"] = frame_id
        return {**template, "m_header": header, "m_carTelemetryData": cars}
    except (KeyError, TypeError, ValueError):
        return None


READ_BLOCK = 8 << 20


def _count_lines(path):
    """Number of lines of a recording, without loading it (a lap file can be 150 MB and more)."""
    n, last = 0, b"\n"
    with open(path, "rb") as f:
        while True:
            block = f.read(READ_BLOCK)
            if not block:
                break
            n += block.count(b"\n")
            last = block[-1:]
    return n + (0 if last == b"\n" else 1)


def _iter_lines(path):
    """The lines of a recording, 8 MB of the file at a time. The file is open only while a block is read, so
    a long replay neither holds the whole file in memory nor keeps it locked against the recordings clean-up."""
    pos, rest = 0, b""
    while True:
        with open(path, "rb") as f:
            f.seek(pos)
            block = f.read(READ_BLOCK)
        if not block:
            break
        pos += len(block)
        parts = (rest + block).split(b"\n")
        rest = parts.pop()
        for part in parts:
            yield part.decode("utf-8").rstrip(chr(13))      # recorded on Windows: lines end in CR LF
    if rest:
        yield rest.decode("utf-8").rstrip(chr(13))


async def _read_dashboard(websocket: WebSocket, stream: DashboardStream):
    """What a dashboard tells us. {"focus": "p_7"}: the car whose laps, corners and setup it is showing, so the
    stream sends that car's detail (see state_mgmt/stream.py). {"hidden": true}: its window is not visible (the
    driver is in the game), so 10 messages a second are enough - the radio still gets every call.
    Ends when the socket closes."""
    while True:
        try:
            msg = await websocket.receive_json()
        except ValueError:
            continue                       # not JSON: ignore
        except Exception:
            return                         # closed
        if isinstance(msg, dict) and "focus" in msg:
            stream.set_focus(msg["focus"])
        if isinstance(msg, dict) and "hidden" in msg:
            stream.background = bool(msg["hidden"])


async def replay_telemetry_loop(websocket: WebSocket, update_rate: int, units: str, circuit: str = None, lap: str = "all", speed: float = 1.0, loop: bool = True, session: str = None, stream: DashboardStream = None):
    stream = stream or DashboardStream(units)
    data_dir = os.path.join(BASE_DIR, "backend", "data")
    avail = recorded_circuits(data_dir)
    if not circuit or circuit not in avail:
        # asked-for circuit was deleted (or none given): play the most recently recorded one left
        if not avail:
            logger.error("No replay data directories found.")
            return
        if circuit:
            logger.warning(f"Replay: {circuit} has no recorded laps any more, using {avail[0]}")
        circuit, session, lap = avail[0], (None if circuit else session), ("all" if circuit else lap)
    target_dir = os.path.join(data_dir, circuit)

    # One session at a time: default to the session with the most recorded frames
    sessions = list_sessions(target_dir)
    if sessions and not any(x["uid"] == str(session) for x in sessions):
        session = max(sessions, key=lambda x: x["frames"])["uid"] if sessions else None
    session_meta = next((x for x in sessions if x["uid"] == str(session)), None)

    replay_manager = stream.replay_manager = StateManager(auto_preload=False)
    replay_manager.preload_circuit_laps(circuit, session_uid=session)
    global _active_replay_manager
    _active_replay_manager = replay_manager

    valid_lap_nums = {l["lap"] for l in replay_manager.lap_history.get(replay_manager.player_car_index, [])}

    files_to_play = []
    if lap == "all":
        all_laps = []
        for fname in os.listdir(target_dir):
            if fname.startswith("lap") and fname.endswith(".jsonl"):
                fpath = os.path.join(target_dir, fname)
                fsize = os.path.getsize(fpath)
                if fsize > 1_000_000:
                    match = re.search(r'lap(\d+)\.jsonl', fname)
                    lap_num = int(match.group(1)) if match else 0
                    if not valid_lap_nums or lap_num in valid_lap_nums:
                        all_laps.append((lap_num, fpath))
        all_laps.sort(key=lambda x: x[0])
        files_to_play = [p for _, p in all_laps]
    else:
        target_file = os.path.join(target_dir, f"lap{lap}.jsonl" if not str(lap).endswith(".jsonl") else str(lap))
        if os.path.exists(target_file):
            files_to_play = [target_file]

    session_lines = None  # {fpath: set(line_idx)} when replaying one session
    if session:
        refs = session_frame_refs(target_dir, session)
        session_lines = {}
        for fp, li in refs:
            session_lines.setdefault(fp, set()).add(li)
        lap_num_of = lambda fp: int(re.search(r"lap(\d+)\.jsonl", fp).group(1)) if re.search(r"lap(\d+)\.jsonl", fp) else 0
        files_to_play = sorted(session_lines, key=lap_num_of)
        logger.info(f"Replay session {session_meta['label'] if session_meta else session}: "
                    f"{len(refs)} frames in {len(files_to_play)} file(s)")

    if not files_to_play:
        logger.error(f"No valid replay files found in {target_dir} for lap={lap}")
        return

    logger.info(f"Replaying {len(files_to_play)} file(s) for {circuit}: {[os.path.basename(f) for f in files_to_play]} at speed {speed}x")
    delay = max(0.015, 0.2 / max(0.1, speed))
    overlay_sent_at = {}  # packet id -> last time it was forwarded to the TV overlay
    car_tele_template = None  # last recorded car-telemetry packet (id 6) of this session, see _overlay_car_telemetry

    while True:
        sent_this_pass = 0
        for fpath in files_to_play:
            logger.info(f"Streaming {os.path.basename(fpath)}...")
            try:
                if True:
                    total_lines = await asyncio.get_running_loop().run_in_executor(None, _count_lines, fpath)
                    last_frames = {}
                    last_p_dist = -9999.0

                    keep_lines = session_lines.get(fpath) if session_lines is not None else None
                    for line_idx, line in enumerate(_iter_lines(fpath)):
                        if line_idx % 500 == 0:
                            await asyncio.sleep(0)  # filtered-out stretches must not starve the event loop
                        if keep_lines is not None and line_idx not in keep_lines:
                            continue
                        entry = json.loads(line)
                        data = entry.get("data", {})
                        if session and lap != "all":
                            try:
                                pi = int(data["packet_id_1"]["m_header"]["m_playerCarIndex"])
                                if str(data["packet_id_2"]["m_lapData"][pi]["m_currentLapNum"]) != str(lap):
                                    continue
                            except Exception:
                                continue

                        # Check if player car distance changed so we skip parked garage frames
                        p1 = data.get("packet_id_1", {})
                        p2 = data.get("packet_id_2", {})
                        p_idx = p1.get("m_header", {}).get("m_playerCarIndex", replay_manager.player_car_index)
                        p2_list = p2.get("m_lapData", [])
                        if p_idx < len(p2_list):
                            curr_d = float(p2_list[p_idx].get("m_lapDistance", -1.0))
                            if line_idx > 2 and abs(curr_d - last_p_dist) < 0.3:
                                continue
                            last_p_dist = curr_d

                        # Update packets in deterministic order (session & participants before lap_data & telemetry)
                        # 16 (2026 car telemetry 2: active aero / overtake) only feeds the TV overlay
                        fresh_this_frame = set()
                        for pid in (1, 4, 5, 7, 10, 11, 0, 6, 16, 2):
                            key = f"packet_id_{pid}"
                            pkt_dict = data.get(key)
                            # recorder snapshots can hold stale packets from a previous session
                            if session and packet_session_uid(pkt_dict) not in (None, str(session)):
                                continue
                            if pid == 6 and isinstance(pkt_dict, dict):
                                car_tele_template = pkt_dict
                            if pkt_dict and isinstance(pkt_dict, dict):
                                f_id = pkt_dict.get("m_header", {}).get("m_frameIdentifier")
                                if f_id is None or last_frames.get(pid) != f_id or line_idx == 0:
                                    last_frames[pid] = f_id
                                    fresh_this_frame.add(pid)
                                    replay_manager.update(pid, Dict2Obj(pkt_dict))
                                    if overlay_manager.forwarding:
                                        overlay_manager.forward(encode_packet(pid, pkt_dict))
                                        overlay_sent_at[pid] = time.time()
                                elif (pid in (1, 4) and overlay_manager.forwarding
                                      and time.time() - overlay_sent_at.get(pid, 0) > 2.0):
                                    # Session / participants rarely change in a recording, so they would
                                    # be sent once; an overlay started a moment later would never get
                                    # driver names. Re-send them every 2 s, like the game does live.
                                    overlay_manager.forward(encode_packet(pid, pkt_dict))
                                    overlay_sent_at[pid] = time.time()

                        # Recordings often hold the same (stale) car-telemetry packet for many frames, so the overlay's
                        # halo (speed, gear, RPM, pedals) froze while the tower and lap cards moved on. When this
                        # frame's lap data is new but its car telemetry is not, send the overlay the values the
                        # dashboard shows: the replay manager's kinematics derived from lap distance.
                        if (overlay_manager.forwarding and 2 in fresh_this_frame and 6 not in fresh_this_frame
                                and car_tele_template):
                            synth = _overlay_car_telemetry(car_tele_template, p_idx,
                                                           replay_manager._car_kinematics.get(p_idx),
                                                           last_frames.get(2))
                            if synth:
                                overlay_manager.forward(encode_packet(6, synth))
                        overlay_manager.on_game_packet()   # a replay counts as game data for the TV overlay
                        # rows every frame, a car's detail only when it changed (state_mgmt/stream.py);
                        # the engineer's call for this frame is worked out in there too
                        payload = stream.message(replay_manager, radio=True, is_replay=True)
                        if payload.get("status") == "live":
                            payload["replay_info"] = {
                                "is_replay": True,
                                "circuit": circuit,
                                "session": session_meta,
                                "file": os.path.basename(fpath),
                                "frame": line_idx + 1,
                                "total_frames": total_lines,
                                "progress_pct": round(((line_idx + 1) / total_lines) * 100, 1),
                                "speed": speed,
                            }
                        await websocket.send_json(payload)
                        sent_this_pass += 1
                        await asyncio.sleep(delay)
            except WebSocketDisconnect:
                logger.info("WebSocket disconnected during replay")
                return
            except Exception as e:
                logger.error(f"Error during replay of {fpath}: {e}")
                return

        if not sent_this_pass:
            # e.g. a lap number the chosen session doesn't have: looping would spin forever
            logger.error(f"Replay: no frames match session={session} lap={lap} in {circuit}; stopping")
            try:
                await websocket.close()
            except Exception:
                pass
            return
        if not loop:
            break
        logger.info("Replay sequence finished, looping from beginning...")


def _int_param(value, default, low, high):
    """A whole number from the address, or the default when it is missing, not a number or out of range."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return number if low <= number <= high else default


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    if not _own_page(websocket.headers):
        await websocket.close(code=1008)
        return
    await websocket.accept()

    query_params = websocket.query_params
    port = _int_param(query_params.get("port"), 20777, 1, 65535)
    update_rate = _int_param(query_params.get("rate"), 60, 1, 60)
    units = query_params.get("units", "metric")
    replay = query_params.get("replay", "false").lower() == "true"
    circuit = query_params.get("circuit") or None
    lap = query_params.get("lap", "all")
    try:
        speed = float(query_params.get("speed", 1.0))
    except (ValueError, TypeError):
        speed = 1.0
    loop = query_params.get("loop", "true").lower() == "true"
    session = query_params.get("session") or None

    logger.info(f"Client connected. Settings - Port: {port}, Rate: {update_rate}Hz, Units: {units}, Replay: {replay}")

    stream = DashboardStream(units)
    reader = asyncio.create_task(_read_dashboard(websocket, stream))

    if replay:
        logger.info(f"Starting Replay Mode: circuit={circuit}, lap={lap}, speed={speed}x, loop={loop}")
        global _active_replay_manager
        await asyncio.to_thread(recordings.replay_begin)      # nothing is cut out of the lap files while it plays
        try:
            await replay_telemetry_loop(websocket, update_rate, units, circuit=circuit, lap=lap, speed=speed, loop=loop, session=session, stream=stream)
        finally:
            if _active_replay_manager is stream.replay_manager:    # not when a replay in another tab took over
                _active_replay_manager = None
            recordings.replay_end()
            reader.cancel()
        return

    global _live_clients
    ensure_udp_listener(port, update_rate)   # app-wide listener (also feeds the TV overlay); kept on close
    _live_clients += 1
    base_period = 1.0 / max(1, min(60, update_rate))
    next_at = time.monotonic()
    retry_udp_at = next_at + 5.0
    try:
        while not reader.done():
            if udp_listener is None and time.monotonic() >= retry_udp_at:      # the port may be free again
                retry_udp_at = time.monotonic() + 5.0
                ensure_udp_listener(port, update_rate)
            # the engineer talks only about a session the game is sending now: not about the snapshot seeded at
            # start-up (debug_payload.json), not after the game stopped sending, not while it is paused
            payload = stream.message(state_manager, radio=game_data_live())
            payload["game"] = game_status()
            await websocket.send_json(payload)
            period = max(base_period, 0.1) if stream.background else base_period
            if payload.get("status") != "live":
                next_at = time.monotonic() + 0.25          # nothing to show yet: no need to say so 60 times a second
            else:
                next_at = max(next_at + period, time.monotonic() - period)   # steady ticks; never try to catch up a backlog
            await asyncio.sleep(max(0.0, next_at - time.monotonic()))
    except WebSocketDisconnect:
        logger.info("Client disconnected")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        _live_clients -= 1
        reader.cancel()



FRONTEND_DIST = app_paths.FRONTEND_DIST
if os.path.exists(FRONTEND_DIST):
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
    logger.info(f"Mounted static frontend distribution from {FRONTEND_DIST}")

def _open_browser_when_ready(server, url, timeout=30.0):
    """Open the web UI once *this* server is listening (never on a bind failure)."""
    deadline = time.monotonic() + timeout
    while not server.started:
        if server.should_exit or time.monotonic() > deadline:
            return
        time.sleep(0.1)
    if not os.path.exists(FRONTEND_DIST):
        logger.warning(f"Web UI not built ({FRONTEND_DIST} missing): run `npm run build` in "
                       "project/frontend, or use `npm run dev` and open http://localhost:5173")
        return
    app_window.open_page(url)


def _running_app(port):
    """What this app answers on a TCP port ({"app", "version", "up_s"}), None when another program has it. One that
    is just starting has its port already and answers as soon as it is up."""
    import http.client
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("GET", "/api/app")
        reply = json.loads(conn.getresponse().read())
        return reply if isinstance(reply, dict) and reply.get("app") == APP_ID else None
    except (OSError, ValueError, http.client.HTTPException):
        return None
    finally:
        conn.close()


def _take_port(host, port):
    """A socket that listens on the port, None when another program has it. It is taken before anything else starts,
    so of two starts at the same moment one is the app and the other finds it."""
    if _port_busy_tcp(port):
        return None
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", socket.SO_REUSEADDR), 1)
        sock.bind((host, port))
        sock.listen(128)
        return sock
    except OSError:
        sock.close()
        return None


def _quit_when_closed(server):
    """The page is the app's window: closed, the app ends, and with it the overlay, the radio and the recording
    (the shutdown steps write what is still queued). See presence.py for what counts as closed."""
    while not server.should_exit:
        time.sleep(0.25)
        if presence.should_quit(game_data_live()):
            logger.info("The app's window was closed: ending the app")
            server.should_exit = True
    time.sleep(20)               # a shutdown step that hangs must not keep an invisible app running
    os._exit(1)


def run(host="127.0.0.1", port=None, open_browser=True):
    """Start the API + web UI on one port and open the app's window, which ends the app when it is closed. Started
    again while it is already running, it only opens the page of the running one.
    host: 127.0.0.1 = this PC only; 0.0.0.0 = every device on the network may open and control the app.
    port: None = the first free one of PORTS.
    Set F1_NO_BROWSER=1 (or pass --no-browser) to open no window and run until Ctrl+C."""
    import threading
    import uvicorn
    global _ui_port
    bug_log.start()
    open_browser = open_browser and os.environ.get("F1_NO_BROWSER", "").strip() not in ("1", "true", "yes")
    for _ui_port in ([port] if port else PORTS):
        url = f"http://localhost:{_ui_port}"
        sock = _take_port(host, _ui_port)
        if sock:
            break
        running = _running_app(_ui_port)
        if running:
            print(f"F1 AI Race Engineer is already running: {url}")
            if open_browser and running.get("up_s", 0) > 10:      # a second double-click while it starts: no 2nd window
                app_window.open_page(url + LIVE_PAGE)
            return
    else:
        raise SystemExit(f"Port {_ui_port} is in use by another program. Close that program, or start this app with "
                         f"--port {_ui_port + 1}." if port else
                         f"Ports {PORTS[0]} to {PORTS[-1]} are all in use by other programs. Close some and try again.")
    print("=" * 65)
    print("  F1 AI Race Engineer - Real-time Pit Wall Telemetry & Radio")
    print(f"  Web UI: {url}")
    print("  Listening for F1 UDP Telemetry on 20777")
    print("=" * 65)
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=_ui_port, log_level="info", timeout_graceful_shutdown=5))
    bug_log.attach("uvicorn")
    if open_browser:
        threading.Thread(target=_open_browser_when_ready, args=(server, url + LIVE_PAGE), daemon=True).start()
        threading.Thread(target=_quit_when_closed, args=(server,), daemon=True).start()
    try:
        server.run(sockets=[sock])
    except KeyboardInterrupt:     # Ctrl+C: the server has already stopped cleanly
        pass


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="F1 AI Race Engineer server (API + web UI)")
    parser.add_argument("--port", type=int, help="default: the first free one from 8080 on")
    parser.add_argument("--host", default="127.0.0.1", help="0.0.0.0 lets other devices on the network in")
    parser.add_argument("--no-browser", action="store_true", help="don't open the web UI in a browser")
    args = parser.parse_args()
    run(host=args.host, port=args.port, open_browser=not args.no_browser)
