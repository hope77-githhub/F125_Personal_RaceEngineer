"""The app's icon on the taskbar (taskbar.py): which windows get it, that it stays, and that nothing stops without it.
The Windows calls themselves are behind taskbar.Windows; here a made-up desktop takes their place."""
import logging
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402
import app_window  # noqa: E402
import taskbar  # noqa: E402

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


class Desktop:
    """Windows by number: [title, class, program, icon]. Every wait() runs the next step of the test."""

    def __init__(self, *steps):
        self.open, self.pins, self.waits, self.steps, self.broken, self.no_pin = {}, {}, [], list(steps), (), False

    def add(self, number, title=app_window.TITLE, kind="Chrome_WidgetWin_1", program=CHROME, icon="browser"):
        self.open[number] = [title, kind, program, icon]

    def windows(self):
        return list(self.open)

    def title(self, number):
        return self.open[number][0]

    def kind(self, number):
        return self.open[number][1]

    def program(self, number):
        return self.open[number][2]

    def app_icon(self, number):
        return "app"

    def has_icon(self, number, icon):
        return self.open[number][3] == icon

    def set_icon(self, number, icon):
        if number in self.broken:
            raise OSError("access denied")
        self.open[number][3] = icon

    def set_pin(self, number, command, name, icon):
        if self.no_pin:
            raise OSError("no property store")
        self.pins[number] = (command, name, icon)

    def icon(self, number):
        return self.open[number][3]

    def wait(self, seconds):
        self.waits.append(seconds)
        if not self.steps:
            raise SystemExit
        self.steps.pop(0)()


def run(desktop):
    with pytest.raises(SystemExit):
        taskbar.watch(CHROME, desktop, desktop.wait)


def test_only_the_window_of_the_app_gets_the_icon():
    d = Desktop()
    d.add(1)
    d.add(2, title=app_window.TITLE + " - Chrome")                        # a tab in an ordinary window
    d.add(3, title="Mail")
    d.add(4, program=r"C:\F1RaceEngineer\overlay\electron.exe")           # another program on the same engine
    d.add(5, kind="Notepad")
    run(d)
    assert [d.icon(n) for n in range(1, 6)] == ["app"] + ["browser"] * 4


def test_the_icon_stays_when_the_browser_sets_its_own_again():
    d = Desktop(lambda: d.open[1].__setitem__(3, "browser"), lambda: None)
    d.add(1)
    run(d)
    assert d.icon(1) == "app"


def test_a_window_that_opens_later_gets_it_too():
    d = Desktop(lambda: d.add(7), lambda: None)
    run(d)
    assert d.icon(7) == "app"


def test_looks_often_at_first_and_rarely_later(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(taskbar.time, "monotonic", lambda: clock[0])
    d = Desktop(lambda: clock.__setitem__(0, 100.0), lambda: None)
    d.add(1)
    run(d)
    assert d.waits[0] < 0.5 and d.waits[-1] >= 2


def test_a_window_that_refuses_the_icon_does_not_keep_the_others_from_it(caplog):
    d = Desktop(*[lambda: None] * 5)
    d.add(1)
    d.add(2)
    d.broken = (1,)
    with caplog.at_level(logging.WARNING):
        run(d)
    assert d.icon(2) == "app" and len(caplog.records) == 1 and "access denied" in caplog.text


def test_a_browser_that_is_busy_gets_it_later(caplog):
    d = Desktop(lambda: setattr(d, "broken", ()), lambda: None)
    d.add(1)
    d.broken = (1,)
    with caplog.at_level(logging.WARNING):
        run(d)
    assert d.icon(1) == "app"


def test_a_window_closed_meanwhile_is_no_error(caplog):
    class Closing(Desktop):
        def set_icon(self, number, icon):
            del self.open[number]
            raise OSError("invalid window handle")
    d = Closing(lambda: None)
    d.add(1)
    with caplog.at_level(logging.WARNING):
        run(d)
    assert not caplog.records


def test_no_window_found_is_one_line_in_the_log(monkeypatch, caplog):
    clock = [0.0]
    monkeypatch.setattr(taskbar.time, "monotonic", lambda: clock[0])
    d = Desktop(*[lambda: clock.__setitem__(0, clock[0] + 20)] * 5)
    d.add(3, title="Private window title")
    with caplog.at_level(logging.WARNING):
        run(d)
    assert len(caplog.records) == 1 and "chrome.exe" in caplog.text and "Private" not in caplog.text


def test_without_the_windows_calls_the_app_goes_on(monkeypatch, caplog):
    def no_windows():
        raise AttributeError("function not found")
    monkeypatch.setattr(taskbar, "Windows", no_windows)
    with caplog.at_level(logging.WARNING):
        taskbar.keep_icon(CHROME).join(5)
    assert len(caplog.records) == 1 and "function not found" in caplog.text


def test_a_pin_starts_the_app_only_in_the_build(monkeypatch):
    d = Desktop()
    d.add(1)
    run(d)
    assert not d.pins
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", r"D:\games\F1 RaceEngineer\F1RaceEngineer.exe")
    run(d)
    command, name, icon = d.pins[1]
    assert command == '"D:\\games\\F1 RaceEngineer\\F1RaceEngineer.exe"' and name == app_window.TITLE
    assert icon == taskbar.ICON + ",0"


def test_the_icon_does_not_depend_on_the_pin(monkeypatch, caplog):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    d = Desktop(lambda: d.open[1].__setitem__(3, "browser"), lambda: None)
    d.add(1)
    d.no_pin = True
    with caplog.at_level(logging.WARNING):
        run(d)
    assert d.icon(1) == "app" and len(caplog.records) == 1 and "no property store" in caplog.text


def test_the_page_has_the_title_the_window_is_known_by():
    for page in ("index.html", "dist/index.html"):
        with open(os.path.join(app_paths.PROJECT_DIR, "frontend", page), encoding="utf-8") as f:
            assert re.search("<title>(.*)</title>", f.read()).group(1) == app_window.TITLE
    assert os.path.isfile(taskbar.ICON)


def test_open_page_starts_it_for_an_app_window_only(monkeypatch):
    started = []
    monkeypatch.setattr(taskbar, "keep_icon", started.append)
    monkeypatch.setattr(app_window.subprocess, "Popen", lambda command: None)
    monkeypatch.setattr("webbrowser.open", lambda url: True)
    monkeypatch.setattr(app_window, "window_command", lambda url: [CHROME, "--app=" + url])
    assert app_window.open_page("http://localhost:8080") and started == [CHROME]
    monkeypatch.setattr(app_window, "window_command", lambda url: None)
    assert app_window.open_page("http://localhost:8080") and started == [CHROME]
