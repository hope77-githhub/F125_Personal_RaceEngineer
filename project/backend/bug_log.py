"""The bug log: one text file beside the app that a user can send when something goes wrong.

bug-log.txt holds, for every start, the version and the system, what the app did, and every error with its traceback:
Python errors, errors of the web pages (POST /api/bug) and what the TV overlay printed (overlay_manager). The app has no
console window (setup.py, base "gui"), so this is also where its messages go.

Kept small: a log over KEEP_MAX becomes bug-log.old.txt at the next start (the one before is deleted), one run writes at
most RUN_MAX, and an error that comes again and again is written the first times and then at 10, 100, 1000 ...
Kept clean: strangers send it, so the Windows user name in paths and the support account are taken out of every line.
Where the app's folder cannot be written to (Program Files), the log goes to the user's own app data folder.
"""
import faulthandler
import logging
import os
import platform
import re
import sys
import tempfile
import threading
import time

import app_paths
import support



def read_version():
    """project/version.txt, beside the .exe in a build: setup.py raises it by one on every build."""
    try:
        with open(os.path.join(app_paths.PROJECT_DIR, "version.txt"), encoding="utf-8-sig") as f:
            text = f.read().strip()
    except (OSError, UnicodeDecodeError):
        return "0.0.0"
    parts = text.split(".")
    return text if len(parts) == 3 and all(p.isdigit() for p in parts) else "0.0.0"


VERSION = read_version()
NAME, OLD = "bug-log.txt", "bug-log.old.txt"
KEEP_MAX, RUN_MAX = 1_000_000, 2_000_000
FOLDERS = [app_paths.PROJECT_DIR,
           os.path.join(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir(), "F1RaceEngineer")]
FIRST_TIMES = 5                   # the same error is written this often in full

_handler = None


def build_name():
    """Which build this is: setup.py writes the commit and the date into build-info.txt."""
    try:
        with open(os.path.join(app_paths.PROJECT_DIR, "build-info.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "from source"


def clean(text):
    """The text without the user's name (it is in every path below the home folder) and the support account."""
    home = os.path.expanduser("~").rstrip("\\/")
    if len(home) > 3:
        for form in (home.replace("\\", "\\\\"), home, home.replace("\\", "/")):
            text = re.sub(re.escape(form), "~", text, flags=re.IGNORECASE)
    text = re.sub(r"(?i)((?:[a-z]:)?[\\/]+(?:users|home)[\\/]+)[^\\/\s'\":]+", r"\1...", text)
    account = support.account()
    for form in {account, re.sub(r"[\s-]", "", account)} - {""}:
        text = text.replace(form, "...")
    return text


class _Handler(logging.FileHandler):
    def __init__(self, path):
        super().__init__(path, encoding="utf-8", errors="replace")
        self.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
        self.start_size = os.path.getsize(path)
        self.seen = {}
        self.full = False

    def emit(self, record):
        if self.full or (record.name == "uvicorn.access" and record.levelno < logging.ERROR):
            return
        if record.levelno >= logging.ERROR:
            if not record.exc_info and sys.exc_info()[0]:        # logged in an except block without the traceback
                record.exc_info = sys.exc_info()
            times = self.seen[key] = self.seen.get(key := (record.name, record.lineno, str(record.msg)[:80]), 0) + 1
            if times > FIRST_TIMES:
                if times < 10 or times != 10 ** (len(str(times)) - 1):
                    return
                record = logging.makeLogRecord({**record.__dict__, "exc_info": None, "exc_text": None, "args": None,
                                                "msg": f"({times} times so far) {record.getMessage()}"})
        super().emit(record)
        if self.stream and self.stream.tell() - self.start_size > RUN_MAX:
            self.full = True
            self.stream.write("(the log of this run is full)\n")
            self.flush()

    def format(self, record):
        return clean(super().format(record))


def _open():
    """The handler for the first folder that can be written to, and why not an earlier one."""
    trouble = []
    for folder in FOLDERS:
        path = os.path.join(folder, NAME)
        try:
            os.makedirs(folder, exist_ok=True)
            if os.path.exists(path) and os.path.getsize(path) > KEEP_MAX:
                os.replace(path, os.path.join(folder, OLD))
            return _Handler(path), trouble
        except OSError as e:
            trouble.append(f"{folder} cannot be written to ({e.__class__.__name__}): recordings and settings are not "
                           "saved there either. Move the app's folder to the desktop or the documents.")
    return None, trouble


def start():
    """Open the log and send everything there. Returns its path, None when there is no place to write it."""
    global _handler
    if _handler:
        return _handler.baseFilename
    if sys.stderr is None or sys.stdout is None:      # started without a console: print() must not fail
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    else:
        logging.basicConfig(level=logging.INFO)       # from source: the console as before
    logging.getLogger().setLevel(logging.INFO)
    _handler, trouble = _open()
    if not _handler:
        return None
    _handler.stream.write(clean(
        f"\n==== {time.strftime('%Y-%m-%d %H:%M:%S')}  F1 Race Engineer {VERSION} ({build_name()})  "
        f"{platform.platform()} {platform.machine()}  Python {platform.python_version()}\n").lstrip(
        "" if _handler.start_size else "\n"))
    _handler.flush()
    faulthandler.enable(_handler.stream)              # a crash inside a library
    logging.getLogger().addHandler(_handler)
    for line in trouble:
        logging.getLogger(__name__).warning(line)
    sys.excepthook = lambda kind, error, tb: logging.getLogger("app").critical(
        "The app stopped", exc_info=(kind, error, tb))
    threading.excepthook = lambda a: logging.getLogger("app").error(
        "Thread %s failed", a.thread.name if a.thread else "?", exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
    return _handler.baseFilename


def attach(name):
    """uvicorn's loggers do not pass their messages on."""
    if _handler and _handler not in logging.getLogger(name).handlers:
        logging.getLogger(name).addHandler(_handler)


def stop():
    global _handler
    if _handler:
        faulthandler.disable()
        sys.excepthook, threading.excepthook = sys.__excepthook__, threading.__excepthook__
        logging.getLogger().removeHandler(_handler)
        _handler.close()
        _handler = None
