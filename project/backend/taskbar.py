"""The app's icon on the Windows taskbar.

The page is shown by the user's browser, so Windows takes the picture on the taskbar from the browser: one shows the
icon of the page, another its own. keep_icon() gives the window the app's icon and looks again from time to time,
because a browser sets its picture once more when the page's icon has loaded and after a reload.

Only a window that shows our page without tabs and address bar is touched: a window of that browser's program with the
browser engine's window class and exactly our page's title. An ordinary browser window has the browser's name behind
the title. In the build the window also carries the command that starts the app, so that pinning the open window to
the taskbar pins the app and not a bare page.

The app works without any of this. What fails is a line in bug-log.txt, and the browser's picture stays.
"""
import ctypes
import logging
import ntpath
import os
import sys
import threading
import time
import uuid

import app_paths

logger = logging.getLogger(__name__)

TITLE = "F1 Race Engineer"                  # <title> of frontend/index.html
WINDOW_CLASS = "Chrome_WidgetWin_"          # + a number: Chrome, Edge, Whale and the others on the same engine
APP_ID = "F1RaceEngineer.App"               # Windows groups the taskbar by it
ICON = os.path.join(app_paths.PROJECT_DIR, "app-icon.ico")
OFTEN, RARELY, AT_START = 0.25, 2.0, 30.0   # s between two looks; often in the first 30 s, while the page loads


def keep_icon(program):
    """program: the browser that shows the page. Runs beside the app until it ends."""
    thread = threading.Thread(target=_keep, args=(program,), name="taskbar-icon", daemon=True)
    thread.start()
    return thread


def _keep(program):
    try:
        watch(program, Windows(), time.sleep)
    except Exception as e:                  # an older Windows without one of the calls, no icon file ...
        logger.warning(f"The taskbar shows the browser's icon: {type(e).__name__}: {e}")


def watch(program, system, wait):
    browser = ntpath.basename(program).lower()
    started, icons, done, told = time.monotonic(), {}, set(), set()
    while True:
        for window in system.windows():
            if not (system.title(window) == TITLE and system.kind(window).startswith(WINDOW_CLASS)
                    and ntpath.basename(system.program(window)).lower() == browser):
                continue
            try:
                icon = icons.get(window) or system.app_icon(window)
                icons[window] = icon
                if not system.has_icon(window, icon):
                    system.set_icon(window, icon)
                if window not in done:
                    done.add(window)
                    logger.info(f"The app's icon is on the taskbar (window of {browser})")
                    _pin(system, window)
            except OSError as e:                        # closed just now, or busy: then the next look tries again
                if window not in told and window in system.windows():
                    told.add(window)
                    logger.warning(f"The taskbar shows the browser's icon, {browser} did not take ours: {e}")
        at_start = time.monotonic() - started < AT_START
        if not (at_start or icons or told):
            told.add(browser)
            logger.warning(f"The taskbar may show the browser's icon: no app window of {browser} found")
        wait(OFTEN if at_start else RARELY)


def _pin(system, window):
    if getattr(sys, "frozen", False):                   # from source there is no program to pin
        try:
            system.set_pin(window, f'"{sys.executable}"', TITLE, f"{ICON},0")
        except OSError as e:
            logger.warning(f"Pinning the open window to the taskbar will not start the app: {e}")


