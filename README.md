# Makro Chat Price 🍚

เว็บเทียบราคา **ข้าวตราฉัตร** กับ **ARO** บน makro.pro สาขาหาดใหญ่ (รหัสไปรษณีย์ 90110)

- เปิดดู: เปิด `index.html` หรือผ่านลิงก์ GitHub Pages ของ repository นี้
- ราคาอัปเดตเองทุกวัน 06:47 น. ผ่าน GitHub Actions (`.github/workflows/update-prices.yml`)
- กดอัปเดตเองได้ที่แท็บ **Actions → อัปเดตราคาทุกเช้า → Run workflow**

| ไฟล์ | หน้าที่ |
|---|---|
| `index.html` | หน้าเว็บ (HTML/CSS/JS ไฟล์เดียว) |
| `data.json`, `data.js` | ราคาและประวัติราคา (สคริปต์เขียนให้อัตโนมัติ) |
| `update.py` | ตัวดึงราคาจาก makro.pro |
| `img/` | รูปถุงข้าว |
