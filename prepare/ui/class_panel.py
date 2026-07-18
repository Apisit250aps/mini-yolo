"""
prepare/ui/class_panel.py
Left-side panel for managing YOLO class labels.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Callable, List


# ─── Colour palette (matches app theme) ────────────────────────────────────
BG = "#1a1a2e"
PANEL_BG = "#16213e"
ACCENT = "#e94560"
ACCENT2 = "#0f3460"
TEXT = "#eaeaea"
MUTED = "#8892a4"
ENTRY_BG = "#0d1b2a"
TAG_BG = "#0f3460"
TAG_ACTIVE = "#e94560"


class ClassPanel(ttk.Frame):
    """
    Displays a list of class labels with add / remove controls
    and a dropdown to select the *active* class for capture.
    """

    def __init__(
        self,
        parent,
        on_class_change: Callable[[List[str]], None] = None, # type: ignore
        **kwargs,
    ):
        super().__init__(parent, **kwargs)
        self._on_change = on_class_change or (lambda _: None)
        self._classes: List[str] = []
        self._tag_buttons: dict = {}
        self._active_var = tk.StringVar()

        self._build()

    # ------------------------------------------------------------------ #
    # Build UI
    # ------------------------------------------------------------------ #

    def _build(self) -> None:
        self.configure(style="Panel.TFrame")

        # Title
        title = tk.Label(
            self,
            text="🏷  Class Labels",
            bg=PANEL_BG,
            fg=ACCENT,
            font=("Segoe UI", 12, "bold"),
            anchor="w",
        )
        title.pack(fill="x", padx=12, pady=(14, 6))

        # Tag container (scrollable)
        self._tag_frame = tk.Frame(self, bg=PANEL_BG)
        self._tag_frame.pack(fill="both", expand=True, padx=10)

        # Add-class entry row
        add_row = tk.Frame(self, bg=PANEL_BG)
        add_row.pack(fill="x", padx=10, pady=8)

        self._entry_var = tk.StringVar()
        entry = tk.Entry(
            add_row,
            textvariable=self._entry_var,
            bg=ENTRY_BG,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            font=("Segoe UI", 10),
        )
        entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 6))
        entry.bind("<Return>", lambda _: self._add_class())

        add_btn = tk.Button(
            add_row,
            text="＋ Add",
            bg=ACCENT,
            fg="white",
            activebackground="#c73652",
            activeforeground="white",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            command=self._add_class,
        )
        add_btn.pack(side="left", ipady=5, ipadx=8)

        # Separator
        sep = tk.Frame(self, bg=ACCENT2, height=1)
        sep.pack(fill="x", padx=10, pady=(0, 8))

        # Active class selector
        active_label = tk.Label(
            self,
            text="Active class",
            bg=PANEL_BG,
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w",
        )
        active_label.pack(fill="x", padx=12)

        self._active_combo = ttk.Combobox(
            self,
            textvariable=self._active_var,
            state="readonly",
            font=("Segoe UI", 10),
        )
        self._active_combo.pack(fill="x", padx=10, pady=(2, 12), ipady=4)
        self._active_combo.bind("<<ComboboxSelected>>", lambda _: self._on_change(self._classes))

    # ------------------------------------------------------------------ #
    # Actions
    # ------------------------------------------------------------------ #

    def _add_class(self) -> None:
        name = self._entry_var.get().strip()
        if not name:
            return
        if name in self._classes:
            messagebox.showwarning("Duplicate", f'Class "{name}" already exists.')
            return
        self._classes.append(name)
        self._entry_var.set("")
        self._refresh_tags()
        if len(self._classes) == 1:
            self._active_var.set(name)
        self._on_change(self._classes)

    def _remove_class(self, name: str) -> None:
        if name in self._classes:
            self._classes.remove(name)
        self._refresh_tags()
        # Update active selection
        if self._active_var.get() == name:
            self._active_var.set(self._classes[0] if self._classes else "")
        self._on_change(self._classes)

    def _refresh_tags(self) -> None:
        for widget in self._tag_frame.winfo_children():
            widget.destroy()
        self._tag_buttons.clear()

        for cls in self._classes:
            row = tk.Frame(self._tag_frame, bg=PANEL_BG)
            row.pack(fill="x", pady=2)

            tag = tk.Label(
                row,
                text=f"  {cls}  ",
                bg=TAG_BG,
                fg=TEXT,
                font=("Segoe UI", 10),
                relief="flat",
                anchor="w",
                cursor="hand2",
            )
            tag.pack(side="left", fill="x", expand=True, ipady=4)
            tag.bind("<Button-1>", lambda _, c=cls: self._set_active(c))

            del_btn = tk.Button(
                row,
                text="✕",
                bg=TAG_BG,
                fg=MUTED,
                activebackground=ACCENT,
                activeforeground="white",
                relief="flat",
                font=("Segoe UI", 9),
                cursor="hand2",
                command=lambda c=cls: self._remove_class(c),
            )
            del_btn.pack(side="left", ipadx=6, ipady=4)

            self._tag_buttons[cls] = (row, tag)

        # Update combobox
        self._active_combo["values"] = self._classes
        if self._classes and not self._active_var.get():
            self._active_var.set(self._classes[0])
        elif self._active_var.get() not in self._classes and self._classes:
            self._active_var.set(self._classes[0])

        self._highlight_active()

    def _set_active(self, name: str) -> None:
        self._active_var.set(name)
        self._highlight_active()

    def _highlight_active(self) -> None:
        active = self._active_var.get()
        for cls, (row, tag) in self._tag_buttons.items():
            if cls == active:
                tag.configure(bg=TAG_ACTIVE, fg="white", font=("Segoe UI", 10, "bold"))
            else:
                tag.configure(bg=TAG_BG, fg=TEXT, font=("Segoe UI", 10))

    # ------------------------------------------------------------------ #
    # Public helpers
    # ------------------------------------------------------------------ #

    @property
    def classes(self) -> List[str]:
        return list(self._classes)

    @property
    def active_class(self) -> str:
        return self._active_var.get()

    def set_classes(self, classes: List[str]) -> None:
        """Programmatically set the class list."""
        self._classes = list(classes)
        self._refresh_tags()
        if classes:
            self._active_var.set(classes[0])
        self._on_change(self._classes)
