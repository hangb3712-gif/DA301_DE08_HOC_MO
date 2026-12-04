# SKILL 3: KPI CALCULATION SKILL

- **Tên Skill**: KPI Calculation Skill (Tính toán KPI chuẩn từ điển dữ liệu)
- **Mã định danh**: `SKL_03_KPI`
- **Phiên bản**: `1.0.0`
- **Phụ trách triển khai (Task 4)**: Hằng (theo kiến trúc từ Yến - Task 1)

## 1. Mục tiêu
Tính toán chính xác 5 KPI bắt buộc và KPI riêng (Mục 5 `DATA_DICTIONARY.md`) ở cấp toàn hệ thống, theo tháng, theo cơ sở (`month`, `campus_id`), theo quý (`Q3` vs `Q4/2025`), và theo các chiều nghiệp vụ; đồng thời gộp đúng cấp `(month, campus_id)` trước khi nối `targets.csv` và `context.csv` để đảm bảo không nhân bội chỉ tiêu hay doanh thu.

## 2. Phạm vi trách nhiệm
- **Bao gồm**:
  - Tính 5 KPI bắt buộc đúng công thức từ điển dữ liệu:
    1. **Tổng doanh thu**: `SUM(r)` (VNĐ), với `r = ROUND_HALF_UP(quantity * unit_price * (1 - discount_rate))` trên `COMPLETED`, ngược lại `0`.
    2. **Tổng lợi nhuận gộp**: `SUM(g)` (VNĐ), với `g = r - c`, `c = quantity * unit_cost` trên `COMPLETED`, ngược lại `0`.
    3. **Biên lợi nhuận**: `SUM(g) / SUM(r)` (tỷ lệ/%, mẫu số `SUM(r) == 0` -> trả `NA` kèm giải thích).
    4. **Giá trị giao dịch hoàn tất bình quân (AOV)**: `SUM(r) / COUNT(COMPLETED)` (VNĐ/giao dịch, mẫu số `0` -> `NA`).
    5. **Tỷ lệ hoàn thành chỉ tiêu**: `SUM(r) / SUM(revenue_target)` tại cùng cấp `(month, campus_id)` (hoặc tổng hợp từ bảng cấp tháng–cơ sở; mẫu số `0` hoặc thiếu chỉ tiêu như `2026-01` -> `NA`, không tự điền `0`).
  - Tính KPI riêng Mục 5:
    6. **Tỷ lệ tham gia bình quân**: `MEAN(attendance_pct)` trên tập `COMPLETED` (%), đối chiếu kèm nhóm khóa (`category`) và số lượt đăng ký (`COUNT(COMPLETED)`).
  - Gộp KPI theo `(month, campus_id)` trước khi nối `targets.csv` và `context.csv`. Xác minh số giao dịch và tổng doanh thu trước/sau nối không đổi.
  - Tính bảng so sánh **Q3 (07–09/2025)** vs **Q4 (10–12/2025)** cùng phạm vi đơn vị: `delta = Q4 - Q3`, `pct_change = (Q4 - Q3) / Q3` (nếu `Q3 == 0` -> `NA`).
  - Xuất dữ liệu trung gian chuẩn hóa (JSON/CSV) dùng chung cho báo cáo, kiểm thử độc lập (Task 5) và Website.
- **Không bao gồm**:
  - **Tuyệt đối không** lấy trung bình của các biên lợi nhuận hoặc trung bình các tỷ lệ hoàn thành để thay cho tỷ lệ của tổng (`SUM/SUM`).
  - **Tuyệt đối không** dùng hàm `round()` mặc định của Python (round-to-even) cho công thức doanh thu; bắt buộc dùng `Decimal` + `ROUND_HALF_UP`.
  - **Tuyệt đối không** cộng dữ liệu `replay_batch.csv` (01/2026) vào lịch sử KPI 2025.

## 3. Input và cấu trúc dữ liệu đầu vào
Xem chi tiết tại `input_schema.json`.
- `integrated_csv_path` (string): Đường dẫn `integrated.csv` từ `SKL_01_DATA_PREP`.
- `targets_csv_path` (string): Đường dẫn `targets.csv` (360 dòng, năm 2025).
- `context_csv_path` (string): Đường dẫn `context.csv` (360 dòng, năm 2025).
- `output_dir` (string): Thư mục xuất các bảng KPI.
- `compare_periods` (object): Mặc định `{"base": "2025-Q3", "current": "2025-Q4"}`.

## 4. Output và cấu trúc kết quả đầu ra
Xem chi tiết tại `output_schema.json`.
- `kpi_overall.json` & `kpi_overall.csv`: 5 KPI chung + KPI riêng toàn kỳ (2025) kèm công thức, đơn vị, tử số, mẫu số và ghi chú xử lý mẫu số bằng 0.
- `kpi_monthly_campus.csv`: Bảng KPI cấp `(month, campus_id)` đã nối `targets.csv` và `context.csv` (không nhân bội chỉ tiêu).
- `kpi_q3_vs_q4.json` & `kpi_q3_vs_q4.csv`: So sánh toàn bộ 6 KPI giữa Q3/2025 và Q4/2025 (`q3_value`, `q4_value`, `delta`, `pct_change`).
- `kpi_attendance_by_category.csv`: Đối chiếu `MEAN(attendance_pct)` theo nhóm khóa (`category`) và số lượt đăng ký.
- `kpi_reconciliation.json`: Bằng chứng kiểm tra số giao dịch và tổng doanh thu trước/sau khi nối `targets`/`context`.

