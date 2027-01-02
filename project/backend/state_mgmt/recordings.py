"""
Recording retention.

While a live dashboard is open, main.on_udp_packet_received appends a full snapshot of every game packet to
backend/data/circuit_<track>/lap<N>.jsonl five times a second, roughly 200 MB per session. The app only needs
a session's recording while that session is being shown, so unless `keep` is on:

* when a new session starts recording, every other session is cut out of the lap files;
* when the app closes (or, after a crash, when it next starts) all lap files are deleted.

The per-session lap caches built from those recordings (_parsed_laps_cache_v3_<uid>.json) go with them.
Only recorder output is removed: lap*.jsonl files (never committed) and the caches of sessions found in them
or in the ledger. Demo caches that ship with the repo, the generic _parsed_laps_cache_v3.json and the session
index (_sessions_index_v1.json, which notices by itself when a lap file changed) are left alone.

keep = True (POST /api/recordings {"keep": true}) keeps recordings, for replays, up to limit_gb of disk
(POST /api/recordings {"limit_gb": 5}; one of LIMITS_GB). Over the limit the oldest sessions are removed, never the
one being recorded: checked when the app starts and closes, when a session starts recording and when the setting
changes. One session can also be removed by hand (DELETE /api/recordings/<circuit>/<uid>).

A race that starts recording removes every practice and qualifying recording at once, on every circuit, keep on
or off: they were the run-up to it. Races, time trials and sessions of an unknown type are not touched by this.

Nothing is removed while a replay plays (replay_begin / replay_end); the rules above then wait for its end.

The settings and the ledger of recorded sessions live in backend/data/_recordings.json.
"""
import json
import logging
import os
import re
import threading
import time
from contextlib import contextmanager

from .sessions import (frame_session_uid, packet_session_uid, build_session_index, list_sessions, session_group,
                       session_name, file_signature, load_index_parts, save_index_parts, part_without)

logger = logging.getLogger(__name__)

LEDGER = "_recordings.json"
LAP_FILE = re.compile(r"^lap\d+\.jsonl$")
# session UID of a recorded line, read from its lap-data packet header without parsing the ~150 KB line
LAP_UID = re.compile(rb'"packet_id_2": \{"m_header": \{[^}]*?"m_sessionUID": (\d+)')
ANY_UID = re.compile(rb'"m_sessionUID": (\d+)')
LINE_TS = re.compile(rb'^\{"timestamp": ([0-9.]+)')
# session UID and type of a recorded line's session packet (the fields before the type are plain numbers)
SESSION_TYPE = re.compile(rb'"packet_id_1": \{"m_header": \{[^}]*?"m_sessionUID": (\d+)[^}]*\}[^{}\[\]]*?'
                          rb'"m_sessionType": (\d+)')
RUN_UP_TYPES = range(1, 15)     # practice, qualifying and sprint shootout (sessions.SESSION_TYPE_NAMES)
CIRCUIT = re.compile(r"^circuit_[^/\\.]+$")
UID = re.compile(r"^\d{1,20}$")

LIMITS_GB = (2, 5, 10, 20)      # the choices of the setup page
DEFAULT_LIMIT_GB = 5            # about 25 sessions

RETRY_WAIT_S = 0.25             # a lap file somebody has open: try again after this
AGAIN_AFTER_S = 15.0            # a rule that could not finish: run it again after this ...
AGAIN_MAX = 40                  # ... so many times (not counting the time a replay plays)

write_lock = threading.Lock()   # the recorder appends under it; a cleanup swaps a lap file under it


class ReplayRunning(Exception):
    """Nothing can be removed now: a replay is playing."""


def _line_uid(line: bytes):
    m = LAP_UID.search(line)
    if m:
        return m.group(1).decode()
    try:   # lap-data packet missing from this frame: fall back to the other packets, like the replay does
        return frame_session_uid(json.loads(line).get("data", {}))
    except Exception:
        return None


def _copy_without(path, tmp, uids, size):
    """Copy the first size bytes of a lap file without the lines of some sessions. Returns the numbers of the lines
    left out. A line no session can be read from stays."""
    left_out = []
    with open(path, "rb") as src, open(tmp, "wb") as dst:
        number = 0
        while src.tell() < size:
            line = src.readline()
            if not line:
                break
            if _line_uid(line) in uids:
                left_out.append(number)
            else:
                dst.write(line)
            number += 1
    return left_out


def _retry(fn, *args, tries=6):
    """os.remove / os.replace fail on Windows while another handle has the file open (a replay or a
    preload reading it): retry for a moment, then give up and leave it for the next cleanup."""
    for i in range(tries):
        try:
            return fn(*args)
        except FileNotFoundError:
            return None
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(RETRY_WAIT_S)


