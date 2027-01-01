"""Is a page of the app still open?

The built app has no window of its own: the page in the browser is the window, and closing it ends the app. Every page
(start screen, dashboard, QA) holds a connection for as long as it is open (/ws/page) and says goodbye when it is
closed (/api/page/closed, sent with sendBeacon). So

  * closed, with a goodbye      the app ends after RELOAD_S, unless a page is there again: a reload says goodbye too;
  * gone without a goodbye      the browser put the tab to sleep to save memory, or crashed, or never opened one. Not a
                                close: the app stays while the game is sending, and LOST_S longer.
"""
import collections
import time


class Presence:
    RELOAD_S = 6.0
    LOST_S = 1800.0

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._open = collections.Counter()      # page -> its connections
        self._goodbyes = set()
        self._last = None            # the page that left last
        self._alone_since = clock()  # no page is open since then, None while one is

    def came(self, page):
        self._open[page] += 1
        self._alone_since = None
        self._goodbyes.clear()

    def left(self, page):
        self._open[page] -= 1
        self._open += collections.Counter()      # drops the ones at 0
        self._last = page
        if not self._open and self._alone_since is None:
            self._alone_since = self._clock()

    def said_goodbye(self, page):
        self._goodbyes.add(page)

    def should_quit(self, game_live):
        if self._alone_since is None:
            return False
        if self._last in self._goodbyes:
            return self._clock() - self._alone_since >= self.RELOAD_S
        if game_live:
            self._alone_since = self._clock()
        return self._clock() - self._alone_since >= self.LOST_S
