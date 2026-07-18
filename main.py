"""
main.py — Test training script using Ultralytics YOLO
ทดสอบ train โมเดล YOLOv8n กับ dataset ที่เตรียมไว้ใน dataset/data.yaml
"""
import torch
from ultralytics import YOLO

# ── Config ────────────────────────────────────────────────────────────────────
DATA_YAML  = "dataset/data.yaml"   # path to dataset config
MODEL      = "yolo11n.pt"          # pretrained model (nano — เร็วที่สุด)
EPOCHS     = 50                    # จำนวน epoch สำหรับทดสอบ
IMGSZ      = 640                   # input image size
BATCH      = 16                    # batch size (เพิ่มได้เพราะรูปถูกย่อขนาดมาแล้ว)
PROJECT    = "runs/train"          # output folder
NAME       = "test_run"            # experiment name
DEVICE     = 0 if torch.cuda.is_available() else "cpu"  # auto GPU/CPU

# ─────────────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("  YOLO Test Training")
    print(f"  Model   : {MODEL}")
    print(f"  Data    : {DATA_YAML}")
    print(f"  Epochs  : {EPOCHS}")
    print(f"  ImgSize : {IMGSZ}")
    print(f"  Batch   : {BATCH}")
    print(f"  Device  : {DEVICE}")
    print("=" * 60)

    # Load pretrained model
    model = YOLO(MODEL)

    # Train
    results = model.train(
        data=DATA_YAML,
        epochs=EPOCHS,
        imgsz=IMGSZ,
        batch=BATCH,
        project=PROJECT,
        name=NAME,
        device=DEVICE,
        exist_ok=True,      # overwrite previous test run
        verbose=True,
    )

    print("\n✅ Training complete!")
    save_dir = getattr(results, "save_dir", getattr(model, "trainer", None))
    if save_dir and hasattr(save_dir, "save_dir"):
        save_dir = save_dir.save_dir # type: ignore
    print(f"   Results saved to: {save_dir or PROJECT + '/' + NAME}")

    # Quick validation
    print("\n── Validation ──────────────────────────────────────")
    val = model.val(data=DATA_YAML, imgsz=IMGSZ, device=DEVICE)
    print(f"   mAP50   : {val.box.map50:.4f}")
    print(f"   mAP50-95: {val.box.map:.4f}")


if __name__ == "__main__":
    main()