class Recordings:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.path = os.path.join(data_dir, LEDGER)
        self.keep = False
        self.limit_gb = DEFAULT_LIMIT_GB
        self.sessions = {}          # uid -> [circuit folder, ...] for sessions this app recorded
        self.current_uid = None     # the session recorded last: the rules leave it alone
        self.is_live = lambda: True     # whether frames are recorded now (main.py: a live dashboard is open)
        self._typed_uid = None      # session whose type has been read (once per session)
        self._replays = 0           # replays playing now
        self._replays_lock = threading.Lock()
        self._purge_lock = threading.Lock()
        self._load()

    # ---------------------------------------------------------------- settings / ledger
    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                d = json.load(f)
            self.keep = bool(d.get("keep", False))
            if d.get("limit_gb") in LIMITS_GB:
                self.limit_gb = d["limit_gb"]
            self.sessions = {str(k): list(v) for k, v in (d.get("sessions") or {}).items()}
        except FileNotFoundError:
            pass
        except Exception as e:
            logger.warning(f"Could not read {self.path}: {e}")

    def _save(self):
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump({"keep": self.keep, "limit_gb": self.limit_gb, "sessions": self.sessions}, f, indent=2)
        except Exception as e:
            logger.warning(f"Could not write {self.path}: {e}")

    def set_keep(self, keep: bool):
        self.keep = bool(keep)
        self._save()
        return self.status()

    def recording(self):
        """UID of the session being recorded at this moment, or None."""
        return self.current_uid if self.is_live() else None

    def set_limit(self, gb):
        if gb not in LIMITS_GB:
            raise ValueError(f"limit_gb must be one of {LIMITS_GB}")
        self.limit_gb = gb
        self._save()
        return self.status()

    def limit_bytes(self):
        return self.limit_gb * 1024 ** 3

    # ---------------------------------------------------------------- recorder side
    def note_frame(self, circuit_folder, data):
        """Called for every recorded frame (cheap). A new session UID means the previous session ended:
        unless keep is on, the other sessions are cut out of the lap files in the background."""
        uid = frame_session_uid(data)
        if not uid:
            return
        folders = self.sessions.get(uid)
        if uid != self.current_uid:
            prev, self.current_uid = self.current_uid, uid
            self.sessions.setdefault(uid, [])
            if circuit_folder not in self.sessions[uid]:
                self.sessions[uid].append(circuit_folder)
            self._save()
            if prev is not None and not self.keep:
                logger.info(f"New session {uid} is recording: removing the recordings of earlier sessions")
                self.purge_in_background(keep_uid=uid)
            elif self.keep:
                self.enforce_limit_in_background()
        elif folders is not None and circuit_folder not in folders:
            folders.append(circuit_folder)
            self._save()
        if uid != self._typed_uid:
            p1 = data.get("packet_id_1") or {}
            if packet_session_uid(p1) == uid:       # the session packet of this session has arrived
                self._typed_uid = uid
                if session_group(p1.get("m_sessionType")) == "race":
                    logger.info(f"Race {uid} is recording: removing practice and qualifying recordings")
                    self.purge_run_up_in_background()

    def append(self, path, line):
        with write_lock:
            with open(path, "a", encoding="utf-8") as f:
                f.write(line)

    # ---------------------------------------------------------------- cleanup
    def _circuits(self):
        if not os.path.isdir(self.data_dir):
            return []
        return [os.path.join(self.data_dir, d) for d in sorted(os.listdir(self.data_dir))
                if d.startswith("circuit_") and os.path.isdir(os.path.join(self.data_dir, d))]

    @staticmethod
    def _lap_files(folder):
        return [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if LAP_FILE.match(f)]

    @staticmethod
    def _uids_in(path):
        uids, tail = set(), b""
        with open(path, "rb") as f:
            while True:
                chunk = f.read(16 << 20)
                if not chunk:
                    break
                buf = tail + chunk
                uids.update(m.decode() for m in ANY_UID.findall(buf))
                tail = buf[-64:]
        return uids

    def _filter_file(self, path, keep_uid):
        """Keep only keep_uid's lines in one lap file. Lines appended while it runs (the session now
        recording) are copied over under write_lock just before the swap. Returns the removed UIDs."""
        removed = set()
        tmp = path + ".tmp"
        size0 = os.path.getsize(path)
        kept = 0
        with open(path, "rb") as src, open(tmp, "wb") as dst:
            while src.tell() < size0:
                line = src.readline()
                if not line:
                    break
                uid = _line_uid(line)
                if uid == keep_uid:
                    dst.write(line)
                    kept += 1
                elif uid:
                    removed.add(uid)
        if not removed:
            os.remove(tmp)
            return removed
        with write_lock:
            with open(path, "rb") as src:
                src.seek(size0)
                tail_bytes = src.read()
            if tail_bytes:
                with open(tmp, "ab") as dst:
                    dst.write(tail_bytes)
            try:
                if kept == 0 and not tail_bytes:
                    _retry(os.remove, path)
                    os.remove(tmp)
                else:
                    _retry(os.replace, tmp, path)
            except PermissionError:
                logger.warning(f"{path} is in use; its old sessions are removed next time")
                if os.path.exists(tmp):
                    os.remove(tmp)
                return set()
        return removed

    def purge(self, keep_uid=None):
        """Remove every recorded session except keep_uid (None: all of them). Returns MB freed."""
        if self.keep:
            return 0.0
        with self._purge_lock:
            if keep_uid is not None and self._replays:
                return 0.0          # they go with the next session, or when the app closes
            freed = 0.0
            removed_all = set()
            for folder in self._circuits():
                files = self._lap_files(folder)
                if not files:
                    continue
                before = sum(os.path.getsize(f) for f in files)
                removed = set()
                for path in files:
                    try:
                        if keep_uid is None:
                            removed |= self._uids_in(path)
                            with write_lock:
                                _retry(os.remove, path)
                        else:
                            removed |= self._filter_file(path, keep_uid)
                    except PermissionError:
                        logger.warning(f"{path} is in use; it is removed next time")
                    except Exception as e:
                        logger.warning(f"Could not clean {path}: {e}")
                name = os.path.basename(folder)
                removed |= {u for u, fs in self.sessions.items() if name in fs}
                removed.discard(keep_uid)
                for uid in removed:
                    cache = os.path.join(folder, f"_parsed_laps_cache_v3_{uid}.json")
                    try:
                        _retry(os.remove, cache)
                    except Exception:
                        pass
                after = sum(os.path.getsize(f) for f in self._lap_files(folder))
                freed += (before - after) / 1048576
                removed_all |= removed
            for uid in removed_all:
                self.sessions.pop(uid, None)
            if keep_uid is None:
                self.current_uid = None
            self._save()
            if freed > 0.05:
                logger.info(f"Removed recordings of {len(removed_all)} session(s), {freed:.1f} MB freed")
            return round(freed, 1)

    def purge_in_background(self, keep_uid=None):
        if self.keep:
            return None
        t = threading.Thread(target=self.purge, kwargs={"keep_uid": keep_uid}, name="recordings-purge", daemon=True)
        t.start()
        return t

    # ---------------------------------------------------------------- replays
    # A replay finds its frames by line number, so nothing may be cut out of the lap files while one plays. A
    # replay that starts waits for a cut that is under way; a rule that finds one playing tries again later.
    def replay_begin(self):
        with self._purge_lock, self._replays_lock:
            self._replays += 1

    def replay_end(self):
        with self._replays_lock:
            self._replays -= 1

    @contextmanager
    def replaying(self):
        self.replay_begin()
        try:
            yield
        finally:
            self.replay_end()

    # ---------------------------------------------------------------- one session / the size limit
    def _folder(self, circuit):
        """The folder of a circuit name from a request, only when it is one of ours."""
        if not isinstance(circuit, str) or not CIRCUIT.match(circuit):
            raise LookupError(f"no such circuit: {circuit!r}")
        folder = os.path.join(self.data_dir, circuit)
        if not os.path.isdir(folder):
            raise LookupError(f"no such circuit: {circuit!r}")
        return folder

    def _bytes(self, folder):
        return sum(os.path.getsize(f) for f in self._lap_files(folder))

    def _cut(self, folder, uids):
        """Take sessions (a set of UIDs) out of a circuit's lap files, with their lap caches. All of it or nothing:
        PermissionError when somebody has one of the files open, OSError when the disk is full. Returns the bytes
        freed. Call under _purge_lock."""
        if self._replays:
            raise ReplayRunning()
        before = self._bytes(folder)
        parts = load_index_parts(folder)
        plan = []           # [path, its copy without the sessions or None when nothing else is in it, size, signature, lines]
        try:
            for path in self._lap_files(folder):
                size, sig = os.path.getsize(path), file_signature(path)
                here = set(self._scan(path))
                if not here & uids:
                    continue
                step = [path, None, size, sig, []]
                plan.append(step)
                if here - uids - {None}:
                    step[1] = path + ".tmp"
                    step[4] = _copy_without(path, step[1], uids, size)
            for step in plan:       # Windows refuses this while a reader has the file open: found out before any change
                _retry(os.rename, step[0], step[0])
            with write_lock:
                for path, tmp, size, sig, lines in plan:
                    with open(path, "rb") as src:       # recorded since the copy was made
                        src.seek(size)
                        tail = src.read()
                    if tail:
                        with open(path + ".tmp", "ab" if tmp else "wb") as dst:
                            dst.write(tail)
                        tmp = path + ".tmp"
                    part = parts.pop(os.path.basename(path), None)
                    if tmp is None:
                        _retry(os.remove, path, tries=2)
                        continue
                    _retry(os.replace, tmp, path, tries=2)
                    if part and part.get("sig") == sig and not tail:
                        parts[os.path.basename(path)] = part_without(part, uids, lines, file_signature(path))
        finally:
            for path, *_ in plan:
                try:
                    os.remove(path + ".tmp")
                except OSError:
                    pass
        save_index_parts(folder, parts)
        name = os.path.basename(folder)
        for uid in uids:
            try:
                _retry(os.remove, os.path.join(folder, f"_parsed_laps_cache_v3_{uid}.json"))
            except OSError:
                pass
            folders = [f for f in self.sessions.get(uid, []) if f != name]
            if folders:
                self.sessions[uid] = folders
            else:
                self.sessions.pop(uid, None)
        self._save()
        return before - self._bytes(folder)

    def _cut_all(self, victims):
        """_cut for [(folder, uid), ...], each circuit's files rewritten once. Returns (bytes freed, all done)."""
        by_folder, freed, done = {}, 0, True
        for folder, uid in victims:
            by_folder.setdefault(folder, set()).add(uid)
        for folder, uids in by_folder.items():
            try:
                freed += self._cut(folder, uids)
            except ReplayRunning:
                return freed, False
            except OSError as e:
                logger.warning(f"Could not remove {len(uids)} session(s) in {folder} now: {e}")
                done = False
        return freed, done

    def delete_session(self, circuit, uid):
        """Remove one recorded session (the setup page's list). LookupError: no such circuit or session;
        ValueError: it is being recorded; ReplayRunning; PermissionError: somebody has a lap file open."""
        folder = self._folder(circuit)
        uid = str(uid)
        if not UID.match(uid):
            raise LookupError(f"no such session: {uid!r}")
        if uid == self.recording():
            raise ValueError("this session is being recorded")
        with self._purge_lock:
            if self._replays:
                raise ReplayRunning()
            if not any(uid in self._uids_in(p) for p in self._lap_files(folder)):
                raise LookupError(f"no such session: {uid!r}")
            freed = self._cut(folder, {uid})
            # its first frames, when they landed in the folder of the track before
            freed += self._cut_all([(f, uid) for f in self._circuits() if f != folder
                                    and any(uid in self._uids_in(p) for p in self._lap_files(f))])[0]
            if uid == self.current_uid:     # driven on later, it starts a recording of its own
                self.current_uid = self._typed_uid = None
        logger.info(f"Removed the recording of session {uid} in {circuit}, {freed / 1048576:.1f} MB freed")
        return self.status()

    @staticmethod
    def _scan(path):
        """{uid: [bytes, first timestamp, session type or None]} of one lap file, without parsing its lines.
        Lines no session can be read from are under None."""
        found = {}
        with open(path, "rb") as f:
            for line in f:
                uid = _line_uid(line)
                row = found.setdefault(uid, [0, None, None])
                row[0] += len(line)
                if row[1] is None:
                    m = LINE_TS.match(line)
                    row[1] = float(m.group(1)) if m else 0.0
                if uid and row[2] is None:
                    m = SESSION_TYPE.search(line)
                    if m and m.group(1).decode() == uid:      # not the previous session's packet, still in the frame
                        row[2] = int(m.group(2))
        return found

    def _scan_all(self):
        """{(folder, uid): [bytes, first timestamp, session type or None]} of everything recorded. The type is that
        of the session in any folder: its first frames can land in the folder of the track before, without it."""
        rows, kinds = {}, {}
        for folder in self._circuits():
            for path in self._lap_files(folder):
                try:
                    found = self._scan(path)
                except OSError:
                    continue
                for uid, (size, ts, kind) in found.items():
                    if not uid:
                        continue
                    row = rows.setdefault((folder, uid), [0, ts, None])
                    row[0] += size
                    row[1] = min(row[1], ts)
                    if kind is not None:
                        kinds[uid] = kind
        for (_folder, uid), row in rows.items():
            row[2] = kinds.get(uid)
        return rows

    def _run_up(self):
        with self._purge_lock:
            if self._replays:
                return 0, False
            victims = [key for key, (_size, _ts, kind) in self._scan_all().items()
                       if kind in RUN_UP_TYPES and key[1] != self.current_uid]
            freed, done = self._cut_all(victims)
        if freed:
            logger.info(f"Removed practice and qualifying recordings, {freed / 1048576:.1f} MB freed")
        return freed, done

    def purge_run_up(self):
        """Remove every practice and qualifying recording (a race has started). Returns MB freed."""
        return round(self._run_up()[0] / 1048576, 3)

    def _limit(self):
        if not self.keep:
            return 0, True
        limit = self.limit_bytes()
        with self._purge_lock:
            if self._replays:
                return 0, False
            left = sum(self._bytes(folder) for folder in self._circuits())
            if left <= limit:
                return 0, True
            victims = []
            for key, (size, _ts, _kind) in sorted(self._scan_all().items(), key=lambda kv: kv[1][1]):
                if left <= limit:
                    break
                if key[1] != self.current_uid:
                    victims.append(key)
                    left -= size
            freed, done = self._cut_all(victims)
        if freed:
            logger.info(f"Recordings over {self.limit_gb} GB: removed the oldest, {freed / 1048576:.1f} MB freed")
        return freed, done

    def enforce_limit(self):
        """With keep on: remove the oldest sessions until the recordings fit limit_bytes(). The session being
        recorded stays. Returns MB freed."""
        return round(self._limit()[0] / 1048576, 3)

    def _until_done(self, name, job):
        """Run a rule in the background, again and again while a replay or a reader keeps it from finishing."""
        if any(t.name == name for t in threading.enumerate()):
            return

        def run():
            tries = 0
            while tries < AGAIN_MAX:
                try:
                    if job()[1]:
                        return
                except Exception as e:
                    logger.warning(f"{name}: {e}")
                tries += not self._replays          # a replay may take as long as it likes
                time.sleep(AGAIN_AFTER_S)
        threading.Thread(target=run, name=name, daemon=True).start()

    def purge_run_up_in_background(self):
        self._until_done("recordings-run-up", self._run_up)

    def enforce_limit_in_background(self):
        if self.keep:
            self._until_done("recordings-limit", self._limit)

    def list_sessions(self):
        """Every recorded session, newest first: [{circuit, name, uid, label, laps, mb, first_ts, recording}].
        mb is the session's share of its lap files by line count (the files mix sessions). One row per session: its
        first frames can land in the folder of the track before, and count with the rest."""
        out, kinds = [], {}
        for folder in self._circuits():
            sizes = {os.path.basename(f): os.path.getsize(f) for f in self._lap_files(folder)}
            if not sizes:
                continue
            try:
                index = build_session_index(folder)
                labels = {r["uid"]: r["label"] for r in list_sessions(folder)}
            except Exception as e:
                logger.warning(f"Session index failed for {folder}: {e}")
                continue
            lines_in = {}
            for s in index.values():
                for fname, lines in s["files"].items():
                    lines_in[fname] = lines_in.get(fname, 0) + len(lines)
            circuit = os.path.basename(folder)
            for uid, s in index.items():
                if s["type"]:
                    kinds[uid] = s["type"]
                size = sum(sizes.get(fname, 0) * len(lines) / lines_in[fname] for fname, lines in s["files"].items())
                out.append({"circuit": circuit, "name": circuit[len("circuit_"):], "uid": uid,
                            "label": (labels.get(uid) or s["name"]) if s["type"] else None, "laps": len(s["laps"]),
                            "mb": round(size / 1048576, 1), "first_ts": s.get("first_ts"),
                            "recording": uid == self.recording()})
        rows = {}
        for r in sorted(out, key=lambda r: r["mb"], reverse=True):
            row = rows.setdefault(r["uid"], r)
            if row is not r:
                row["mb"] = round(row["mb"] + r["mb"], 1)
        out = list(rows.values())
        for r in out:
            r["label"] = r["label"] or session_name(kinds.get(r["uid"], 0))
        out.sort(key=lambda r: r["first_ts"] or 0, reverse=True)
        return out

    def status(self):
        circuits = {}
        for folder in self._circuits():
            mb = sum(os.path.getsize(f) for f in self._lap_files(folder)) / 1048576
            if mb > 0:
                circuits[os.path.basename(folder)] = round(mb, 1)
        return {"keep": self.keep, "limit_gb": self.limit_gb, "limits_gb": list(LIMITS_GB),
                "recording_session": self.recording(),
                "total_mb": round(sum(circuits.values()), 1), "circuits": circuits}
