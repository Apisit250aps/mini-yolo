"""
detect.py — Live camera detection / inference test
เปิดกล้องและรัน YOLO inference แบบ real-time

Usage
-----
  python detect.py                        # ใช้ model และ config default
  python detect.py --model best.pt        # ระบุ model path เอง
  python detect.py --source 0             # กล้อง index 0
  python detect.py --source video.mp4     # ทดสอบกับไฟล์วิดีโอ
  python detect.py --conf 0.4             # ปรับ confidence threshold
"""

import os
import sys
import argparse
import glob

import cv2
import torch
from ultralytics import YOLO
from config import load_dotenv, env_float, env_int, env_str, resolve_torch_device

load_dotenv()

# Suppress OpenCV log noise
os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")

# ── Default config ─────────────────────────────────────────────────────────────
DEFAULT_MODEL = None  # None = auto-find best.pt ใน runs/
DEFAULT_SOURCE = env_str("YOLO_SOURCE", "0")  # กล้อง index 0 หรือ video path
DEFAULT_CONF = env_float("YOLO_CONF", 0.35)  # confidence threshold
DEFAULT_IOU = env_float("YOLO_IOU", 0.45)  # NMS IoU threshold
IMGSZ = env_int("YOLO_IMGSZ", 640)
DEVICE = resolve_torch_device(torch, env_str("YOLO_DEVICE", "auto"))

# ── Colour palette สำหรับ bounding box ────────────────────────────────────────
PALETTE = [
    (229, 69, 96),  # red-pink
    (0, 210, 255),  # cyan
    (249, 202, 36),  # yellow
    (106, 176, 76),  # green
    (224, 86, 253),  # purple
    (255, 159, 67),  # orange
]


def find_latest_model() -> str:
    """หา best.pt ล่าสุดใน runs/ folder"""
    patterns = [
        "runs/detect/runs/train/*/weights/best.pt",
        "runs/train/*/weights/best.pt",
        "runs/*/weights/best.pt",
        "*.pt",
    ]
    for pattern in patterns:
        matches = sorted(glob.glob(pattern))
        if matches:
            return matches[-1]
    return "yolo11n.pt"  # fallback: pretrained


def draw_boxes(frame, results):
    """วาด bounding box และ label บน frame"""
    for result in results:
        boxes = getattr(result, "boxes", None)
        if boxes is None:
            continue
        names = (
            result.names
        )  # dictionary {0: 'class1', ...} from the model that produced this result
        for box in boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            label = names.get(cls_id, str(cls_id))
            color = PALETTE[cls_id % len(PALETTE)]

            # Box
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

            # Label background
            text = f"{label}  {conf:.2f}"
            (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
            cv2.rectangle(frame, (x1, y1 - th - 8), (x1 + tw + 6, y1), color, -1)

            # Label text
            cv2.putText(
                frame,
                text,
                (x1 + 3, y1 - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )
    return frame


def overlay_stats(frame, fps: float, det_count: int, model_paths: list):
    """แสดง FPS และจำนวน detection มุมบนซ้าย"""
    h, w = frame.shape[:2]
    # Dark banner
    cv2.rectangle(frame, (0, 0), (w, 36), (20, 20, 46), -1)

    # Format model names for display
    model_names = [os.path.basename(p) for p in model_paths]
    models_str = ", ".join(model_names)
    if len(models_str) > 40:
        models_str = models_str[:37] + "..."

    cv2.putText(
        frame,
        f"FPS: {fps:5.1f}   Detections: {det_count}   Models: {models_str}",
        (10, 24),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.58,
        (234, 234, 234),
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        "Press Q to quit",
        (w - 140, 24),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (138, 146, 164),
        1,
        cv2.LINE_AA,
    )
    return frame


# ── Main ───────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(description="YOLO Live Detection")
    parser.add_argument(
        "--models",
        nargs="+",
        default=[],
        help="Paths to one or more .pt model files (overrides defaults)",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Test mode: Load only the latest model from runs/",
    )
    parser.add_argument(
        "--source", default=DEFAULT_SOURCE, help="Camera index or video path"
    )
    parser.add_argument(
        "--conf", default=DEFAULT_CONF, type=float, help="Confidence threshold"
    )
    parser.add_argument(
        "--iou", default=DEFAULT_IOU, type=float, help="NMS IoU threshold"
    )
    args = parser.parse_args()

    # Ensure models directory exists
    os.makedirs("models", exist_ok=True)

    # Resolve models
    if args.models:
        model_paths = args.models
    elif args.test:
        model_paths = [find_latest_model()]
    else:
        model_paths = sorted(glob.glob("models/*.pt"))
        if not model_paths:
            print("[detect] ❌ No models found in 'models/' directory.")
            print(
                "[detect] 💡 Place your .pt files there, or use 'python detect.py --test' to load the latest trained model."
            )
            sys.exit(1)

    print(f"[detect] Loading models: {model_paths}")
    print(f"[detect] Source        : {args.source}")
    print(f"[detect] Device        : {DEVICE}")
    print(f"[detect] Conf / IoU    : {args.conf} / {args.iou}")
    print("[detect] Press  Q  in the window to quit\n")

    models = [YOLO(p) for p in model_paths]

    # Open source (camera index or file path)
    try:
        source = int(args.source)
    except (ValueError, TypeError):
        source = args.source

    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        # Try DSHOW as fallback for camera
        if isinstance(source, int):
            cap = cv2.VideoCapture(source, cv2.CAP_DSHOW)
        if not cap.isOpened():
            print(f"[ERROR] Cannot open source: {source}")
            sys.exit(1)

    # Window
    win_name = "YOLO Detection  [Q to quit]"
    cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(win_name, 1280, 720)

    import time

    prev_time = time.time()
    fps = 0.0
    alpha = 0.1  # EMA smoothing for FPS

    while True:
        ret, frame = cap.read()
        if not ret:
            print("[detect] Stream ended or frame read failed.")
            break

        # Inference across all models
        all_results = []
        for model in models:
            res = model.predict(
                source=frame,
                conf=args.conf,
                iou=args.iou,
                imgsz=IMGSZ,
                device=DEVICE,
                verbose=False,
            )
            all_results.extend(res)

        # Count detections (type ignore added because Pylance misidentifies Results as Tensor)
        det_count = sum(
            len(r.boxes) for r in all_results if getattr(r, "boxes", None) is not None
        )  # type: ignore

        # Draw
        frame = draw_boxes(frame, all_results)

        # FPS (EMA)
        now = time.time()
        instant_fps = 1.0 / max(now - prev_time, 1e-6)
        fps = alpha * instant_fps + (1 - alpha) * fps
        prev_time = now

        frame = overlay_stats(frame, fps, det_count, model_paths)

        # Display current Confidence Threshold
        cv2.putText(
            frame,
            f"Conf: {args.conf:.2f} (W/S to adjust)",
            (10, 60),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 255),
            2,
            cv2.LINE_AA,
        )

        cv2.imshow(win_name, frame)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), ord("Q"), 27):  # Q or Esc
            break
        elif key in (ord("w"), ord("W")):  # Increase conf
            args.conf = min(0.95, args.conf + 0.05)
        elif key in (ord("s"), ord("S")):  # Decrease conf
            args.conf = max(0.05, args.conf - 0.05)

    cap.release()
    cv2.destroyAllWindows()
    print("[detect] Done.")


if __name__ == "__main__":
    main()
