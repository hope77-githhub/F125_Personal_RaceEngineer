"""
cx_Freeze build of F1 AI Race Engineer -> build/F1RaceEngineer/F1RaceEngineer.exe

    build.bat                      (double-click; uses the venv next to this repo)
    build.bat zip                  (the same, and build/F1RaceEngineer.zip to hand out)
    build.bat zip keep-version     (build the same version again)
    python setup.py build_exe      (same thing, with any Python that has cx_Freeze + requirements.txt)

Every build raises the last number of version.txt by one (1.1.0 -> 1.1.1) and ships that file; the app reads its
version from it (backend/bug_log.py). A build that fails gives the number back. For a bigger step, type the new
version into version.txt: the next build starts counting from there. Commit version.txt after a build you hand out.

The result is a standalone folder: Python, the server, the web UI, the engineer voice clips, the corner maps
and the TV overlay (Node server + Electron window; Electron runs the server too, so the user needs no Node.js).
Run F1RaceEngineer.exe: there is no console window, the server starts and the web UI opens in the browser. Closing that
page quits the app. Messages and errors are in bug-log.txt beside the .exe (backend/bug_log.py).

The folder layout beside the .exe mirrors project/ (backend/data, backend/circuit_data, docs/tracks,
frontend/dist, overlay), see backend/app_paths.py.

cx_Freeze deletes the whole build folder on every build. What the app wrote there (recordings and lap caches,
the "keep recordings" setting, TV overlay switch / layouts / learned turn maps, bug logs) is set aside first and put
back afterwards, so rebuilding never loses it. The zip is made in between, so it holds nothing of the builder.

Nor does it take the builder's own files from the source folder: of backend/data and overlay only what git tracks
is shipped (plus Electron), and docs/debug_payload.json as committed. So lap caches, overlay layouts and learned
turn maps made by running the app from source stay out. Without git everything there is shipped, as before.
"""
import fnmatch
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
for p in (BACKEND_DIR, BASE_DIR):   # the backend imports its packages as top-level (telemetry, state_mgmt, ...)
    if p not in sys.path:
        sys.path.insert(0, p)

from cx_Freeze import Executable, setup  # noqa: E402

VERSION_FILE = os.path.join(BASE_DIR, "version.txt")

APP_NAME = "F1RaceEngineer"
EXE_NAME = f"{APP_NAME}.exe"
TARGET_DIR = os.path.join(BASE_DIR, "build", APP_NAME)
KEEP_DIR = os.path.join(BASE_DIR, "build", f"_{APP_NAME}_userdata")   # app data set aside during a build

# Recorder output (state_mgmt/recordings.py): never shipped from the source tree.
RECORDING_FILE = re.compile(r"^(lap\d+\.jsonl|_parsed_laps_cache_v3_.+\.json|_recordings\.json)$")
# What the running app writes into its own folder, carried over from the previous build
# (relative to the build folder; the last part may be a glob).
USER_DATA = [
    "bug-log*.txt",
    "backend/data/_recordings.json",
    "backend/data/circuit_*",
    "docs/debug_payload.json",
    "overlay/engineer-overlay.json",
    "overlay/halo-layouts.json",
    "overlay/hud-scales.json",
    "overlay/hud-offsets.json",
    "overlay/hud-prefs.json",
    "overlay/curvas",
]
# Overlay files that are local artefacts, not part of the program.
OVERLAY_SKIP = ["*.log", "dump", "backup-before-*", "*.zip", "halo-layouts-before-redesign.json"]


def _src(*parts):
    return os.path.join(BASE_DIR, *parts)


def read_version():
    try:
        with open(VERSION_FILE, encoding="utf-8-sig") as f:
            text = f.read().strip()
    except OSError:
        sys.exit(f"{VERSION_FILE} is missing. Put the current version in it, for example 1.0.0")
    if not re.fullmatch(r"\d+\.\d+\.\d+", text):
        sys.exit(f"{VERSION_FILE} must hold a version like 1.2.3, not {text!r}")
    return text


def write_version(version):
    with open(VERSION_FILE, "w", encoding="utf-8", newline="") as f:
        f.write(version + "\r\n")


def next_version(version):
    major, minor, patch = (int(n) for n in version.split("."))
    return f"{major}.{minor}.{patch + 1}"


def bump_version():
    """The version of this build: the one in version.txt plus one, written back. Returns (previous, new)."""
    old = read_version()
    new = next_version(old)
    write_version(new)
    print(f"Version {old} -> {new}")
    return old, new


