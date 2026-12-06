# HƯỚNG DẪN CHẠY WEBSITE TRÊN LOCALHOST
## Học Mở – AI Business Diagnostic Agent (DA301 Đề 08 – Nhóm 6)

### 1. Yêu cầu môi trường
- Python **3.10 – 3.12** (đã cài `pandas`, `numpy`, `matplotlib`, `python-docx`, `openpyxl`).
- Nếu chưa cài thư viện, chạy một lần tại thư mục gốc dự án:
  ```powershell
  pip install -r DA301_DE08_HOC_MO/requirements.txt
  ```

### 2. Khởi chạy Website trên Localhost (1 lệnh duy nhất)
Mở PowerShell hoặc CMD tại thư mục gốc `c:\Users\ad\Bài Giữa môn_Nhóm 6_DA301` và chạy:
```powershell
python DA301_DE08_HOC_MO/website/server.py
```
*(Hoặc nếu dùng Python 3.12 cài qua `uv`: `& "$env:USERPROFILE\.local\bin\python3.12.exe" DA301_DE08_HOC_MO/website/server.py`)*

### 3. Truy cập trên trình duyệt
Mở Chrome / Edge và truy cập:
- **http://127.0.0.1:8000**

### 4. Thao tác kiểm chứng nhanh
1. Bấm nút **▶ Chạy Agent Đề 08 (Dữ liệu thật)** ở góc trên bên phải (xử lý toàn bộ 48.480 giao dịch + 71.824 sự kiện trong ~13–15 giây).
2. Xem tiến trình 4 Skills và chốt kiểm tra Human-in-the-loop (`CONTINUE` / `WARN` / `HALT`) tại tab **3. Tiến trình Agent & HITL**.
3. Khám phá số liệu thật tại các tab **4. Chất lượng dữ liệu**, **5. Phân tích EDA**, **6. KPI & Bộ lọc động** (thử lọc theo Quý/Kênh/Nhóm khóa/Cơ sở), **7. Chẩn đoán & Tham gia**, **8. Giả thuyết & Đề xuất**.
4. Vào tab **9. Xuất báo cáo & Nhật ký** để tải tệp **DOCX tổng hợp**, CSV sạch, 8 biểu đồ PNG 300 DPI và xem nhật ký chạy.
