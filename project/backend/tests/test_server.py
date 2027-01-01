"""The app server (backend/main.py): what it tells the dashboard about the game's stream, who may control it, and
what a second start does."""
import asyncio
import http.client
import http.server
import inspect
import json
import logging
import os
import socket
import struct
import sys
import threading
import time

import pytest
import uvicorn
from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.disable(logging.CRITICAL)
import main  # noqa: E402  (module import only: no server, no startup clean-up)
from state_mgmt.manager import StateManager  # noqa: E402
from telemetry.f1_types.router import parse_packet  # noqa: E402
from telemetry.listener import F1UDPListener  # noqa: E402


def packet(fmt, size=1352, pid=6):
    """A car telemetry packet as the game sends it: header, 22 or 24 cars, trailing bytes."""
    head = struct.pack("<HBBBBBQfIIBB", fmt, 25, 1, 0, 1, pid, 7, 1.0, 1, 1, 0, 255)
    return head + b"\x01" * (size - len(head))


def free_udp_port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("0.0.0.0", 0))
        return s.getsockname()[1]


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    monkeypatch.setattr(main.overlay_manager, "on_game_packet", lambda live=False: None)
    monkeypatch.setattr(main.bug_log, "start", lambda: None)
    for name, value in (("_last_game_packet_at", 0.0), ("_other_format", None), ("_udp_error", None),
                        ("udp_listener", None)):
        monkeypatch.setattr(main, name, value)
    yield
    if main.udp_listener:
        main.udp_listener.stop()


@pytest.fixture
def app_port():
    """The app on a free port, without its start-up and shutdown steps (they clean up recordings)."""
    server = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=0, lifespan="off", log_level="critical"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    yield server.servers[0].sockets[0].getsockname()[1]
    server.should_exit = True
    thread.join(5)


# --------------------------------------------------------------------------- the game's stream
def test_only_the_2026_packet_layout_is_read():
    assert parse_packet(packet(2026, 1448))[1].m_header.m_packetFormat == 2026
    assert parse_packet(packet(2025)) == (6, None)              # other car size: every car but the first was garbage


def test_sample_numbers_are_not_shown_as_the_last_ones_received(monkeypatch):
    """Before the first game data of a run the state holds the repository's sample race: the page must know it."""
    monkeypatch.setattr(main, "_last_game_packet_at", 0.0)
    assert main.game_status()["seen"] is False
    monkeypatch.setattr(main, "_last_game_packet_at", time.time() - 3600)
    status = main.game_status()
    assert status["seen"] is True and status["live"] is False


def test_a_game_sending_another_format_is_reported_until_it_is_put_right(monkeypatch):
    monkeypatch.setattr(main, "state_manager", StateManager(auto_preload=False))
    main.on_udp_packet_received(packet(2025))
    status = main.game_status()
    assert status["format"] == 2025 and not status["live"]
    main.on_udp_packet_received(packet(2026, 1448))
    status = main.game_status()
    assert status["format"] is None and status["live"]


def test_two_programs_cannot_share_the_udp_port_unnoticed():
    port = free_udp_port()
    first, second = F1UDPListener(port=port), F1UDPListener(port=port)
    first.start()
    try:
        with pytest.raises(OSError):
            second.start()
        assert not second.is_listening and second.sock is None
    finally:
        first.stop()
        second.stop()


def test_the_dashboard_is_told_that_the_udp_port_is_taken():
    port = free_udp_port()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other:
        other.bind(("0.0.0.0", port))
        assert main.ensure_udp_listener(port) is None
        assert main.game_status()["udp_error"] == port


def test_the_last_session_shown_at_start_is_not_called_live(app_port):
    with connect(f"ws://127.0.0.1:{app_port}/ws?port={free_udp_port()}", max_size=None) as ws:
        msg = json.loads(ws.recv())
    assert msg["status"] == "live"                               # there is something to look at ...
    assert msg["game"] == {"live": False, "seen": False, "format": None, "udp_error": None}     # ... but no game


