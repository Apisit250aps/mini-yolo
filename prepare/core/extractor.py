"""
prepare/core/extractor.py
Extract frames from a video file and save them into the dataset staging area.
"""
import cv2
from pathlib import Path
from typing import Callable, Optional

from prepare.core.dataset import DatasetManager


def extract_frames(
    video_path: str,
    class_name: str,
    dataset: DatasetManager,
    frame_step: int = 5,
    progress_cb: Optional[Callable[[int, int], None]] = None,
) -> int:
    """
    Extract every `frame_step`-th frame from `video_path` and save to staging.

    Parameters
    ----------
    video_path   : path to the input video file
    class_name   : YOLO class label; images go to staging/<class_name>/
    dataset      : DatasetManager instance
    frame_step   : save one frame every N frames (default 5)
    progress_cb  : optional callback(current_frame, total_frames)

    Returns
    -------
    Number of frames saved.
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise IOError(f"Cannot open video: {video_path}")

    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    saved = 0
    frame_idx = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx % frame_step == 0:
            dataset.save_image(frame, class_name, index=saved)
            saved += 1

        if progress_cb:
            progress_cb(frame_idx, total)

        frame_idx += 1

    cap.release()
    return saved
