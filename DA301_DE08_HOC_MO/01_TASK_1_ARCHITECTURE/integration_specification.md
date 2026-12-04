# TÀI LIỆU ĐẶC TẢ TÍCH HỢP HỆ THỐNG (INTEGRATION SPECIFICATION)

- **Dự án**: Data Analytics Agent – DA301 Đề 08 (Trung tâm đào tạo Học Mở)
- **Phụ trách kiến trúc (Task 1)**: Yến (Nhóm 6)
- **Đối tượng áp dụng**: Duy (Task 2), Ly (Task 3), Hằng (Task 4), Vi (Task 5)

---

## 1. Nguyên tắc tích hợp cốt lõi
1. **Single Source of Truth (Một nguồn tính toán duy nhất)**: Website và Báo cáo phải gọi **cùng một bộ Orchestrator và 4 Skills**. Tuyệt đối không viết lại công thức KPI, làm sạch hay phân rã bằng logic riêng trên Frontend Website.
2. **Bất biến dữ liệu gốc (Immutable Raw Data)**: Thư mục chứa dữ liệu gốc (`source_A.csv`, `source_B.csv`, `units.csv`, `items.csv`, `parties.csv`, `targets.csv`, `context.csv`, `events.csv`, `replay_batch.csv`) chỉ được mở ở chế độ đọc (read-only). Mọi tệp trung gian và đầu ra phải lưu tách biệt tại `data/processed/` và `data/outputs/<run_id>/`.
3. **Bảo vệ kết quả hợp lệ trước đó**: Khi có lỗi nghiêm trọng tại Checkpoint 1 (ví dụ: thiếu cột bắt buộc), hệ thống ghi lỗi vào `logs/`, giữ nguyên toàn bộ kết quả tại `data/outputs/latest_valid/` và không ghi đè.
4. **Cách ly tuyệt đối dữ liệu kiểm thử**: `replay_batch.csv` (1.050 dòng, có tháng 01/2026) chỉ chạy ở chế độ `run_mode = "replay_test"` trên bản sao trạng thái (`data/outputs/replay_<run_id>/`), không bao giờ cộng vào KPI lịch sử năm 2025.

---

## 2. Giao thức giao tiếp giữa Orchestrator và 4 Skills

### 2.1. Chữ ký hàm thống nhất (Python Contract)
Mỗi Skill trong `skills/<skill_name>/runner.py` phải cung cấp đúng một hàm entrypoint nhận `payload: dict` và trả về `result: dict` tuân thủ `input_schema.json` và `output_schema.json`:

| Thứ tự | Mã Skill | Module Python | Hàm Entrypoint | Phụ trách |
| :-: | :--- | :--- | :--- | :--- |
| 1 | `SKL_01_DATA_PREP` | `skills.data_preparation.runner` | `run_data_preparation(payload)` | Duy (Task 2) |
| 2 | `SKL_02_EDA` | `skills.eda.runner` | `run_eda(payload)` | Ly (Task 3) |
| 3 | `SKL_03_KPI` | `skills.kpi_calculation.runner` | `run_kpi_calculation(payload)` | Hằng (Task 4) |
| 4 | `SKL_04_DIAGNOSIS` | `skills.business_diagnosis.runner` | `run_business_diagnosis(payload)` | Hằng (Task 4) |

### 2.2. Cấu trúc phản hồi chuẩn (Standard Response Envelope)
Mọi Skill bắt buộc trả về JSON/dict theo khung thống nhất:
```json
{
  "skill_id": "SKL_01_DATA_PREP",
  "run_id": "2025_hist_001",
  "status": "SUCCESS | HALTED_CHECKPOINT | FAILED",
  "duration_ms": 1420,
  "artifacts": { "...": "đường dẫn file đầu ra" },
  "reconciliation": { "...": "kết quả đối soát" },
  "warnings": [],
  "errors": []
}
```

### 2.3. Luồng truyền dữ liệu giữa các Skill
- `SKL_01_DATA_PREP` -> xuất `clean.csv`, `integrated.csv`, `quarantine.csv`, `duplicates.csv`, `data_quality_report.json`.
- `SKL_02_EDA` -> đọc `integrated.csv`, xuất `eda_summary_stats.json`, `eda_correlation.json`, `eda_outliers.json`, `hypotheses.json`, `charts/*.png`.
- `SKL_03_KPI` -> đọc `integrated.csv` + `targets.csv` + `context.csv`, xuất `kpi_overall.json`, `kpi_monthly_campus.csv`, `kpi_q3_vs_q4.json`, `kpi_attendance_by_category.csv`.
- `SKL_04_DIAGNOSIS` -> đọc `integrated.csv` + `hypotheses.json` + `kpi_q3_vs_q4.json`, xuất `revenue_decomposition.json`, `hypothesis_verification.json`, `channel_attendance_mix.json`, `diagnosis_report.json` & `.md`.

---

## 3. Cơ chế Checkpoint Human-in-the-loop và mã lỗi chuẩn

