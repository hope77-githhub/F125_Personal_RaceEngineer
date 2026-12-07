"""The recorder thread (state_mgmt/recorder.py) must write the same lines the app used to write on its event loop."""
import ctypes
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from state_mgmt.recorder import Recorder, ctypes_to_dict  # noqa: E402
from state_mgmt.recordings import LAP_UID, Recordings      # noqa: E402


class Header(ctypes.LittleEndianStructure):
    _pack_ = 1
    _fields_ = [("m_packetId", ctypes.c_uint8), ("m_sessionUID", ctypes.c_uint64), ("m_playerCarIndex", ctypes.c_uint8)]


class Car(ctypes.LittleEndianStructure):
    _pack_ = 1
    _fields_ = [("m_speed", ctypes.c_uint16), ("m_throttle", ctypes.c_float), ("m_name", ctypes.c_char * 8)]


class Packet(ctypes.LittleEndianStructure):
    _pack_ = 1
    _fields_ = [("m_header", Header), ("m_cars", Car * 3)]


def packet(pid, uid=77, speed=100):
    p = Packet()
    p.m_header.m_packetId, p.m_header.m_sessionUID = pid, uid
    for i, car in enumerate(p.m_cars):
        car.m_speed, car.m_throttle, car.m_name = speed + i, 0.5, b"VER"
    return p


def make(tmp_path):
    rec = Recordings(str(tmp_path))
    rec.keep = True
    return Recorder(rec, str(tmp_path), str(tmp_path / "docs" / "debug_payload.json"), {5: "Shanghai GP"})


def test_line_is_byte_for_byte_the_old_format(tmp_path):
    r = make(tmp_path)
    packets = {"packet_id_2": packet(2), "packet_id_6": packet(6)}
    r.write(1700000000.25, packets, 5, 3)
    path = tmp_path / "circuit_Shanghai_GP" / "lap3.jsonl"
    old = json.dumps({"timestamp": 1700000000.25, "data": {k: ctypes_to_dict(v) for k, v in packets.items()}},
                     ensure_ascii=False) + "\n"
    assert path.read_text(encoding="utf-8") == old
    assert LAP_UID.search(path.read_bytes()).group(1) == b"77"       # the retention code finds the session
    assert json.loads(old)["data"]["packet_id_6"]["m_cars"][1] == {"m_speed": 101, "m_throttle": 0.5, "m_name": "VER"}


def test_unchanged_packet_is_converted_once(tmp_path):
    r = make(tmp_path)
    same, first = packet(4), packet(2)
    r.write(1.0, {"packet_id_4": same, "packet_id_2": first}, 5, 1)
    text_before = r._cache["packet_id_4"][2]
    r.write(1.2, {"packet_id_4": same, "packet_id_2": packet(2, speed=200)}, 5, 1)
    assert r._cache["packet_id_4"][2] is text_before
    lines = (tmp_path / "circuit_Shanghai_GP" / "lap1.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(x)["data"]["packet_id_2"]["m_cars"][0]["m_speed"] for x in lines] == [100, 200]


def test_seed_file_is_rewritten_every_ten_seconds_not_every_snapshot(tmp_path):
    r = make(tmp_path)
    seed = tmp_path / "docs" / "debug_payload.json"
    r.write(100.0, {"packet_id_2": packet(2, speed=10)}, 5, 1)
    assert json.loads(seed.read_text(encoding="utf-8"))["packet_id_2"]["m_cars"][0]["m_speed"] == 10
    r.write(100.2, {"packet_id_2": packet(2, speed=20)}, 5, 1)
    assert json.loads(seed.read_text(encoding="utf-8"))["packet_id_2"]["m_cars"][0]["m_speed"] == 10
    r.write(110.5, {"packet_id_2": packet(2, speed=30)}, 5, 1)
    assert json.loads(seed.read_text(encoding="utf-8"))["packet_id_2"]["m_cars"][0]["m_speed"] == 30
    assert not os.path.exists(str(seed) + ".tmp")


def test_thread_writes_everything_and_the_last_snapshot_on_close(tmp_path):
    r = make(tmp_path)
    for k in range(5):
        r.submit(200.0 + k * 0.2, {"packet_id_2": packet(2, speed=k)}, 5, 2)
    r.close()
    lines = (tmp_path / "circuit_Shanghai_GP" / "lap2.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) + r.dropped == 5 and len(lines) >= 1
    seed = json.loads((tmp_path / "docs" / "debug_payload.json").read_text(encoding="utf-8"))
    assert seed == json.loads(lines[-1])["data"]


def test_unknown_track_goes_to_its_own_folder(tmp_path):
    r = make(tmp_path)
    assert r.folder_for(-1) == "circuit_unknown" and r.folder_for(99) == "circuit_99"
