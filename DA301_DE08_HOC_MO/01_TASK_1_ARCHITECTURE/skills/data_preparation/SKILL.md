# SKILL 1: DATA PREPARATION SKILL

- **Tên Skill**: Data Preparation Skill (Chuẩn bị, làm sạch và hợp nhất dữ liệu)
- **Mã định danh**: `SKL_01_DATA_PREP`
- **Phiên bản**: `1.0.0`
- **Phụ trách triển khai (Task 2)**: Duy (theo kiến trúc từ Yến - Task 1)

## 1. Mục tiêu
Tiếp nhận toàn bộ dữ liệu thô từ 2 nguồn giao dịch (`source_A.csv`: 24.000 dòng, `source_B.csv`: 24.480 dòng; tổng 48.480 dòng) và các bảng danh mục/sự kiện (`units.csv`, `items.csv`, `parties.csv`, `targets.csv`, `context.csv`, `events.csv`), thực hiện chuẩn hóa schema, kiểm tra tính toàn vẹn, khử trùng, cách ly lỗi có dấu vết, tổng hợp nhật ký sự kiện và hợp nhất bảng phân tích sạch phục vụ EDA, tính KPI và chẩn đoán mà không làm sai lệch số giao dịch hay tổng doanh thu.

## 2. Phạm vi trách nhiệm
- **Bao gồm**:
  - Kiểm tra tồn tại tệp, đối chiếu `manifest.json` (tùy chọn checksum SHA-256), kiểm tra đủ 12 cột bắt buộc sau ánh xạ `schema_mapping.json`.
  - Đọc dữ liệu bằng thư viện CSV/Pandas (`utf-8-sig`), gắn dấu vết `source_file` và `source_row` (đánh số từ 1 sau dòng tiêu đề).
  - Chuẩn hóa: cắt khoảng trắng, chuyển chữ hoa cho mã (`record_id`, `campus_id`, `course_id`, `learner_id`), `channel`, `status`; chuẩn hóa ngày (`YYYY-MM-DD`, `DD/MM/YYYY`); loại bỏ dấu phẩy hàng nghìn ở trường số trước khi ép kiểu.
  - Khử trùng theo `record_id` sau chuẩn hóa; phát hiện xung đột nội dung (trùng mã nhưng khác giá trị nghiệp vụ) để dừng/cách ly toàn nhóm cho con người kiểm tra.
  - Cách ly (`quarantine.csv`) các dòng thiếu khóa, sai khóa ngoại, sai định dạng ngày/số, `quantity <= 0`, giá/chi phí âm, `discount_rate` ngoài `[0, 1]`, `attendance_pct` ngoài `[0, 100]`, `channel`/`status` ngoài danh mục hợp lệ.
  - Đánh dấu ngoại lai hợp lệ (`is_outlier_flag`) theo quy tắc kiểm tra nhưng **giữ nguyên** trong `clean.csv` (không xóa chỉ vì lớn).
  - Tổng hợp `events.csv` về 1 dòng/`record_id` (`event_count`, `event_score_mean`; không có sự kiện thì `event_count = 0`, `event_score_mean = NA`).
  - Nối nhiều–một với `units.csv`, `items.csv`, `parties.csv` và bảng `events` đã tổng hợp để tạo `integrated.csv`.
  - Đối soát số dòng (`raw_rows = clean_rows + quarantine_rows + duplicate_rows`) và đối soát số giao dịch + tổng doanh thu trước/sau phép nối.
  - Hỗ trợ chế độ nạp lại (`replay_mode=True`) trên bản sao trạng thái cho `replay_batch.csv` (không ghi đè lịch sử 2025).
- **Không bao gồm**:
  - Không tự điền (impute) mã, ngày, giá bị thiếu (không dùng `items.standard_price` thay cho `unit_price`).
  - Không tự sửa bảng danh mục chuẩn (`units`, `items`, `parties`).
  - Không tự chọn bản ghi khi trùng `record_id` nhưng khác nội dung.
  - Không tính KPI tổng hợp cấp doanh nghiệp hay vẽ biểu đồ EDA (thuộc `SKL_02` và `SKL_03`).

