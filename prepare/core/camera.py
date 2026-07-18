"""
prepare/core/camera.py
Manages OpenCV VideoCapture: scanning available cameras, opening/closing streams.

On Windows, cv2.CAP_DSHOW can raise hard C++ exceptions on some indices which
kill the process. We therefore try the default backend first and fall back to
DSHOW only if the default does not open the device.
"""
import os
import cv2
import threading
from typing import Optional, List, Callable

# Suppress OpenCV log spam globally (before any VideoCapture is created)
os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")


def _try_open(index: int) -> Optional[cv2.VideoCapture]:
    """
    Try opening camera at `index` using the safest available backend.
    Returns an opened VideoCapture or None.
    Tries the default backend first (avoids DSHOW C++ crash on bad indices),
    then DSHOW as a fallback.
    """
    # 1. Default backend (MSMF on Windows – safe, no hard crashes)
    cap = cv2.VideoCapture(index)
    if cap.isOpened():
        return cap
    cap.release()

    # 2. DSHOW fallback (suppress OpenCV warnings via environment flag)
    try:
        cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if cap.isOpened():
            return cap
        cap.release()
    except Exception:
        pass

    return None


def scan_cameras(max_index: int = 5) -> List[int]:
    """
    Scan camera indices 0..max_index and return those that open successfully.
    Runs with the safe _try_open helper; call in a background thread.
    Limit max_index to 5 (default) to keep scan time short.
    """
    available = []
    for i in range(max_index + 1):
        cap = _try_open(i)
        if cap is not None:
            available.append(i)
            cap.release()
    return available if available else [0]


class Camera:
    """
    Wraps an OpenCV VideoCapture.  Delivers frames to a callback at ~30 fps
    via a daemon thread so the main UI thread stays responsive.
    """

    def __init__(self, index: int = 0, width: int = 640, height: int = 480):
        self.index = index
        self.width = width
        self.height = height
        self._cap: Optional[cv2.VideoCapture] = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._frame_callbacks: List[Callable] = []
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def add_frame_callback(self, cb: Callable) -> None:
        """Register a callback(frame: np.ndarray) called for every new frame."""
        self._frame_callbacks.append(cb)

    def open(self) -> bool:
        """Open the camera and start the frame-delivery thread."""
        cap = _try_open(self.index)
        if cap is None:
            return False

        self._cap = cap
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return True

    def close(self) -> None:
        """Stop the frame thread and release the camera."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)
        if self._cap:
            self._cap.release()
            self._cap = None

    def read_frame(self):
        """
        Read a single frame synchronously (used for capture).
        Returns np.ndarray or None.
        """
        with self._lock:
            if self._cap and self._cap.isOpened():
                ret, frame = self._cap.read()
                return frame if ret else None
        return None

    def switch(self, index: int) -> bool:
        """Close current camera and open a different one."""
        self.close()
        self.index = index
        return self.open()

    # ------------------------------------------------------------------ #
    # Internal
    # ------------------------------------------------------------------ #

    def _loop(self) -> None:
        while self._running:
            with self._lock:
                if self._cap is None or not self._cap.isOpened():
                    break
                ret, frame = self._cap.read()
            if ret:
                for cb in self._frame_callbacks:
                    try:
                        cb(frame)
                    except Exception:
                        pass
