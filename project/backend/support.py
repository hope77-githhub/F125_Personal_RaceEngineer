"""The account number of the coffee support notice (frontend/src/SupportNotice.jsx).

It is typed into project/support.txt (a copy of support.example.txt), on the line `account =`. That file stays out of
the repository and out of the web bundle (frontend/dist is committed): the page asks for the number when it opens, so a
change shows after a reload. No file or nothing after the `=`: no notice."""
import os

import app_paths

FILE = os.path.join(app_paths.PROJECT_DIR, "support.txt")     # in the cx_Freeze build: beside the .exe


def account(path=None):
    try:
        with open(path or FILE, encoding="utf-8-sig") as f:
            for line in f:
                name, _, value = line.partition("=")
                if name.strip() == "account":
                    return value.strip()
    except (OSError, UnicodeDecodeError):
        pass
    return ""
