# Báo cáo chất lượng dữ liệu - SKL_01_DATA_PREP (task2_20261204_153757)

- Chế độ: `historical_2025`
- raw_rows = 48,480; clean = 45,120; quarantine = 2,880; duplicates = 480; chênh lệch = 0
- Tổng doanh thu clean (VNĐ) = 465,720,850,973

## Lý do cách ly

- INVALID_FK_COURSE_ID: 480
- NON_NUMERIC_UNIT_PRICE: 480
- DISCOUNT_RATE_OUT_OF_RANGE: 480
- QUANTITY_LE_ZERO: 480
- INVALID_CALENDAR_DATE: 480
- MISSING_CAMPUS_ID: 480

## Checkpoints

- CP1_SCHEMA: CONTINUE - Đủ tệp, đủ 12 cột bắt buộc sau schema_mapping, khóa danh mục duy nhất.
- CP2_CLEAN_JOIN: WARN - Đối soát raw = clean + quarantine + duplicates đạt; không xung đột chưa xử lý.
- CP3_ACCEPTANCE: WARN - Số giao dịch, record_id duy nhất và tổng doanh thu không đổi qua mọi phép nối.

## Cảnh báo

- 257 giao dịch ngoại lai hợp lệ được gắn cờ và GIỮ LẠI (xem outlier_review.csv).
- Tỷ lệ cách ly 5.94% > 5%.
- 11412 giao dịch sạch không có sự kiện (event_count=0, event_score_mean=NA) - không ảnh hưởng phép tính doanh thu.