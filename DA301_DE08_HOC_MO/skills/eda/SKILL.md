# SKILL 2: EDA SKILL

- **Tên Skill**: Exploratory Data Analysis Skill (Phân tích khám phá dữ liệu và hình thành giả thuyết)
- **Mã định danh**: `SKL_02_EDA`
- **Phiên bản**: `1.0.0`
- **Phụ trách triển khai (Task 3)**: Ly (theo kiến trúc từ Yến - Task 1)

## 1. Mục tiêu
Thực hiện phân tích khám phá định lượng trên tập giao dịch `COMPLETED` đã làm sạch và hợp nhất từ `SKL_01_DATA_PREP`, tính bộ thống kê mô tả doanh thu giao dịch, trực quan hóa tối thiểu 4 biểu đồ cốt lõi, đánh giá tương quan giữa `discount_rate` và `attendance_pct`, khảo sát tối thiểu 2 ngoại lai hợp lệ và hình thành 2 giả thuyết có thể kiểm chứng cho `SKL_04_DIAGNOSIS`.

## 2. Phạm vi trách nhiệm
- **Bao gồm**:
  - Lọc chính xác tập quan sát `status == "COMPLETED"` (ghi rõ số quan sát `N` và đơn vị VNĐ / %).
  - Tính thống kê mô tả cho doanh thu mỗi giao dịch (`revenue`): `count`, `mean`, `median`, `std` (ghi rõ quy ước độ lệch chuẩn: mẫu `ddof=1` mặc định, nhất quán toàn dự án), `min`, `max`, `P25`, `P75`, kèm `IQR`.
  - Tạo tối thiểu 4 biểu đồ chuẩn xuất PNG (300 DPI) và dữ liệu JSON cho Website:
    1. Phân phối doanh thu giao dịch `COMPLETED` (Histogram + Boxplot / đánh dấu Mean & Median).
    2. Xu hướng doanh thu & số lượt đăng ký theo tháng (01–12/2025, nổi bật Q3 vs Q4).
    3. So sánh theo nhóm (cơ sở/vùng, kênh tuyển sinh, nhóm khóa học `category`).
    4. Quan hệ hai biến giữa `discount_rate` và `attendance_pct` (Scatter/Hexbin kèm đường xu hướng).
  - Phân tích tương quan giữa `discount_rate` và `attendance_pct` trên toàn bộ cặp hợp lệ thuộc `COMPLETED`: chọn Pearson hoặc Spearman (có kiểm định phân phối/độ lệch/ngoại lai để giải thích lựa chọn), công bố số cặp hợp lệ `n_valid_pairs`, giá trị hệ số, `p-value`, chiều, mức độ liên hệ và giới hạn diễn giải (tương quan không đồng nghĩa nhân quả).
  - Kiểm tra chi tiết tối thiểu 2 giao dịch ngoại lai hợp lệ (dựa trên IQR/P99 của `revenue` hoặc `quantity`), xác nhận lý do giữ lại.
  - Hình thành 2 giả thuyết có thể kiểm chứng liên quan đến mức ưu đãi học phí (`discount_rate`), nhóm khóa học (`category`) và mức tham gia (`attendance_pct`).
- **Không bao gồm**:
  - Không thay đổi dữ liệu sạch hoặc tự ý xóa ngoại lai.
  - Không kết luận chất lượng giảng dạy hoặc kết quả học tập (dữ liệu không có điểm đánh giá).
  - Không dùng `event_score` thay thế cho `attendance_pct`.

## 3. Input và cấu trúc dữ liệu đầu vào
Xem chi tiết tại `input_schema.json`.
- `integrated_csv_path` (string): Đường dẫn tới `integrated.csv` từ `SKL_01_DATA_PREP`.
- `output_dir` (string): Thư mục xuất bảng thống kê, biểu đồ và báo cáo EDA.
- `std_ddof` (integer): `1` (mẫu - mặc định) hoặc `0` (tổng thể), bắt buộc ghi nhận trong output.
- `correlation_method` (enum): `"auto"` | `"spearman"` | `"pearson"` (mặc định `"auto"` chọn dựa trên kiểm tra phân phối và giải thích).
- `period_filter` (object, optional): Lọc phạm vi thời gian (mặc định năm 2025).

## 4. Output và cấu trúc kết quả đầu ra
Xem chi tiết tại `output_schema.json`.
- `eda_summary_stats.json` & `eda_summary_stats.csv`: Thống kê mô tả doanh thu `COMPLETED` (`N`, `mean`, `median`, `std`, `ddof`, `min`, `max`, `p25`, `p75`, `unit`).
- `eda_correlation.json`: Phương pháp chọn (Pearson/Spearman), lý do chọn, `n_valid_pairs`, hệ số tương quan, `p_value`, diễn giải chiều/mức độ/giới hạn.
- `eda_outliers.csv` & `eda_outliers.json`: Danh sách ngoại lai hợp lệ và phân tích chi tiết tối thiểu 2 trường hợp điển hình.
- `hypotheses.json`: 2 giả thuyết chuẩn hóa (`hypothesis_id`, `statement`, `variables`, `expected_direction`, `test_plan`) chuyển giao cho `SKL_04_DIAGNOSIS`.
- `charts/`: Tối thiểu 4 tệp ảnh biểu đồ (`chart_01_distribution.png`, `chart_02_monthly_trend.png`, `chart_03_group_comparison.png`, `chart_04_discount_vs_attendance.png`) và dữ liệu JSON tương ứng để Website hiển thị.

