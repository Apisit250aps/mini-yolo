# Workspace Rules

## Shell / Command Execution
- ใช้ **cmd** (Command Prompt) เสมอในการรันคำสั่ง — ห้ามใช้ PowerShell
- ตัวอย่าง: `cmd /c "python prepare.py"`

## Progress Tracking
- บันทึกความคืบหน้าของงานขนาดใหญ่ลงใน artifact `task.md` ทุกครั้ง
- อัปเดต status (`[ ]` → `[/]` → `[x]`) ให้ตรงกับสถานะจริงก่อนหยุดทำงาน

## Dependency Management
- เมื่อติดตั้ง library ใหม่ด้วย `pip install` ให้อัปเดต `requirements.txt` ทันทีทุกครั้ง
- ใช้คำสั่ง: `cmd /c "r:\Workspaces\yolo\env\Scripts\pip.exe freeze > requirements.txt"` เพื่อ regenerate
- หรือเพิ่มเฉพาะ package ที่ติดตั้งใหม่ลงใน `requirements.txt` พร้อม version ที่ชัดเจน
- Virtual environment ของ project นี้อยู่ที่ `r:\Workspaces\yolo\env\`
- Python ที่ใช้: `r:\Workspaces\yolo\env\Scripts\python.exe`
- Pip ที่ใช้: `r:\Workspaces\yolo\env\Scripts\pip.exe`
