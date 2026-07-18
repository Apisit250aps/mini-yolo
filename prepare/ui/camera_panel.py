"""
prepare/ui/camera_panel.py
Live camera preview widget using PIL → ImageTk.
"""
import tkinter as tk
from typing import Optional

import cv2
from PIL import Image, ImageTk


BG = "#1a1a2e"
PANEL_BG = "#0d1b2a"
MUTED = "#8892a4"


class CameraPanel(tk.Frame):
    """
    Displays a continuous live feed from a Camera instance.
    Receives frames via an update_frame() call (driven by the camera callback).
    Uses after() to schedule UI updates on the main thread.
    """

    def __init__(self, parent, width: int = 640, height: int = 480, **kwargs):
        super().__init__(parent, bg=PANEL_BG, **kwargs)
        self.preview_w = width
        self.preview_h = height
        self._photo: Optional[ImageTk.PhotoImage] = None
        self._pending_frame = None
        self._build()

    # ------------------------------------------------------------------ #
    # Build
    # ------------------------------------------------------------------ #

    def _build(self) -> None:
        self._canvas = tk.Canvas(
            self,
            width=self.preview_w,
            height=self.preview_h,
            bg=PANEL_BG,
            highlightthickness=0,
        )
        self._canvas.pack(padx=0, pady=0)

        # Placeholder text until camera opens
        self._canvas.create_text(
            self.preview_w // 2,
            self.preview_h // 2,
            text="📷  Initialising camera…",
            fill=MUTED,
            font=("Segoe UI", 13),
            tags="placeholder",
        )

        # Status bar below the canvas
        self._status = tk.Label(
            self,
            text="No camera",
            bg=PANEL_BG,
            fg=MUTED,
            font=("Segoe UI", 8),
            anchor="w",
        )
        self._status.pack(fill="x", padx=6, pady=(2, 4))

    # ------------------------------------------------------------------ #
    # Public API (called from camera callback — runs in background thread)
    # ------------------------------------------------------------------ #

    def update_frame(self, bgr_frame) -> None:
        """Store the latest frame; the Tk loop will pick it up."""
        self._pending_frame = bgr_frame

    def poll(self) -> None:
        """
        Must be called repeatedly from the Tk main thread (via root.after).
        Draws the latest pending frame onto the canvas.
        """
        frame = self._pending_frame
        if frame is not None:
            self._pending_frame = None
            self._draw(frame)

    def set_status(self, text: str) -> None:
        self._status.configure(text=text)

    # ------------------------------------------------------------------ #
    # Internal drawing
    # ------------------------------------------------------------------ #

    def _draw(self, bgr_frame) -> None:
        # Resize to fit canvas
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb)
        img = img.resize((self.preview_w, self.preview_h), Image.Resampling.BILINEAR)

        self._photo = ImageTk.PhotoImage(img)
        self._canvas.delete("placeholder")
        self._canvas.create_image(0, 0, anchor="nw", image=self._photo, tags="feed")
