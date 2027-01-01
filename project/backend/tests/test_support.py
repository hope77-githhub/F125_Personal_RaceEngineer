"""The coffee support notice of the start screen: the account number lives in project/support.txt, which is not in the
repository. Without it there is no notice."""
import os
import subprocess

import pytest

from test_build_script import build  # noqa: F401  (fixture)
from test_server import app_port, main, quiet  # noqa: F401  (fixtures)
import support

PROJECT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PLACEHOLDER = "계좌번호-자리"          # never a number that could be taken for a real one


@pytest.mark.parametrize("text, account", [
    (None, ""),                                           # no file
    ("", ""),
    ("account =\n", ""),
    ("account =    \n", ""),
    (f"account = {PLACEHOLDER}\n", PLACEHOLDER),
    (f"\ufeff# a note\r\n# account = an example\r\n account={PLACEHOLDER} \r\n", PLACEHOLDER),     # Windows Notepad
])
def test_the_account_is_the_one_line_of_the_file(tmp_path, text, account):
    path = tmp_path / "support.txt"
    if text is not None:
        path.write_bytes(text.encode("utf-8"))
    assert support.account(str(path)) == account


def test_a_file_that_cannot_be_read_shows_no_notice(tmp_path):
    (tmp_path / "support.txt").write_bytes(b"account = \xff\xfe\xb0")
    assert support.account(str(tmp_path / "support.txt")) == ""
    assert support.account(str(tmp_path)) == ""           # a folder of that name


def test_the_page_gets_the_number_without_a_restart(monkeypatch, tmp_path, app_port):  # noqa: F811
    import json
    import urllib.request
    path = tmp_path / "support.txt"
    monkeypatch.setattr(support, "FILE", str(path))
    ask = lambda: json.loads(urllib.request.urlopen(f"http://127.0.0.1:{app_port}/api/support", timeout=3).read())
    assert ask() == {"account": ""}
    path.write_text(f"account = {PLACEHOLDER}", encoding="utf-8")
    assert ask() == {"account": PLACEHOLDER}


def test_the_example_is_empty_and_the_real_file_is_kept_out_of_git():
    assert support.account(os.path.join(PROJECT, "support.example.txt")) == ""
    done = subprocess.run(["git", "check-ignore", "-q", "support.txt"], cwd=PROJECT)
    assert done.returncode in (0, 128)                    # 128: not a git checkout


@pytest.mark.parametrize("there", [True, False])
def test_the_build_carries_the_file_when_there_is_one(build, monkeypatch, tmp_path, there):  # noqa: F811
    (tmp_path / "backend" / "circuit_data").mkdir(parents=True)
    if there:
        (tmp_path / "support.txt").write_text(f"account = {PLACEHOLDER}", encoding="utf-8")
    monkeypatch.setattr(build, "BASE_DIR", str(tmp_path))
    assert ((str(tmp_path / "support.txt"), "support.txt") in build.include_files()) == there
