"""
prepare/app.py
Main application window — wires Camera, DatasetManager, CaptureController,
and all UI panels together.
"""

import threading
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

from prepare.core.camera import Camera, scan_cameras
from prepare.core.dataset import DatasetManager
from prepare.core.capture import CaptureController
from prepare.core.extractor import extract_frames
from prepare.ui.class_panel import ClassPanel
from prepare.ui.camera_panel import CameraPanel
from prepare.ui.control_panel import ControlPanel
from prepare.ui.annotate_window import AnnotateWindow
from prepare.ui.manage_window import ManageWindow

# ─── Theme colours ────────────────────────────────────────────────────────────
BG = "#1a1a2e"
PANEL_BG = "#16213e"
ACCENT = "#e94560"
TEXT = "#eaeaea"
MUTED = "#8892a4"

PREVIEW_W = 640
PREVIEW_H = 480
POLL_MS = 33  # ~30 fps UI refresh


class App:
    """
    Root Tk window.  Owns the Camera, DatasetManager, and CaptureController.
    Delegates UI construction to the three panel classes.
    """

    def __init__(self, dataset_root: str = "dataset"):
        self._root = tk.Tk()
        self._root.title("🎯  YOLO Dataset Collector")
        self._root.configure(bg=BG)
        self._root.resizable(False, False)

        self._apply_theme()

        # ── Core objects ──────────────────────────────────────────────
        self._dataset = DatasetManager(root=dataset_root)
        self._camera = Camera(index=0, width=PREVIEW_W, height=PREVIEW_H)
        self._capture = CaptureController(self._camera, self._dataset)
        self._capture.on_saved(self._on_images_saved)

        # ── Build UI ──────────────────────────────────────────────────
        self._build_header()
        self._build_main()

        # ── Restore existing classes ───────────────────────────────────
        existing = self._dataset.discover_classes()
        if existing:
            self._class_panel.set_classes(existing)
            self._title_status.configure(
                text=f"Loaded {len(existing)} class(es) from dataset"
            )

        # ── Open camera ───────────────────────────────────────────────
        self._camera.add_frame_callback(self._cam_panel.update_frame)
        self._open_camera(0)

        # ── Kick off UI poll loop ─────────────────────────────────────
        self._root.after(POLL_MS, self._poll)
        self._root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------ #
    # Theme
    # ------------------------------------------------------------------ #

    def _apply_theme(self) -> None:
        style = ttk.Style(self._root)
        style.theme_use("clam")
        style.configure(".", background=BG, foreground=TEXT, fieldbackground="#0d1b2a")
        style.configure("Panel.TFrame", background=PANEL_BG)
        style.configure(
            "TCombobox",
            fieldbackground="#0d1b2a",
            background=PANEL_BG,
            foreground=TEXT,
            selectbackground=ACCENT,
            selectforeground="white",
        )
        style.map("TCombobox", fieldbackground=[("readonly", "#0d1b2a")])

    # ------------------------------------------------------------------ #
    # UI construction
    # ------------------------------------------------------------------ #

    def _build_header(self) -> None:
        header = tk.Frame(self._root, bg=ACCENT, height=48)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="  🎯  YOLO Dataset Collector",
            bg=ACCENT,
            fg="white",
            font=("Segoe UI", 14, "bold"),
            anchor="w",
        ).pack(side="left", padx=16, pady=8)

        self._title_status = tk.Label(
            header,
            text="",
            bg=ACCENT,
            fg="white",
            font=("Segoe UI", 10),
            anchor="e",
        )
        self._title_status.pack(side="right", padx=16)

    def _build_main(self) -> None:
        content = tk.Frame(self._root, bg=BG)
        content.pack(fill="both", expand=True)

        # ── Left panel: class labels ──────────────────────────────────
        left = tk.Frame(content, bg=PANEL_BG, width=240)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        self._class_panel = ClassPanel(
            left,
            on_class_change=self._on_class_change,
            style="Panel.TFrame",
        )
        self._class_panel.pack(fill="both", expand=True)

        # Thin divider
        tk.Frame(content, bg=ACCENT, width=2).pack(side="left", fill="y")

        # ── Right side: camera preview + controls ─────────────────────
        right = tk.Frame(content, bg=BG)
        right.pack(side="left", fill="both", expand=True)

        self._cam_panel = CameraPanel(right, width=PREVIEW_W, height=PREVIEW_H)
        self._cam_panel.pack(fill="both", expand=True)

        # Thin divider
        tk.Frame(right, bg=PANEL_BG, height=2).pack(fill="x")

        # Scan cameras first (fast, only indices)
        initial_cams = [0]

        self._ctrl_panel = ControlPanel(
            right,
            on_camera_change=self._open_camera,
            on_single=self._do_single,
            on_burst_start=self._do_burst_start,
            on_burst_stop=self._do_burst_stop,
            on_record_toggle=self._do_record_toggle,
            on_import_video=self._do_import_video,
            on_finalize=self._do_finalize,
            on_annotate=self._do_annotate,
            on_manage=self._do_manage,
            camera_indices=initial_cams,
        )
        self._ctrl_panel.pack(fill="x")

        # Kick off background camera scan
        threading.Thread(target=self._bg_scan_cameras, daemon=True).start()

    # ------------------------------------------------------------------ #
    # Camera
    # ------------------------------------------------------------------ #

    def _bg_scan_cameras(self) -> None:
        indices = scan_cameras()
        self._root.after(
            0,
            lambda: self._ctrl_panel._cam_combo.configure(
                values=[str(i) for i in indices]
            ),
        )

    def _open_camera(self, index: int) -> None:
        was_open = self._camera._cap is not None
        if was_open:
            self._camera.close()
        ok = self._camera.switch(index) if was_open else self._camera.open()
        status = f"Camera {index} ✔" if ok else f"Camera {index} ✘ (not found)"
        self._cam_panel.set_status(status)
        self._title_status.configure(text=status)

    # ------------------------------------------------------------------ #
    # Capture actions
    # ------------------------------------------------------------------ #

    def _active_class(self) -> str:
        return self._class_panel.active_class

    def _do_single(self) -> None:
        cls = self._active_class()
        if not cls:
            messagebox.showwarning(
                "No class", "Please add and select a class label first."
            )
            return
        ok = self._capture.single(cls)
        if not ok:
            messagebox.showerror("Error", "Could not read frame from camera.")

    def _do_burst_start(self) -> None:
        cls = self._active_class()
        if cls:
            self._capture.start_burst(cls)

    def _do_burst_stop(self) -> None:
        self._capture.stop_burst()

    def _do_record_toggle(self) -> None:
        if self._capture.is_recording:
            video_path = self._capture.stop_record()
            self._cam_panel.set_status("Processing video…")
            if video_path:
                self._extract_video_async(video_path)
        else:
            cls = self._active_class()
            if not cls:
                messagebox.showwarning(
                    "No class", "Select a class label before recording."
                )
                self._ctrl_panel.force_stop_record()
                return
            path = self._capture.start_record(cls)
            self._cam_panel.set_status(f"Recording → {Path(path).name}")

    def _do_import_video(self, path: str) -> None:
        cls = self._active_class()
        if not cls:
            messagebox.showwarning(
                "No class", "Select a class label before importing video."
            )
            return
        self._cam_panel.set_status(f"Extracting frames from {Path(path).name}…")
        self._extract_video_async(path, cls)

    def _extract_video_async(self, video_path: str, class_name: str = "") -> None:
        cls = class_name or self._active_class()
        step = self._ctrl_panel.frame_step

        def _run():
            try:
                n = extract_frames(video_path, cls, self._dataset, frame_step=step)
                self._root.after(
                    0,
                    lambda: self._cam_panel.set_status(f"Extracted {n} frames → {cls}"),
                )
                self._root.after(0, self._refresh_stats)
            except Exception as e:
                self._root.after(
                    0,
                    lambda: messagebox.showerror(
                        "Error", str(e.add_note("Failed to extract frames from video."))  # noqa: F821
                    ),
                )

        threading.Thread(target=_run, daemon=True).start()

    # ------------------------------------------------------------------ #
    # Manage
    # ------------------------------------------------------------------ #

    def _do_manage(self) -> None:
        ManageWindow(self._root, dataset_root="dataset")

    # ------------------------------------------------------------------ #
    # Annotate
    # ------------------------------------------------------------------ #

    def _do_annotate(self) -> None:
        classes = self._class_panel.classes
        if not classes:
            messagebox.showwarning(
                "No classes",
                "Add at least one class label before annotating.",
            )
            return
        AnnotateWindow(self._root, dataset_root="dataset", class_names=classes)

    # ------------------------------------------------------------------ #
    # Finalize
    # ------------------------------------------------------------------ #

    def _do_finalize(self) -> None:
        classes = self._class_panel.classes
        if not classes:
            messagebox.showwarning("No classes", "Add at least one class label.")
            return

        # Check any staged images exist
        total_staged = sum(self._dataset.staged_count(c) for c in classes)
        if total_staged == 0:
            messagebox.showwarning("Nothing to finalize", "No staged images found.")
            return

        if not messagebox.askyesno(
            "Finalize Dataset",
            f"Split {total_staged} staged images (80 / 20) into train / val?\n"
            "data.yaml will be written.",
        ):
            return

        summary = self._dataset.finalize(classes)
        self._refresh_stats()

        lines = ["Dataset finalized ✔\n"]
        for cls, s in summary.items():
            lines.append(f"  {cls}: train={s['train']}  val={s['val']}")
        messagebox.showinfo("Done", "\n".join(lines))

    # ------------------------------------------------------------------ #
    # Stats / callbacks
    # ------------------------------------------------------------------ #

    def _on_class_change(self, classes) -> None:
        self._refresh_stats()

    def _on_images_saved(self, count: int) -> None:
        self._root.after(0, self._refresh_stats)

    def _refresh_stats(self) -> None:
        classes = self._class_panel.classes
        staged = sum(self._dataset.staged_count(c) for c in classes)
        totals = self._dataset.total_counts()
        self._ctrl_panel.update_stats(staged, totals["train"], totals["val"])

    # ------------------------------------------------------------------ #
    # Poll loop & lifecycle
    # ------------------------------------------------------------------ #

    def _poll(self) -> None:
        self._cam_panel.poll()
        self._root.after(POLL_MS, self._poll)

    def _on_close(self) -> None:
        self._capture.stop_burst()
        if self._capture.is_recording:
            self._capture.stop_record()
        self._camera.close()
        self._root.destroy()

    # ------------------------------------------------------------------ #
    # Entry point
    # ------------------------------------------------------------------ #

    def run(self) -> None:
        self._root.mainloop()
