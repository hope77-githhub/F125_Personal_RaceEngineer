"""The app's window (app_window.py): the page in the user's own browser, without tabs where the browser can do that."""
import os
import sys
import types

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_window  # noqa: E402

URL = "http://localhost:8080/?start=live"


@pytest.fixture
def windows(monkeypatch):
    """A Windows registry with the given default browser; yields browser(progid, command)."""
    values = {}

    def read(root, path, name=""):
        if (root, path, name) not in values:
            raise FileNotFoundError(path)
        return values[(root, path, name)]
    monkeypatch.setattr(app_window, "IS_WIN", True)
    monkeypatch.setattr(app_window, "_registry", read)

    def browser(progid, command):
        values[("HKCU", app_window.USER_CHOICE, "ProgId")] = progid
        values[("HKCR", progid + r"\shell\open\command", "")] = command
    return browser


@pytest.mark.parametrize("command, expected", [
    (r'"C:\Program Files\Google\Chrome\Application\chrome.exe" --single-argument %1', "chrome.exe"),
    (r'"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --single-argument %1', "msedge.exe"),
    (r'"C:\Program Files\Naver\Naver Whale\Application\whale.exe" -- "%1"', "whale.exe"),
])
def test_a_chromium_browser_shows_the_page_as_a_window(windows, command, expected):
    windows("Some", command)
    program, argument = app_window.window_command(URL)
    assert program.endswith(expected) and program.startswith("C:\\Program Files") and argument == "--app=" + URL


def test_another_browser_opens_a_tab(windows, monkeypatch):
    windows("FirefoxURL", r'"C:\Program Files\Mozilla Firefox\firefox.exe" -osint -url "%1"')
    opened = []
    monkeypatch.setattr("webbrowser.open", lambda url: opened.append(url) or True)
    assert app_window.window_command(URL) is None
    assert app_window.open_page(URL) and opened == [URL]


def test_an_unknown_or_broken_registry_opens_a_tab(windows, monkeypatch):
    opened = []
    monkeypatch.setattr("webbrowser.open", lambda url: opened.append(url) or True)
    assert app_window.open_page(URL) and opened == [URL]
    windows("Gone", r'"C:\no\chrome.exe" %1')                 # the program is not there: Popen fails
    monkeypatch.setattr(app_window.subprocess, "Popen", lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError()))
    assert app_window.open_page(URL) and opened == [URL, URL]


def test_no_browser_at_all_tells_the_address(monkeypatch):
    told = []
    monkeypatch.setattr(app_window, "window_command", lambda url: None)
    monkeypatch.setattr("webbrowser.open", lambda url: False)
    monkeypatch.setattr(app_window, "tell", lambda ko, en: told.append((ko, en)))
    assert not app_window.open_page(URL)
    assert all("http://localhost:8080" in text for text in told[0])
