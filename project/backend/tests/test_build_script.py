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
    fake.setup, fake.Executable = (lambda **kw: None), (lambda **kw: kw)
    monkeypatch.setitem(sys.modules, "cx_Freeze", fake)
    monkeypatch.setattr(sys, "argv", ["setup.py"])
    monkeypatch.setattr(sys, "path", list(sys.path))
    spec = importlib.util.spec_from_file_location("f1_setup", os.path.join(PROJECT, "setup.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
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
