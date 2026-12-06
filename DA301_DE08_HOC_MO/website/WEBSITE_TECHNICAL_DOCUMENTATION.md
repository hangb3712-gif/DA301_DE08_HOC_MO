# TÀI LIỆU KỸ THUẬT WEBSITE (TECHNICAL DOCUMENTATION)
## Học Mở – AI Business Diagnostic Agent (DA301 Đề 08 – Nhóm 6)

### 1. Kiến trúc Single Source of Truth
- **Backend (`website/server.py`)**: HTTP Server đa luồng (`ThreadingHTTPServer`, Python 3.12), gọi trực tiếp `AnalyticsAgentOrchestrator` (`agent/orchestrator/orchestrator.py`) và 4 Skills chính thức (`SKL_01_DATA_PREP`, `SKL_02_EDA`, `SKL_03_KPI`, `SKL_04_DIAGNOSIS`). Tuyệt đối không viết lại công thức KPI trên Frontend.
- **Per-Run DOCX Exporter (`website/backend/report_exporter.py`)**: Tự động sinh báo cáo Word `HocMo_Diagnostic_Report_<run_id>.docx` từ JSON/CSV/PNG của đúng phiên chạy.
- **Frontend (`website/public/index.html`, `styles.css`, `app.js`)**: Giao diện SPA responsive có Sidebar 9 tab, polling tiến trình thực tế mỗi 900ms, bộ lọc động gọi Backend và tải file thật.

### 2. Danh mục REST API
| Method | Endpoint | Chức năng |
| :--- | :--- | :--- |
| `GET` | `/`, `/styles.css`, `/app.js` | Phục vụ giao diện Frontend |
| `GET` | `/api/v1/health` | Trạng thái Backend, danh sách 4 Skills và dữ liệu Workspace |
| `POST` | `/api/v1/upload` | Tải 1 hoặc nhiều tệp CSV vào `website/uploads/<session_id>/`, kiểm tra schema 9 tệp |
| `GET` | `/api/v1/upload/status` | Kiểm tra danh sách tệp đã tải, tệp thiếu và lỗi thiếu cột |
| `DELETE` | `/api/v1/upload` | Xóa phiên tải lên tạm |
| `GET` | `/api/v1/runs` | Danh sách lịch sử các phiên chạy (`website/run_outputs/`) |
| `POST` | `/api/v1/runs` | Kích hoạt chạy thật Orchestrator + 4 Skills (`sync: false` async mặc định, `sync: true` cho test) |
| `GET` | `/api/v1/runs/{run_id}/status` | Trạng thái tiến trình từng Skill (`%`, `stage_label`, `hitl_status`, `checkpoints`) |
| `GET` | `/api/v1/runs/{run_id}/results` | Toàn bộ kết quả JSON (Data Quality, EDA, KPI, Diagnosis, Downloads, Log) |
| `GET` | `/api/v1/runs/{run_id}/filter` | Lọc động theo `quarter`, `channel`, `category`, `campus_id` và tính lại KPI từ `integrated_transactions.csv` |
| `GET` | `/api/v1/runs/{run_id}/download/{path}` | Tải tệp DOCX, CSV, PNG, JSON, LOG thực tế (chặn path traversal `..`) |

### 3. Bảo mật & Cô lập dữ liệu
- **Không ghi đè dữ liệu gốc**: Các tệp CSV gốc chỉ mở ở chế độ đọc; tệp upload lưu tại `website/uploads/<session_id>/`, kết quả mỗi lần chạy cô lập tại `website/run_outputs/<run_id>/`.
- **Giới hạn dung lượng**: Chặn request tải lên > 25 MB (`HTTP 413`).
- **Không lộ đường dẫn nội bộ**: API chỉ trả về đường dẫn tương đối (`01_data_prep/clean.csv`), chặn tuyệt đối ký tự `..` (`HTTP 400/403`).
- **Cấu hình triển khai đám mây**: Sẵn sàng `website/vercel.json` (Frontend), `website/render.yaml` và `website/Dockerfile` (Backend).
