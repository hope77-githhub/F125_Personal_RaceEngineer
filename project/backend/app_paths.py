"""
Where the app's files live.

From source, the root is the project folder (project/). In the cx_Freeze build (setup.py), the code is
compiled into lib/, so __file__ no longer points next to the data. The build copies the files into the
same layout beside the .exe (backend/data, backend/circuit_data, docs/tracks, frontend/dist, overlay), and
the root becomes the .exe's folder.
"""
import os
import sys

if getattr(sys, "frozen", False):
    PROJECT_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BACKEND_DIR = os.path.join(PROJECT_DIR, "backend")
DATA_DIR = os.path.join(BACKEND_DIR, "data")                  # voice clips, recordings, lap caches
CIRCUIT_DATA_DIR = os.path.join(BACKEND_DIR, "circuit_data")  # official corner maps (*_corners.json)
DOCS_DIR = os.path.join(PROJECT_DIR, "docs")                  # racing lines (tracks/), debug_payload.json
FRONTEND_DIST = os.path.join(PROJECT_DIR, "frontend", "dist")
OVERLAY_DIR = os.path.join(PROJECT_DIR, "overlay")
