"""When does closing the page end the app (presence.py)? A reload, a second tab and a tab the browser put to sleep are
not a closed window."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from presence import Presence  # noqa: E402


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


def start():
    clock = Clock()
    return Presence(clock), clock


def test_the_first_page_has_plenty_of_time_to_open():
    p, clock = start()
    clock.now += 600
    assert not p.should_quit(game_live=False)
    clock.now += p.LOST_S
    assert not p.should_quit(game_live=True)
    clock.now += p.LOST_S + 1
    assert p.should_quit(game_live=False)     # no browser opened: an app nobody can see does not run for ever


def test_closing_the_only_page_ends_the_app_after_a_moment():
    p, clock = start()
    p.came("a")
    clock.now += 600
    assert not p.should_quit(False)
    p.said_goodbye("a")
    p.left("a")
    clock.now += p.RELOAD_S - 1
    assert not p.should_quit(False)
    clock.now += 2
    assert p.should_quit(False)
    assert p.should_quit(True)                # also in the middle of a race: that is what closing means


def test_the_goodbye_may_come_after_the_connection_is_gone():
    p, clock = start()
    p.came("a")
    p.left("a")
    p.said_goodbye("a")
    clock.now += p.RELOAD_S + 1
    assert p.should_quit(False)


def test_a_reload_is_not_a_close():
    p, clock = start()
    p.came("a")
    p.said_goodbye("a")
    p.left("a")
    clock.now += 2
    p.came("b")                               # the same tab, loaded again
    clock.now += 600
    assert not p.should_quit(False)


def test_a_page_that_connects_again_is_still_open_when_its_old_connection_ends():
    p, clock = start()
    p.came("a")
    p.came("a")
    p.left("a")
    clock.now += 2 * p.LOST_S
    assert not p.should_quit(False)


def test_the_app_stays_while_another_tab_is_open():
    p, clock = start()
    p.came("a")
    p.came("b")
    p.said_goodbye("a")
    p.left("a")
    clock.now += 600
    assert not p.should_quit(False)
    p.said_goodbye("b")
    p.left("b")
    clock.now += p.RELOAD_S + 1
    assert p.should_quit(False)


def test_a_tab_the_browser_unloaded_is_not_a_close():
    """Chrome and Edge drop background tabs to save memory: the connection ends, no goodbye comes."""
    p, clock = start()
    p.came("a")
    p.left("a")
    clock.now += 600
    assert not p.should_quit(False)
    clock.now += 3 * 3600
    assert not p.should_quit(game_live=True)  # driving, with the page asleep: overlay and recording go on
    assert not p.should_quit(False)           # the game has only just stopped
    clock.now += p.LOST_S + 1
    assert p.should_quit(False)               # a crashed browser does not leave the app behind for good