# --------------------------------------------------------------------------- who may control the app
def test_the_server_listens_on_this_pc_only_unless_asked():
    assert inspect.signature(main.run).parameters["host"].default == "127.0.0.1"


@pytest.mark.parametrize("origin, allowed", [
    (None, True), ("http://127.0.0.1:PORT", True), ("http://localhost:5173", True),
    ("https://example.com", False), ("null", False)])
def test_other_websites_cannot_press_our_buttons(monkeypatch, app_port, origin, allowed):
    pressed = []
    monkeypatch.setattr(main.overlay_manager, "set_enabled", lambda on: pressed.append(on) or {})
    conn = http.client.HTTPConnection("127.0.0.1", app_port, timeout=5)
    conn.request("POST", "/api/overlay/stop",
                 headers={"Origin": origin.replace("PORT", str(app_port))} if origin else {})
    status = conn.getresponse().status
    conn.close()
    assert status == (200 if allowed else 403) and bool(pressed) is allowed


def test_other_websites_cannot_read_the_stream(app_port):
    with pytest.raises(WebSocketException):
        with connect(f"ws://127.0.0.1:{app_port}/ws", origin="https://example.com") as ws:
            ws.recv()


# --------------------------------------------------------------------------- starting it twice
@pytest.fixture
def program_on_a_port():
    """A program that already answers on a TCP port; yields start(reply) -> port."""
    servers = []

    def start(reply):
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps(reply).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        servers.append(srv)
        return srv.server_address[1]
    yield start
    for srv in servers:
        srv.shutdown()
        srv.server_close()


@pytest.fixture
def opened(monkeypatch):
    """The pages the app opens."""
    urls = []
    monkeypatch.setattr(main.app_window, "open_page", urls.append)
    monkeypatch.delenv("F1_NO_BROWSER", raising=False)
    return urls


def test_starting_it_again_opens_the_running_app(opened, program_on_a_port):
    port = program_on_a_port({"app": main.APP_ID, "up_s": 300})
    main.run(port=port)                                          # returns at once instead of failing
    assert opened == [f"http://localhost:{port}/?start=live"]


def test_an_impatient_second_double_click_does_not_open_a_second_window(opened, program_on_a_port):
    main.run(port=program_on_a_port({"app": main.APP_ID, "up_s": 2}))
    assert opened == []


def test_without_a_chosen_port_another_program_on_it_is_no_problem(monkeypatch, opened, program_on_a_port):
    """A double-click cannot pass --port: the next free one is taken."""
    taken, used = program_on_a_port({"hello": "world"}), []
    monkeypatch.setattr(main, "PORTS", range(taken, taken + 10))
    monkeypatch.setattr(uvicorn.Server, "run", lambda self, sockets: used.append(sockets[0].getsockname()[1]))
    main.run()
    assert taken < used[0] < taken + 10 and main._ui_port == used[0]


def test_closing_the_page_ends_the_app_and_keeps_the_recording(monkeypatch, opened):
    """The whole way: the page connects, says goodbye and leaves; the server stops and runs its shutdown steps."""
    done = []
    monkeypatch.setattr(main.presence, "RELOAD_S", 0.3)
    monkeypatch.setattr(main.recorder, "close", lambda: done.append("recording written"))
    for name in ("purge", "purge_in_background"):
        monkeypatch.setattr(main.recordings, name, lambda: None)
    monkeypatch.setattr(main, "ensure_udp_listener", lambda *a: None)
    monkeypatch.setattr(main, "PORTS", [free_udp_port()])
    thread = threading.Thread(target=main.run)
    thread.start()
    while not opened:
        time.sleep(0.05)
    port = main._ui_port
    with connect(f"ws://127.0.0.1:{port}/ws/page?id=tab1"):
        time.sleep(1.5)
        assert thread.is_alive()
        http.client.HTTPConnection("127.0.0.1", port).request("POST", "/api/page/closed?id=tab1")
    thread.join(10)
    assert not thread.is_alive() and done == ["recording written"]


