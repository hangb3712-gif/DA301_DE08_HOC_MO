# DA301 ĐỀ 08 – BUSINESS DIAGNOSTIC AGENT (TRUNG TÂM ĐÀO TẠO HỌC MỞ)

Dự án giữa môn DA301 – **Nhóm 6** (5 thành viên: **Yến, Duy, Ly, Hằng, Vi**).

## 1. Cấu trúc hoàn chỉnh (Task 1 – Task 5)
| Thư mục / Thành phần | Phụ trách | Nội dung chính |
| :--- | :--- | :--- |
| `01_TASK_1_ARCHITECTURE/` | **Yến** | Kiến trúc 10 giai đoạn, 4 Skills, 3 Checkpoint HITL, phân công 5 thành viên |
| `02_TASK_2_DATA_PREPARATION/` | **Duy** | Làm sạch 48.480 dòng + 71.824 sự kiện, đối soát 0 dòng lệch, `clean.csv`, `integrated_transactions.csv` |
| `03_TASK_3_EDA/` | **Ly** | Thống kê `COMPLETED` (39.754 GD), 4 biểu đồ PNG 300 DPI, tương quan Spearman, ngoại lai & 3 giả thuyết |
| `04_TASK_4_KPI_DIAGNOSIS/` | **Hằng** | 5 KPI chung + KPI riêng Mục 5, phân rã Q3–Q4 lệch 0 VNĐ, kiểm định H1–H3, 3 insight + 2 hành động |
| `05_TASK_5_TESTING_DEPLOYMENT/` | **Vi** | 9 Test cases (TC01–TC09), kiểm chứng độc lập 5 KPI, replay 2 lần, benchmark 2 lần, 3 bug thật đã sửa, báo cáo & manifest |
| `agent/orchestrator/orchestrator.py` | **Yến & Vi** | Bộ điều phối trung tâm gọi tuần tự 4 Skills (Single Source of Truth) |
| `skills/` | **Cả nhóm** | 4 Skills hoàn chỉnh (`data_preparation`, `eda`, `kpi_calculation` / alias `kpi`, `business_diagnosis`) |
| `website/` | **Vi** | Giao diện Web (`public/index.html`), Backend API (`server.py`), cấu hình `vercel.json`, `render.yaml`, `Dockerfile` |

## 2. Hướng dẫn cài đặt & chạy nhanh
```powershell
# Cài thư viện (nếu chưa có)
pip install -r DA301_DE08_HOC_MO/requirements.txt

# Chạy toàn bộ bộ kiểm thử tự động Task 5 (TC01-TC09, 5 KPI độc lập, Replay 2x, Benchmark 2x)
python DA301_DE08_HOC_MO/05_TASK_5_TESTING_DEPLOYMENT/run_task5_tests.py

# Khởi chạy Website Business Diagnostic Agent cục bộ (Frontend + Backend API)
python DA301_DE08_HOC_MO/website/server.py
# Mở trình duyệt tại: http://127.0.0.1:8000
```

## 3. Triển khai trực tuyến (Vercel + Render)
Xem hướng dẫn chi tiết từng bước tại [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md).