def tracked_files(rel):
    """What git tracks under project/<rel>, as paths from project/ with forward slashes. None: no git here."""
    try:
        out = subprocess.run(["git", "ls-files", "-z", "--", rel], cwd=BASE_DIR, capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        out = b""
    files = {p for p in out.decode("utf-8", "replace").split("\0") if p}
    if not files:
        print(f"! No git here: shipping everything in {rel}, your own files too. Check the zip before you hand it out.")
    return files or None


def as_committed(rel):
    """project/<rel> for the build: the file itself or, when it differs from the committed one, a copy of that in
    build/_committed (the recorder rewrites docs/debug_payload.json with the builder's last session)."""
    path = _src(*rel.split("/"))
    try:
        if subprocess.run(["git", "diff", "--quiet", "--", rel], cwd=BASE_DIR, capture_output=True).returncode != 1:
            return path
        blob = subprocess.run(["git", "show", f"HEAD:./{rel}"], cwd=BASE_DIR, capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return path
    copy = os.path.join(BASE_DIR, "build", "_committed", os.path.basename(path))
    os.makedirs(os.path.dirname(copy), exist_ok=True)
    with open(copy, "wb") as f:
        f.write(blob)
    print(f"{rel} has local changes: shipping the committed one")
    return copy


def overlay_ignore(tracked):
    """For shutil.copytree of overlay/: local artefacts, and with git what it does not track (Electron stays)."""
    skip = shutil.ignore_patterns(*OVERLAY_SKIP)
    electron = "overlay/janela/node_modules"

    def ignore(folder, names):
        out = set(skip(folder, names))
        rel = os.path.relpath(folder, BASE_DIR).replace(os.sep, "/")
        if tracked is None or (rel + "/").startswith(electron + "/"):
            return out
        for name in names:
            path = f"{rel}/{name}"
            if os.path.isdir(os.path.join(folder, name)):
                if path != electron and not any(t.startswith(path + "/") for t in tracked):
                    out.add(name)
            elif path not in tracked:
                out.add(name)
        return out
    return ignore


def include_files():
    """Data beside the .exe, in the same layout as project/ (see backend/app_paths.py)."""
    files = []
    data_dir = _src("backend", "data")   # voice clips, demo lap caches; not the recorder's output
    tracked = tracked_files("backend/data")
    for root, dirs, names in os.walk(data_dir):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in names:
            path = os.path.join(root, name)
            rel = os.path.relpath(path, BASE_DIR).replace(os.sep, "/")
            if RECORDING_FILE.match(name):
                continue
            if tracked is None or rel in tracked:
                files.append((path, os.path.join("backend", "data", os.path.relpath(path, data_dir))))
            else:
                print(f"Not shipped, git does not track it: {rel}")
    corner_dir = _src("backend", "circuit_data")
    files += [(os.path.join(corner_dir, n), os.path.join("backend", "circuit_data", n))
              for n in sorted(os.listdir(corner_dir)) if n.endswith(".json")]
    files += [
        (_src("docs", "tracks"), os.path.join("docs", "tracks")),   # racing lines (circuit_data/manager.py)
        (_src("frontend", "dist"), os.path.join("frontend", "dist")),
        (_src("app-icon.ico"), "app-icon.ico"),                     # for the taskbar (taskbar.py)
        (VERSION_FILE, "version.txt"),                              # the app's version (bug_log.py)
    ]
    if os.path.exists(_src("docs", "debug_payload.json")):
        files.append((as_committed("docs/debug_payload.json"), os.path.join("docs", "debug_payload.json")))
    if os.path.exists(_src("support.txt")):          # the account number of the coffee support notice
        files.append((_src("support.txt"), "support.txt"))
    else:
        print("No support.txt: this build shows no coffee support notice (see support.example.txt)")
    return files


# ---------------------------------------------------------------------------------------------- build steps
def check_not_running():
    """cx_Freeze cannot clean a folder whose .exe is running."""
    if sys.platform != "win32":
        return
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {EXE_NAME}", "/NH"],
                         capture_output=True, text=True, errors="replace").stdout
    if EXE_NAME.lower() in out.lower():
        sys.exit(f"{EXE_NAME} is running. Close its window and build again.")


def is_installed(name):
    return importlib.util.find_spec(name) is not None


def packages_to_ship():
    """Every package the app needs, and of the optional ones those installed here: cx_Freeze stops with an
    ImportError at a listed package it cannot find."""
    return REQUIRED_PACKAGES + [p for p in OPTIONAL_PACKAGES if is_installed(p)] + APP_PACKAGES


def check_packages():
    """Runs before the previous build is deleted, so a missing package does not cost the working one."""
    missing = [p for p in REQUIRED_PACKAGES if not is_installed(p)]
    if missing:
        sys.exit(f"Missing packages: {', '.join(missing)}. Install them with:\n"
                 f'  "{sys.executable}" -m pip install cx_Freeze -r requirements.txt')


def build_web_ui():
    """Rebuild frontend/dist from frontend/src so the build never ships a stale web UI."""
    frontend = _src("frontend")
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        print("! npm not found: shipping the existing frontend/dist, which may be older than frontend/src.\n"
              "  Install Node.js 18+ and build again to be sure.")
        return
    if not os.path.isdir(os.path.join(frontend, "node_modules")):      # a fresh checkout
        print("Installing the web UI's packages (npm ci)...")
        subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=frontend, check=True)
    print("Building the web UI (npm run build)...")
    subprocess.run([npm, "run", "build"], cwd=frontend, check=True)