## 5. Các bước thực hiện
1. Đọc `integrated.csv`, `targets.csv`, `context.csv`; xác thực khóa ghép `(month, campus_id)` là duy nhất trên `targets.csv` và `context.csv`.
2. Xác minh lại hoặc tính `r`, `c`, `g` bằng `Decimal` + `ROUND_HALF_UP` (chỉ ghi nhận trên `COMPLETED`; `CANCELLED`/`RETURNED` bằng `0`).
3. Tính 5 KPI chung + KPI riêng ở cấp toàn kỳ 2025 (lưu rõ tử số, mẫu số, đơn vị, trạng thái mẫu số bằng 0).
4. Tổng hợp dữ liệu giao dịch về đúng cấp `(month, campus_id)` gồm: `total_tx`, `completed_tx`, `revenue`, `gross_profit`, `attendance_pct_mean`.
5. Nối `kpi_monthly_campus` với `targets.csv` và `context.csv` theo `(month, campus_id)`. Kiểm tra `SUM(revenue)` và `SUM(total_tx)` khớp 100% với `integrated.csv`.
6. Tính `target_attainment = SUM(revenue) / SUM(revenue_target)` ở từng cấp tổng hợp (nếu mẫu số = 0 hoặc thiếu target -> `NA` + giải thích).
7. Tính bảng so sánh Q3 (07–09/2025) vs Q4 (10–12/2025) trên cùng phạm vi cơ sở (`campus_id`).
8. Xuất các tệp CSV/JSON và ghi nhật ký vào `logs/`.

## 6. Công cụ và thư viện sử dụng
- Python 3.10+, `pandas`, `numpy`, `decimal` (`Decimal`, `ROUND_HALF_UP`), `json`, `logging`.

## 7. Cách gọi Skill
- **Điều kiện kích hoạt**: Được Orchestrator gọi sau khi `SKL_01_DATA_PREP` vượt qua **Checkpoint 2** (có thể chạy song song hoặc ngay sau `SKL_02_EDA`).
- **Chữ ký hàm chuẩn**:
  ```python
  run_kpi_calculation(payload: dict) -> dict
  ```

## 8. Điều kiện kiểm tra đầu vào (Input Validation)
- `integrated.csv` tồn tại và đã vượt qua đối soát dòng của `SKL_01_DATA_PREP`.
- `targets.csv` có khóa `(month, campus_id)` duy nhất và `revenue_target >= 0`.
- `context.csv` có khóa `(month, campus_id)` duy nhất.

## 9. Điều kiện kiểm tra đầu ra (Output Validation)
- `SUM(kpi_monthly_campus.revenue) == SUM(integrated.revenue)` (sai lệch = 0 VNĐ).
- `SUM(kpi_monthly_campus.total_tx) == len(integrated)` (sai lệch = 0 dòng).
- `SUM(kpi_monthly_campus.revenue_target) == SUM(targets.revenue_target)` cho các tháng–cơ sở khớp phạm vi 2025 (không nhân bội target theo số giao dịch).
- Không có giá trị `Inf` hoặc `-Inf`; mọi mẫu số bằng 0 trả về `null`/`NA` kèm trường giải thích.
- Khớp kết quả đối chiếu độc lập của Task 5 trên ít nhất 3 KPI.

## 10. Trường hợp báo lỗi hoặc dừng
- **DỪNG BẮT BUỘC (HALT)**:
  - Khóa `(month, campus_id)` trong `targets.csv` hoặc `context.csv` bị trùng -> `ERR_TARGET_KEY_DUPLICATE`.
  - Tổng doanh thu hoặc số giao dịch thay đổi sau khi nối `targets`/`context` -> `ERR_KPI_JOIN_MISMATCH`.
  - Lẫn dữ liệu năm khác (ví dụ 2026 từ `replay_batch`) vào chế độ tính KPI lịch sử 2025 -> `ERR_PERIOD_CONTAMINATION`.
- **CẢNH BÁO (WARN)**:
  - Có tháng–cơ sở không có chỉ tiêu (`revenue_target` là `NA`, ví dụ khi chạy test 01/2026) -> trả `NA` và ghi chú rõ, không gán 0.

## 11. Các Skill phụ thuộc
- **Phụ thuộc trước**: `SKL_01_DATA_PREP`.
- **Cung cấp đầu vào cho**: `SKL_04_DIAGNOSIS`.

## 12. Cách lưu nhật ký
- Ghi log JSONL vào `logs/run_<run_id>.jsonl` với `skill_id = "SKL_03_KPI"`, ghi nhận tổng doanh thu, lợi nhuận gộp, số giao dịch `COMPLETED`, kết quả đối soát join, `duration_ms`, `status`.

## 13. Khả năng tái sử dụng trong Website
- Là **nguồn chân lý duy nhất (Single Source of Truth)** cho mọi KPI hiển thị trên Website và trong Báo cáo. Website đọc trực tiếp JSON trả về từ `run_kpi_calculation(payload)`, tuyệt đối không viết lại công thức KPI bằng JavaScript ở frontend.
