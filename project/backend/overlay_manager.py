"""
Runs the vendored TV overlay (project/overlay, MIT, github.com/thenotrealuser/f1-25-tv-overlay)
next to the dashboard and feeds it telemetry.

The game can only send UDP to one port, and our app already listens on 20777. So the overlay's
Node server is started on UDP 20778 / HTTP 8090, and every packet we receive is forwarded to it
(replays are re-encoded to binary first, see telemetry/encoder.py). An Electron window shows the
overlay transparently on top of the game (game must be in borderless / windowed-fullscreen).
"""
import json
import logging
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request

import app_paths

logger = logging.getLogger(__name__)

IS_WIN = sys.platform == "win32"


def _port_busy_udp(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.bind(("0.0.0.0", port))
        return False
    except OSError:
        return True
    finally:
        s.close()


def _port_busy_tcp(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.3)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


class _KillOnExitJob:
    """Windows Job Object with KILL_ON_JOB_CLOSE: every process assigned to it (and the processes
    those start, e.g. Electron's renderer/GPU processes) is killed by Windows when this app exits —
    even on a hard kill or a closed console window, where Python's shutdown hooks never run."""

    def __init__(self):
        self.handle = None
        if not IS_WIN:
            return
        try:
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)

            class IO_COUNTERS(ctypes.Structure):
                _fields_ = [(n, ctypes.c_ulonglong) for n in (
                    "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                    "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

            class BASIC(ctypes.Structure):
                _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                            ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                            ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                            ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                            ("SchedulingClass", wintypes.DWORD)]

            class EXTENDED(ctypes.Structure):
                _fields_ = [("BasicLimitInformation", BASIC), ("IoInfo", IO_COUNTERS),
                            ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                            ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

            k32.CreateJobObjectW.restype = wintypes.HANDLE
            k32.OpenProcess.restype = wintypes.HANDLE
            job = k32.CreateJobObjectW(None, None)
            info = EXTENDED()
            info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if job and k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):  # 9 = Extended
                self.handle = job
                self._k32 = k32
        except Exception as e:
            logger.warning(f"Kill-on-exit job object unavailable: {e}")

    def add(self, proc):
        if not self.handle or proc is None:
            return
        try:
            h = self._k32.OpenProcess(0x0101, False, proc.pid)  # PROCESS_SET_QUOTA | PROCESS_TERMINATE
            if h:
                self._k32.AssignProcessToJobObject(self.handle, h)
                self._k32.CloseHandle(h)
        except Exception:
            pass


def _kill_tree(proc):
    if proc is None or proc.poll() is not None:
        return
    try:
        if IS_WIN:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10,
                           creationflags=subprocess.CREATE_NO_WINDOW)      # the built app has no console of its own
        else:
            proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


