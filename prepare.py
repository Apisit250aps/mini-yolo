# ./env/Scripts/python.exe
"""
YOLO Dataset Preparation Tool
Entry point — run this file to start the application.
"""
import sys
import os
import subprocess

# Silence OpenCV backend warnings (DSHOW scan noise) before cv2 is imported
os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")

# ── Auto-bootstrap: re-launch with venv Python if needed ─────────────────────
_ROOT = os.path.dirname(os.path.abspath(__file__))
_VENV_PYTHON = os.path.join(_ROOT, "env", "Scripts", "python.exe")

def _in_venv() -> bool:
    """Return True if the current interpreter is the project venv."""
    current = os.path.abspath(sys.executable)
    target = os.path.abspath(_VENV_PYTHON)
    return current.lower() == target.lower()

if not _in_venv() and os.path.exists(_VENV_PYTHON):
    # Re-launch this script with the venv interpreter and exit
    result = subprocess.run([_VENV_PYTHON] + sys.argv)
    sys.exit(result.returncode)
# ─────────────────────────────────────────────────────────────────────────────

# Ensure the workspace root is on the path
sys.path.insert(0, _ROOT)

from prepare.app import App

if __name__ == "__main__":
    app = App()
    app.run()
