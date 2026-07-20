# YOLO Vision Workspace (Robot Arm & General Detection)

โปรเจกต์นี้เป็นชุดเครื่องมือแบบครบวงจร (End-to-End) สำหรับการทำ Object Detection ด้วยโมเดล YOLO เริ่มตั้งแต่การเก็บภาพ, ตีเส้นกรอบ (Annotate), ฝึกสอนโมเดล (Train), ไปจนถึงการเปิดกล้องทดสอบ (Detect) ออกแบบมาให้ใช้งานง่ายบน PC และสามารถนำไปปรับใช้กับบอร์ด NVIDIA Jetson สำหรับแขนกลได้

---

## 🛠️ โครงสร้างและการใช้งานไฟล์ต่างๆ

### 1. `prepare.py` (ระบบเก็บและจัดการข้อมูล)

ใช้สำหรับเปิดหน้าต่าง GUI เพื่อจัดการ Dataset ทั้งหมด

* **คำสั่งรัน:** `python prepare.py`
* **ฟีเจอร์:**
  * `Scan`: ค้นหากล้องที่เชื่อมต่อ
  * `Capture / Hold Burst`: ถ่ายรูปทีละภาพ หรือกดค้างเพื่อถ่ายรัวๆ
  * `Record`: อัดเป็นวิดีโอ
  * `Annotate`: เปิดหน้าต่างวาดกรอบสี่เหลี่ยมรอบวัตถุที่ต้องการสอน
  * `Manage`: เข้าไปดูรูปที่เคยถ่าย ลบรูปและ Label ที่ผิดทิ้งได้
  * `Finalize Dataset`: จัดเรียงไฟล์ทั้งหมดให้เป็นระเบียบ แบ่งเป็นโฟลเดอร์ `train` และ `val` อัตโนมัติ พร้อมสร้าง `data.yaml`

### 2. `optimize.py` (บีบอัดลดขนาดข้อมูล)

หาก Dataset ของคุณใหญ่เกินไป หรือถ่ายมาความละเอียดสูงเกินไป สคริปต์นี้จะช่วยบีบอัดเพื่อประหยัดพื้นที่ โดยไม่ยุ่งกับไฟล์ต้นฉบับ

* **คำสั่งรัน:** `python optimize.py`
* *(ตัวระบบจะสร้างโฟลเดอร์ชื่อ `optimized/` ขึ้นมา ซึ่งคุณสามารถใช้โฟลเดอร์นี้ไปรันเทรนแทน `dataset/` เดิมได้เลย)*

### 3. `main.py` (ระบบเทรนโมเดล)

ใช้สำหรับสั่งให้โมเดล YOLO เริ่มเรียนรู้จากรูปภาพที่เราวาดกรอบเอาไว้

* **คำสั่งรัน:** `python main.py`
* *(สามารถเข้าไปแก้ไขตัวแปร `EPOCHS`, `BATCH`, หรือรุ่นของโมเดล `yolo11n.pt` ได้ในโค้ดบรรทัดบนสุด)*
* *เมื่อเทรนเสร็จ โมเดลที่ดีที่สุดจะถูกเก็บไว้ที่ `runs/.../weights/best.pt`*

### 4. `detect.py` (ระบบเปิดกล้องทดสอบจริง)

ใช้สำหรับเปิดกล้องและรันโมเดลที่เทรนเสร็จแล้ว เพื่อดูว่าโมเดลตรวจจับวัตถุได้แม่นยำแค่ไหน

* **รันโมเดลทุกตัวที่มีในโฟลเดอร์ models/:** `python detect.py`
* **รันโมเดลที่เพิ่งเทรนเสร็จล่าสุด:** `python detect.py --test`
* **รันโดยระบุไฟล์โมเดลเอง:** `python detect.py --models best.pt yolov8n-face.pt`
* *(ในหน้าต่างกล้อง สามารถกดปุ่ม `W` เพื่อเพิ่มความเข้มงวด (Conf) หรือกด `S` เพื่อลดความเข้มงวดลงได้)*

---

## 🚀 วิธีการนำไปใช้งานบนบอร์ด NVIDIA Jetson

บนบอร์ด Jetson เราจะไม่ลง PyTorch ด้วย `pip` แบบปกติ เพราะจะไม่ดึงพลัง GPU ออกมาใช้ ให้ทำตามวิธีนี้ครับ:

### วิธีที่ 1: ติดตั้งบนเครื่อง (Native)

ดูคำแนะนำและคำสั่งอย่างละเอียดที่ด้านบนสุดของไฟล์ `requirements-jetson.txt`

### วิธีที่ 2: ใช้ Docker (แนะนำสำหรับ Jetson)

เราได้เตรียม `docker-compose.jetson.yml` เอาไว้ให้แล้ว

1. บน Jetson ให้รัน: `xhost +`
2. รัน Docker: `docker compose -f docker-compose.jetson.yml up -d`
3. เข้าไปใน Docker: `docker exec -it yolo-jetson-env /bin/bash`
4. ใช้งานโปรแกรมต่างๆ ได้เลย (เช่น `python detect.py`)

---

## 🍎 รันบน macOS

### 1) สร้าง Virtual Environment ใหม่บน Mac

ห้ามใช้โฟลเดอร์ `env/` เดิมจาก Windows เพราะ binary คนละระบบ

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2) ตั้งค่าไฟล์ .env

คัดลอกไฟล์ตัวอย่างแล้วปรับค่าให้เหมาะกับเครื่อง

```bash
cp .env.example .env
```

ตัวอย่างค่าที่สำคัญ:
* `YOLO_DEVICE=auto` (แนะนำ) หรือ `YOLO_DEVICE=mps` สำหรับ Apple Silicon
* `YOLO_SOURCE=0` (กล้องตัวแรก)
* `YOLO_CONF=0.35`

### 3) เปิดสิทธิ์กล้องใน macOS

ไปที่ System Settings > Privacy & Security > Camera แล้วอนุญาต Terminal หรือ VS Code

### 4) เริ่มใช้งาน

```bash
python prepare.py
python main.py
python detect.py
```

หมายเหตุ:
* `run_prepare.bat` ใช้เฉพาะ Windows
* ระบบรองรับการเลือกอุปกรณ์แบบ auto: CUDA -> MPS -> CPU
