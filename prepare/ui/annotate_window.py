"""
prepare/ui/annotate_window.py

Annotation window: browse dataset images, draw bounding boxes with mouse,
save labels in YOLO format (class_id cx cy w h, normalised 0-1).

Keyboard shortcuts
------------------
  →  / D   : next image
  ←  / A   : previous image
  Z        : undo last box
  Del      : delete selected box
  S        : save current image labels
  Esc      : close window
"""

import tkinter as tk
from tkinter import messagebox
from pathlib import Path
from typing import List, Tuple, Optional

from PIL import Image, ImageTk

# ── colour palette ──────────────────────────────────────────────────────────
BG = "#1a1a2e"
PANEL_BG = "#16213e"
ACCENT = "#e94560"
TEXT = "#eaeaea"
MUTED = "#8892a4"
ENTRY_BG = "#0d1b2a"
BOX_COLS = [
    "#e94560",
    "#00d2ff",
    "#f9ca24",
    "#6ab04c",
    "#e056fd",
    "#ff9f43",
    "#48dbfb",
    "#ff6b81",
]


# ── YOLO box (normalised) ───────────────────────────────────────────────────
class YoloBox:
    def __init__(self, cls_id: int, cx: float, cy: float, w: float, h: float):
        self.cls_id = cls_id
        self.cx, self.cy, self.w, self.h = cx, cy, w, h

    def to_pixel(self, img_w: int, img_h: int) -> Tuple[int, int, int, int]:
        """Return (x1, y1, x2, y2) in pixel coords."""
        x1 = int((self.cx - self.w / 2) * img_w)
        y1 = int((self.cy - self.h / 2) * img_h)
        x2 = int((self.cx + self.w / 2) * img_w)
        y2 = int((self.cy + self.h / 2) * img_h)
        return x1, y1, x2, y2

    def to_yolo_line(self) -> str:
        return f"{self.cls_id} {self.cx:.6f} {self.cy:.6f} {self.w:.6f} {self.h:.6f}"

    @staticmethod
    def from_pixel(
        cls_id: int, x1: int, y1: int, x2: int, y2: int, img_w: int, img_h: int
    ) -> "YoloBox":
        cx = ((x1 + x2) / 2) / img_w
        cy = ((y1 + y2) / 2) / img_h
        w = abs(x2 - x1) / img_w
        h = abs(y2 - y1) / img_h
        return YoloBox(cls_id, cx, cy, w, h)


