"""
Which radio call goes out now.

Every tick the director shows the new snapshot to all situation detectors (situations/). Their calls wait in a
short queue; `take()` hands out the most important one that is still worth saying:

* a call at URGENT or above goes out at once, the rest wait for the pause the caller enforces between lines;
* routine calls wait for a straight (flat out, wheel straight): an engineer does not talk into a braking zone.
  After STRAIGHT_WAIT_S they go anyway;
* a call that has waited longer than its situation's `ttl` is dropped: old news is not said;
* a newer call of the same situation replaces the one still waiting;
* variant groups (`pos_gain` -> pos_gain_v1 / _v2 / _v3) rotate, so a sentence is not repeated back to back.
"""
import logging

from . import lines, situations
from .calls import URGENT, Call

logger = logging.getLogger(__name__)

STRAIGHT_WAIT_S = 4.0
# How long a line is on air. Measured on the baked lines at the dashboard's playback speed: 3.9 words a second on
# the median line, 2.95 on the slowest tenth; the estimate takes the slow end, so the next call is not sent while
# a line is still playing (the dashboard also queues a non-urgent call that arrives during a line).
WORDS_PER_SECOND = 2.9
CHIME_S = 1.8                 # team-radio chime in front of every line, plus loading the audio


def speech_seconds(text):
    """About how long a line takes on the radio, chime included."""
    return CHIME_S + len((text or "").split()) / WORDS_PER_SECOND


class RadioDirector:
    def __init__(self):
        self.reset()

    def reset(self):
        """A new session: forget everything."""
        self.prev = None        # the snapshot of the tick before
        self.mem = {}           # the detectors' memory, one dict per topic
        self.queue = []
        self._rotation = {}

    # ------------------------------------------------------------------ detectors -> queue
    def observe(self, snap):
        """Show the detectors a new snapshot. Calls they make join the queue."""
        prev, self.prev = self.prev, snap
        if prev is None or prev.session_type != snap.session_type:
            self.queue = []
            return                      # the first tick only sets the baseline
        if snap.finished and not prev.finished:
            self.queue = []             # the race is over: what was still waiting is about a race that no longer runs
        self._now = snap.t
        for mod in situations.MODULES:
            try:
                mod.detect(snap, prev, self.mem, self.say)
            except Exception:           # one broken detector must not silence the radio
                logger.exception("radio situation detector %s failed", mod.TOPIC)

    def say(self, situation_id, *keys, details=None):
        """Queue a call. Keys may be variant groups; unknown lines are left out."""
        sit = situations.SITUATIONS[situation_id]
        resolved = []
        for key in keys:
            if not key:
                continue
            group = lines.variants(key)
            if len(group) > 1:
                n = self._rotation.get(key, 0)
                self._rotation[key] = n + 1
                key = group[n % len(group)]
            if lines.exists(key):
                resolved.append(key)
            else:
                logger.warning("radio line '%s' (situation %s) is not in the catalogue", key, situation_id)
        if not resolved:
            return None
        call = Call(sit, resolved, born=getattr(self, "_now", 0.0), details=details)
        self.queue = [c for c in self.queue if c.situation.id != situation_id] + [call]
        return call

    # ------------------------------------------------------------------ queue -> radio
    def take(self, now, min_priority=0):
        """The call to send now, or None. Removes it from the queue."""
        self.queue = [c for c in self.queue if now - c.born <= c.ttl]
        ready = [c for c in self.queue if c.priority >= min_priority]
        if not ready:
            return None
        call = max(ready, key=lambda c: (c.priority, -c.born))
        if call.priority < URGENT and self.prev is not None and not self.prev.on_straight \
                and now - call.born < STRAIGHT_WAIT_S:
            return None
        self.queue.remove(call)
        return call

    def sample(self, situation_id):
        """An example call of a situation (QA page, documentation)."""
        sit = situations.SITUATIONS[situation_id]
        return Call(sit, [lines.variants(k)[0] for k in sit.sample])
