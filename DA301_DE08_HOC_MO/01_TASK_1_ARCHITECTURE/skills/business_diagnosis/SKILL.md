# SKILL 4: BUSINESS DIAGNOSIS SKILL

- **Tên Skill**: Business Diagnosis Skill (Chẩn đoán biến động doanh thu và khuyến nghị hành động)
- **Mã định danh**: `SKL_04_DIAGNOSIS`
- **Phiên bản**: `1.0.0`
- **Phụ trách triển khai (Task 4)**: Hằng (theo kiến trúc từ Yến - Task 1)

## 1. Mục tiêu
Trả lời trực tiếp câu hỏi nghiệp vụ trọng tâm của Ban Giám đốc Trung tâm đào tạo Học Mở: *"Cơ sở, kênh tuyển sinh và nhóm khóa học nào đóng góp vào biến động doanh thu học phí ghi nhận giữa quý III và quý IV năm 2025?"*, đồng thời kiểm chứng 2 giả thuyết từ `SKL_02_EDA`, so sánh mức tham gia (`attendance_pct`) giữa các kênh có kiểm soát cơ cấu nhóm khóa học, và xuất 3 insight có bằng chứng định lượng kèm 2 hành động thực thi.

## 2. Phạm vi trách nhiệm
- **Bao gồm**:
  - Phân rã biến động doanh thu `Q4 - Q3 (2025)` theo tối thiểu 2 chiều độc lập (khuyến nghị phân rã đầy đủ cả 4 chiều: `category` [nhóm khóa học], `region`/`campus_id` [vùng/cơ sở], `channel` [kênh tuyển sinh], `segment` [phân khúc học viên]).
  - Đối soát từng chiều riêng lẻ: tổng chênh lệch (`SUM(delta_group)`) của mỗi chiều phải khớp tuyệt đối 100% với chênh lệch tổng doanh thu (`total_delta = Q4_total - Q3_total`).
  - Kiểm chứng định lượng 2 giả thuyết từ `hypotheses.json` (`SKL_02_EDA`) bằng thống kê mô tả, kiểm định phù hợp (ví dụ Mann-Whitney U / Kruskal-Wallis / kiểm định tương quan có phân tầng) và nêu rõ kết luận (Ủng hộ / Bác bỏ / Chưa đủ bằng chứng).
  - So sánh `MEAN(attendance_pct)` (trên `COMPLETED`) giữa các kênh (`DIRECT`, `WEBSITE`, `PARTNER`) **có kiểm soát cơ cấu nhóm khóa học (`category`)** (phân tích hai chiều `channel x category` và phân tích tỷ trọng khóa học để phát hiện hiệu ứng pha trộn cơ cấu / Simpson's paradox nếu có).
  - Tổng hợp **3 insight** có dẫn chứng số liệu cụ thể, rõ tập quan sát và đơn vị.
  - Đề xuất **2 hành động** điều chỉnh tư vấn tuyển sinh hoặc hỗ trợ học viên, mỗi hành động ghi rõ: đối tượng, cách thực hiện, KPI theo dõi và giới hạn/rủi ro.
- **Không bao gồm**:
  - **Tuyệt đối không** cộng đóng góp của hai chiều phân tích khác nhau thành một tổng (ví dụ không cộng delta theo `channel` với delta theo `category`).
  - **Tuyệt đối không** kết luận về chất lượng giảng dạy hoặc kết quả học tập vì dữ liệu không có điểm kiểm tra/đánh giá (`event_score` chỉ là điểm mã hóa tương tác, không phải điểm học tập).
  - Không bịa số liệu hoặc đưa nhận định thiếu bằng chứng từ bảng tính.

## 3. Input và cấu trúc dữ liệu đầu vào
Xem chi tiết tại `input_schema.json`.
- `integrated_csv_path` (string): Đường dẫn `integrated.csv` từ `SKL_01_DATA_PREP`.
- `eda_artifacts_dir` (string): Thư mục chứa kết quả EDA và `hypotheses.json` từ `SKL_02_EDA`.
- `kpi_artifacts_dir` (string): Thư mục chứa `kpi_q3_vs_q4.json` và `kpi_monthly_campus.csv` từ `SKL_03_KPI`.
- `dimensions` (array of strings): Danh sách chiều phân rã, tối thiểu 2 chiều trong `["category", "region", "campus_id", "channel", "segment"]`.
- `output_dir` (string): Thư mục xuất kết quả chẩn đoán và báo cáo.

## 4. Output và cấu trúc kết quả đầu ra
Xem chi tiết tại `output_schema.json`.
- `revenue_decomposition.json` & `revenue_decomposition_<dim>.csv`: Bảng phân rã biến động Q3–Q4 theo từng chiều (`q3_rev`, `q4_rev`, `delta_rev`, `pct_change`, `contribution_share_pct`) kèm cờ đối soát `reconciled == true`.
- `hypothesis_verification.json`: Kết quả kiểm chứng định lượng 2 giả thuyết từ `SKL_02_EDA`.
- `channel_attendance_mix.csv` & `channel_attendance_mix.json`: So sánh `attendance_pct` theo `channel` và ma trận `channel x category` (có kiểm soát cơ cấu nhóm khóa học).
- `diagnosis_report.json` & `diagnosis_report.md`: Báo cáo chẩn đoán hoàn chỉnh gồm 3 insight có số liệu và 2 hành động (đối tượng, cách thực hiện, KPI theo dõi, giới hạn).

## 5. Các bước thực hiện
1. Đọc `integrated.csv`, `hypotheses.json` và `kpi_q3_vs_q4.json`. Xác thực các chiều phân rã hợp lệ và không giao nhau.
2. Lọc giao dịch thuộc Q3 (`2025-07` đến `2025-09`) và Q4 (`2025-10` đến `2025-12`), xác nhận cùng phạm vi cơ sở (`campus_id`).
3. Với từng chiều độc lập trong `dimensions`: tính doanh thu Q3, Q4, `delta_rev = Q4 - Q3`, `pct_change`, và tỷ trọng đóng góp vào biến động tổng. Đối soát `SUM(delta_rev) == total_delta_rev`.
4. Chạy kiểm chứng thống kê cho 2 giả thuyết nhận từ `SKL_02_EDA`; lưu đầy đủ cỡ mẫu, chỉ số so sánh, giá trị kiểm định và kết luận.
5. Tính bảng so sánh `attendance_pct` theo `channel`, sau đó phân tầng theo `channel x category` và tính tỷ trọng đăng ký từng `category` trong mỗi `channel` để tách biệt hiệu ứng kênh và hiệu ứng cơ cấu khóa học.
6. Tổng hợp 3 insight có dẫn chứng trực tiếp từ bảng tính và 2 hành động tư vấn tuyển sinh / hỗ trợ học viên (kiểm tra tự động không chứa kết luận vi phạm phạm vi về chất lượng giảng dạy/kết quả học tập).
7. Đệ trình **Checkpoint 3** (trước khi chấp nhận báo cáo chính thức) và ghi nhật ký vào `logs/`.

## 6. Công cụ và thư viện sử dụng
- Python 3.10+, `pandas`, `numpy`, `scipy.stats`, `json`, `logging`.

## 7. Cách gọi Skill
- **Điều kiện kích hoạt**: Được Orchestrator gọi sau khi cả `SKL_02_EDA` và `SKL_03_KPI` đều hoàn tất thành công.
- **Chữ ký hàm chuẩn**:
  ```python
  run_business_diagnosis(payload: dict) -> dict
  ```

## 8. Điều kiện kiểm tra đầu vào (Input Validation)
- Tồn tại `integrated.csv`, `hypotheses.json` (có ít nhất 2 giả thuyết) và `kpi_q3_vs_q4.json`.
- Tham số `dimensions` có ít nhất 2 chiều hợp lệ.

## 9. Điều kiện kiểm tra đầu ra (Output Validation)
- Với mỗi chiều phân rã: các nhóm không giao nhau và `ABS(SUM(delta_group) - total_delta) == 0` (tính theo VNĐ nguyên).
- Không có phép cộng đóng góp giữa 2 chiều khác nhau.
- Cả 2 giả thuyết đều có bằng chứng định lượng rõ ràng.
- Bảng so sánh kênh có đầy đủ phân tầng theo `category`.
- Có đúng ≥3 insight kèm số liệu và ≥2 hành động đủ 4 thành phần (đối tượng, cách thực hiện, KPI theo dõi, giới hạn).
- Vượt qua kiểm tra phạm vi: không suy diễn chất lượng giảng dạy/kết quả học tập.

## 10. Trường hợp báo lỗi hoặc dừng
- **DỪNG BẮT BUỘC (HALT)**:
  - Tổng đóng góp theo một chiều không khớp biến động tổng doanh thu Q4–Q3 -> `ERR_DECOMPOSITION_MISMATCH`.
  - Thiếu giả thuyết từ `SKL_02_EDA` hoặc thiếu KPI Q3–Q4 từ `SKL_03_KPI` -> `ERR_DIAGNOSIS_DEPENDENCY_MISSING`.
  - Số chiều phân rã `< 2` -> `ERR_INSUFFICIENT_DIMENSIONS`.
- **CẢNH BÁO (WARN)**:
  - Có nhóm mới xuất hiện ở Q4 mà Q3 = 0 (`pct_change = NA`, vẫn giữ `delta_rev` hợp lệ).

## 11. Các Skill phụ thuộc
- **Phụ thuộc trước**: `SKL_01_DATA_PREP`, `SKL_02_EDA`, `SKL_03_KPI`.
- **Cung cấp đầu vào cho**: Giai đoạn Quality Assurance (Task 5), Reporting và Website.

## 12. Cách lưu nhật ký
- Ghi log JSONL vào `logs/run_<run_id>.jsonl` với `skill_id = "SKL_04_DIAGNOSIS"`, ghi nhận danh sách chiều đã phân rã, kết quả đối soát từng chiều, trạng thái kiểm chứng giả thuyết, `duration_ms`, `status`.

## 13. Khả năng tái sử dụng trong Website
- Website gọi `run_business_diagnosis(payload)` để hiển thị bảng đóng góp biến động doanh thu Q3–Q4 theo chiều người dùng chọn, bảng kiểm chứng giả thuyết, ma trận tham gia `channel x category`, 3 insight và 2 khuyến nghị hành động kèm nút tải báo cáo.
