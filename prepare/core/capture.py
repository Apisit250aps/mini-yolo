"""
prepare/core/capture.py
Capture logic: single-shot, burst (hold), and video recording.
"""
import threading
import time
from typing import Callable, Optional

import cv2

from prepare.core.camera import Camera
from prepare.core.dataset import DatasetManager


class CaptureController:
    """
    Orchestrates three capture modes:
      1. single()   — capture one frame right now.
      2. start_burst() / stop_burst() — capture at `fps` while held.
      3. start_record() / stop_record() — write a .mp4, then extract frames.
    """

    def __init__(
        self,
        camera: Camera,
        dataset: DatasetManager,
        burst_fps: float = 5.0,
    ):
        self._cam = camera
        self._ds = dataset
        self._burst_fps = burst_fps

        # --- burst state ---
        self._burst_running = False
        self._burst_thread: Optional[threading.Thread] = None
        self._burst_counter = 0

        # --- record state ---
        self._recording = False
        self._writer: Optional[cv2.VideoWriter] = None
        self._video_path: Optional[str] = None

        # Callbacks: called after any image(s) are saved
        self._on_saved: list[Callable[[int], None]] = []

    # ------------------------------------------------------------------ #
    # Event subscription
    # ------------------------------------------------------------------ #

    def on_saved(self, cb: Callable[[int], None]) -> None:
        """Register a callback(count) invoked every time image(s) are saved."""
        self._on_saved.append(cb)

    def _notify(self, count: int) -> None:
        for cb in self._on_saved:
            try:
                cb(count)
            except Exception:
                pass

    # ------------------------------------------------------------------ #
    # Single shot
    # ------------------------------------------------------------------ #

    def single(self, class_name: str) -> bool:
        """Capture one frame and save it. Returns True on success."""
        frame = self._cam.read_frame()
        if frame is None:
            return False
        self._ds.save_image(frame, class_name, index=self._next_index(class_name))
        self._notify(1)
        return True

    # ------------------------------------------------------------------ #
    # Burst (hold to capture)
    # ------------------------------------------------------------------ #

    def start_burst(self, class_name: str) -> None:
        if self._burst_running:
            return
        self._burst_running = True
        self._burst_thread = threading.Thread(
            target=self._burst_loop, args=(class_name,), daemon=True
        )
        self._burst_thread.start()

    def stop_burst(self) -> None:
        self._burst_running = False
        if self._burst_thread:
            self._burst_thread.join(timeout=2)

    def _burst_loop(self, class_name: str) -> None:
        interval = 1.0 / self._burst_fps
        while self._burst_running:
            frame = self._cam.read_frame()
            if frame is not None:
                idx = self._next_index(class_name)
                self._ds.save_image(frame, class_name, index=idx)
                self._notify(1)
            time.sleep(interval)

    # ------------------------------------------------------------------ #
    # Video recording
    # ------------------------------------------------------------------ #

    @property
    def is_recording(self) -> bool:
        return self._recording

    def start_record(self, class_name: str, out_dir: str = "dataset/_videos") -> str:
        """
        Start recording to a .mp4 file.
        Returns the output file path so the UI can display it.
        """
        import os
        from prepare.utils.helpers import timestamp

        if self._recording:
            return self._video_path or ""

        os.makedirs(out_dir, exist_ok=True)
        fname = f"{class_name}_{timestamp()}.mp4"
        self._video_path = os.path.join(out_dir, fname)

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self._writer = cv2.VideoWriter(
            self._video_path, fourcc, 20.0, (self._cam.width, self._cam.height)
        )
        self._recording = True

        # Feed live frames into the writer via the camera callback
        self._cam.add_frame_callback(self._record_frame)
        return self._video_path

    def stop_record(self) -> Optional[str]:
        """
        Stop recording.  Returns the path of the saved video, or None.
        """
        if not self._recording:
            return None
        self._recording = False

        # Remove our callback (by flag — the callback checks self._recording)
        if self._writer:
            self._writer.release()
            self._writer = None

        return self._video_path

    def _record_frame(self, frame) -> None:
        if self._recording and self._writer:
            self._writer.write(frame)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    def _next_index(self, class_name: str) -> int:
        return self._ds.staged_count(class_name)
