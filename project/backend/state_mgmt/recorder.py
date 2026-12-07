"""Writes the session recording on its own thread.

While a live dashboard is open the app records a snapshot of the game's packets five times a second
(backend/data/circuit_<track>/lap<N>.jsonl, one JSON line per snapshot) and keeps docs/debug_payload.json, the
snapshot the app starts from next time. Turning ~10 packets of ctypes structures into ~150 KB of JSON and
writing it took about 20 ms each time, on the app's event loop: the dashboard, the radio and the packets on
their way to the TV overlay all waited behind it.

The event loop now only hands over the packet objects (Recorder.submit). The worker thread
  * converts each packet once: a packet that was not replaced since the last snapshot (participants, setups,
    session) reuses its JSON text;
  * appends the line in exactly the format the readers expect (default JSON separators: the retention code
    finds a line's session by regex);
  * rewrites debug_payload.json every 10 s instead of 5 times a second, through a temp file, so a crash can
    never leave half a file behind.
If the disk cannot keep up, snapshots are dropped rather than queued without limit.
"""
import ctypes
import json
import logging
import os
import queue
import re
import threading
import time

logger = logging.getLogger(__name__)

SEED_EVERY_S = 10.0


def ctypes_to_dict(obj):
    if isinstance(obj, ctypes.Array):
        return [ctypes_to_dict(item) for item in obj]
    if hasattr(obj, '_fields_'):
        return {field: ctypes_to_dict(getattr(obj, field)) for field, _ in obj._fields_}
    if isinstance(obj, bytes):
        return obj.decode('utf-8', errors='ignore').rstrip('\x00')
    return obj


class Recorder:
    def __init__(self, recordings, data_dir, seed_path, track_names):
        self.recordings = recordings      # state_mgmt.recordings.Recordings (retention, the file lock)
        self.data_dir = data_dir
        self.seed_path = seed_path        # docs/debug_payload.json
        self.track_names = track_names    # track id -> name
        self.dropped = 0
        self._queue = queue.Queue(maxsize=8)
        self._thread = None
        self._cache = {}                  # packet key -> (packet object, its dict, its JSON text)
        self._seed_at = 0.0
        self._latest = None               # the last snapshot written, for the seed file

    # ---------------------------------------------------------------- event loop side
    def submit(self, timestamp, packets, track_id, lap):
        """packets: {"packet_id_N": parsed packet}. The packet objects are never modified after parsing, so
        the worker can read them while the app goes on."""
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._run, name="recorder", daemon=True)
            self._thread.start()
        try:
            self._queue.put_nowait((timestamp, packets, track_id, lap))
        except queue.Full:
            self.dropped += 1
            if self.dropped in (1, 50) or self.dropped % 500 == 0:
                logger.warning(f"Recorder is behind the game: {self.dropped} snapshot(s) not recorded")

    def close(self, timeout=3.0):
        """Write what is still queued and the seed file (app shutdown)."""
        if self._thread is not None and self._thread.is_alive():
            self._queue.put(None)
            self._thread.join(timeout)
        self._thread = None

    # ---------------------------------------------------------------- worker side
    def _run(self):
        while True:
            job = self._queue.get()
            if job is None:
                self._write_seed()
                return
            try:
                self.write(*job)
            except Exception as e:
                logger.error(f"Failed to record a snapshot: {e}")

    def _convert(self, packets):
        data, texts = {}, []
        for key, obj in packets.items():
            hit = self._cache.get(key)
            if hit is None or hit[0] is not obj:
                as_dict = ctypes_to_dict(obj)
                hit = self._cache[key] = (obj, as_dict, json.dumps(as_dict, ensure_ascii=False))
            data[key] = hit[1]
            texts.append(f'"{key}": {hit[2]}')
        return data, texts

    def folder_for(self, track_id):
        name = "unknown"
        if track_id != -1:
            name = re.sub(r'[^a-zA-Z0-9_\-]', '_', str(self.track_names.get(track_id, track_id)))
        return f"circuit_{name}"

    def write(self, timestamp, packets, track_id, lap):
        data, texts = self._convert(packets)
        folder = self.folder_for(track_id)
        log_dir = os.path.join(self.data_dir, folder)
        os.makedirs(log_dir, exist_ok=True)
        self.recordings.note_frame(folder, data)     # a new session clears the earlier ones
        line = '{"timestamp": %s, "data": {%s}}\n' % (json.dumps(timestamp), ", ".join(texts))
        self.recordings.append(os.path.join(log_dir, f"lap{lap}.jsonl"), line)
        self._latest = data
        if timestamp - self._seed_at >= SEED_EVERY_S:
            self._seed_at = timestamp
            self._write_seed()

    def _write_seed(self):
        if self._latest is None or not self.seed_path:
            return
        try:
            os.makedirs(os.path.dirname(self.seed_path), exist_ok=True)
            tmp = self.seed_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._latest, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.seed_path)
        except Exception as e:
            logger.warning(f"Could not write {self.seed_path}: {e}")