class OverlayManager:
    WINDOW_SHORT_LIFE_S = 20.0   # a window that closes by itself sooner than this did not start properly ...
    WINDOW_TRIES = 3             # ... and after this many in a row it is not opened again until the switch is used
    LOG_MAX = 1_000_000          # overlay-run.log starts again above this size

    def __init__(self, project_dir, udp_port=None, http_port=None):
        self.dir = os.path.join(project_dir, "overlay")
        self.window_dir = os.path.join(self.dir, "janela")
        self.udp_port = int(udp_port or os.environ.get("OVERLAY_UDP_PORT", 20778))
        self.http_port = int(http_port or os.environ.get("OVERLAY_HTTP_PORT", 8090))
        self.server_proc = None
        self.window_proc = None
        self.demo_proc = None      # QA tab: a second overlay server fed by simulated data (server.js --demo)
        self.demo_mode = None
        self.installing = False
        self.last_error = None
        self.forwarded = 0
        self._lock = threading.Lock()
        self._fwd_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._fwd_sock.setblocking(False)
        self._log_path = os.path.join(self.dir, "overlay-run.log")
        self._job = _KillOnExitJob()
        # ON/OFF switch, remembered between runs (default ON). When ON the overlay is "armed": it starts by
        # itself on the first game packet we parse and only draws while game data flows.
        self._settings_path = os.path.join(self.dir, "engineer-overlay.json")
        self.enabled = self._load_enabled()
        self.last_game_packet = 0.0
        self.last_live_packet = 0.0     # last packet from the real game (replays excluded)
        self._starting = False
        self._retry_at = 0.0
        self._window_started_at = 0.0
        self._window_failures = 0       # windows in a row that closed right after they opened
        self._follow_log = None         # passes what the overlay prints on to the bug log (log_follower)

    def _load_enabled(self):
        try:
            with open(self._settings_path, encoding="utf-8") as f:
                return bool(json.load(f).get("enabled", True))
        except Exception:
            return True

    def _save_enabled(self):
        try:
            with open(self._settings_path, "w", encoding="utf-8") as f:
                json.dump({"enabled": self.enabled}, f)
        except Exception as e:
            logger.warning(f"Overlay switch not saved: {e}")

    # ------------------------------------------------------------------ helpers
    @property
    def node(self):
        return shutil.which("node")

    @property
    def npm(self):
        return shutil.which("npm.cmd" if IS_WIN else "npm") or shutil.which("npm")

    @property
    def electron_cli(self):
        return os.path.join(self.window_dir, "node_modules", "electron", "cli.js")

    @property
    def electron_installed(self):
        return os.path.exists(self.electron_cli) and os.path.exists(
            os.path.join(self.window_dir, "node_modules", "electron", "path.txt"))

    @property
    def electron_exe(self):
        """The Electron program in overlay/janela, None before it is installed."""
        folder = os.path.join(self.window_dir, "node_modules", "electron")
        try:
            with open(os.path.join(folder, "path.txt"), encoding="utf-8") as f:
                exe = os.path.join(folder, "dist", f.read().strip())
        except OSError:
            return None
        return exe if os.path.isfile(exe) else None

    @property
    def can_run(self):
        return bool(self.electron_exe or self.node)

    def _server_command(self, *args):
        """(command, environment) that runs the overlay server. Electron is a Node.js too, so the user of the built
        app, which ships Electron, installs nothing; without Electron it takes Node.js."""
        exe = self.electron_exe
        return [exe or self.node, "server.js", *args], {"ELECTRON_RUN_AS_NODE": "1"} if exe else {}

    @property
    def server_running(self):
        return self.server_proc is not None and self.server_proc.poll() is None

    @property
    def window_running(self):
        return self.window_proc is not None and self.window_proc.poll() is None

    @property
    def forwarding(self):
        return self.server_running

    def _spawn(self, args, cwd, env_extra):
        env = os.environ.copy()
        env.update(env_extra)
        full = os.path.exists(self._log_path) and os.path.getsize(self._log_path) > self.LOG_MAX
        log = open(self._log_path, "w" if full else "a", encoding="utf-8", errors="replace")
        if self._follow_log is None:
            self._follow_log = self.log_follower()
            threading.Thread(target=self._follow_forever, name="overlay-log", daemon=True).start()
        log.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} {' '.join(args)}\n")
        log.flush()
        flags = 0
        if IS_WIN:
            flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        try:
            proc = subprocess.Popen(args, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, creationflags=flags)
        finally:
            log.close()          # the program has its own handle
        self._job.add(proc)  # dies with this app, however it exits
        return proc

    # ------------------------------------------------------------------ bug log
    def log_follower(self):
        """A function that sends what the overlay has printed since its last call to the app's own log, where a user
        finds it (bug_log.py), and says when a part of the overlay ended by itself."""
        at = [os.path.getsize(self._log_path) if os.path.exists(self._log_path) else 0]
        reported = set()

        def follow():
            try:
                with open(self._log_path, encoding="utf-8", errors="replace") as f:
                    f.seek(0, os.SEEK_END)
                    f.seek(min(at[0], f.tell()))
                    text = f.read(20_000).strip()
                    at[0] = f.tell()
            except OSError:
                text = ""
            if text:
                bad = re.search(r"error|exception|uncaught|fatal|crash", text, re.IGNORECASE)
                logger.log(logging.ERROR if bad else logging.INFO, f"TV overlay printed:\n{text}")
            proc = self.server_proc
            if proc is not None and proc.poll() is not None and proc not in reported:
                reported.add(proc)
                logger.error(f"The TV overlay's server ended by itself (exit code {proc.poll()})")
        return follow

    def _follow_forever(self):
        while True:
            time.sleep(2.0)
            self._follow_log()

    # ------------------------------------------------------------------ switch / auto-start
    def set_enabled(self, on):
        """User switch. ON arms the overlay (and installs the window once, if needed - an explicit click);
        OFF stops it right away."""
        self.enabled = bool(on)
        self._save_enabled()
        if not self.enabled:
            return self.stop()
        self.last_error = None
        self._retry_at = 0.0
        self._window_failures = 0
        if not self.electron_installed:
            self.install_window(wait=False)
        elif time.time() - self.last_game_packet < 5:
            self._auto_start_async()          # the game is already sending: show it now
        return self.status()

    def on_game_packet(self, live=False):
        """Called for every parsed game packet (live UDP: live=True, or replay). Cheap; starts the overlay once."""
        now = time.time()
        self.last_game_packet = now
        if live:
            self.last_live_packet = now       # the real game (not a replay) is sending
        if not self.enabled or self._starting or now < self._retry_at or self.installing:
            return
        if self.server_running and (self.window_running or not self.electron_installed):
            return
        if not self.electron_installed:
            return                            # never download Electron without a click
        if not self.window_running and not self._window_may_open(now):
            return
        self._auto_start_async()

    def _window_may_open(self, now):
        """The window is not running: may the next game packet open it? stop() forgets its process, so one we
        still know has closed by itself. After a normal run it may open again at once. One that closed right
        after it opened (damaged install, graphics driver, antivirus) waits longer each time and is given up
        after WINDOW_TRIES, instead of being started again with every packet, 60 times a second."""
        if self.window_proc is not None:
            short = now - self._window_started_at < self.WINDOW_SHORT_LIFE_S
            self.window_proc = None
            self._window_failures = self._window_failures + 1 if short else 0
            if self._window_failures >= self.WINDOW_TRIES:
                self.last_error = "The overlay window closes right after it opens - see overlay/overlay-run.log"
                logger.warning(self.last_error)
            elif short:
                self._retry_at = now + 15.0 * self._window_failures
                return False
        return self._window_failures < self.WINDOW_TRIES

    def _auto_start_async(self):
        if self._starting:
            return
        self._starting = True

        def run():
            try:
                st = self.start(window=True, halo=True)
                if st.get("error"):
                    self._retry_at = time.time() + 15
                else:
                    logger.info("TV overlay auto-started on game data")
            finally:
                self._starting = False
        threading.Thread(target=run, daemon=True).start()

    def state(self):
        """One word for the UI: off | needs_install | installing | waiting | starting | ready | live | error."""
        if not self.enabled:
            return "off"
        if self.installing:
            return "installing"
        if (not self.can_run or self._window_failures >= self.WINDOW_TRIES
                or (self.last_error and not self.server_running)):
            return "error"
        if not self.electron_installed:
            return "needs_install"
        if self._starting:
            return "starting"
        if self.server_running and self.window_running:
            return "live" if time.time() - self.last_game_packet < 3 else "ready"
        return "waiting"

    # ------------------------------------------------------------------ status
    def status(self):
        st = {
            "enabled": self.enabled,
            "state": self.state(),
            "game_data_age_s": round(time.time() - self.last_game_packet, 1) if self.last_game_packet else None,
            "live_game_age_s": round(time.time() - self.last_live_packet, 1) if self.last_live_packet else None,
            "node": bool(self.node),
            "electron_installed": self.electron_installed,
            "installing": self.installing,
            "server_running": self.server_running,
            "window_running": self.window_running,
            "udp_port": self.udp_port,
            "http_port": self.http_port,
            "overlay_url": f"http://127.0.0.1:{self.http_port}/",
            "control_url": f"http://127.0.0.1:{self.http_port}/control",
            "forwarded_packets": self.forwarded,
            "error": self.last_error,
        }
        if self.server_running:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.http_port}/state", timeout=0.5) as r:
                    s = json.loads(r.read().decode("utf-8"))
                dbg = s.get("dbg") or {}
                st["overlay_received"] = dbg.get("counts")      # packets per id the overlay got
                st["overlay_parsed"] = dbg.get("parsed")        # id -> layout recognised
                st["overlay_has_data"] = bool(s.get("lastPacketAt"))
                st["halo_on"] = bool((s.get("ui") or {}).get("halo"))
                st["turn_map"] = s.get("turn")                 # {n, total, status} for the current track
            except Exception:
                st["overlay_has_data"] = None
        return st

    # ------------------------------------------------------------------ install
    def install_window(self, wait=False):
        """npm ci in overlay/janela (downloads Electron, ~100-200 MB, first time only)."""
        if self.electron_installed or self.installing:
            return True
        if not self.npm:
            self.last_error = "npm not found - install Node.js 18+ (https://nodejs.org)"
            return False

        def run():
            self.installing = True
            try:
                with open(self._log_path, "a", encoding="utf-8", errors="replace") as log:
                    log.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} npm ci (Electron)\n")
                    log.flush()
                    flags = subprocess.CREATE_NO_WINDOW if IS_WIN else 0
                    rc = subprocess.run([self.npm, "ci", "--no-audit", "--no-fund"], cwd=self.window_dir,
                                        stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                        creationflags=flags).returncode
                    # Electron 44 does not fetch its binary during `npm ci`; its install.js does
                    # (~370 MB unpacked). Run it explicitly so the first launch doesn't stall.
                    installer = os.path.join(self.window_dir, "node_modules", "electron", "install.js")
                    if rc == 0 and not self.electron_installed and os.path.exists(installer):
                        rc = subprocess.run([self.node, installer], cwd=self.window_dir, stdout=log,
                                            stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                            creationflags=flags).returncode
                if rc != 0 or not self.electron_installed:
                    self.last_error = f"Electron install failed (npm exit {rc}) - see overlay/overlay-run.log"
                else:
                    self.last_error = None
            finally:
                self.installing = False

        if wait:
            run()
            return self.electron_installed
        threading.Thread(target=run, daemon=True).start()
        return True

    # ------------------------------------------------------------------ telemetry links
    def sync_turn_maps(self):
        """Give the overlay's TURN counter our official turn numbers.

        The game does not send the corner number. Upstream learns corners from steering on the first
        clean lap (nothing is shown until then, and the count can differ from the official one).
        circuit_data/*_corners.json has every official turn of 24 tracks as lap distances, so we
        write them as overlay/curvas/<trackId>.json. Files the user edited by hand are left alone.
        """
        src_dir = app_paths.CIRCUIT_DATA_DIR
        dst_dir = os.path.join(self.dir, "curvas")
        written = 0
        try:
            os.makedirs(dst_dir, exist_ok=True)
            for name in sorted(os.listdir(src_dir)):
                if not name.endswith("_corners.json"):
                    continue
                with open(os.path.join(src_dir, name), encoding="utf-8") as f:
                    data = json.load(f)
                tid, corners = data.get("track_id"), data.get("corners") or []
                if tid is None or not corners:
                    continue
                dst = os.path.join(dst_dir, f"{tid}.json")
                if os.path.exists(dst):
                    try:
                        with open(dst, encoding="utf-8") as f:
                            old = json.load(f)
                    except Exception:
                        old = {}
                    if not (old.get("learned") or str(old.get("source", "")).startswith("f125-engineer")):
                        continue  # hand-edited map: keep
                out = {
                    "trackId": tid,
                    "trackLength": data.get("lap_length_m"),
                    "source": "f125-engineer circuit_data (official turn numbers)",
                    # dir: L / R from the official corner list, drawn as an arrow in the halo's TURN box
                    "corners": [{"n": int(c["turn"]), "start": int(c["entry_dist"]), "end": int(c["exit_dist"]),
                                 **({"dir": str(c["direction"])[0].upper()}
                                    if str(c.get("direction", "")).lower() in ("left", "right") else {})}
                                for c in corners if c.get("turn") is not None],
                }
                with open(dst, "w", encoding="utf-8") as f:
                    json.dump(out, f, indent=1)
                written += 1
        except Exception as e:
            logger.warning(f"Overlay turn maps not written: {e}")
        return written

    def toast(self, text):
        """Short notice at the bottom of the overlay (server.js /api/ui {toast}, shown ~6 s). Sent from a
        thread, so a caller on the packet path never waits for the overlay server."""
        if not self.forwarding:
            return False
        body = json.dumps({"toast": str(text)[:90]}).encode("utf-8")

        def send():
            req = urllib.request.Request(f"http://127.0.0.1:{self.http_port}/api/ui", data=body, method="POST",
                                         headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=1.0).close()
            except Exception as e:
                logger.debug(f"Overlay toast not shown: {e}")

        threading.Thread(target=send, name="overlay-toast", daemon=True).start()
        return True

    def radio(self, action, line_id, text="", delay_ms=0, duration_ms=0, driver=""):
        """Team radio card on the overlay (server.js /api/radio): 'start' when the web app starts playing an
        engineer line (driver: the question it answers, if any), 'end' when it stops. Sent from a thread, like
        toast()."""
        if not self.forwarding or action not in ("start", "end"):
            return False
        body = json.dumps({"action": action, "id": str(line_id)[:80], "text": str(text)[:400],
                           "delayMs": int(delay_ms or 0), "durationMs": int(duration_ms or 0),
                           "driver": str(driver or "")[:160]}).encode("utf-8")

        def send():
            req = urllib.request.Request(f"http://127.0.0.1:{self.http_port}/api/radio", data=body, method="POST",
                                         headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=1.0).close()
            except Exception as e:
                logger.debug(f"Overlay radio card not sent: {e}")

        threading.Thread(target=send, name="overlay-radio", daemon=True).start()
        return True

    def set_ui(self, key, value):
        """Switch one overlay HUD on/off (server.js /api/ui {set, value})."""
        body = json.dumps({"set": key, "value": bool(value)}).encode("utf-8")
        req = urllib.request.Request(f"http://127.0.0.1:{self.http_port}/api/ui", data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=1.0) as r:
                return r.status == 200
        except Exception as e:
            logger.warning(f"Overlay UI '{key}' not set: {e}")
            return False

    # ------------------------------------------------------------------ QA tab
    # A demo overlay server (server.js --demo: a simulated race or qualifying with SC/VSC/red flag phases and a
    # fastest-lap banner) on its own ports, so every HUD can be checked in the web app without the game and
    # without touching the real overlay (8090). It is killed with the app like the other overlay processes.
    DEMO_HTTP_PORT, DEMO_UDP_PORT = 8095, 20795

    @property
    def demo_running(self):
        return self.demo_proc is not None and self.demo_proc.poll() is None

    def demo_status(self):
        return {"running": self.demo_running, "mode": self.demo_mode if self.demo_running else None,
                "url": f"http://127.0.0.1:{self.DEMO_HTTP_PORT}/"}

    def stop_demo(self):
        _kill_tree(self.demo_proc)
        self.demo_proc, self.demo_mode = None, None
        return self.demo_status()

    def start_demo(self, mode):
        """mode 'race' or 'quali' (simulated session); anything else stops the demo."""
        with self._lock:
            self.stop_demo()
            if mode not in ("race", "quali"):
                return self.demo_status()
            if not self.can_run:
                return {**self.demo_status(), "error": "Node.js not found"}
            if _port_busy_tcp(self.DEMO_HTTP_PORT):
                return {**self.demo_status(), "error": f"Port {self.DEMO_HTTP_PORT} is already in use"}
            args, env = self._server_command("--demo", "--no-open", *(["--quali"] if mode == "quali" else []))
            self.demo_proc = self._spawn(args, self.dir, {**env, "UDP_PORT": str(self.DEMO_UDP_PORT),
                                                          "HTTP_PORT": str(self.DEMO_HTTP_PORT), "NO_OPEN": "1"})
            for _ in range(30):
                if _port_busy_tcp(self.DEMO_HTTP_PORT) or self.demo_proc.poll() is not None:
                    break
                time.sleep(0.1)
            if not self.demo_running:
                self.demo_proc = None
                return {**self.demo_status(), "error": "Demo overlay exited at start - see overlay/overlay-run.log"}
            self.demo_mode = mode
        self.post_ui({"set": "halo", "value": True}, source="demo")   # the real overlay turns the halo on too
        return self.demo_status()

    def _qa_port(self, source):
        return self.DEMO_HTTP_PORT if source == "demo" else self.http_port

    def post_ui(self, action, source="live"):
        """POST /api/ui to the real overlay ('live') or the QA demo ('demo') -> its ui state, or None."""
        body = json.dumps(action).encode("utf-8")
        req = urllib.request.Request(f"http://127.0.0.1:{self._qa_port(source)}/api/ui", data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=1.0) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            logger.debug(f"Overlay UI action not applied ({source}): {e}")
            return None

    def qa_snapshot(self, source="live"):
        """What the overlay ('live' = the real one fed by the game, 'demo' = QA demo) has received and shows."""
        running = self.demo_running if source == "demo" else self.server_running
        out = {"source": source, "running": running, "url": f"http://127.0.0.1:{self._qa_port(source)}/",
               "demo": self.demo_status(), "enabled": self.enabled,
               "live_game_age_s": round(time.time() - self.last_live_packet, 1) if self.last_live_packet else None}
        if not running:
            return out
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self._qa_port(source)}/state", timeout=0.8) as r:
                st = json.loads(r.read().decode("utf-8"))
        except Exception as e:
            out["error"] = str(e)
            return out
        dbg = st.get("dbg") or {}
        out["packets"] = {pid: {"count": n, "size": (dbg.get("sizes") or {}).get(pid),
                                "parsed": (dbg.get("parsed") or {}).get(pid)}
                          for pid, n in (dbg.get("counts") or {}).items()}
        keys = ("connected", "paused", "visible", "sessionType", "isSprintRace", "totalLaps", "sessionTimeLeft",
                "safetyCar", "safetyDelta", "redFlag", "yellowZones", "gamePaused", "spectating", "player",
                "viewCar", "numActive", "fastestLap", "best", "car", "ers", "turn", "ui", "lastPacketAt")
        out["state"] = {k: st.get(k) for k in keys}
        cars = [c for c in (st.get("cars") or []) if c.get("pos")]
        out["state"]["cars"] = sorted(cars, key=lambda c: c["pos"])
        return out

    # ------------------------------------------------------------------ start / stop
    def start(self, window=True, halo=True):
        with self._lock:
            self.last_error = None
            if not self.can_run:
                self.last_error = "Node.js not found - install Node.js 18+ (https://nodejs.org)"
                return self.status()
            if not self.server_running:
                n = self.sync_turn_maps()
                if n:
                    logger.info(f"TV overlay: official turn maps for {n} tracks")
                if _port_busy_tcp(self.http_port):
                    self.last_error = f"HTTP port {self.http_port} is already in use (another overlay running?)"
                    return self.status()
                if _port_busy_udp(self.udp_port):
                    self.last_error = f"UDP port {self.udp_port} is already in use"
                    return self.status()
                args, env = self._server_command("--no-open")
                self.server_proc = self._spawn(
                    args, self.dir,
                    {**env, "UDP_PORT": str(self.udp_port), "HTTP_PORT": str(self.http_port), "NO_OPEN": "1"})
                for _ in range(30):  # wait until the HTTP side answers
                    if _port_busy_tcp(self.http_port) or self.server_proc.poll() is not None:
                        break
                    time.sleep(0.1)
                if self.server_proc.poll() is not None:
                    self.last_error = "Overlay server exited at start - see overlay/overlay-run.log"
                    return self.status()
                logger.info(f"TV overlay server on UDP {self.udp_port} / http://127.0.0.1:{self.http_port}/")
                # The halo HUD starts off upstream (the game doesn't say which camera is used). This app
                # targets the centred TV-pod camera, so switch it on; Ctrl+Alt+G still hides it.
                if halo:
                    self.set_ui("halo", True)
            if window and not self.window_running:
                if not self.electron_installed:
                    self.install_window(wait=False)
                    threading.Thread(target=self._start_window_after_install, daemon=True).start()
                else:
                    self._start_window()
            return self.status()

    def _start_window(self):
        self.window_proc = self._spawn(
            [self.electron_exe, "."] if self.electron_exe else [self.node, self.electron_cli, "."], self.window_dir,
            {"OVERLAY_URL": f"http://127.0.0.1:{self.http_port}/"})
        self._window_started_at = time.time()
        logger.info("TV overlay window started")

    def _start_window_after_install(self):
        while self.installing:
            time.sleep(0.5)
        with self._lock:
            if self.electron_installed and self.server_running and not self.window_running:
                self._start_window()

    def stop(self):
        with self._lock:
            _kill_tree(self.window_proc)
            _kill_tree(self.server_proc)
            self.window_proc = None
            self.server_proc = None
            if self._follow_log:
                self._follow_log()
            logger.info("TV overlay stopped")
            return self.status()

    # ------------------------------------------------------------------ forwarding
    def forward(self, data):
        """Send one raw UDP packet to the overlay (no-op when it isn't running)."""
        if not self.forwarding or not data:
            return
        try:
            self._fwd_sock.sendto(data, ("127.0.0.1", self.udp_port))
            self.forwarded += 1
        except (BlockingIOError, ConnectionResetError, OSError):
            pass  # overlay busy/restarting: dropping a frame is fine
