"""The first fixed radio clips (voice/clips), listed in backend/data/voice/manifest.json. The dashboard's voice
test console plays them by id; the live radio uses the radio check and the tyre degradation and pace clips."""
import json
import os

FOLDER = "clips"
TITLE = "고정 무전 클립"


def _load():
    try:
        import app_paths
        data_dir = app_paths.DATA_DIR
    except ImportError:
        data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data")
    try:
        with open(os.path.join(data_dir, "voice", "manifest.json"), encoding="utf-8") as f:
            return {c["id"]: (c["text"], c.get("text_ko", "")) for c in json.load(f).get("clips", [])}
    except (OSError, ValueError, KeyError):
        return {}


LINES = _load()