def install_overlay_window():
    """Electron for the TV overlay goes into the build (~370 MB): otherwise every user would need Node.js and download
    it on first use."""
    window = _src("overlay", "janela")
    electron = os.path.join(window, "node_modules", "electron")
    if os.path.exists(os.path.join(electron, "path.txt")):
        return
    npm, node = shutil.which("npm.cmd") or shutil.which("npm"), shutil.which("node")
    if not npm or not node:
        print("! Node.js not found: this build ships the TV overlay without its window. Each user would have to install\n"
              "  Node.js. Install Node.js 18+ here and build again.")
        return
    print("Installing the TV overlay window (Electron, ~370 MB, first time only)...")
    subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=window, check=True)
    if not os.path.exists(os.path.join(electron, "path.txt")):        # npm ci alone does not fetch the program
        subprocess.run([node, os.path.join(electron, "install.js")], cwd=window, check=True)


def copy_own_logos():
    """The builder's own logos and fonts (overlay/local-assets, not in git: most are not ours to hand out) for the
    build that stays here. Call it after the zip is made."""
    src = _src("overlay", "local-assets")
    if os.path.isdir(src):
        shutil.copytree(src, os.path.join(TARGET_DIR, "overlay", "local-assets"), dirs_exist_ok=True)


def build_info():
    """One line for the bug log: which state of the code this build was made from. "-dirty": with changes that
    are not committed, other than what the build makes itself (version.txt, the rebuilt frontend/dist) and
    docs/debug_payload.json, which ships as committed."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=BASE_DIR, capture_output=True, text=True, check=True).stdout
    try:
        out = git("rev-parse", "--short=7", "HEAD").strip()
        changed = git("status", "--porcelain", "--untracked-files=no", "--", ".",
                      ":(exclude)version.txt", ":(exclude)frontend/dist", ":(exclude)docs/debug_payload.json").strip()
        if out and changed:
            out += "-dirty"
    except (OSError, subprocess.CalledProcessError):
        out = ""
    return f"{'build ' + out if out else 'build of an unknown commit'}, {time.strftime('%Y-%m-%d')}"


def make_zip():
    """build/F1RaceEngineer.zip: the folder as a new user gets it. Call it before put_user_data_back()."""
    build_dir, name = os.path.split(TARGET_DIR)
    print("Zipping the build (a few minutes)...")
    return shutil.make_archive(TARGET_DIR, "zip", root_dir=build_dir, base_dir=name)


def set_user_data_aside():
    """Move what the previous build's app wrote out of the build folder, which cx_Freeze is about to wipe."""
    if os.path.isdir(KEEP_DIR):
        # left by a build that failed: the build folder no longer holds this data, so keep using it
        print(f"Using the app data set aside by an earlier, unfinished build: {KEEP_DIR}")
        return
    if not os.path.isdir(TARGET_DIR):
        return
    moved = 0
    for pattern in USER_DATA:
        parent, glob = os.path.split(pattern)
        src_parent = os.path.join(TARGET_DIR, parent)
        if not os.path.isdir(src_parent):
            continue
        for name in fnmatch.filter(os.listdir(src_parent), glob):
            os.makedirs(os.path.join(KEEP_DIR, parent), exist_ok=True)
            shutil.move(os.path.join(src_parent, name), os.path.join(KEEP_DIR, parent, name))
            moved += 1
    if moved:
        print(f"Set aside {moved} item(s) of app data from the previous build in {KEEP_DIR}")


