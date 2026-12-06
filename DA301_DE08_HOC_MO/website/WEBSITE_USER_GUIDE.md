# HƯỚNG DẪN SỬ DỤNG WEBSITE (USER GUIDE)
## Học Mở – AI Business Diagnostic Agent (DA301 Đề 08)

Website gồm **9 phân hệ** được điều hướng từ thanh Sidebar bên trái:

1. **📊 1. Tổng quan Dashboard**: Hiển thị 8 thẻ KPI thực tế từ phiên chạy mới nhất (Tổng giao dịch, Doanh thu, Lợi nhuận gộp, Biên LN gộp, AOV, Hoàn thành chỉ tiêu, Tỷ lệ tham gia TB, Thời gian xử lý) cùng bảng **Lịch sử các phiên chạy** (bấm *Xem kết quả* để mở lại bất kỳ phiên cũ nào).
2. **📁 2. Tải & Kiểm tra dữ liệu**:
   - Hỗ trợ kéo thả hoặc chọn **nhiều tệp CSV cùng lúc** (đủ 9 tệp chuẩn Đề 08: `source_A.csv`, `source_B.csv`, `units.csv`, `items.csv`, `parties.csv`, `targets.csv`, `context.csv`, `events.csv`, `replay_batch.csv`).
   - Tự động kiểm tra dung lượng (<=25 MB), số dòng, số cột, tệp thiếu và cột bắt buộc thiếu.
   - Tích chọn **Dùng tệp Workspace chuẩn Đề 08 cho các tệp chưa tải lên** để demo nhanh mà không phải tải lại toàn bộ 9 tệp.
3. **🤖 3. Tiến trình Agent & HITL**: Theo dõi thanh tiến trình trực tiếp từng giai đoạn (*Đang kiểm tra dữ liệu → SKL_01 → SKL_02 → SKL_03 → SKL_04 → Xuất DOCX*) và bảng trạng thái **CONTINUE / WARN / HALT**.
4. **🧹 4. Chất lượng dữ liệu**: Xem đối soát `raw = clean + quarantine + duplicate` (lệch 0), bảng kiểm tra bảo toàn 5 phép nối và danh sách lý do cách ly.
5. **📈 5. Phân tích EDA**: Xem bảng thống kê mô tả doanh thu `COMPLETED` (N, Mean, Median, SD `ddof=1`, Min, P25, P75, IQR, Max, Skewness), kết quả tương quan Spearman & Pearson, tác động ngoại lai hợp lệ và 4 biểu đồ EDA 300 DPI.
6. **🎯 6. KPI & Bộ lọc động**: Sử dụng bộ lọc **Quý / Kênh / Nhóm khóa học / Cơ sở** để truy vấn và tính lại KPI trực tiếp từ Backend, cùng bảng 5 KPI cốt lõi + KPI bổ sung Mục 5 (so sánh Q3 vs Q4/2025).
7. **🔍 7. Chẩn đoán & Tham gia**: Xem bảng phân rã biến động doanh thu Q4–Q3 theo Kênh, Nhóm khóa học, 30 Cơ sở (đối soát lệch 0 VNĐ từng chiều), bảng phân tích `attendance_pct` theo `channel × category` và 4 biểu đồ chẩn đoán.
8. **🧪 8. Giả thuyết & Đề xuất**: Xem kết quả kiểm định H1, H2, H3, 3 Insight định lượng và 2 Hành động quản trị.
9. **⬇️ 9. Xuất báo cáo & Nhật ký**: Tải trực tiếp báo cáo **DOCX tổng hợp của phiên chạy**, các tệp CSV/JSON/PNG thực tế và xem nhật ký `pipeline.log`.
