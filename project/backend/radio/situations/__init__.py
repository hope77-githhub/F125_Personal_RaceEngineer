"""
When the engineer speaks.

One module per topic, matching radio/lines. Each module has
    TOPIC        its name
    SITUATIONS   the calls it can make (calls.Situation: priority, how long a call stays fresh, when it is made)
    detect(s, p, mem, say)
                 s: the snapshot now, p: the snapshot of the tick before, mem: a dict that lives for the session,
                 say(situation id, *line keys): queue a call with the director

A detector reads snapshots only (radio/snapshot.py), never the game packets, so it can be tested with two
hand-made snapshots.
"""
from . import car, finish, flags, gaps, pace, penalties, pit, position, progress, qualifying, rivals, start, weather

# In the order a race is told: start, fighting, stops, incidents, the car, the weather, the end.
MODULES = [start, position, gaps, rivals, pit, pace, flags, penalties, car, weather, progress, finish, qualifying]
SITUATIONS = {}
for _mod in MODULES:
    for _sit in _mod.SITUATIONS:
        if _sit.id in SITUATIONS:
            raise ValueError(f"radio situation '{_sit.id}' is defined twice")
        SITUATIONS[_sit.id] = _sit
TOPIC_OF = {sit.id: mod.TOPIC for mod in MODULES for sit in mod.SITUATIONS}