## 3. Input và cấu trúc dữ liệu đầu vào
Xem chi tiết tại `input_schema.json`.
- `raw_dir` (string): Thư mục chứa dữ liệu gốc (không ghi đè).
- `schema_mapping_path` (string): Đường dẫn `schema_mapping.json`.
- `manifest_path` (string, optional): Đường dẫn `manifest.json`.
- `output_dir` (string): Thư mục lưu dữ liệu sạch, cách ly, bản dư và báo cáo chất lượng.
- `run_mode` (enum): `"historical_2025"` | `"replay_test"`.
- `replay_file` (string, optional): Đường dẫn `replay_batch.csv` khi `run_mode == "replay_test"`.
- `strict_conflict_policy` (enum): `"halt"` (mặc định) | `"quarantine_group"`.

## 4. Output và cấu trúc kết quả đầu ra
Xem chi tiết tại `output_schema.json`.
- `clean.csv`: Toàn bộ giao dịch hợp lệ (gồm `COMPLETED`, `CANCELLED`, `RETURNED`), đầy đủ 12 cột chuẩn + `source_file`, `source_row`, `month`, `quarter`, `revenue`, `cost`, `gross_profit`, `gross_margin`, `is_outlier_flag`.
- `integrated.csv`: `clean.csv` đã nối nhiều–một với `units.csv`, `items.csv`, `parties.csv` và bảng tổng hợp `events` (`event_count`, `event_score_mean`).
- `quarantine.csv`: Các dòng không đạt quy tắc kèm `source_file`, `source_row`, `reason` (ghép nhiều lý do nếu có, mỗi dòng chỉ đếm 1 lần).
- `duplicates.csv`: Các bản ghi dư sau khử trùng kèm `source_file`, `source_row`, `reason = "DUPLICATE_RECORD_ID"`.
- `data_quality_report.json` & `data_quality_report.md`: Thống kê trước/sau làm sạch, bảng đối soát dòng, kiểm tra khóa ngoại, danh sách xung đột (nếu có) và kiểm chứng bảo toàn doanh thu/số giao dịch sau phép nối.

## 5. Các bước thực hiện
1. Kiểm tra tồn tại tệp, đối chiếu `manifest.json` (nếu có) và xác thực cấu trúc cột của `source_A.csv`, `source_B.csv` theo `schema_mapping.json` (**Checkpoint 1**).
2. Đọc `source_A.csv` và `source_B.csv` với encoding `utf-8-sig`, gắn `source_file` và `source_row` (1-indexed), đổi tên cột `source_B.csv` về schema chuẩn, hợp nhất thành bảng thô 48.480 dòng.
3. Chuẩn hóa chuỗi (`strip`, `upper` cho mã, `channel`, `status`), chuẩn hóa số (bỏ dấu phẩy hàng nghìn), chuẩn hóa ngày (`YYYY-MM-DD`, `DD/MM/YYYY`).
4. Khử trùng theo `record_id` sau chuẩn hóa:
   - Nếu trùng `record_id` và nội dung nghiệp vụ tương đương: giữ bản đầu tiên, đẩy bản dư vào `duplicates.csv`.
   - Nếu trùng `record_id` nhưng khác nội dung nghiệp vụ: kích hoạt cảnh báo/dừng theo `strict_conflict_policy` (**Checkpoint 2**).
5. Kiểm tra từng quy tắc hợp lệ (thiếu khóa, khóa ngoại với `units`/`items`/`parties`, miền giá trị `quantity > 0`, `unit_price >= 0`, `unit_cost >= 0`, `discount_rate in [0, 1]`, `attendance_pct in [0, 100]`, ngày hợp lệ trong phạm vi kỳ, `channel` & `status` hợp lệ). Ghi dòng lỗi vào `quarantine.csv` kèm `reason`.
6. Tính các trường giao dịch theo Mục 5 `DATA_DICTIONARY.md` bằng `Decimal` + `ROUND_HALF_UP`: `revenue`, `cost`, `gross_profit`, `gross_margin`, gắn cờ ngoại lai hợp lệ `is_outlier_flag` (không xóa).
7. Đối soát bắt buộc: `raw_rows == clean_rows + quarantine_rows + duplicate_rows`.
8. Tổng hợp `events.csv` theo `record_id` -> `event_count`, `event_score_mean` (giữ `NA` nếu không có sự kiện). Đảm bảo sự kiện của `record_id` bị cách ly không kéo dòng cách ly quay lại bảng sạch.
9. Nối nhiều–một (`left join`) `clean.csv` với `units`, `items`, `parties` và `events_agg` tạo `integrated.csv`. Kiểm tra tính duy nhất của khóa danh mục và xác minh `row_count` & `SUM(revenue)` không đổi trước/sau nối (**Checkpoint 2**).
10. Xuất file kết quả và ghi nhật ký chạy vào `logs/`.

