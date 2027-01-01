"""
F1 AI Race Engineer - desktop launcher, and the entry point of the cx_Freeze build (setup.py).
Same as `python backend/main.py`: starts the server and opens the web UI in the browser as the app's window. The built
app has no console: closing that window ends it, messages and errors go to bug-log.txt beside the .exe
(backend/bug_log.py), and a start that fails says so in a message box.

    F1RaceEngineer.exe [--port 8080] [--no-browser]
"""
import argparse
import logging
import os
import sys

FROZEN = getattr(sys, "frozen", False)

if not FROZEN:   # from source: the backend imports its packages as top-level (telemetry, state_mgmt, ...)
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(BASE_DIR, "backend"), BASE_DIR):
        if p not in sys.path:
            sys.path.insert(0, p)


def main():
    parser = argparse.ArgumentParser(description="F1 AI Race Engineer (API + web UI)")
    parser.add_argument("--port", type=int, help="default: the first free one from 8080 on")
    parser.add_argument("--host", default="127.0.0.1", help="0.0.0.0 lets other devices on the network in")
    parser.add_argument("--no-browser", action="store_true", help="don't open the web UI in a browser")
    args = parser.parse_args()

    from backend.main import run
    run(host=args.host, port=args.port, open_browser=not args.no_browser)


def start_app():
    import app_window
    import bug_log
    log = bug_log.start()           # first of all: an import that fails below is logged too
    try:
        main()
    except (Exception, SystemExit) as e:
        if isinstance(e, SystemExit) and e.code in (None, 0):
            raise
        logging.getLogger("app").critical("The app could not start", exc_info=True)
        if FROZEN:                  # started by a double-click: there is no console to read this in
            reason = str(e) or type(e).__name__
            where = log or "-"
            app_window.tell(f"앱을 시작하지 못했어요.\n\n{reason}\n\n자세한 내용은 버그 로그에 있어요. 이 파일을 보내 주세요:\n{where}",
                            f"The app could not start.\n\n{reason}\n\nThe details are in the bug log. Please send this file:\n{where}")
            sys.exit(1)
        raise


if __name__ == "__main__":
    start_app()