def test_an_error_in_a_page_reaches_the_bug_log(caplog, app_port):
    logging.disable(logging.NOTSET)
    try:
        conn = http.client.HTTPConnection("127.0.0.1", app_port)
        conn.request("POST", "/api/bug", json.dumps({"where": "dashboard", "message": "x is undefined", "stack": "at Lap" + "x" * 99999}),
                     {"Content-Type": "application/json"})
        assert conn.getresponse().status == 200
    finally:
        logging.disable(logging.CRITICAL)
    record = [r for r in caplog.records if "x is undefined" in r.getMessage()][0]
    assert record.levelno == logging.ERROR and "at Lap" in record.getMessage() and len(record.getMessage()) < 5000


def test_another_program_on_the_port_is_named_as_the_reason(opened, program_on_a_port):
    port = program_on_a_port({"hello": "world"})
    with pytest.raises(SystemExit) as stop:
        main.run(port=port)
    assert str(port) in str(stop.value) and "--port" in str(stop.value)


# --------------------------------------------------------------------------- replays
def test_closing_one_replay_leaves_the_other_ones_engineer(monkeypatch, app_port):
    playing = {}

    async def replay(websocket, *args, stream=None, circuit=None, **kw):
        playing[circuit] = main._active_replay_manager = stream.replay_manager = object()
        await websocket.send_json({"circuit": circuit})
        while stream.focus is None:                              # plays until the dashboard is closed by the test
            await asyncio.sleep(0.01)
    monkeypatch.setattr(main, "replay_telemetry_loop", replay)
    monkeypatch.setattr(main, "_active_replay_manager", None)
    url = f"ws://127.0.0.1:{app_port}/ws?replay=true&circuit="
    with connect(url + "first") as first:
        first.recv()
        with connect(url + "second") as second:
            second.recv()                                        # the engineer now answers about the second one
            first.send(json.dumps({"focus": "p_1"}))
            with pytest.raises(WebSocketException):              # the first replay has ended
                first.recv(timeout=5)
            assert main._active_replay_manager is playing["second"]


def test_ctrl_c_ends_the_program_without_an_error_report(monkeypatch):
    """uvicorn raises KeyboardInterrupt again after a clean stop: the console must not show a traceback for it."""
    import uvicorn

    def stopped_with_ctrl_c(self, sockets=None):
        raise KeyboardInterrupt

    monkeypatch.setattr(uvicorn.Server, "run", stopped_with_ctrl_c)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    main.run(port=port, open_browser=False)


def recorded(monkeypatch):
    """What the recorder is handed from now on: a list of {"packet_id_N": packet} snapshots."""
    got = []
    monkeypatch.setattr(main.recorder, "submit", lambda at, packets, track, lap: got.append(packets))
    monkeypatch.setattr(main, "_live_clients", 1)
    monkeypatch.setattr(main.overlay_manager, "on_game_packet", lambda live=False: None)
    monkeypatch.setattr(main, "state_manager", StateManager(auto_preload=False))
    main.latest_raw_packet_objs.clear()
    return got


def game_packet(pid, uid, **fields):
    from telemetry.f1_types.router import PACKET_TYPES
    pkt = PACKET_TYPES[pid]()
    pkt.m_header.m_packetFormat, pkt.m_header.m_packetId, pkt.m_header.m_sessionUID = 2026, pid, uid
    for name, value in fields.items():
        setattr(pkt, name, value)
    return bytes(pkt)


def test_a_recording_never_mixes_two_sessions(monkeypatch):
    got = recorded(monkeypatch)
    for pid, uid in ((4, 7), (1, 7), (2, 8)):
        main._last_raw_dump_time = 0.0
        main.on_udp_packet_received(game_packet(pid, uid))
    assert sorted(got[1]) == ["packet_id_1", "packet_id_4"]
    assert sorted(got[2]) == ["packet_id_2"]                # the new session's own packet only


def test_a_pause_is_not_recorded(monkeypatch):
    got = recorded(monkeypatch)
    for paused, expected in ((0, 1), (1, 1), (1, 1), (0, 2)):
        main._last_raw_dump_time = 0.0
        main.on_udp_packet_received(game_packet(1, 9, m_gamePaused=paused))
        assert len(got) == expected
