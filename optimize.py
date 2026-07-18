"""
optimize.py — เครื่องมือลดขนาดไฟล์รูปภาพใน Dataset
ช่วยบีบอัดรูปภาพและคัดลอก Dataset ไปยังโฟลเดอร์ใหม่ (optimized/) 
เพื่อประหยัดพื้นที่จัดเก็บและเก็บโฟลเดอร์ต้นฉบับไว้
"""
import argparse
import shutil
import yaml
from pathlib import Path
from PIL import Image

def optimize_images(dataset_dir="dataset", output_dir="optimized", max_dim=1280, quality=80):
    root = Path(dataset_dir)
    out_root = Path(output_dir)
    
    if not root.exists():
        print(f"[optimize] Error: Directory '{dataset_dir}' not found!")
        return

    exts = {".jpg", ".jpeg", ".png"}
    all_files = list(root.rglob("*"))
    files = [p for p in all_files if p.is_file()]
    
    if not files:
        print("[optimize] No files found to optimize.")
        return

    print(f"[optimize] Found {len(files)} files in '{dataset_dir}'.")
    print(f"[optimize] Saving optimized dataset to: '{output_dir}'")
    print(f"[optimize] Settings: Max Dimension={max_dim}px, Quality={quality}%\n")
    
    total_orig_bytes = 0
    total_new_bytes = 0
    optimized_count = 0
    copied_count = 0
    
    for file_path in files:
        # คำนวณ path ปลายทางให้เหมือนโครงสร้างเดิม
        rel_path = file_path.relative_to(root)
        out_path = out_root / rel_path
        
        # สร้างโฟลเดอร์ปลายทางถ้ายังไม่มี
        out_path.parent.mkdir(parents=True, exist_ok=True)
        
        orig_size = file_path.stat().st_size
        total_orig_bytes += orig_size
        
        # ถ้ารูปภาพ -> ทำการ Optimize
        if file_path.suffix.lower() in exts:
            try:
                with Image.open(file_path) as img:
                    if img.mode in ("RGBA", "P"):
                        img = img.convert("RGB")
                    
                    w, h = img.size
                    if max(w, h) > max_dim:
                        scale = max_dim / max(w, h)
                        new_w, new_h = int(w * scale), int(h * scale)
                        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
                    
                    # บันทึกเป็น JPEG (หรือ PNG ถ้าจำเป็น แต่ปกติ YOLO ใช้ JPEG ได้หมด)
                    # บังคับนามสกุลเป็น .jpg ในปลายทางให้เหมือนเดิม
                    img.save(out_path, format="JPEG", quality=quality, optimize=True)
                    
                total_new_bytes += out_path.stat().st_size
                optimized_count += 1
            except Exception as e:
                print(f"[optimize] Error processing image {file_path.name}: {e}")
                # Fallback: copy original
                shutil.copy2(file_path, out_path)
                total_new_bytes += out_path.stat().st_size
                
        # ถ้าเป็น data.yaml -> copy และแก้ path ให้ชี้มาที่โฟลเดอร์ใหม่
        elif file_path.name == "data.yaml":
            try:
                with open(file_path, encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                
                # เปลี่ยน path ให้เป็นโฟลเดอร์ใหม่ (Absolute path)
                data["path"] = str(out_root.resolve()).replace("\\", "/")
                
                with open(out_path, "w", encoding="utf-8") as f:
                    yaml.dump(data, f, allow_unicode=True, sort_keys=False)
                
                total_new_bytes += out_path.stat().st_size
                copied_count += 1
            except Exception as e:
                print(f"[optimize] Error updating data.yaml: {e}")
                shutil.copy2(file_path, out_path)
                total_new_bytes += out_path.stat().st_size

        # ไฟล์อื่นๆ (เช่น .txt labels) -> Copy ธรรมดา
        else:
            shutil.copy2(file_path, out_path)
            total_new_bytes += out_path.stat().st_size
            copied_count += 1

    saved_mb = (total_orig_bytes - total_new_bytes) / (1024 * 1024)
    orig_mb = total_orig_bytes / (1024 * 1024)
    new_mb = total_new_bytes / (1024 * 1024)
    
    print("=" * 60)
    print(f"Optimization Complete!")
    print(f"   Images optimized : {optimized_count}")
    print(f"   Other files      : {copied_count}")
    print(f"   Original Size    : {orig_mb:.2f} MB")
    print(f"   New Size         : {new_mb:.2f} MB")
    print(f"   Space saved      : {saved_mb:.2f} MB")
    print("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Optimize images and clone dataset to a new directory.")
    parser.add_argument("--dir", default="dataset", help="Input dataset directory (default: 'dataset')")
    parser.add_argument("--out", default="optimized", help="Output optimized directory (default: 'optimized')")
    parser.add_argument("--max-dim", type=int, default=1280, help="Maximum width/height in pixels (default: 1280)")
    parser.add_argument("--quality", type=int, default=85, help="JPEG compression quality 1-100 (default: 85)")
    args = parser.parse_args()
    
    optimize_images(
        dataset_dir=args.dir, 
        output_dir=args.out, 
        max_dim=args.max_dim, 
        quality=args.quality
    )
