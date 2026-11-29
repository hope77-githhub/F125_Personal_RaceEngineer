"""
F1 AI Race Engineer - desktop launcher, and the entry point of the cx_Freeze build (setup.py).
Same as `python backend/main.py`: starts the server and opens the web UI.

    F1RaceEngineer.exe [--port 8080] [--no-browser]
"""
import argparse
import os
import sys
import traceback

FROZEN = getattr(sys, "frozen", False)

if not FROZEN:   # from source: the backend imports its packages as top-level (telemetry, state_mgmt, ...)
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(BASE_DIR, "backend"), BASE_DIR):
        if p not in sys.path:
            sys.path.insert(0, p)


def main():
    parser = argparse.ArgumentParser(description="F1 AI Race Engineer (API + web UI)")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--no-browser", action="store_true", help="don't open the web UI in a browser")
    args = parser.parse_args()

    from backend.main import run
    run(host=args.host, port=args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    try:
        main()
    except (Exception, SystemExit) as e:
        if isinstance(e, SystemExit) and e.code in (None, 0):
            raise
        if not isinstance(e, SystemExit):
            traceback.print_exc()
        if FROZEN:
            # started by a double-click: keep the console open so the error can be read
            # (uvicorn exits with code 1 when the port is taken, e.g. the app is already running)
            print("\nF1RaceEngineer stopped with an error. Press Enter to close this window.")
            try:
                input()
            except EOFError:
                pass
        raise
