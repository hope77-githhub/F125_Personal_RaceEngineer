"""The TV overlay's processes (backend/overlay_manager.py): a window that cannot stay open is not started for ever."""
import logging
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.disable(logging.CRITICAL)
import overlay_manager  # noqa: E402
from overlay_manager import OverlayManager  # noqa: E402


class Process:
    def __init__(self, running=True):
        self.running = running

    def poll(self):
        return None if self.running else 1


@pytest.fixture
def overlay(tmp_path, monkeypatch):
    """An overlay whose server runs and whose window start is only counted. clock[0] is the time."""
    (tmp_path / "overlay" / "janela" / "node_modules" / "electron").mkdir(parents=True)
    for name in ("cli.js", "path.txt"):
        (tmp_path / "overlay" / "janela" / "node_modules" / "electron" / name).write_text("")
    clock = [1000.0]
    monkeypatch.setattr(overlay_manager.time, "time", lambda: clock[0])
    monkeypatch.setattr(OverlayManager, "node", "node")
    mgr = OverlayManager(str(tmp_path))
    mgr.server_proc, mgr.starts = Process(), []

    def start_window():
        mgr.starts.append(clock[0])
        mgr.window_proc = Process()
        mgr._window_started_at = clock[0]

    def start_now():
        start_window()
    monkeypatch.setattr(mgr, "_auto_start_async", start_now)
    mgr.clock = clock
    return mgr


def play(mgr, seconds, window_lives):
    """Game packets at 10 Hz; every window that was opened closes by itself after window_lives seconds."""
    for _ in range(int(seconds * 10)):
        mgr.on_game_packet(live=True)
        mgr.clock[0] += 0.1
        if mgr.window_proc and mgr.window_proc.running and mgr.clock[0] - mgr.starts[-1] >= window_lives:
            mgr.window_proc.running = False


def test_a_window_that_closes_at_once_is_tried_three_times_then_reported(overlay):
    play(overlay, 600, window_lives=1.0)
    assert len(overlay.starts) == 3
    assert overlay.starts[1] - overlay.starts[0] > 10            # not back to back
    assert overlay.status()["state"] == "error" and "overlay-run.log" in overlay.status()["error"]


def test_switching_it_on_again_gives_it_a_new_chance(overlay):
    play(overlay, 600, window_lives=1.0)
    overlay.set_enabled(True)
    play(overlay, 1, window_lives=1000)
    assert len(overlay.starts) >= 4 and overlay.status()["error"] is None


def test_a_window_that_ran_for_a_while_comes_back_right_away(overlay):
    play(overlay, 130, window_lives=60.0)
    assert len(overlay.starts) == 3 and overlay.starts[1] - overlay.starts[0] < 61


def test_switched_off_stays_off(overlay):
    play(overlay, 1, window_lives=1000)
    overlay.server_proc = overlay.window_proc = None
    overlay.set_enabled(False)
    play(overlay, 30, window_lives=1000)
    assert len(overlay.starts) == 1


def install_electron(mgr):
    """What npm ci and electron's install.js leave behind."""
    folder = os.path.join(mgr.window_dir, "node_modules", "electron")
    os.makedirs(os.path.join(folder, "dist"), exist_ok=True)
    for name, text in (("cli.js", ""), ("path.txt", "electron.exe"), (os.path.join("dist", "electron.exe"), "")):
        with open(os.path.join(folder, name), "w") as f:
            f.write(text)
    return os.path.join(folder, "dist", "electron.exe")


@pytest.fixture
def spawned(monkeypatch, tmp_path):
    """A manager whose programs are only noted: spawned.runs = [(command, extra environment)]."""
    monkeypatch.setattr(overlay_manager.shutil, "which", lambda name: None)          # no Node.js on this PC
    monkeypatch.setattr(overlay_manager, "_port_busy_udp", lambda port: False)
    up = []
    monkeypatch.setattr(overlay_manager, "_port_busy_tcp", lambda port: bool(up))
    (tmp_path / "overlay" / "janela").mkdir(parents=True)
    mgr = OverlayManager(str(tmp_path))
    mgr.runs = []

    def spawn(args, cwd, env):
        mgr.runs.append((args, env))
        up.append(1)
        return Process()
    monkeypatch.setattr(mgr, "_spawn", spawn)
    monkeypatch.setattr(mgr, "set_ui", lambda key, value: True)
    return mgr


def test_the_overlay_needs_no_node_js_when_electron_is_there(spawned):
    """Electron is a Node.js too (ELECTRON_RUN_AS_NODE): a user of the built app installs nothing."""
    exe = install_electron(spawned)
    assert spawned.state() != "error"
    status = spawned.start()
    (server, server_env), (window, window_env) = spawned.runs
    assert server == [exe, "server.js", "--no-open"] and server_env["ELECTRON_RUN_AS_NODE"] == "1"
    assert window == [exe, "."] and "ELECTRON_RUN_AS_NODE" not in window_env
    assert status["error"] is None


def test_without_electron_and_node_the_overlay_says_what_is_missing(spawned):
    assert spawned.state() == "error"
    assert "Node.js" in spawned.start()["error"] and spawned.runs == []


def test_what_the_overlay_prints_is_in_the_bug_log(spawned, caplog):
    logging.disable(logging.NOTSET)
    try:
        log = spawned._log_path
        with open(log, "w", encoding="utf-8") as f:
            f.write("from an earlier run\n")
        follow = spawned.log_follower()
        with open(log, "a", encoding="utf-8") as f:
            f.write("Listening for UDP\n")
        follow()
        with open(log, "a", encoding="utf-8") as f:
            f.write("Page error: x is not defined\n    at render (overlay.html:980)\n")
        follow()
        follow()
    finally:
        logging.disable(logging.CRITICAL)
    records = [(r.levelname, r.getMessage()) for r in caplog.records if "TV overlay" in r.getMessage()]
    assert [level for level, _ in records] == ["INFO", "ERROR"]
    assert "overlay.html:980" in records[1][1] and not any("earlier run" in text for _, text in records)


def test_a_server_that_dies_is_reported(spawned, caplog):
    logging.disable(logging.NOTSET)
    try:
        spawned.server_proc = Process()
        follow = spawned.log_follower()
        follow()
        spawned.server_proc.running = False
        follow()
        follow()
    finally:
        logging.disable(logging.CRITICAL)
    assert len([r for r in caplog.records if r.levelname == "ERROR" and "ended by itself" in r.getMessage()]) == 1
