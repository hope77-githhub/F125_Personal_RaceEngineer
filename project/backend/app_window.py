"""The app's window. The app itself has none: it is a page in the browser.

Chrome, Edge and the other Chromium browsers can show a page as a window of its own, without tabs and address bar
(--app), so the app looks like one. It is always the user's own default browser; any other one opens a tab.
What the user must know before there is a page (the app cannot start) comes as a message box: the built app has no
console window.
"""
import logging
import re
import subprocess
import sys
import webbrowser

import taskbar

logger = logging.getLogger(__name__)

IS_WIN = sys.platform == "win32"
TITLE = taskbar.TITLE
APP_WINDOW_BROWSERS = {"chrome.exe", "msedge.exe", "whale.exe", "brave.exe", "vivaldi.exe"}
USER_CHOICE = r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice"


def _registry(root, path, name=""):
    import winreg
    with winreg.OpenKey({"HKCU": winreg.HKEY_CURRENT_USER, "HKCR": winreg.HKEY_CLASSES_ROOT}[root], path) as key:
        return winreg.QueryValueEx(key, name)[0]


def window_command(url):
    """The command that shows url as a window in the default browser, None when that browser cannot."""
    if not IS_WIN:
        return None
    try:
        command = _registry("HKCR", _registry("HKCU", USER_CHOICE, "ProgId") + r"\shell\open\command")
    except OSError:
        return None
    program = re.match(r'"([^"]+)"|(\S+)', command.strip())
    program = (program.group(1) or program.group(2)) if program else ""
    if program.replace("/", "\\").rsplit("\\", 1)[-1].lower() not in APP_WINDOW_BROWSERS:
        return None
    return [program, f"--app={url}"]


def open_page(url):
    command = window_command(url)
    if command:
        try:
            subprocess.Popen(command)
            taskbar.keep_icon(command[0])
            return True
        except OSError as e:
            logger.warning(f"Could not open {command[0]} as a window: {e}")
    try:
        if webbrowser.open(url):
            return True
    except Exception as e:
        logger.warning(f"Could not open a browser: {e}")
    address = url.split("/?")[0]
    tell(f"브라우저를 열지 못했어요. 브라우저 주소창에 {address} 을 입력해 주세요.",
         f"No browser could be opened. Type {address} into your browser's address bar.")
    return False


def tell(ko, en):
    """A message for the user when there is no page to show it on."""
    logger.warning(en)
    if not IS_WIN:
        print(en)
        return
    import ctypes
    korean = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x12
    ctypes.windll.user32.MessageBoxW(None, ko if korean else en, TITLE, 0x30 | 0x10000)     # warning sign, in front
