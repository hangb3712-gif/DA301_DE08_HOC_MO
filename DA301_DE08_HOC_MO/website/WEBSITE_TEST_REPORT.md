# BÁO CÁO KIỂM THỬ WEBSITE AI BUSINESS DIAGNOSTIC AGENT (E2E TEST REPORT)
## DA301 Đề 08 – Trung tâm đào tạo Học Mở (Nhóm 6)

- **Script kiểm thử**: `DA301_DE08_HOC_MO/website/tests/test_website_e2e.py`
- **Tệp bằng chứng JSON**: `DA301_DE08_HOC_MO/website/tests/e2e_results.json`
- **Tổng thời gian thực thi toàn bộ 16 bài kiểm thử trên dữ liệu thật (48.480 dòng + 71.824 sự kiện)**: **19.112 ms**
- **Kết quả tổng hợp**: **16 / 16 PASS (100%)**

| STT | Hạng mục kiểm thử bắt buộc | Trạng thái | Bằng chứng thực tế |
| :-: | :--- | :---: | :--- |
| 01 | Mở trang chủ & tải tài nguyên tĩnh (`index.html`, `styles.css`, `app.js`) | **PASS** | `HTML=13,205 B`, `CSS=7,769 B`, `JS=27,430 B` (`HTTP 200`) |
| 02 | Upload nhiều file CSV hợp lệ | **PASS** | `uploaded=2` (`units.csv`, `items.csv`), `ready=True` |
| 03 | Phát hiện file bắt buộc bị thiếu | **PASS** | Phát hiện thiếu 6 tệp bắt buộc khi tắt chế độ fallback |
| 04 | Phát hiện thiếu cột bắt buộc & kích hoạt HALT | **PASS** | `HTTP 422`, `hitl=HALT`, `ERR_MISSING_REQUIRED_COLUMN` (nêu rõ 9 cột thiếu) |
| 05 | Chạy thực tế `SKL_01_DATA_PREP` (48.480 dòng + 71.824 sự kiện) | **PASS** | `clean=45,120`, đối soát dòng lệch = `0` |
| 06 | Chạy thực tế `SKL_02_EDA` | **PASS** | `N=39,754 COMPLETED`, `Spearman rho=0.006832` |
| 07 | Chạy thực tế `SKL_03_KPI` | **PASS** | `Revenue=465,720,850,973 VNĐ`, `Gross Margin=44.0835%` |
| 08 | Chạy thực tế `SKL_04_DIAGNOSIS` | **PASS** | `Delta Q4-Q3=+2,316,746,530 VNĐ`, đủ `3 insights + 2 actions` |
| 09 | Orchestrator điều phối đúng thứ tự 4 Skills | **PASS** | `SKL_01_DATA_PREP -> SKL_02_EDA -> SKL_03_KPI -> SKL_04_DIAGNOSIS` (`13,989 ms`) |
| 10 | Hiển thị đủ cơ chế `CONTINUE` / `WARN` / `HALT` | **PASS** | Full run: `CONTINUE` & `WARN`; thiếu cột: `HALT` |
| 11 | Dashboard số liệu thật & Bộ lọc động Backend (`/filter`) | **PASS** | Lọc `Q4 + PARTNER` = `31,791,188,662 VNĐ` (khớp 100% Task 4) |
| 12 | Hiển thị & tải biểu đồ PNG thật (8 biểu đồ 300 DPI) | **PASS** | `8 PNG` hợp lệ (VD: `chart_01_revenue_distribution.png = 258,612 B`) |
| 13 | Tải xuống tệp CSV thực tế (`clean.csv`) | **PASS** | `clean.csv = 7,616,462 bytes` (`HTTP 200`) |
| 14 | Tải xuống báo cáo tổng hợp DOCX sinh theo phiên | **PASS** | `HocMo_Diagnostic_Report_run_20261206_093552_de792d.docx = 704,887 bytes` (OOXML hợp lệ) |
| 15 | Dữ liệu gốc nguyên vẹn 100% (SHA-256 `manifest.json`) | **PASS** | `9/9` tệp CSV gốc khớp SHA-256 100% |
| 16 | Chạy phiên mới (`replay_test`) không ghi đè kết quả phiên cũ | **PASS** | `run1` giữ nguyên doanh thu 2025; `run2` lưu tại thư mục `run_id` tách biệt |
