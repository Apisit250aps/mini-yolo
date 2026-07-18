"""
prepare/ui/control_panel.py
Bottom control bar: camera selector, capture buttons, stats, finalize.
"""
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Callable, List, Optional

BG = "#1a1a2e"
PANEL_BG = "#16213e"
ACCENT = "#e94560"
ACCENT2 = "#0f3460"
TEXT = "#eaeaea"
MUTED = "#8892a4"
GREEN = "#27ae60"
RED = "#e74c3c"
ORANGE = "#e67e22"


def _btn(parent, text, cmd, bg=ACCENT2, fg=TEXT, **kw):
    b = tk.Button(
        parent,
        text=text,
        command=cmd,
        bg=bg,
        fg=fg,
        activebackground=ACCENT,
        activeforeground="white",
        relief="flat",
        font=("Segoe UI", 10, "bold"),
        cursor="hand2",
        **kw,
    )
    return b


class ControlPanel(tk.Frame):
    """
    Houses:
    - Camera index dropdown + Refresh button
    - Capture / Burst / Record buttons
    - Stats counter
    - Import video button
    - Finalize button
    """

    def __init__(
        self,
        parent,
        on_camera_change: Callable[[int], None] = None,
        on_single: Callable[[], None] = None,
        on_burst_start: Callable[[], None] = None,
        on_burst_stop: Callable[[], None] = None,
        on_record_toggle: Callable[[], None] = None,
        on_import_video: Callable[[str], None] = None,
        on_finalize: Callable[[], None] = None,
        on_annotate: Callable[[], None] = None,
        on_manage: Callable[[], None] = None,
        camera_indices: List[int] = None,
        **kwargs,
    ):
        super().__init__(parent, bg=PANEL_BG, **kwargs)

        self._on_camera_change = on_camera_change or (lambda _: None)
        self._on_single = on_single or (lambda: None)
        self._on_burst_start = on_burst_start or (lambda: None)
        self._on_burst_stop = on_burst_stop or (lambda: None)
        self._on_record_toggle = on_record_toggle or (lambda: None)
        self._on_import_video = on_import_video or (lambda _: None)
        self._on_finalize = on_finalize or (lambda: None)
        self._on_annotate = on_annotate or (lambda: None)
        self._on_manage   = on_manage   or (lambda: None)

        self._camera_indices = camera_indices or [0]
        self._is_recording = False
        self._stat_var = tk.StringVar(value="Staged: 0  |  Train: 0  |  Val: 0")
        self._cam_var = tk.StringVar()

        self._build()

    # ------------------------------------------------------------------ #
    # Build
    # ------------------------------------------------------------------ #

    def _build(self) -> None:
        # ── Row 1: Camera selector ──────────────────────────────────────
        row1 = tk.Frame(self, bg=PANEL_BG)
        row1.pack(fill="x", padx=12, pady=(10, 4))

        tk.Label(row1, text="📷 Camera:", bg=PANEL_BG, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="left", padx=(0, 6))

        self._cam_combo = ttk.Combobox(
            row1,
            textvariable=self._cam_var,
            state="readonly",
            width=10,
            font=("Segoe UI", 9),
        )
        self._cam_combo.pack(side="left", padx=(0, 6))
        self._cam_combo.bind("<<ComboboxSelected>>", self._on_cam_select)
        self._refresh_cam_list()

        refresh_btn = _btn(row1, "⟳ Scan", self._scan_cameras, bg=ACCENT2)
        refresh_btn.pack(side="left", ipadx=8, ipady=3)

        # Frame step for burst / record
        tk.Label(row1, text="   Frame step:", bg=PANEL_BG, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="left", padx=(12, 4))
        self._step_var = tk.IntVar(value=5)
        step_spin = tk.Spinbox(
            row1, from_=1, to=30, textvariable=self._step_var, width=4,
            bg="#0d1b2a", fg=TEXT, buttonbackground=ACCENT2,
            relief="flat", font=("Segoe UI", 9),
        )
        step_spin.pack(side="left")

        # ── Row 2: Capture buttons ──────────────────────────────────────
        row2 = tk.Frame(self, bg=PANEL_BG)
        row2.pack(fill="x", padx=12, pady=(4, 2))

        # Single shot
        self._cap_btn = _btn(row2, "📸 Capture", self._on_single, bg=ACCENT2)
        self._cap_btn.pack(side="left", ipadx=14, ipady=8, padx=(0, 6))

        # Burst (hold)
        self._burst_btn = _btn(row2, "🖐 Hold Burst", None, bg=ACCENT2)
        self._burst_btn.pack(side="left", ipadx=10, ipady=8, padx=(0, 6))
        self._burst_btn.bind("<ButtonPress-1>", lambda _: self._on_burst_start())
        self._burst_btn.bind("<ButtonRelease-1>", lambda _: self._on_burst_stop())

        # Record toggle
        self._rec_btn = _btn(row2, "⏺ Record", self._toggle_record, bg="#1a1a2e")
        self._rec_btn.pack(side="left", ipadx=12, ipady=8, padx=(0, 6))

        # Import video
        imp_btn = _btn(row2, "📂 Import Video", self._import_video, bg=ACCENT2)
        imp_btn.pack(side="left", ipadx=10, ipady=8, padx=(0, 6))

        # ── Row 3: Dataset action buttons ───────────────────────────────
        row3 = tk.Frame(self, bg=PANEL_BG)
        row3.pack(fill="x", padx=12, pady=(2, 4))

        # Annotate
        ann_btn = _btn(row3, "✏️  Annotate", self._on_annotate, bg="#8e44ad", fg="white")
        ann_btn.pack(side="left", ipadx=14, ipady=8, padx=(0, 6))

        # Manage dataset
        mgn_btn = _btn(row3, "🗂  Manage", self._on_manage, bg="#2c3e50", fg="white")
        mgn_btn.pack(side="left", ipadx=14, ipady=8, padx=(0, 6))

        # Finalize (right-aligned)
        fin_btn = _btn(
            row3, "✅  Finalize Dataset", self._on_finalize,
            bg=GREEN, fg="white"
        )
        fin_btn.pack(side="right", ipadx=14, ipady=8)

        # ── Row 4: Stats ─────────────────────────────────────────────────
        row3 = tk.Frame(self, bg=PANEL_BG)
        row3.pack(fill="x", padx=12, pady=(0, 10))
        tk.Label(
            row3,
            textvariable=self._stat_var,
            bg=PANEL_BG,
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(side="left")

    # ------------------------------------------------------------------ #
    # Camera helpers
    # ------------------------------------------------------------------ #

    def _refresh_cam_list(self) -> None:
        values = [str(i) for i in self._camera_indices]
        self._cam_combo["values"] = values
        if values:
            self._cam_combo.current(0)
            self._cam_var.set(values[0])

    def _scan_cameras(self) -> None:
        from prepare.core.camera import scan_cameras
        def _scan():
            indices = scan_cameras()
            self._camera_indices = indices
            self._cam_combo["values"] = [str(i) for i in indices]
            if indices:
                self._cam_combo.current(0)
                self._cam_var.set(str(indices[0]))
                self._on_camera_change(indices[0])
        threading.Thread(target=_scan, daemon=True).start()

    def _on_cam_select(self, _event=None) -> None:
        try:
            idx = int(self._cam_var.get())
            self._on_camera_change(idx)
        except ValueError:
            pass

    # ------------------------------------------------------------------ #
    # Record toggle
    # ------------------------------------------------------------------ #

    def _toggle_record(self) -> None:
        self._is_recording = not self._is_recording
        if self._is_recording:
            self._rec_btn.configure(bg=RED, text="⏹ Stop Rec")
        else:
            self._rec_btn.configure(bg="#1a1a2e", text="⏺ Record")
        self._on_record_toggle()

    def force_stop_record(self) -> None:
        """Called externally to sync button state if recording stopped elsewhere."""
        self._is_recording = False
        self._rec_btn.configure(bg="#1a1a2e", text="⏺ Record")

    # ------------------------------------------------------------------ #
    # Import video
    # ------------------------------------------------------------------ #

    def _import_video(self) -> None:
        path = filedialog.askopenfilename(
            title="Select video file",
            filetypes=[("Video files", "*.mp4 *.avi *.mov *.mkv"), ("All files", "*.*")],
        )
        if path:
            self._on_import_video(path)

    # ------------------------------------------------------------------ #
    # Stats
    # ------------------------------------------------------------------ #

    def update_stats(self, staged: int, train: int, val: int) -> None:
        self._stat_var.set(
            f"Staged: {staged}  |  Train: {train}  |  Val: {val}"
        )

    @property
    def frame_step(self) -> int:
        return self._step_var.get()