### 3.1. Phân loại quyết định
- **`CONTINUE`**: Tất cả tiêu chí kiểm tra đều đạt -> Orchestrator tự động chuyển sang bước tiếp theo.
- **`WARN`**: Phát hiện bất thường nhẹ (ví dụ: ngoại lai hợp lệ giá trị lớn, thiếu chỉ tiêu tháng 01/2026 trong chế độ replay) -> Ghi cảnh báo vào `logs/` và báo cáo, vẫn cho phép tiếp tục.
- **`HALT`**: Lỗi ảnh hưởng tính đúng đắn số liệu -> Dừng pipeline, lưu trạng thái vào `logs/run_<run_id>.jsonl`, hiển thị thông báo rõ nguyên nhân để con người kiểm tra/phê duyệt trước khi chạy lại (`resume_from`).

### 3.2. Danh mục mã lỗi chuẩn (Error Codes)
| Mã lỗi | Checkpoint | Ý nghĩa | Hành động hệ thống |
| :--- | :---: | :--- | :--- |
| `ERR_MISSING_REQUIRED_COLUMN` | CP1 | Thiếu cột trong 12 cột giao dịch bắt buộc | Dừng, giữ nguyên kết quả hợp lệ trước đó |
| `ERR_FILE_READ_FAILED` | CP1 | Không đọc được file CSV / sai encoding nghiêm trọng | Dừng, yêu cầu kiểm tra file đầu vào |
| `ERR_DIM_KEY_NOT_UNIQUE` | CP1 | Khóa chính bảng danh mục bị trùng | Dừng, không tự sửa danh mục |
| `ERR_CONFLICTING_DUPLICATE` | CP2 | Trùng `record_id` nhưng khác nội dung nghiệp vụ | Dừng/cách ly toàn nhóm, yêu cầu người xác nhận |
| `ERR_RECONCILIATION_FAILED` | CP2 | `raw != clean + quarantine + duplicate` | Dừng, báo sai lệch số dòng |
| `ERR_JOIN_FANOUT` | CP2 | Phép nối làm tăng số giao dịch hoặc tổng doanh thu | Dừng, báo bảng gây phồng dòng |
| `ERR_TARGET_KEY_DUPLICATE` | CP2/CP3 | Trùng khóa `(month, campus_id)` ở `targets`/`context` | Dừng, ngăn nhân bội chỉ tiêu |
| `ERR_DECOMPOSITION_MISMATCH` | CP3 | Tổng đóng góp các nhóm không khớp biến động tổng Q4–Q3 | Dừng, không xuất báo cáo chính thức |
| `ERR_PERIOD_CONTAMINATION` | CP3 | Lẫn dữ liệu 2026 vào lịch sử KPI 2025 | Dừng, yêu cầu tách lô replay |

---

## 4. Kiến trúc tích hợp Website (Triển khai trực tuyến ở Task 5)

### 4.1. Mô hình kết nối Frontend – Backend – Agent
- **Frontend (Vercel – Next.js / React)**: Cung cấp giao diện trực tuyến cho giảng viên:
  1. Chọn bộ dữ liệu chuẩn Đề 08 hoặc tải lên bộ CSV mới (hỗ trợ cả `replay_batch.csv` và file test thiếu cột).
  2. Chọn chế độ chạy (`historical_2025` hoặc `replay_test`), chọn chiều phân rã (`category`, `region`, `campus_id`, `channel`, `segment`).
  3. Bấm nút **Chạy Agent** để kích hoạt xử lý thật qua API (không dùng dữ liệu làm sẵn).
  4. Xem trực tiếp trạng thái 3 Checkpoint, báo cáo chất lượng, bảng KPI, 4+ biểu đồ EDA, bảng phân rã doanh thu Q3–Q4, 3 insight và 2 hành động.
  5. Tải xuống trực tiếp các tệp kết quả (`clean.csv`, `quarantine.csv`, `duplicates.csv`, bảng KPI, báo cáo).
- **Backend API (FastAPI – triển khai cùng Vercel Python Serverless hoặc Render/Railway kết nối trực tuyến với Frontend Vercel)**:
  - Gọi trực tiếp `AnalyticsAgentOrchestrator` và 4 Skills Python.
  - Danh sách Endpoint chuẩn hóa:
    - `POST /api/v1/runs`: Nhận cấu hình & tệp (hoặc chọn bộ Đề 08 có sẵn), trả về `run_id` và trạng thái thực thi.
    - `GET /api/v1/runs/{run_id}/status`: Trả về tiến độ từng Skill, kết quả 3 Checkpoint, `warnings` và `errors`.
    - `POST /api/v1/runs/{run_id}/approve`: Ghi nhận xác nhận của con người tại Checkpoint để chạy tiếp (`resume_from`).
    - `GET /api/v1/runs/{run_id}/results`: Trả về JSON tổng hợp (chất lượng, EDA, KPI, phân rã, 3 insight, 2 hành động).
    - `GET /api/v1/runs/{run_id}/download/{artifact_name}`: Tải xuống từng file CSV/JSON/PNG/DOCX.

### 4.2. Cơ chế chạy lại (Resume & Idempotency)
- Mỗi lần chạy có `run_id` riêng lưu tại `data/outputs/<run_id>/`.
- Khi một lần chạy hợp lệ hoàn tất và vượt qua **Checkpoint 3**, hệ thống mới cập nhật con trỏ `data/outputs/latest_valid.json`.
- Nếu lần chạy sau thất bại ở Checkpoint 1 (ví dụ test thiếu cột), `latest_valid.json` hoàn toàn không bị thay đổi.