## 5. Các bước thực hiện
1. Đọc `integrated.csv`, xác thực có đủ các cột cần thiết và kiểm tra `Checkpoint 2` đã đạt.
2. Lọc tập `COMPLETED`, ghi nhận tổng số giao dịch toàn tập và số giao dịch `COMPLETED`.
3. Tính toán bộ chỉ số thống kê mô tả của `revenue` trên `COMPLETED` với `ddof` đã cấu hình; trích xuất số liệu giải thích chênh lệch `mean` vs `median` và độ phân tán `std`.
4. Kiểm tra phân phối của `discount_rate` và `attendance_pct` (skewness, ngoại lai, tuyến tính/đơn điệu), chọn Pearson hoặc Spearman, lọc cặp đủ cả hai giá trị (không `NA`), tính hệ số và `p-value`.
5. Xác định các ngoại lai hợp lệ bằng quy tắc IQR (`Q3 + 1.5 * IQR`) / phân vị cao, trích xuất chi tiết ít nhất 2 trường hợp (mã `record_id`, `course_id`, `quantity`, `unit_price`, `revenue`, `channel`).
6. Sinh tối thiểu 4 biểu đồ bằng `matplotlib`/`seaborn` (lưu PNG + JSON).
7. Xuất tệp `hypotheses.json` chứa 2 giả thuyết có cấu trúc để `SKL_04_DIAGNOSIS` kiểm chứng.
8. Kiểm tra đầu ra và ghi nhật ký vào `logs/`.

## 6. Công cụ và thư viện sử dụng
- Python 3.10+, `pandas`, `numpy`, `scipy.stats` (`pearsonr`, `spearmanr`), `matplotlib`, `seaborn`, `json`, `logging`.

## 7. Cách gọi Skill
- **Điều kiện kích hoạt**: Được Orchestrator gọi sau khi `SKL_01_DATA_PREP` hoàn tất và vượt qua **Checkpoint 2**.
- **Chữ ký hàm chuẩn**:
  ```python
  run_eda(payload: dict) -> dict
  ```
- **Tham số truyền vào**: Theo `input_schema.json`.

## 8. Điều kiện kiểm tra đầu vào (Input Validation)
- Tệp `integrated.csv` tồn tại, không rỗng và chứa các cột: `record_id`, `status`, `revenue`, `discount_rate`, `attendance_pct`, `month`, `campus_id`, `region`, `channel`, `category`, `segment`.
- Tập `COMPLETED` có số quan sát `N > 0`.
- `std_ddof` thuộc `{0, 1}`.

## 9. Điều kiện kiểm tra đầu ra (Output Validation)
- Mọi chỉ số thống kê đều gắn rõ: tập quan sát (`COMPLETED`), đơn vị (`VNĐ` hoặc `%`), `N`, và quy ước `ddof`.
- Tương quan công bố rõ `n_valid_pairs`, phương pháp (Pearson/Spearman), hệ số và `p-value`.
- Tồn tại tối thiểu 4 biểu đồ hợp lệ (file PNG tồn tại, dung lượng > 0).
- Có tối thiểu 2 ngoại lai được kiểm tra và 2 giả thuyết hợp lệ trong `hypotheses.json`.

## 10. Trường hợp báo lỗi hoặc dừng
- **DỪNG BẮT BUỘC (HALT)**:
  - `integrated.csv` không tồn tại hoặc thiếu cột đầu vào -> `ERR_EDA_INPUT_INVALID`.
  - Số giao dịch `COMPLETED == 0` -> `ERR_NO_COMPLETED_RECORDS`.
  - `n_valid_pairs < 3` khi tính tương quan -> `ERR_INSUFFICIENT_CORR_PAIRS`.
- **CẢNH BÁO (WARN)**:
  - Số cặp hợp lệ `n_valid_pairs` nhỏ hơn tổng `COMPLETED` do có `NA` ở `attendance_pct` (ghi nhận rõ tỷ lệ khuyết).

## 11. Các Skill phụ thuộc
- **Phụ thuộc trước**: `SKL_01_DATA_PREP`.
- **Cung cấp đầu vào cho**: `SKL_04_DIAGNOSIS` (cung cấp `hypotheses.json` và ngữ cảnh phân phối/ngoại lai).

## 12. Cách lưu nhật ký
- Ghi log cấu trúc JSONL vào `logs/run_<run_id>.jsonl` với `skill_id = "SKL_02_EDA"`, ghi nhận `completed_count`, `std_ddof`, `corr_method`, `n_valid_pairs`, `charts_generated`, `duration_ms`, `status`.

## 13. Khả năng tái sử dụng trong Website
- Website gọi `run_eda(payload)` để sinh bảng thống kê mô tả, hiển thị 4+ biểu đồ trực tiếp trên dashboard (dưới dạng ảnh hoặc biểu đồ tương tác từ JSON) và cho phép tải xuống báo cáo EDA.
