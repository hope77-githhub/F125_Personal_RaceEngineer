"""
Session awareness for F1 25 telemetry.

Every UDP packet header carries m_sessionUID (unique per session) and the Session packet
(id 1) carries m_sessionType. The raw recorder appends frames to lap{N}.jsonl by lap number
only, so one file can hold frames from several sessions (e.g. Practice 1 lap 1 and Race lap 1).
This module indexes recorded frames by session so replay / preload can use one session at a time.
"""
import bisect
import json
import os
import re
import threading

SESSION_TYPE_NAMES = {
    0: "Unknown",
    1: "Practice 1", 2: "Practice 2", 3: "Practice 3", 4: "Short Practice",
    5: "Qualifying 1", 6: "Qualifying 2", 7: "Qualifying 3", 8: "Short Qualifying",
    9: "One-Shot Qualifying",
    10: "Sprint Shootout 1", 11: "Sprint Shootout 2", 12: "Sprint Shootout 3",
    13: "Short Sprint Shootout", 14: "One-Shot Sprint Shootout",
    15: "Race", 16: "Race 2", 17: "Race 3",
    18: "Time Trial",
}

INDEX_FILE = "_sessions_index_v1.json"


def circuit_folder(track_name):
    """Recording folder of a track: "Las Vegas" -> "circuit_Las_Vegas". The recorder writes to it, and the replay
    and the restart after a crash look the track up by it, so the rule lives in one place."""
    return "circuit_" + re.sub(r'[^a-zA-Z0-9_\-]', '_', str(track_name))


def recorded_circuits(data_dir):
    """circuit_* folders that still hold recorded lap files, most recently recorded first."""
    out = []
    try:
        names = os.listdir(data_dir)
    except OSError:
        return out
    for name in names:
        path = os.path.join(data_dir, name)
        if not (name.startswith("circuit_") and name != "circuit_unknown" and os.path.isdir(path)):
            continue
        laps = [os.path.join(path, f) for f in os.listdir(path)
                if f.startswith("lap") and f.endswith(".jsonl") and os.path.getsize(os.path.join(path, f)) > 1_000_000]
        if laps:
            out.append((max(os.path.getmtime(f) for f in laps), name))
    return [name for _, name in sorted(out, reverse=True)]


def latest_recorded_circuit(data_dir):
    """Folder name of the most recently recorded circuit that still exists, or None."""
    found = recorded_circuits(data_dir)
    return found[0] if found else None


def session_group(session_type):
    """'practice' | 'qualifying' | 'race' — drives which radio calls the engineer makes."""
    t = int(session_type or 0)
    if 5 <= t <= 14:
        return "qualifying"
    if 15 <= t <= 17:
        return "race"
    return "practice"  # practice sessions, time trial, unknown


def session_name(session_type):
    return SESSION_TYPE_NAMES.get(int(session_type or 0), f"Session {session_type}")


def frame_session_uid(data):
    """Session UID of a recorded frame, taken from the lap-data packet (it drives replay)."""
    for key in ("packet_id_2", "packet_id_6", "packet_id_0", "packet_id_1"):
        hdr = (data.get(key) or {}).get("m_header") or {}
        uid = hdr.get("m_sessionUID")
        if uid:
            return str(uid)
    return None


def packet_session_uid(pkt):
    hdr = (pkt or {}).get("m_header") or {}
    uid = hdr.get("m_sessionUID")
    return str(uid) if uid else None


def _lap_files(circuit_path):
    out = []
    for fname in os.listdir(circuit_path):
        if fname.startswith("lap") and fname.endswith(".jsonl"):
            fpath = os.path.join(circuit_path, fname)
            if os.path.getsize(fpath) > 1000:
                out.append(fpath)
    return sorted(out)


def file_signature(path):
    """What tells one state of a lap file from the next."""
    st = os.stat(path)
    return [st.st_size, st.st_mtime_ns]


def _index_file(fpath):
    """The sessions of one lap file: {uid: {lines:[...], first_ts, last_ts, laps:[...], type (None: not seen)}}"""
    sessions = {}
    with open(fpath, "r", encoding="utf-8") as f:
        for line_idx, line in enumerate(f):
            try:
                entry = json.loads(line)
            except Exception:
                continue
            data = entry.get("data", {})
            uid = frame_session_uid(data)
            if not uid:
                continue
            s = sessions.setdefault(uid, {"lines": [], "first_ts": None, "last_ts": None, "laps": [], "type": None})
            p1 = data.get("packet_id_1") or {}
            if packet_session_uid(p1) == uid and "m_sessionType" in p1:
                s["type"] = int(p1.get("m_sessionType") or 0)
            ts = entry.get("timestamp")
            if ts is not None:
                s["first_ts"] = ts if s["first_ts"] is None else min(s["first_ts"], ts)
                s["last_ts"] = ts if s["last_ts"] is None else max(s["last_ts"], ts)
            s["lines"].append(line_idx)
            try:
                pidx = int((p1.get("m_header") or {}).get("m_playerCarIndex", 0))
                lap = int(data["packet_id_2"]["m_lapData"][pidx]["m_currentLapNum"])
                if lap > 0 and lap not in s["laps"]:
                    s["laps"].append(lap)
            except Exception:
                pass
    return sessions


