"""
prepare/core/dataset.py
Manages dataset folder structure, image saving, and data.yaml generation.

Layout
------
dataset/
├── images/
│   ├── train/
│   │   ├── person/
│   │   └── cat/
│   └── val/
│       ├── person/
│       └── cat/
├── labels/
│   ├── train/
│   │   ├── person/
│   │   └── cat/
│   └── val/
│       ├── person/
│       └── cat/
└── data.yaml
"""
import os
import random
import shutil
from pathlib import Path
from typing import List, Dict

import yaml

from prepare.utils.helpers import safe_name, unique_filename

# Default ratio for train split (remainder goes to val)
DEFAULT_TRAIN_RATIO = 0.8


class DatasetManager:
    """
    Handles:
    - Creating / maintaining the dataset directory structure.
    - Writing captured images to a per-class staging area.
    - Finalising the dataset: shuffling images into train/ val/ and writing data.yaml.
    """

    def __init__(self, root: str = "dataset"):
        self.root = Path(root)
        self._staging: Path = self.root / "_staging"  # temporary per-class bucket
        self._ensure_dirs()

    # ------------------------------------------------------------------ #
    # Class discovery
    # ------------------------------------------------------------------ #

    def discover_classes(self) -> List[str]:
        """
        Return a list of class names already present in this dataset.

        Priority:
          1. `data.yaml` → names field  (most reliable, user-confirmed order)
          2. `_staging/` subdirectory names
          3. Class subfolders under images/train/ and images/val/
        """
        # 1. data.yaml
        yaml_path = self.root / "data.yaml"
        if yaml_path.exists():
            try:
                with open(yaml_path, encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                names = data.get("names", [])
                if names:
                    return list(names)
            except Exception:
                pass

        # 2. _staging subdirectories
        classes: List[str] = []
        if self._staging.exists():
            for d in sorted(self._staging.iterdir()):
                if d.is_dir() and d.name not in classes:
                    classes.append(d.name)

        # 3. Class subfolders under images/train/ and images/val/
        seen = set(classes)
        for split in ("train", "val"):
            img_dir = self.root / "images" / split
            if not img_dir.exists():
                continue
            for d in sorted(img_dir.iterdir()):
                if d.is_dir() and d.name not in seen:
                    seen.add(d.name)
                    classes.append(d.name)

        return classes


    # ------------------------------------------------------------------ #
    # Directory helpers
    # ------------------------------------------------------------------ #

    def _ensure_dirs(self) -> None:
        for split in ("train", "val"):
            (self.root / "images" / split).mkdir(parents=True, exist_ok=True)
            (self.root / "labels" / split).mkdir(parents=True, exist_ok=True)
        self._staging.mkdir(parents=True, exist_ok=True)

    def staging_dir(self, class_name: str) -> Path:
        d = self._staging / safe_name(class_name)
        d.mkdir(parents=True, exist_ok=True)
        return d

    # ------------------------------------------------------------------ #
    # Image saving
    # ------------------------------------------------------------------ #

    def save_image(self, frame, class_name: str, index: int = 0) -> Path:
        """
        Save a numpy BGR frame as JPEG into the staging directory for class_name.
        Automatically resizes the image to max 640px dimension to save space.
        Returns the full path of the saved file.
        """
        import cv2
        
        # Resize if larger than 640px (YOLO standard size)
        h, w = frame.shape[:2]
        max_dim = 640
        if max(h, w) > max_dim:
            scale = max_dim / max(h, w)
            frame = cv2.resize(frame, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

        fname = unique_filename(class_name, index)
        dest = self.staging_dir(class_name) / fname
        cv2.imwrite(str(dest), frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        return dest

    # ------------------------------------------------------------------ #
    # Counting helpers
    # ------------------------------------------------------------------ #

    def staged_count(self, class_name: str) -> int:
        d = self._staging / safe_name(class_name)
        if not d.exists():
            return 0
        return len(list(d.glob("*.jpg")))

    def split_counts(self) -> Dict[str, Dict[str, int]]:
        """Return {class: {train: N, val: N}} for already-finalised images."""
        result: Dict[str, Dict[str, int]] = {}
        for split in ("train", "val"):
            split_dir = self.root / "images" / split
            if not split_dir.exists():
                continue
            for cls_dir in split_dir.iterdir():
                if not cls_dir.is_dir():
                    continue
                count = len(list(cls_dir.glob("*.jpg")))
                result.setdefault(cls_dir.name, {"train": 0, "val": 0})
                result[cls_dir.name][split] += count
        return result

    def total_counts(self) -> Dict[str, int]:
        """Total images per split across all classes."""
        counts = {"train": 0, "val": 0}
        for split in ("train", "val"):
            split_dir = self.root / "images" / split
            if split_dir.exists():
                counts[split] = sum(
                    len(list(d.glob("*.jpg")))
                    for d in split_dir.iterdir() if d.is_dir()
                )
        return counts

    # ------------------------------------------------------------------ #
    # Finalize
    # ------------------------------------------------------------------ #

    def finalize(
        self,
        class_names: List[str],
        train_ratio: float = DEFAULT_TRAIN_RATIO,
    ) -> Dict[str, Dict[str, int]]:
        """
        Move all staged images into images/train/{class}/ and images/val/{class}/.
        Create empty label placeholder files in labels/train/{class}/.
        Write / update data.yaml.
        Returns per-class split counts.
        """
        summary: Dict[str, Dict[str, int]] = {}

        for class_name in class_names:
            staged = list(self.staging_dir(class_name).glob("*.jpg"))
            if not staged:
                continue
            random.shuffle(staged)
            n_train = max(1, int(len(staged) * train_ratio))
            train_files = staged[:n_train]
            val_files = staged[n_train:]

            for files, split in [(train_files, "train"), (val_files, "val")]:
                # Create per-class subfolder
                img_dir = self.root / "images" / split / safe_name(class_name)
                lbl_dir = self.root / "labels" / split / safe_name(class_name)
                img_dir.mkdir(parents=True, exist_ok=True)
                lbl_dir.mkdir(parents=True, exist_ok=True)

                for src in files:
                    dst_img = img_dir / src.name
                    shutil.move(str(src), str(dst_img))
                    # Create empty label placeholder
                    dst_lbl = lbl_dir / (src.stem + ".txt")
                    dst_lbl.touch(exist_ok=True)

            summary[class_name] = {
                "train": len(train_files),
                "val": len(val_files),
            }

        self._write_yaml(class_names)
        return summary

    # ------------------------------------------------------------------ #
    # data.yaml
    # ------------------------------------------------------------------ #

    def _write_yaml(self, class_names: List[str]) -> None:
        yaml_path = self.root / "data.yaml"
        data = {
            "path": str(self.root.resolve()).replace("\\", "/"),
            "train": "images/train",
            "val": "images/val",
            "nc": len(class_names),
            "names": class_names,
        }
        with open(yaml_path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, allow_unicode=True, sort_keys=False)

    def update_yaml(self, class_names: List[str]) -> None:
        """Public shortcut to refresh data.yaml without finalising."""
        self._write_yaml(class_names)
