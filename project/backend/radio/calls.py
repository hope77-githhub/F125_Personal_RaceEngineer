"""What a situation detector hands to the director: a Call (a few lines said back to back) for a Situation."""
from typing import NamedTuple

# Priority bands. A call at URGENT or above cuts into the line being spoken; the rest wait for a pause.
CRITICAL = 100     # red flag, safety car, box this lap
URGENT = 85        # yellow / blue flag, penalty, pit lane, rain now
IMPORTANT = 70     # places won and lost, the start, the finish, rain coming
NORMAL = 50        # gaps, laps to go, fuel, battery
COLOUR = 30        # encouragement and other nice-to-hear lines


class Situation(NamedTuple):
    id: str
    title: str            # short English name, shown as the title of the radio event
    ko: str               # Korean name (documentation, QA page)
    when: str             # Korean: when the call is made (documentation)
    priority: int
    sample: tuple         # an example call (line keys), for the documentation and the QA page
    ttl: float = 8.0      # seconds the call stays worth saying while it waits its turn
    badge: str = "RADIO"
    sessions: tuple = ("race",)


class Call:
    """Line keys to say back to back, for one situation."""
    __slots__ = ("situation", "keys", "priority", "ttl", "born", "details")

    def __init__(self, situation, keys, born=0.0, details=None):
        self.situation = situation
        self.keys = list(keys)
        self.priority = situation.priority
        self.ttl = situation.ttl
        self.born = born
        self.details = list(details or [])

    def __repr__(self):
        return f"Call({self.situation.id}: {' + '.join(self.keys)})"