class Windows:
    """The Windows calls, each window by its handle. A call that fails raises OSError."""

    def __init__(self):
        from ctypes import wintypes as w
        self._user = ctypes.WinDLL("user32", use_last_error=True)
        self._kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self._shell = ctypes.WinDLL("shell32")
        # without the types, a 64-bit handle would be cut to 32 bits
        self._found = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        for library, name, result, *arguments in (
                (self._user, "EnumWindows", w.BOOL, self._found, w.LPARAM),
                (self._user, "IsWindowVisible", w.BOOL, w.HWND),
                (self._user, "GetWindowTextW", ctypes.c_int, w.HWND, w.LPWSTR, ctypes.c_int),
                (self._user, "GetClassNameW", ctypes.c_int, w.HWND, w.LPWSTR, ctypes.c_int),
                (self._user, "GetWindowThreadProcessId", w.DWORD, w.HWND, ctypes.POINTER(w.DWORD)),
                (self._user, "LoadImageW", w.HANDLE, w.HINSTANCE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT),
                (self._user, "SendMessageTimeoutW", w.LPARAM, w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT,
                 ctypes.POINTER(ctypes.c_size_t)),
                (self._kernel, "OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD),
                (self._kernel, "QueryFullProcessImageNameW", w.BOOL, w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)),
                (self._kernel, "CloseHandle", w.BOOL, w.HANDLE),
                (self._shell, "SHGetPropertyStoreForWindow", ctypes.HRESULT, w.HWND, ctypes.c_void_p, ctypes.c_void_p)):
            function = getattr(library, name)
            function.restype, function.argtypes = result, arguments
        self._dpi = getattr(self._user, "GetDpiForWindow", None)       # since Windows 10
        self._icons = {}
        ctypes.WinDLL("ole32").CoInitializeEx(None, 0)

    def windows(self):
        found = []

        def each(window, _):
            if self._user.IsWindowVisible(window):
                found.append(window)
            return True
        self._user.EnumWindows(self._found(each), 0)
        return found

    def _text(self, call, window):
        text = ctypes.create_unicode_buffer(512)
        call(window, text, len(text))
        return text.value

    def title(self, window):
        return self._text(self._user.GetWindowTextW, window)

    def kind(self, window):
        return self._text(self._user.GetClassNameW, window)

    def program(self, window):
        """Path of the program the window belongs to, "" when Windows does not tell."""
        from ctypes import wintypes as w
        number = w.DWORD()
        self._user.GetWindowThreadProcessId(window, ctypes.byref(number))
        process = self._kernel.OpenProcess(0x1000, False, number.value)        # PROCESS_QUERY_LIMITED_INFORMATION
        if not process:
            return ""
        try:
            path, size = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
            return path.value if self._kernel.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size)) else ""
        finally:
            self._kernel.CloseHandle(process)

    def app_icon(self, window):
        """Twice the size the taskbar draws at the scaling of the window's screen: Windows 11 leaves the taskbar
        as it is when the picture is too small."""
        size = min(256, 48 * (self._dpi(window) if self._dpi else 96) // 96 or 48)
        if size not in self._icons:
            icon = self._user.LoadImageW(None, ICON, 1, size, size, 0x10)      # IMAGE_ICON, LR_LOADFROMFILE
            if not icon:
                raise ctypes.WinError(ctypes.get_last_error())
            self._icons[size] = icon
        return self._icons[size]

    def _send(self, window, message, which, value):
        answer = ctypes.c_size_t()
        ctypes.set_last_error(0)
        # not SendMessage, which would wait for a browser that hangs
        if not self._user.SendMessageTimeoutW(window, message, which, value, 2, 1000, ctypes.byref(answer)):
            raise OSError(f"no answer to window message {message:#x}, Windows error {ctypes.get_last_error()}")
        return answer.value

    def has_icon(self, window, icon):
        return all(self._send(window, 0x7F, which, 0) == icon for which in (0, 1))      # WM_GETICON, small and big

    def set_icon(self, window, icon):
        for which in (0, 1):
            self._send(window, 0x80, which, icon)                                       # WM_SETICON

    def set_pin(self, window, command, name, icon):
        """What the taskbar uses when the window is pinned (System.AppUserModel.*). The id comes last: with it Windows
        reads the others."""
        store = ctypes.c_void_p()
        interface = uuid.UUID("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99").bytes_le          # IPropertyStore
        self._shell.SHGetPropertyStoreForWindow(window, interface, ctypes.byref(store))
        try:
            for number, text in ((2, command), (4, name), (3, icon), (5, APP_ID)):
                set_text(store, number, text)
        finally:
            _method(store, 2, ctypes.c_ulong)(store)                                    # Release


def _method(thing, place, result, *arguments):
    """A method of a COM object, by its place in the object's table."""
    table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    return ctypes.WINFUNCTYPE(result, ctypes.c_void_p, *arguments)(table[place])


class _Key(ctypes.Structure):       # PROPERTYKEY
    _fields_ = [("group", ctypes.c_ubyte * 16), ("number", ctypes.c_uint32)]


class _Value(ctypes.Structure):     # PROPVARIANT with a text in it
    _fields_ = [("kind", ctypes.c_uint16), ("unused", ctypes.c_uint16 * 3), ("text", ctypes.c_wchar_p),
                ("rest", ctypes.c_void_p)]


def set_text(store, number, text):
    group = uuid.UUID("9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3").bytes_le                  # System.AppUserModel
    key = _Key((ctypes.c_ubyte * 16).from_buffer_copy(group), number)
    value = _Value(kind=31, text=text)                                                  # VT_LPWSTR
    _method(store, 6, ctypes.HRESULT, ctypes.c_void_p, ctypes.c_void_p)(store, ctypes.byref(key), ctypes.byref(value))
