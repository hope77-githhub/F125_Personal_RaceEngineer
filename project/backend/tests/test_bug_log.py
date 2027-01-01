"""The bug log a user sends when something goes wrong (bug_log.py): enough to find the fault, nothing private, and it
never grows without end."""
import logging
import os
import subprocess
import sys

import pytest

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
import bug_log  # noqa: E402


@pytest.fixture
def log(tmp_path, monkeypatch):
    monkeypatch.setattr(bug_log, "FOLDERS", [str(tmp_path)])
    monkeypatch.setattr(bug_log, "_handler", None)
    root, level = logging.getLogger(), logging.getLogger().level
    before, off = list(root.handlers), logging.root.manager.disable
    logging.disable(logging.NOTSET)
    path = bug_log.start()
    yield lambda: open(path, encoding="utf-8").read()
    bug_log.stop()
    root.handlers[:] = before
    root.setLevel(level)
    logging.disable(off)


def test_every_start_says_which_version_runs_where(log):
    first = log().splitlines()[0]
    assert bug_log.VERSION in first and "Python " + sys.version.split()[0] in first


def test_an_error_is_logged_with_its_traceback_even_when_the_code_did_not_add_it(log):
    try:
        {}["wing"]
    except KeyError as e:
        logging.getLogger("x").error(f"Could not read: {e}")
    assert "Could not read" in log() and "Traceback" in log() and "KeyError: 'wing'" in log()


def test_the_same_error_sixty_times_a_second_does_not_fill_the_disk(log):
    for i in range(5000):
        logging.getLogger("x").error("tick failed in frame %d", i)
    text = log()
    assert text.count("tick failed") < 15 and "1000 times" in text


def test_a_run_stops_writing_at_its_limit_and_an_old_log_makes_room(log, tmp_path, monkeypatch):
    monkeypatch.setattr(bug_log, "RUN_MAX", 5000)
    for i in range(500):
        logging.getLogger("x").info("line %d %s", i, "." * 60)
    size = os.path.getsize(tmp_path / bug_log.NAME)
    assert 4000 < size < 6000
    bug_log.stop()
    monkeypatch.setattr(bug_log, "KEEP_MAX", 3000)
    bug_log.start()
    assert os.path.getsize(tmp_path / bug_log.NAME) < 1000
    assert os.path.getsize(tmp_path / bug_log.OLD) == size


@pytest.mark.parametrize("text", [
    r"C:\Users\HongGildong\Desktop\F1RaceEngineer\backend\main.py",
    r"C:\\Users\\HongGildong\\Desktop\\x.py",
    "c:/users/HongGildong/Desktop/x.py",
    "file:///C:/Users/HongGildong/Desktop/x.html",
    "/home/HongGildong/x.py",
    "/Users/HongGildong/x.py",
])
def test_the_windows_user_name_is_not_in_the_log(log, text):
    logging.getLogger("x").error("No such file: '%s'", text)
    assert "HongGildong" not in log() and "x.py" in log() or "main.py" in log() or "x.html" in log()
    assert "HongGildong" not in log()


def test_a_home_folder_in_another_place_is_hidden_too(log, monkeypatch):
    monkeypatch.setattr(bug_log.os.path, "expanduser", lambda p: r"D:\Profiles\HongGildong")
    logging.getLogger("x").error(r"No such file: D:\Profiles\HongGildong\app\x.py")
    assert "HongGildong" not in log() and r"~\app\x.py" in log()


def test_the_support_account_is_not_in_the_log(log, monkeypatch, tmp_path):
    import support
    (tmp_path / "support.txt").write_text("account = 계좌번호-자리", encoding="utf-8")
    monkeypatch.setattr(support, "FILE", str(tmp_path / "support.txt"))
    logging.getLogger("x").error("page: 계좌번호-자리 / 계좌번호자리")
    assert "계좌번호" not in log()


def test_a_folder_that_cannot_be_written_to_falls_back(tmp_path, monkeypatch):
    monkeypatch.setattr(logging.root.manager, "disable", logging.NOTSET)
    (tmp_path / "a file").write_text("")
    good = tmp_path / "data"
    monkeypatch.setattr(bug_log, "FOLDERS", [str(tmp_path / "a file"), str(good)])
    monkeypatch.setattr(bug_log, "_handler", None)
    path = bug_log.start()
    try:
        assert path == str(good / bug_log.NAME)
        assert "cannot be written to" in open(path, encoding="utf-8").read()
    finally:
        bug_log.stop()
    monkeypatch.setattr(bug_log, "FOLDERS", [str(tmp_path / "a file")])
    assert bug_log.start() is None                 # nowhere to write: the app runs all the same
    bug_log.stop()


def run(tmp_path, code):
    """Run code in a fresh Python, as the built app does: without a console, sys.stdout and sys.stderr are None."""
    start = (f"import sys; sys.path.insert(0, {BACKEND!r}); sys.stdout = sys.stderr = None\n"
             f"import bug_log; bug_log.FOLDERS = [{str(tmp_path)!r}]; bug_log.start()\n")
    subprocess.run([sys.executable, "-c", start + code], timeout=60)
    return (tmp_path / bug_log.NAME).read_text(encoding="utf-8")


def test_without_a_console_printing_works_and_crashes_are_logged(tmp_path):
    text = run(tmp_path, "print('hello'); import logging, uvicorn\n"
                         "uvicorn.Config(None); logging.getLogger('uvicorn.error').error('from the server')\n"
                         "import threading; t = threading.Thread(target=lambda: 1 / 0); t.start(); t.join()\n"
                         "raise RuntimeError('boom')")
    assert "from the server" not in text or text.count("from the server") == 1
    assert "ZeroDivisionError" in text and "RuntimeError: boom" in text


def test_a_hard_crash_leaves_a_trace(tmp_path):
    text = run(tmp_path, "import ctypes; ctypes.string_at(0)")
    assert "Segmentation fault" in text or "access violation" in text
