"""
Everything the engineer can say.

One module per topic. Each module has
    FOLDER  the folder of its baked files under a voice pack (backend/data/voice/<FOLDER>/<key>.mp3)
    TITLE   the topic's name in the generated documentation (Korean)
    LINES   {key: (english, korean)}

The English text is what the voice says, so numbers are written as words (words.py) and every value has its own
line (`gap_behind_1_4`, `pos_now_4`). Keys ending in `_v1`, `_v2` ... are variants of one call: situations name
the group (`pos_gain`) and the director rotates through them, so the same sentence is not heard twice in a row.

Writing rules for new lines are in radio/README.md.
"""
import re

from . import (car, clips, debrief, finish, flags, gaps, pace, penalties, phrases, pit, position, progress, qa,
               qualifying, race, rivals, setup, start, weather)

# In the order of the generated documentation: the race from start to finish, then the other sessions.
MODULES = [start, position, phrases, gaps, rivals, pit, race, pace, flags, penalties, car, weather, progress, finish,
           qualifying, debrief, setup, qa, clips]
# Baked by other means than VOICE_FILES: the voice baker adds the clips from manifest.json and the first number
# phrases itself.
_SELF_LISTED = (clips, phrases)

FOLDER_OF = {}     # key -> folder
TEXT = {}          # key -> (english, korean)
for _mod in MODULES:
    for _key, _pair in _mod.LINES.items():
        if _key in TEXT:
            raise ValueError(f"radio line '{_key}' is defined twice ({FOLDER_OF[_key]} and {_mod.FOLDER})")
        TEXT[_key] = _pair
        FOLDER_OF[_key] = _mod.FOLDER

_VARIANT = re.compile(r"^(.+)_v(\d+)$")
VARIANTS = {}      # group -> [keys]
for _key in TEXT:
    _m = _VARIANT.match(_key)
    if _m:
        VARIANTS.setdefault(_m.group(1), []).append(_key)


def text(key):
    """(english, korean) of a line, or None."""
    return TEXT.get(key)


def exists(key):
    return key in TEXT


def rel_path(key):
    """Path of a line's file inside a voice pack, e.g. 'pit/pit_entry.mp3'."""
    return f"{FOLDER_OF[key]}/{key}.mp3"


def variants(group):
    """The keys of a variant group, or [group] when it is a single line."""
    return VARIANTS.get(group) or [group]


def join(keys):
    """Several lines said back to back -> (english, korean)."""
    pairs = [TEXT.get(k) or ("", "") for k in keys]
    return " ".join(p[0] for p in pairs if p[0]), " ".join(p[1] for p in pairs if p[1])


def voice_files(everything=False):
    """{file path inside a voice pack: english text}: what a voice has to record. The clips of manifest.json and
    the first number phrases are left out unless `everything` (the baker lists those itself)."""
    return {f"{m.FOLDER}/{k}.mp3": v[0] for m in MODULES if everything or m not in _SELF_LISTED
            for k, v in m.LINES.items()}
