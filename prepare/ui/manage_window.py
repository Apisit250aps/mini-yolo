"""
prepare/ui/manage_window.py

Dataset Manager window — browse images by class/split, select and delete
images along with their paired label (.txt) files.

Layout
------
┌─────────────────────────────────────────────────────────────┐
│  🗂  Dataset Manager                          train:20 val:5 │
├──────────────────┬──────────────────────────────────────────┤
│ CLASS / SPLIT    │   THUMBNAIL GRID (scrollable)            │
│                  │                                          │
│  ▼ person        │  [img][img][img][img][img]               │
│    • train (20)  │  [img][img][img][img][img]               │
│    • val   ( 5)  │                                          │
│                  │                                          │
│  ▼ cat           │                                          │
│    • train (12)  │                                          │
│    • val   ( 3)  │                                          │
│                  │                                          │
│                  ├──────────────────────────────────────────┤
│                  │  Selected: 3    [Select All] [🗑 Delete] │
└──────────────────┴──────────────────────────────────────────┘
"""
import os
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from typing import List, Dict, Optional, Set, Tuple

from PIL import Image, ImageTk

# ── colours ─────────────────────────────────────────────────────────────────
BG       = "#1a1a2e"
PANEL_BG = "#16213e"
ACCENT   = "#e94560"
ACCENT2  = "#0f3460"
TEXT     = "#eaeaea"
MUTED    = "#8892a4"
ENTRY_BG = "#0d1b2a"
GREEN    = "#27ae60"
RED      = "#e74c3c"

THUMB_SIZE = 96     # px per side
THUMB_PAD  = 6
COLS       = 6      # thumbnails per row

# ── helpers ──────────────────────────────────────────────────────────────────

def _label_for(img_path: Path) -> Optional[Path]:
    """Return the paired label .txt path for an image, or None if not found."""
    parts = img_path.parts
    try:
        i = parts.index("images")
        lbl_parts = parts[:i] + ("labels",) + parts[i + 1:]
        lbl = Path(*lbl_parts).with_suffix(".txt")
        return lbl
    except ValueError:
        return None


# ── Thumbnail cell ────────────────────────────────────────────────────────────

class _ThumbCell(tk.Frame):
    """Single thumbnail tile with a checkbox overlay."""

    def __init__(self, parent, img_path: Path, on_toggle, **kwargs):
        super().__init__(parent, bg=ENTRY_BG, cursor="hand2", **kwargs)
        self.img_path = img_path
        self._on_toggle = on_toggle
        self._selected = False
        self._photo: Optional[ImageTk.PhotoImage] = None

        self._build()
        self.bind("<Button-1>", self._click)
        self._canvas.bind("<Button-1>", self._click)
        self._label.bind("<Button-1>", self._click)

    def _build(self) -> None:
        self._canvas = tk.Canvas(
            self, width=THUMB_SIZE, height=THUMB_SIZE,
            bg=ENTRY_BG, highlightthickness=0
        )
        self._canvas.pack(padx=2, pady=(2, 0))

        self._label = tk.Label(
            self,
            text=self.img_path.name[:14] + "…" if len(self.img_path.name) > 14 else self.img_path.name,
            bg=ENTRY_BG, fg=MUTED,
            font=("Segoe UI", 7),
            wraplength=THUMB_SIZE,
        )
        self._label.pack(pady=(0, 2))

    def load_thumb(self) -> None:
        """Load and display the thumbnail (call from background thread then refresh)."""
        try:
            img = Image.open(self.img_path)
            img.thumbnail((THUMB_SIZE, THUMB_SIZE), Image.Resampling.BILINEAR)
            self._photo = ImageTk.PhotoImage(img)
            self._canvas.create_image(
                THUMB_SIZE // 2, THUMB_SIZE // 2,
                anchor="center", image=self._photo
            )
        except Exception:
            self._canvas.create_text(
                THUMB_SIZE // 2, THUMB_SIZE // 2,
                text="?", fill=MUTED, font=("Segoe UI", 20)
            )

    def set_selected(self, val: bool) -> None:
        self._selected = val
        color = ACCENT if val else ENTRY_BG
        self.configure(bg=color)
        self._canvas.configure(bg=color)
        self._label.configure(bg=color)
        # Draw checkmark
        self._canvas.delete("check")
        if val:
            self._canvas.create_oval(2, 2, 18, 18, fill=ACCENT, outline="", tags="check")
            self._canvas.create_text(10, 10, text="✓", fill="white",
                                     font=("Segoe UI", 9, "bold"), tags="check")

    def _click(self, _event=None) -> None:
        self.set_selected(not self._selected)
        self._on_toggle(self.img_path, self._selected)


