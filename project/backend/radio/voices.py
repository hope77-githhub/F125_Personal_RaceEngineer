"""
Voice packs: one folder of baked files per engineer voice.

A pack holds the same files for every line in radio/lines (`<folder>/<key>.mp3`), so a new voice is a new
folder, not new code. The first pack ("gp", the Red Bull engineer) lives directly in backend/data/voice; any
further pack goes in backend/data/voice/packs/<id>/ and falls back to the first pack for lines it does not
have yet.
"""
import os

from . import lines

DEFAULT = "gp"
VOICES = {
    "gp": {"name": "Red Bull engineer", "dir": ""},      # backend/data/voice/
    # "new_id": {"name": "...", "dir": "packs/new_id"},  # backend/data/voice/packs/new_id/
}


def _voice_root():
    try:
        import app_paths
        return os.path.join(app_paths.DATA_DIR, "voice")
    except ImportError:
        return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "voice")


def pack_dir(voice=DEFAULT):
    """Folder on disk of a voice pack."""
    sub = VOICES.get(voice, VOICES[DEFAULT])["dir"]
    return os.path.join(_voice_root(), *sub.split("/")) if sub else _voice_root()


def line_url(key, voice=DEFAULT):
    """URL of a line in the first pack that has it (the asked voice, then the default), served under /voice.
    The default pack's URL is returned even when the file is missing, so callers can test for it."""
    if not lines.exists(key):
        return f"/voice/clips/{key}.mp3"
    rel = lines.rel_path(key)
    for v in dict.fromkeys((voice, DEFAULT)):
        sub = VOICES.get(v, VOICES[DEFAULT])["dir"]
        if v == DEFAULT or os.path.exists(os.path.join(pack_dir(v), *rel.split("/"))):
            return "/voice/" + (f"{sub}/" if sub else "") + rel
    return "/voice/" + rel


def is_baked(key, voice=DEFAULT):
    url = line_url(key, voice)
    return os.path.exists(os.path.join(_voice_root(), *url[len("/voice/"):].split("/")))


def missing(voice=DEFAULT):
    """Lines of the catalogue the voice pack has no file for."""
    root = pack_dir(voice)
    return sorted(k for k in lines.TEXT if not os.path.exists(os.path.join(root, *lines.rel_path(k).split("/"))))