## 6. Công cụ và thư viện sử dụng
- Python 3.10+, `pandas`, `numpy`, `decimal` (`Decimal`, `ROUND_HALF_UP`), `csv`, `json`, `hashlib`, `logging`.

## 7. Cách gọi Skill
- **Điều kiện kích hoạt**: Được Orchestrator gọi ở bước đầu tiên của pipeline (sau khi người dùng chọn bộ dữ liệu/lô chạy trên CLI hoặc Website).
- **Chữ ký hàm chuẩn**:
  ```python
  run_data_preparation(payload: dict) -> dict
  ```
- **Tham số truyền vào**: Theo `input_schema.json` (gồm `run_id`, `raw_dir`, `schema_mapping_path`, `output_dir`, `run_mode`, v.v.).

## 8. Điều kiện kiểm tra đầu vào (Input Validation)
- Tất cả tệp bắt buộc tồn tại và đọc được bằng `utf-8-sig`.
- Sau khi áp dụng `schema_mapping.json`, bảng giao dịch có đủ 12 cột bắt buộc theo Mục 2 `DATA_DICTIONARY.md`.
- Khóa chính các bảng danh mục (`campus_id`, `course_id`, `learner_id`, `event_id`) là duy nhất, không rỗng.

## 9. Điều kiện kiểm tra đầu ra (Output Validation)
- `raw_rows == clean_rows + quarantine_rows + duplicate_rows` (sai lệch = 0).
- `record_id` trong `clean.csv` và `integrated.csv` là duy nhất 100%.
- `len(integrated.csv) == len(clean.csv)` và `SUM(integrated.revenue) == SUM(clean.revenue)`.
- Mọi dòng trong `quarantine.csv` và `duplicates.csv` đều có `source_file`, `source_row`, `reason` không rỗng.
- Không sửa đổi bất kỳ byte nào của tệp gốc trong `raw_dir`.

## 10. Trường hợp báo lỗi hoặc dừng
- **DỪNG BẮT BUỘC (HALT)**:
  - Thiếu bất kỳ cột bắt buộc nào trong 12 cột giao dịch -> trả mã lỗi `ERR_MISSING_REQUIRED_COLUMN`, giữ nguyên kết quả hợp lệ trước đó.
  - Không đọc được tệp hoặc sai định dạng CSV nghiêm trọng -> `ERR_FILE_READ_FAILED`.
  - Trùng `record_id` nhưng khác nội dung nghiệp vụ (khi `strict_conflict_policy == "halt"`) -> `ERR_CONFLICTING_DUPLICATE`.
  - Đối soát số dòng không khớp hoặc phép nối làm phồng số dòng/doanh thu -> `ERR_RECONCILIATION_FAILED` / `ERR_JOIN_FANOUT`.
  - Khóa danh mục bị trùng -> `ERR_DIM_KEY_NOT_UNIQUE`.
- **CẢNH BÁO (WARN)**:
  - Tỷ lệ cách ly bất thường (>5% tổng dòng) hoặc phát hiện ngoại lai giá trị lớn (vẫn giữ bản ghi hợp lệ và gắn cờ).

## 11. Các Skill phụ thuộc
- **Phụ thuộc trước**: Không (là Skill đầu nguồn).
- **Cung cấp đầu vào cho**: `SKL_02_EDA`, `SKL_03_KPI`, `SKL_04_DIAGNOSIS`.

## 12. Cách lưu nhật ký
- Ghi log cấu trúc JSONL vào `logs/run_<run_id>.jsonl` gồm: `timestamp`, `run_id`, `skill_id = "SKL_01_DATA_PREP"`, `status`, `duration_ms`, `input_files`, `row_counts`, `reconciliation_passed`, `warnings`, `errors`.

## 13. Khả năng tái sử dụng trong Website
- API backend của Website gọi trực tiếp hàm `run_data_preparation(payload)` cho cả bộ dữ liệu gốc 2025 và lô tải lên mới (như `replay_batch.csv` hoặc file kiểm thử thiếu cột).
- Kết quả `data_quality_report.json` được render trực tiếp lên giao diện web; các file `clean.csv`, `quarantine.csv`, `duplicates.csv` cho phép giảng viên tải xuống trực tiếp.