def clean_target():
    """cx_Freeze wipes the build folder as well, but on failure only says it "cannot be cleaned". Do it first
    and name what is in use (an Explorer window or a terminal open in the folder, an overlay still running)."""
    if not os.path.isdir(TARGET_DIR):
        return
    failed = []
    on_error = {"onexc" if sys.version_info >= (3, 12) else "onerror": lambda _fn, path, _exc: failed.append(path)}
    shutil.rmtree(TARGET_DIR, **on_error)
    if failed:
        sys.exit(f"Cannot delete the old build: {failed[0]} is in use.\n"
                 f"Close any window, terminal or program using {TARGET_DIR} and build again.")


def put_user_data_back():
    if not os.path.isdir(KEEP_DIR):
        return
    for root, _dirs, names in os.walk(KEEP_DIR):
        for name in names:
            src = os.path.join(root, name)
            dst = os.path.join(TARGET_DIR, os.path.relpath(src, KEEP_DIR))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.replace(src, dst)   # the previous build's copy wins over the fresh one from the source tree
    shutil.rmtree(KEEP_DIR)
    print("Restored the previous build's recordings and settings")


def copy_overlay():
    """The TV overlay as-is, Electron included (~380 MB). Copied here rather than through include_files so
    cx_Freeze doesn't scan every Electron DLL for Python dependencies."""
    src = _src("overlay")
    dst = os.path.join(TARGET_DIR, "overlay")
    print(f"Copying the TV overlay to {dst} ...")
    shutil.copytree(src, dst, ignore=overlay_ignore(tracked_files("overlay")), dirs_exist_ok=True)


# ---------------------------------------------------------------------------------------------- cx_Freeze
# server stack; uvicorn picks its loop / HTTP / WebSocket implementations by import string
REQUIRED_PACKAGES = ["uvicorn", "fastapi", "starlette", "pydantic", "pydantic_core", "anyio", "h11", "websockets", "click"]
OPTIONAL_PACKAGES = ["httptools", "wsproto"]     # used by uvicorn when they are there; requirements.txt has neither
# the app (backend/ is on sys.path, as in run_app.py)
APP_PACKAGES = ["telemetry", "state_mgmt", "circuit_data", "radio"]

build_exe_options = {
    "build_exe": TARGET_DIR,
    "packages": packages_to_ship(),
    "includes": ["app_paths", "app_window", "bug_log", "overlay_manager", "presence", "support", "taskbar", "backend.main"],
    "excludes": [
        "tkinter", "test", "unittest", "pytest", "_pytest", "IPython", "numpy", "pandas", "scipy",
        "matplotlib", "PIL", "torch", "torchvision", "torchaudio", "PyQt5", "PyQt6", "PySide6",
    ],
    "include_msvcr": True,
}


def run_setup():
    setup(
        name=APP_NAME,
        version=VERSION,
        description="F1 AI Race Engineer - Pit Wall Telemetry & Engineer Radio",
        options={"build_exe": build_exe_options},
        # "gui": no console window
        executables=[Executable(script="run_app.py", target_name=EXE_NAME, base="gui", icon=_src("app-icon.ico"))],
    )


WITH_ZIP = "zip" in sys.argv[1:]
KEEP_VERSION = "keep-version" in sys.argv[1:]
for ours in ("zip", "keep-version"):       # not commands of cx_Freeze
    if ours in sys.argv[1:]:
        sys.argv.remove(ours)
VERSION = "0.0.0"        # set by the build below

if any(cmd in sys.argv[1:] for cmd in ("build", "build_exe")):
    check_not_running()
    check_packages()
    build_web_ui()
    install_overlay_window()
    previous_version = read_version()
    try:
        VERSION = previous_version if KEEP_VERSION else bump_version()[1]
        build_exe_options["include_files"] = include_files()   # after the web UI build: its file names change
        set_user_data_aside()
        clean_target()
        run_setup()
        copy_overlay()
        with open(os.path.join(TARGET_DIR, "build-info.txt"), "w", encoding="utf-8") as f:
            f.write(build_info() + "\n")
        if WITH_ZIP:
            print(f"Ready to hand out: {make_zip()}")
        copy_own_logos()
    except BaseException:
        write_version(previous_version)      # a build that failed does not use up a number
        if os.path.isdir(KEEP_DIR):
            print(f"! Build failed. The previous build's app data is safe in {KEEP_DIR} "
                  "(the next build puts it back)")
        raise
    put_user_data_back()
    print(f"\nDone: {os.path.join(TARGET_DIR, EXE_NAME)}  (version {VERSION})")
else:
    VERSION = read_version()
    run_setup()
