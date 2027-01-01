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