# ── Main window ─────────────────────────────────────────────────────────────
class AnnotateWindow(tk.Toplevel):
    """
    A Toplevel window for annotating images in the dataset.

    Parameters
    ----------
    parent     : parent Tk widget
    dataset_root : path to the dataset/ folder
    class_names  : list of class label strings
    """

    MAX_W = 800
    MAX_H = 600

    def __init__(self, parent, dataset_root: str, class_names: List[str]):
        super().__init__(parent)
        self.title("✏️  Annotate Dataset")
        self.configure(bg=BG)
        self.resizable(False, False)

        self._root_path = Path(dataset_root)
        self._class_names = class_names
        self._all_images: List[Path] = self._collect_images()
        self._images: List[Path] = []
        self._idx = 0

        # Annotation state
        self._boxes: List[YoloBox] = []
        self._drag_start: Optional[Tuple[int, int]] = None
        self._drag_rect = None
        self._selected_box: Optional[int] = None

        # Display scale (image may be scaled to fit canvas)
        self._scale_x = 1.0
        self._scale_y = 1.0
        self._img_w = 1
        self._img_h = 1
        self._photo: Optional[ImageTk.PhotoImage] = None

        # Active class
        self._cls_var = tk.IntVar(value=0)

        if not self._all_images:
            messagebox.showinfo(
                "No images",
                "No images found in dataset/images/.\n"
                "Capture some images and finalize the dataset first.",
                parent=self,
            )
            self.destroy()
            return

        self._build()
        self._update_image_list()

        # Key bindings
        self.bind("<Right>", lambda _: self._navigate(+1))
        self.bind("<Left>", lambda _: self._navigate(-1))
        self.bind("d", lambda _: self._navigate(+1))
        self.bind("a", lambda _: self._navigate(-1))
        self.bind("z", lambda _: self._undo())
        self.bind("s", lambda _: self._save())
        self.bind("<Delete>", lambda _: self._delete_selected())
        self.bind("<Escape>", lambda _: self.destroy())
        self.focus_set()

    # ------------------------------------------------------------------ #
    # Collect images
    # ------------------------------------------------------------------ #

    def _collect_images(self) -> List[Path]:
        imgs = []
        for split in ("train", "val"):
            d = self._root_path / "images" / split
            if not d.exists():
                continue
            # Support both flat (images/train/*.jpg) and
            # class-subfolder (images/train/{class}/*.jpg) layouts
            flat = list(d.glob("*.jpg")) + list(d.glob("*.png"))
            nested = list(d.glob("*/*.jpg")) + list(d.glob("*/*.png"))
            imgs.extend(sorted(flat + nested))
        return imgs

    # ------------------------------------------------------------------ #
    # Build UI
    # ------------------------------------------------------------------ #

    def _build(self) -> None:
        # ── Top bar ──────────────────────────────────────────────────
        top = tk.Frame(self, bg=ACCENT)
        top.pack(fill="x")

        tk.Label(
            top,
            text="  ✏️  Annotate Dataset",
            bg=ACCENT,
            fg="white",
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left", padx=12, pady=8)

        self._nav_label = tk.Label(
            top, text="", bg=ACCENT, fg="white", font=("Segoe UI", 10)
        )
        self._nav_label.pack(side="right", padx=12)

        # ── Main area ─────────────────────────────────────────────────
        main = tk.Frame(self, bg=BG)
        main.pack(fill="both", expand=True)

        # Canvas (left)
        self._canvas = tk.Canvas(
            main,
            bg="#000",
            cursor="crosshair",
            highlightthickness=2,
            highlightbackground=ACCENT,
            width=self.MAX_W,
            height=self.MAX_H,
        )
        self._canvas.pack(side="left", padx=(12, 6), pady=12)

        # Mouse bindings on canvas
        self._canvas.bind("<ButtonPress-1>", self._on_press)
        self._canvas.bind("<B1-Motion>", self._on_drag)
        self._canvas.bind("<ButtonRelease-1>", self._on_release)
        self._canvas.bind("<ButtonPress-3>", self._on_right_click)

        # Right panel
        right = tk.Frame(main, bg=PANEL_BG, width=220)
        right.pack(side="left", fill="y", padx=(0, 12), pady=12)
        right.pack_propagate(False)

        # Class selector
        tk.Label(right, text="Class", bg=PANEL_BG, fg=MUTED, font=("Segoe UI", 9)).pack(
            anchor="w", padx=10, pady=(12, 4)
        )

        for i, name in enumerate(self._class_names):
            color = BOX_COLS[i % len(BOX_COLS)]
            rb = tk.Radiobutton(
                right,
                text=f"  {name}",
                variable=self._cls_var,
                value=i,
                command=self._on_class_changed,
                bg=PANEL_BG,
                fg=TEXT,
                selectcolor=PANEL_BG,
                activebackground=PANEL_BG,
                activeforeground=TEXT,
                font=("Segoe UI", 10),
                indicatoron=False,
                relief="flat",
                cursor="hand2",
                highlightthickness=2,
                highlightbackground=color,
            )
            rb.pack(fill="x", padx=10, pady=2, ipady=4)

        sep = tk.Frame(right, bg=ACCENT, height=1)
        sep.pack(fill="x", padx=10, pady=10)

        # Box list label
        tk.Label(right, text="Boxes", bg=PANEL_BG, fg=MUTED, font=("Segoe UI", 9)).pack(
            anchor="w", padx=10
        )

        self._box_list = tk.Listbox(
            right,
            bg=ENTRY_BG,
            fg=TEXT,
            selectbackground=ACCENT,
            font=("Segoe UI", 9),
            relief="flat",
            bd=0,
            height=10,
        )
        self._box_list.pack(fill="both", expand=True, padx=10, pady=(4, 6))
        self._box_list.bind("<<ListboxSelect>>", self._on_list_select)

        # Buttons
        btn_frame = tk.Frame(right, bg=PANEL_BG)
        btn_frame.pack(fill="x", padx=10, pady=(0, 10))

        def _btn(text, cmd, bg=ACCENT):
            return tk.Button(
                btn_frame,
                text=text,
                command=cmd,
                bg=bg,
                fg="white",
                relief="flat",
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
                activebackground="#c73652",
                activeforeground="white",
            )

        _btn("⬅ Prev  [A]", lambda: self._navigate(-1), "#0f3460").pack(
            fill="x", pady=2, ipady=5
        )
        _btn("➡ Next  [D]", lambda: self._navigate(+1), "#0f3460").pack(
            fill="x", pady=2, ipady=5
        )
        _btn("↩ Undo  [Z]", self._undo, "#7f8c8d").pack(fill="x", pady=2, ipady=5)
        _btn("🗑 Delete [Del]", self._delete_selected, "#7f8c8d").pack(
            fill="x", pady=2, ipady=5
        )
        _btn("💾 Save  [S]", self._save, "#27ae60").pack(fill="x", pady=(8, 2), ipady=6)

        # ── Bottom status ─────────────────────────────────────────────
        self._status = tk.Label(
            self, text="", bg=BG, fg=MUTED, font=("Segoe UI", 8), anchor="w"
        )
        self._status.pack(fill="x", padx=14, pady=(0, 6))

    # ------------------------------------------------------------------ #
    # Image loading
    # ------------------------------------------------------------------ #

    def _load_image(self, idx: int) -> None:
        self._save_silent()  # auto-save previous before moving

        self._idx = idx
        path = self._images[idx]

        # Load and scale image to fit canvas
        pil_img = Image.open(path)
        self._img_w, self._img_h = pil_img.size

        scale = min(self.MAX_W / self._img_w, self.MAX_H / self._img_h, 1.0)
        disp_w = int(self._img_w * scale)
        disp_h = int(self._img_h * scale)
        self._scale_x = scale
        self._scale_y = scale

        pil_img = pil_img.resize((disp_w, disp_h), Image.Resampling.BILINEAR)
        self._photo = ImageTk.PhotoImage(pil_img)

        self._canvas.config(width=disp_w, height=disp_h)
        self._canvas.delete("all")
        self._canvas.create_image(0, 0, anchor="nw", image=self._photo)

        # Load existing labels
        self._boxes = self._load_labels(path)
        self._redraw_boxes()
        self._refresh_list()

        # Update labels
        split = "train" if "train" in str(path) else "val"
        self._nav_label.configure(
            text=f"[{split}]  {idx + 1} / {len(self._images)}  — {path.name}"
        )
        self._status.configure(text=str(path))

    # ------------------------------------------------------------------ #
    # Label I/O
    # ------------------------------------------------------------------ #

    def _label_path(self, img_path: Path) -> Path:
        """
        Mirror image path into labels/ directory.
        Supports both flat and class-subfolder layouts:
          images/train/person/foo.jpg  -> labels/train/person/foo.txt
          images/train/foo.jpg         -> labels/train/foo.txt
        """
        parts = img_path.parts
        try:
            img_idx = parts.index("images")
            label_parts = parts[:img_idx] + ("labels",) + parts[img_idx + 1:]
            return Path(*label_parts).with_suffix(".txt")
        except ValueError:
            return img_path.with_suffix(".txt")

    def _load_labels(self, img_path: Path) -> List[YoloBox]:
        lbl = self._label_path(img_path)
        boxes = []
        if lbl.exists():
            for line in lbl.read_text().splitlines():
                parts = line.strip().split()
                if len(parts) == 5:
                    try:
                        boxes.append(
                            YoloBox(
                                int(parts[0]),
                                float(parts[1]),
                                float(parts[2]),
                                float(parts[3]),
                                float(parts[4]),
                            )
                        )
                    except ValueError:
                        pass
        return boxes

    def _save(self) -> None:
        path = self._images[self._idx]
        lbl = self._label_path(path)
        lbl.parent.mkdir(parents=True, exist_ok=True)
        lines = [b.to_yolo_line() for b in self._boxes]
        lbl.write_text("\n".join(lines) + ("\n" if lines else ""))
        self._status.configure(text=f"Saved → {lbl}")

    def _save_silent(self) -> None:
        """Save without feedback (used on image navigation)."""
        if not self._images:
            return
        try:
            path = self._images[self._idx]
            lbl = self._label_path(path)
            lbl.parent.mkdir(parents=True, exist_ok=True)
            lines = [b.to_yolo_line() for b in self._boxes]
            lbl.write_text("\n".join(lines) + ("\n" if lines else ""))
        except Exception:
            pass

    # ------------------------------------------------------------------ #
    # Navigation
    # ------------------------------------------------------------------ #

    def _navigate(self, delta: int) -> None:
        new_idx = (self._idx + delta) % len(self._images)
        self._load_image(new_idx)

    # ------------------------------------------------------------------ #
    # Drawing
    # ------------------------------------------------------------------ #

    def _on_class_changed(self) -> None:
        self._selected_box = None
        self._update_image_list()

    def _update_image_list(self) -> None:
        active_cls_id = self._cls_var.get()
        if active_cls_id < len(self._class_names):
            class_name = self._class_names[active_cls_id]
        else:
            class_name = str(active_cls_id)
            
        filtered = []
        for path in self._all_images:
            if path.parent.name == class_name:
                filtered.append(path)
            else:
                lbl = self._label_path(path)
                if lbl.exists():
                    try:
                        for line in lbl.read_text().splitlines():
                            if line.strip().startswith(f"{active_cls_id} "):
                                filtered.append(path)
                                break
                    except Exception:
                        pass
                        
        self._images = filtered
        self._idx = 0
        
        if self._images:
            self._load_image(0)
        else:
            self._canvas.delete("all")
            self._boxes = []
            self._photo = None
            self._redraw_boxes()
            self._refresh_list()
            self._nav_label.configure(text=f"No images for '{class_name}'")
            self._status.configure(text="")

    def _redraw_boxes(self) -> None:
        self._canvas.delete("box")
        for i, box in enumerate(self._boxes):
            color = BOX_COLS[box.cls_id % len(BOX_COLS)]
            x1, y1, x2, y2 = box.to_pixel(
                int(self._img_w * self._scale_x),
                int(self._img_h * self._scale_y),
            )
            width = 3 if i == self._selected_box else 2
            self._canvas.create_rectangle(
                x1, y1, x2, y2, outline=color, width=width, tags="box"
            )
            # Label tag
            cls_name = (
                self._class_names[box.cls_id]
                if box.cls_id < len(self._class_names)
                else str(box.cls_id)
            )
            self._canvas.create_rectangle(
                x1,
                y1 - 16,
                x1 + len(cls_name) * 7 + 6,
                y1,
                fill=color,
                outline="",
                tags="box",
            )
            self._canvas.create_text(
                x1 + 3,
                y1 - 8,
                text=cls_name,
                fill="white",
                anchor="w",
                font=("Segoe UI", 8, "bold"),
                tags="box",
            )

    def _refresh_list(self) -> None:
        self._box_list.delete(0, "end")
        for i, box in enumerate(self._boxes):
            cls_name = (
                self._class_names[box.cls_id]
                if box.cls_id < len(self._class_names)
                else str(box.cls_id)
            )
            self._box_list.insert(
                "end", f"  [{i}] {cls_name}  ({box.cx:.2f},{box.cy:.2f})"
            )
        if self._selected_box is not None and self._selected_box < len(self._boxes):
            self._box_list.selection_set(self._selected_box)

    # ------------------------------------------------------------------ #
    # Mouse events
    # ------------------------------------------------------------------ #

    def _on_press(self, event) -> None:
        self._drag_start = (event.x, event.y)
        self._selected_box = None
        self._redraw_boxes()

    def _on_drag(self, event) -> None:
        if self._drag_start is None:
            return
        if self._drag_rect:
            self._canvas.delete(self._drag_rect)
        x0, y0 = self._drag_start
        self._drag_rect = self._canvas.create_rectangle(
            x0,
            y0,
            event.x,
            event.y,
            outline=BOX_COLS[self._cls_var.get() % len(BOX_COLS)],
            width=2,
            dash=(4, 2),
        )

    def _on_release(self, event) -> None:
        if self._drag_start is None:
            return
        x0, y0 = self._drag_start
        x1, y1 = event.x, event.y

        if self._drag_rect:
            self._canvas.delete(self._drag_rect)
            self._drag_rect = None

        min_size = 5
        if abs(x1 - x0) < min_size or abs(y1 - y0) < min_size:
            self._drag_start = None
            return

        disp_w = int(self._img_w * self._scale_x)
        disp_h = int(self._img_h * self._scale_y)

        box = YoloBox.from_pixel(
            self._cls_var.get(),
            min(x0, x1),
            min(y0, y1),
            max(x0, x1),
            max(y0, y1),
            disp_w,
            disp_h,
        )
        self._boxes.append(box)
        self._drag_start = None
        self._redraw_boxes()
        self._refresh_list()

    def _on_right_click(self, event) -> None:
        """Right-click to select / deselect nearest box."""
        disp_w = int(self._img_w * self._scale_x)
        disp_h = int(self._img_h * self._scale_y)

        best_idx = None
        best_dist = float("inf")
        for i, box in enumerate(self._boxes):
            x1, y1, x2, y2 = box.to_pixel(disp_w, disp_h)
            cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
            dist = abs(event.x - cx) + abs(event.y - cy)
            if dist < best_dist:
                best_dist = dist
                best_idx = i

        self._selected_box = best_idx
        self._redraw_boxes()
        self._refresh_list()

    def _on_list_select(self, _event) -> None:
        sel = self._box_list.curselection()
        if sel:
            self._selected_box = sel[0]
            self._redraw_boxes()

    # ------------------------------------------------------------------ #
    # Edit actions
    # ------------------------------------------------------------------ #

    def _undo(self) -> None:
        if self._boxes:
            self._boxes.pop()
            self._selected_box = None
            self._redraw_boxes()
            self._refresh_list()

    def _delete_selected(self) -> None:
        if self._selected_box is not None and self._selected_box < len(self._boxes):
            self._boxes.pop(self._selected_box)
            self._selected_box = None
            self._redraw_boxes()
            self._refresh_list()