# ── Main window ───────────────────────────────────────────────────────────────

class ManageWindow(tk.Toplevel):
    """
    Dataset manager window.

    Parameters
    ----------
    parent       : parent Tk widget
    dataset_root : path to the dataset/ folder
    """

    def __init__(self, parent, dataset_root: str = "dataset"):
        super().__init__(parent)
        self.title("🗂  Dataset Manager")
        self.configure(bg=BG)
        self.resizable(True, True)
        self.minsize(900, 560)

        self._root_path = Path(dataset_root)
        self._selected: Set[Path] = set()

        # {(class_name, split): [Path, ...]}
        self._image_map: Dict[Tuple[str, str], List[Path]] = {}
        self._current_key: Optional[Tuple[str, str]] = None
        self._cells: List[_ThumbCell] = []

        self._build()
        self._scan()

    # ------------------------------------------------------------------ #
    # Build
    # ------------------------------------------------------------------ #

    def _build(self) -> None:
        # ── Header ───────────────────────────────────────────────────
        hdr = tk.Frame(self, bg=ACCENT, height=48)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        tk.Label(hdr, text="  🗂  Dataset Manager", bg=ACCENT, fg="white",
                 font=("Segoe UI", 13, "bold")).pack(side="left", padx=14, pady=8)

        self._hdr_stat = tk.Label(hdr, text="", bg=ACCENT, fg="white",
                                  font=("Segoe UI", 10))
        self._hdr_stat.pack(side="right", padx=14)

        # ── Body ─────────────────────────────────────────────────────
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)

        # Left panel: tree
        left = tk.Frame(body, bg=PANEL_BG, width=200)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        tk.Label(left, text="Classes", bg=PANEL_BG, fg=MUTED,
                 font=("Segoe UI", 9)).pack(anchor="w", padx=12, pady=(10, 4))

        tree_frame = tk.Frame(left, bg=PANEL_BG)
        tree_frame.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        style = ttk.Style()
        style.configure("Manage.Treeview",
                        background=ENTRY_BG, foreground=TEXT,
                        fieldbackground=ENTRY_BG, rowheight=26,
                        font=("Segoe UI", 10))
        style.configure("Manage.Treeview.Heading",
                        background=PANEL_BG, foreground=MUTED)
        style.map("Manage.Treeview",
                  background=[("selected", ACCENT2)],
                  foreground=[("selected", TEXT)])

        self._tree = ttk.Treeview(tree_frame, style="Manage.Treeview",
                                  show="tree", selectmode="browse")
        self._tree.pack(fill="both", expand=True)
        self._tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        # Divider
        tk.Frame(body, bg=ACCENT2, width=2).pack(side="left", fill="y")

        # Right panel
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True)

        # Scrollable thumb grid
        grid_container = tk.Frame(right, bg=BG)
        grid_container.pack(fill="both", expand=True)

        self._canvas = tk.Canvas(grid_container, bg=BG,
                                 highlightthickness=0)
        scrollbar = ttk.Scrollbar(grid_container, orient="vertical",
                                  command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)

        self._grid_frame = tk.Frame(self._canvas, bg=BG)
        self._canvas_window = self._canvas.create_window(
            (0, 0), window=self._grid_frame, anchor="nw"
        )
        self._grid_frame.bind("<Configure>", self._on_grid_resize)
        self._canvas.bind("<Configure>", self._on_canvas_resize)
        self._canvas.bind("<MouseWheel>", self._on_mousewheel)

        # Bottom bar
        bot = tk.Frame(right, bg=PANEL_BG, height=52)
        bot.pack(fill="x", side="bottom")
        bot.pack_propagate(False)

        self._sel_label = tk.Label(bot, text="Selected: 0", bg=PANEL_BG,
                                   fg=MUTED, font=("Segoe UI", 10))
        self._sel_label.pack(side="left", padx=14)

        def _btn(text, cmd, bg=ACCENT2):
            return tk.Button(bot, text=text, command=cmd,
                             bg=bg, fg="white", relief="flat",
                             font=("Segoe UI", 10, "bold"), cursor="hand2",
                             activebackground=ACCENT, activeforeground="white")

        _btn("Select All", self._select_all).pack(side="left", ipadx=10, ipady=6, padx=4)
        _btn("Deselect All", self._deselect_all).pack(side="left", ipadx=10, ipady=6, padx=4)
        _btn("🗑  Delete Selected", self._delete_selected, bg=RED).pack(
            side="right", ipadx=14, ipady=6, padx=14)

        # Placeholder label
        self._placeholder = tk.Label(
            self._grid_frame,
            text="← Select a class and split from the left panel",
            bg=BG, fg=MUTED, font=("Segoe UI", 12),
        )
        self._placeholder.pack(pady=60)

    # ------------------------------------------------------------------ #
    # Scan dataset
    # ------------------------------------------------------------------ #

    def _scan(self) -> None:
        """Populate the tree from the dataset folder (runs in background thread)."""
        def _run():
            image_map: Dict[Tuple[str, str], List[Path]] = {}
            for split in ("train", "val"):
                split_dir = self._root_path / "images" / split
                if not split_dir.exists():
                    continue
                # class subfolders
                for cls_dir in sorted(split_dir.iterdir()):
                    if not cls_dir.is_dir():
                        continue
                    imgs = sorted(
                        p for p in cls_dir.iterdir()
                        if p.suffix.lower() in (".jpg", ".png")
                    )
                    if imgs:
                        image_map[(cls_dir.name, split)] = imgs
                # flat images (no subfolder)
                flat = sorted(
                    p for p in split_dir.iterdir()
                    if p.is_file() and p.suffix.lower() in (".jpg", ".png")
                )
                if flat:
                    image_map[("(unsorted)", split)] = flat

            self._image_map = image_map
            self.after(0, self._populate_tree)

        threading.Thread(target=_run, daemon=True).start()

    def _populate_tree(self) -> None:
        self._tree.delete(*self._tree.get_children())

        # Group by class name
        classes: Dict[str, Dict[str, int]] = {}
        for (cls, split), imgs in self._image_map.items():
            classes.setdefault(cls, {})[split] = len(imgs)

        total_train = total_val = 0
        for cls in sorted(classes):
            node = self._tree.insert("", "end", text=f"  📁 {cls}", open=True)
            for split in ("train", "val"):
                n = classes[cls].get(split, 0)
                if n == 0:
                    continue
                self._tree.insert(node, "end",
                                  text=f"    {split}  ({n})",
                                  values=[cls, split])
                if split == "train":
                    total_train += n
                else:
                    total_val += n

        self._hdr_stat.configure(
            text=f"Total — train: {total_train}  |  val: {total_val}"
        )

    # ------------------------------------------------------------------ #
    # Tree selection → load thumbnails
    # ------------------------------------------------------------------ #

    def _on_tree_select(self, _event=None) -> None:
        sel = self._tree.selection()
        if not sel:
            return
        values = self._tree.item(sel[0], "values")
        if not values or len(values) < 2:
            return
        cls, split = values[0], values[1]
        key = (cls, split)
        if key == self._current_key:
            return
        self._current_key = key
        self._selected.clear()
        self._load_grid(key)

    def _load_grid(self, key: Tuple[str, str]) -> None:
        # Clear old cells
        for w in self._grid_frame.winfo_children():
            w.destroy()
        self._cells.clear()
        self._placeholder = None

        imgs = self._image_map.get(key, [])
        if not imgs:
            lbl = tk.Label(self._grid_frame, text="No images found.",
                           bg=BG, fg=MUTED, font=("Segoe UI", 12))
            lbl.pack(pady=60)
            return

        # Build grid
        for i, img_path in enumerate(imgs):
            row, col = divmod(i, COLS)
            cell = _ThumbCell(self._grid_frame, img_path, self._on_thumb_toggle)
            cell.grid(row=row, column=col, padx=THUMB_PAD, pady=THUMB_PAD)
            self._cells.append(cell)

        self._update_sel_label()
        self._canvas.yview_moveto(0)

        # Load thumbnails in background
        def _load_thumbs():
            for cell in list(self._cells):
                try:
                    cell.load_thumb()
                except Exception:
                    pass
        threading.Thread(target=_load_thumbs, daemon=True).start()

    # ------------------------------------------------------------------ #
    # Selection
    # ------------------------------------------------------------------ #

    def _on_thumb_toggle(self, img_path: Path, selected: bool) -> None:
        if selected:
            self._selected.add(img_path)
        else:
            self._selected.discard(img_path)
        self._update_sel_label()

    def _select_all(self) -> None:
        for cell in self._cells:
            cell.set_selected(True)
            self._selected.add(cell.img_path)
        self._update_sel_label()

    def _deselect_all(self) -> None:
        for cell in self._cells:
            cell.set_selected(False)
        self._selected.clear()
        self._update_sel_label()

    def _update_sel_label(self) -> None:
        self._sel_label.configure(text=f"Selected: {len(self._selected)}")

    # ------------------------------------------------------------------ #
    # Delete
    # ------------------------------------------------------------------ #

    def _delete_selected(self) -> None:
        if not self._selected:
            messagebox.showinfo("Nothing selected",
                                "Click images to select them first.",
                                parent=self)
            return

        n = len(self._selected)
        if not messagebox.askyesno(
            "Confirm Delete",
            f"Delete {n} image(s) and their label file(s)?\n"
            "This cannot be undone.",
            parent=self,
        ):
            return

        deleted = 0
        errors = []
        for img_path in list(self._selected):
            try:
                # Delete image
                img_path.unlink(missing_ok=True)
                # Delete paired label
                lbl = _label_for(img_path)
                if lbl and lbl.exists():
                    lbl.unlink()
                deleted += 1
            except Exception as e:
                errors.append(f"{img_path.name}: {e}")

        self._selected.clear()

        # Refresh
        self._scan()
        if self._current_key:
            # Re-scan and reload current view
            def _reload():
                import time; time.sleep(0.3)
                key = self._current_key
                if key in self._image_map:
                    self.after(0, lambda: self._load_grid(key))
            threading.Thread(target=_reload, daemon=True).start()

        msg = f"Deleted {deleted} image(s) and their label files."
        if errors:
            msg += "\n\nErrors:\n" + "\n".join(errors)
        messagebox.showinfo("Done", msg, parent=self)

    # ------------------------------------------------------------------ #
    # Canvas resize / scroll
    # ------------------------------------------------------------------ #

    def _on_grid_resize(self, _event=None) -> None:
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_canvas_resize(self, event) -> None:
        self._canvas.itemconfig(self._canvas_window, width=event.width)

    def _on_mousewheel(self, event) -> None:
        self._canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
