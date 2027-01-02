"""The build script (project/setup.py), loaded without cx_Freeze: what it checks before it touches the old build, and
what it ships."""
import importlib.util
import os
import re
import sys
import types

import pytest

PROJECT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def build(monkeypatch):
    fake = types.ModuleType("cx_Freeze")
    made = {}
    fake.setup, fake.Executable = made.update, (lambda **kw: kw)
    monkeypatch.setitem(sys.modules, "cx_Freeze", fake)
    monkeypatch.setattr(sys, "argv", ["setup.py"])
    monkeypatch.setattr(sys, "path", list(sys.path))
    spec = importlib.util.spec_from_file_location("f1_setup", os.path.join(PROJECT, "setup.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.made = made
    return module


def test_only_installed_speed_ups_are_packed(build, monkeypatch):
    """requirements.txt does not install httptools and wsproto; uvicorn works without them."""
    monkeypatch.setattr(build, "is_installed", lambda name: name != "httptools")
    packages = build.packages_to_ship()
    assert "httptools" not in packages and "wsproto" in packages and "websockets" in packages


def test_a_missing_package_stops_the_build_before_the_old_one_is_deleted(build, monkeypatch):
    monkeypatch.setattr(build, "is_installed", lambda name: name not in ("fastapi", "websockets"))
    with pytest.raises(SystemExit) as stop:
        build.check_packages()
    assert "fastapi, websockets" in str(stop.value) and "requirements.txt" in str(stop.value)
    monkeypatch.setattr(build, "is_installed", lambda name: True)
    build.check_packages()


def test_every_setting_the_overlay_saves_survives_a_rebuild(build):
    with open(os.path.join(PROJECT, "overlay", "server.js"), encoding="utf-8") as f:
        saved = re.findall(r"_FILE = path\.join\(__dirname, '([\w-]+\.json)'\)", f.read())
    assert len(saved) == 4
    assert [name for name in saved if f"overlay/{name}" not in build.USER_DATA] == []


@pytest.mark.parametrize("modules_there, expected", [
    (False, [["npm", "ci"], ["npm", "run", "build"]]),
    (True, [["npm", "run", "build"]])])
def test_the_web_ui_is_always_built_from_the_sources(build, monkeypatch, modules_there, expected):
    ran = []
    monkeypatch.setattr(build.shutil, "which", lambda name: "npm" if name == "npm" else None)
    monkeypatch.setattr(build.os.path, "isdir", lambda path: modules_there)
    monkeypatch.setattr(build.subprocess, "run", lambda cmd, **kw: ran.append([c for c in cmd if not c.startswith("--")]))
    build.build_web_ui()
    assert ran == expected


def test_the_app_starts_without_a_console_and_with_its_icon(build):
    program = build.made["executables"][0]
    assert program["base"] == "gui"                    # "Win32GUI" is refused by cx_Freeze 8 on Python 3.13
    with open(program["icon"], "rb") as f:
        head = f.read(6)
    assert head[:4] == b"\x00\x00\x01\x00" and head[4] >= 6            # an .ico with every size Windows asks for
    assert {"app_window", "bug_log", "presence", "support", "taskbar"} <= set(build.build_exe_options["includes"])
    assert (program["icon"], "app-icon.ico") in build.include_files()         # the taskbar takes it from there


def test_the_overlay_window_is_installed_into_the_build(build, monkeypatch, tmp_path):
    """Without it every user would need Node.js and a 370 MB download."""
    monkeypatch.setattr(build, "BASE_DIR", str(tmp_path))
    electron = tmp_path / "overlay" / "janela" / "node_modules" / "electron"
    monkeypatch.setattr(build.shutil, "which", lambda name: name if name in ("npm", "node") else None)
    ran = []

    def run(cmd, cwd=None, check=False):
        ran.append([os.path.basename(c) for c in cmd if not c.startswith("--")])
        if "ci" in cmd:
            electron.mkdir(parents=True)               # npm ci does not fetch the program itself
        else:
            (electron / "path.txt").write_text("electron.exe")
    monkeypatch.setattr(build.subprocess, "run", run)
    build.install_overlay_window()
    assert ran == [["npm", "ci"], ["node", "install.js"]]
    build.install_overlay_window()
    assert len(ran) == 2                               # there already


def test_the_release_zip_holds_nothing_of_the_builder(build, monkeypatch, tmp_path):
    """Recordings, settings and bug logs of the previous build are put back after the zip is made."""
    target, keep = tmp_path / "build" / "F1RaceEngineer", tmp_path / "build" / "_keep"
    monkeypatch.setattr(build, "TARGET_DIR", str(target))
    monkeypatch.setattr(build, "KEEP_DIR", str(keep))
    target.mkdir(parents=True)
    (target / "bug-log.txt").write_text("mine")
    build.set_user_data_aside()
    (target / "F1RaceEngineer.exe").write_text("app")
    path = build.make_zip()
    build.put_user_data_back()
    import zipfile
    assert [n for n in zipfile.ZipFile(path).namelist() if not n.endswith("/")] == ["F1RaceEngineer/F1RaceEngineer.exe"]
    assert (target / "bug-log.txt").read_text() == "mine"


def test_the_builders_own_files_in_the_source_folder_are_not_shipped(build, monkeypatch, tmp_path):
    """Running the app from source leaves lap caches, overlay layouts and turn maps there; git does not track them."""
    monkeypatch.setattr(build, "BASE_DIR", str(tmp_path))
    for rel in ("backend/data/voice/a.wav", "backend/data/circuit_Austria/_parsed_laps_cache_v3.json",
                "backend/data/circuit_Monza/_parsed_laps_cache_v3.json", "backend/data/circuit_Monza/_sessions_index_v1.json",
                "backend/circuit_data/x_corners.json", "overlay/server.js", "overlay/halo-layouts.json",
                "overlay/curvas/0.json", "overlay/local-assets/logo.svg", "overlay/local-assets/_mine.png",
                "overlay/janela/main.js", "overlay/janela/node_modules/electron/dist/electron.exe", "overlay/run.log",
                "docs/tracks/a.json", "frontend/dist/index.html", "app-icon.ico", "version.txt"):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
    tracked = {"backend/data/voice/a.wav", "backend/data/circuit_Austria/_parsed_laps_cache_v3.json",
               "overlay/server.js", "overlay/local-assets/logo.svg", "overlay/janela/main.js", "overlay/run.log"}
    monkeypatch.setattr(build, "VERSION_FILE", str(tmp_path / "version.txt"))
    monkeypatch.setattr(build, "tracked_files", lambda rel: {t for t in tracked if t.startswith(rel + "/")})
    shipped = {dst.replace(os.sep, "/") for _src, dst in build.include_files()}
    assert {s for s in shipped if s.startswith("backend/data/")} == {
        "backend/data/voice/a.wav", "backend/data/circuit_Austria/_parsed_laps_cache_v3.json"}

    monkeypatch.setattr(build, "TARGET_DIR", str(tmp_path / "out"))
    build.copy_overlay()
    out = tmp_path / "out" / "overlay"
    got = sorted(str(p.relative_to(out)).replace(os.sep, "/") for p in out.rglob("*") if p.is_file())
    assert got == ["janela/main.js", "janela/node_modules/electron/dist/electron.exe", "local-assets/logo.svg", "server.js"]

    monkeypatch.setattr(build, "tracked_files", lambda rel: None)           # no git: everything, as before
    build.copy_overlay()
    assert (out / "halo-layouts.json").exists() and not (out / "run.log").exists()


def test_every_build_is_one_version_up(build, monkeypatch, tmp_path):
    assert build.next_version("1.1.0") == "1.1.1"
    assert build.next_version("1.9.9") == "1.9.10"              # the last number just counts builds
    path = tmp_path / "version.txt"
    monkeypatch.setattr(build, "VERSION_FILE", str(path))
    path.write_text("\ufeff2.0.41\r\n", encoding="utf-8")           # saved by Windows Notepad
    assert build.bump_version() == ("2.0.41", "2.0.42")
    assert build.read_version() == "2.0.42"
    build.write_version("2.0.41")                               # what a failed build does
    assert build.read_version() == "2.0.41"
    assert (str(path), "version.txt") in build.include_files()          # the app reads it beside the .exe
    for wrong in ("", "1.2", "v1.2.3", "1.2.3-beta"):
        path.write_text(wrong, encoding="utf-8")
        with pytest.raises(SystemExit):
            build.read_version()
    path.unlink()
    with pytest.raises(SystemExit):
        build.read_version()


def test_the_app_reads_its_version_from_the_file(monkeypatch, tmp_path):
    sys.path.insert(0, os.path.join(PROJECT, "backend"))
    import bug_log
    assert re.fullmatch(r"\d+\.\d+\.\d+", bug_log.VERSION) and bug_log.VERSION != "0.0.0"
    monkeypatch.setattr(bug_log.app_paths, "PROJECT_DIR", str(tmp_path))
    assert bug_log.read_version() == "0.0.0"                    # no file: still starts
    (tmp_path / "version.txt").write_text("3.4.5\r\n", encoding="utf-8")
    assert bug_log.read_version() == "3.4.5"
    (tmp_path / "version.txt").write_text("three", encoding="utf-8")
    assert bug_log.read_version() == "0.0.0"


def test_the_build_says_which_commit_it_is(build, monkeypatch):
    assert re.match(r"build [0-9a-f]{7,}|build of an unknown commit", build.build_info())
    monkeypatch.setattr(build.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError("no git")))
    assert "unknown commit" in build.build_info()