def load_index_parts(circuit_path):
    """{lap file name: {sig, sessions}} as saved; a part counts only while its sig is that of the file."""
    try:
        with open(os.path.join(circuit_path, INDEX_FILE), "r", encoding="utf-8") as f:
            parts = json.load(f)["parts"]
        return parts if isinstance(parts, dict) else {}
    except (OSError, ValueError, KeyError, TypeError):      # none yet, or one of an earlier version
        return {}


def save_index_parts(circuit_path, parts):
    path = os.path.join(circuit_path, INDEX_FILE)
    tmp = f"{path}.{threading.get_ident()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"parts": parts}, f)
        os.replace(tmp, path)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass


def part_without(part, uids, removed_lines, sig):
    """A file's part after sessions were cut out of it: the lines left moved up by those removed before them."""
    removed = sorted(removed_lines)
    return {"sig": sig, "sessions": {
        uid: {**s, "lines": [i - bisect.bisect_left(removed, i) for i in s["lines"]]}
        for uid, s in part["sessions"].items() if uid not in uids}}


def build_session_index(circuit_path):
    """{uid: {uid, type, name, group, frames, first_ts, last_ts, laps:[...], files:{fname:[line,...]}}}
    Cached in INDEX_FILE by lap file: only a file that changed since is read again (they hold up to gigabytes)."""
    old, parts, changed = load_index_parts(circuit_path), {}, False
    for fpath in _lap_files(circuit_path):
        fname = os.path.basename(fpath)
        try:
            sig = file_signature(fpath)        # before reading: a file that changes meanwhile does not match next time
            part = old.get(fname)
            if not part or part.get("sig") != sig:
                part, changed = {"sig": sig, "sessions": _index_file(fpath)}, True
        except FileNotFoundError:              # removed since it was listed
            continue
        parts[fname] = part
    if changed or len(parts) != len(old):
        save_index_parts(circuit_path, parts)

    sessions = {}
    for fname, part in parts.items():
        for uid, p in part["sessions"].items():
            s = sessions.setdefault(uid, {"uid": uid, "frames": 0, "first_ts": None, "last_ts": None,
                                          "laps": set(), "files": {}, "type": 0})
            s["frames"] += len(p["lines"])
            s["files"][fname] = p["lines"]
            s["laps"].update(p["laps"])
            if p["type"] is not None:
                s["type"] = p["type"]
            for key, pick in (("first_ts", min), ("last_ts", max)):
                if p[key] is not None:
                    s[key] = p[key] if s[key] is None else pick(s[key], p[key])
    for s in sessions.values():
        s["name"] = session_name(s["type"])
        s["group"] = session_group(s["type"])
        s["laps"] = sorted(s["laps"])
    return sessions


def list_sessions(circuit_path, min_frames=60):
    """Sessions worth replaying, oldest first, numbered per type (Race #1, Race #2 …)."""
    idx = build_session_index(circuit_path)
    rows = [s for s in idx.values() if s["frames"] >= min_frames]
    rows.sort(key=lambda s: s.get("first_ts") or 0)
    counts, out = {}, []
    for s in rows:
        counts[s["name"]] = counts.get(s["name"], 0) + 1
        out.append({
            "uid": s["uid"], "type": s["type"], "name": s["name"], "group": s["group"],
            "ordinal": counts[s["name"]], "frames": s["frames"], "laps": s["laps"],
            "first_ts": s.get("first_ts"),
        })
    totals = {}
    for r in out:
        totals[r["name"]] = totals.get(r["name"], 0) + 1
    for r in out:
        r["label"] = r["name"] if totals[r["name"]] == 1 else f"{r['name']} #{r['ordinal']}"
    return out


def session_frame_refs(circuit_path, uid, lap=None):
    """[(fpath, line_idx), …] for one session in recording order. With lap, only that lap's frames
    are kept (decided per frame while streaming, so this returns the whole session here)."""
    idx = build_session_index(circuit_path)
    s = idx.get(str(uid))
    if not s:
        return []
    refs = []
    for fname, lines in s["files"].items():
        fpath = os.path.join(circuit_path, fname)
        refs.extend((fpath, li) for li in lines)
    return refs
