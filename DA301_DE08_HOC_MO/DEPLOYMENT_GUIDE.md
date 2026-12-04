# HƯỚNG DẪN CHẠY CỤC BỘ & TRIỂN KHAI TRỰC TUYẾN (VERCEL + RENDER)
## Học Mở – Business Diagnostic Agent (DA301 Đề 08 – Nhóm 6)

---

## 1. Kiến trúc triển khai (Single Source of Truth)
- **Backend (Python 3.12 – `DA301_DE08_HOC_MO/website/server.py`)**: Gọi trực tiếp `AnalyticsAgentOrchestrator` (`agent/orchestrator/orchestrator.py`) và 4 Skills chính thức (`SKL_01_DATA_PREP`, `SKL_02_EDA`, `SKL_03_KPI`, `SKL_04_DIAGNOSIS`). Không tách bộ công thức KPI riêng.
- **Frontend (`DA301_DE08_HOC_MO/website/public/index.html`)**: Giao diện web tương tác cho phép chọn bộ dữ liệu Đề 08 hoặc tải lên CSV mới (tối đa 25MB), kích hoạt xử lý thật, xem trạng thái 3 Checkpoint (`CONTINUE`/`WARN`/`HALT`), xem KPI/Biểu đồ/Insight và tải file kết quả.

---

## 2. Chạy thử cục bộ trên máy (1 lệnh duy nhất)
Từ thư mục gốc dự án (`c:\Users\ad\Bài Giữa môn_Nhóm 6_DA301`):
```powershell
python DA301_DE08_HOC_MO/website/server.py
```
Sau đó mở trình duyệt tại: **http://127.0.0.1:8000**

---

## 3. Triển khai trực tuyến (Render Backend + Vercel Frontend)

### Bước 1: Đẩy mã nguồn lên GitHub
- Đưa thư mục dự án (kèm `DA301_DE08_HOC_MO/` và thư mục dữ liệu gốc `Du_lieu/De_08/`) lên kho GitHub của Nhóm 6. Không đưa bất kỳ API key hay biến môi trường bí mật nào vào repository.

### Bước 2: Triển khai Backend Python lên Render (hoặc Railway)
1. Truy cập https://render.com → **New +** → **Web Service** → Kết nối kho GitHub.
2. Sử dụng cấu hình sẵn trong `DA301_DE08_HOC_MO/website/render.yaml` (hoặc `Dockerfile`):
   - **Runtime**: Python 3.12 (hoặc Docker)
   - **Build Command**: `pip install -r DA301_DE08_HOC_MO/requirements.txt`
   - **Start Command**: `python DA301_DE08_HOC_MO/website/server.py`
3. Sau khi triển khai thành công, sao chép URL Backend (ví dụ `https://hoc-mo-da301-de08-backend.onrender.com`) và kiểm tra `/api/v1/health` trả về `{"status": "OK"}`.

### Bước 3: Triển khai Frontend lên Vercel & kết nối Backend
1. Mở `DA301_DE08_HOC_MO/website/vercel.json`, thay `https://REPLACE_WITH_RENDER_BACKEND_URL` bằng URL Backend Render vừa tạo ở Bước 2.
2. Truy cập https://vercel.com → **Add New Project** → Chọn kho GitHub → Đặt **Root Directory** là `DA301_DE08_HOC_MO/website` → **Deploy**.
3. Truy cập URL Vercel công khai, kiểm tra đủ 4 thao tác: (a) chọn dữ liệu & chạy Agent thật; (b) tải lên file thiếu cột kiểm tra báo lỗi `HALT`; (c) xem biểu đồ & KPI; (d) tải file CSV/PNG kết quả.

### Lưu ý giới hạn nền tảng miễn phí
- Gói miễn phí Render có thời gian khởi động lạnh (cold start ~30–50 giây) và thời gian xử lý toàn bộ 48.480 dòng + 71.824 sự kiện mất ~13–15 giây (hoàn toàn nằm trong ngưỡng timeout HTTP 60 giây).
- Hệ thống giới hạn dung lượng tệp tải lên <= 25 MB và lưu tệp tải lên tại `data/outputs/web_uploads/` (tuyệt đối không ghi đè dữ liệu gốc).
