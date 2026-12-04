# DA301 ĐỀ 08 – TASK 1: THIẾT KẾ KIẾN TRÚC AGENT & XÂY DỰNG SKILLS

Thư mục này chứa toàn bộ sản phẩm bàn giao của **Task 1** (Phụ trách: **Yến** – Nhóm 6) cho dự án **Data Analytics Agent – Trung tâm đào tạo Học Mở (Đề 08)**.

## 1. Danh mục tệp bàn giao trong thư mục này
| STT | Tên tệp / thư mục | Mô tả nội dung |
| :-: | :--- | :--- |
| 1 | `Task1_Architecture_Report.docx` | Báo cáo kiến trúc tổng thể 10 giai đoạn, bảng Input–Process–Output, công cụ/thư viện, 3 Checkpoint Human-in-the-loop (điều kiện tiếp tục/cảnh báo/dừng) và mô hình tích hợp Website. |
| 2 | `Task1_Skills_Specification.docx` | Đặc tả kỹ thuật chi tiết 15 trường bắt buộc cho 4 Skills (`SKL_01_DATA_PREP`, `SKL_02_EDA`, `SKL_03_KPI`, `SKL_04_DIAGNOSIS`). |
| 3 | `Task1_Member_Allocation.xlsx` | Bảng phân công chi tiết 5 thành viên (Yến, Duy, Ly, Hằng, Vi), ma trận phụ thuộc, sản phẩm bàn giao và tiêu chí nghiệm thu. |
| 4 | `architecture_diagram.mmd` | Sơ đồ kiến trúc Data Analytics Agent chuẩn Mermaid thể hiện luồng dữ liệu, Orchestrator, 4 Skills và 3 Checkpoint. |
| 5 | `integration_specification.md` | Quy chuẩn giao tiếp giữa Orchestrator và 4 Skills, danh mục mã lỗi, cơ chế Checkpoint, Resume và API tích hợp Website. |
| 6 | `skills/` | Thư mục chứa 4 Skill chuẩn hóa (`data_preparation`, `eda`, `kpi_calculation`, `business_diagnosis`), mỗi thư mục gồm `SKILL.md`, `input_schema.json`, `output_schema.json`, và `runner.py` (khung giao tiếp). |
| 7 | `README.md` | Tài liệu hướng dẫn đọc và áp dụng thiết kế cho Task 2–5. |

## 2. Cấu trúc thư mục dự án chung (`DA301_DE08_HOC_MO/`)
```text
DA301_DE08_HOC_MO/
├── 01_TASK_1_ARCHITECTURE/   # Sản phẩm bàn giao Task 1 (Yến)
├── data/
│   ├── raw/                  # Chỉ đọc - không ghi đè dữ liệu gốc
│   ├── processed/            # Dữ liệu trung gian (clean, integrated, quarantine, duplicates)
│   └── outputs/              # Kết quả phân tích theo từng run_id
├── agent/
│   ├── orchestrator/         # orchestrator.py (khung điều phối chuẩn)
│   └── config/               # agent_config.json (quy tắc chuẩn từ DATA_DICTIONARY.md)
├── skills/
│   ├── data_preparation/     # SKL_01_DATA_PREP (Task 2 - Duy)
│   ├── eda/                  # SKL_02_EDA (Task 3 - Ly)
│   ├── kpi_calculation/      # SKL_03_KPI (Task 4 - Hằng)
│   └── business_diagnosis/   # SKL_04_DIAGNOSIS (Task 4 - Hằng)
├── website/                  # Giao diện & API triển khai trực tuyến (Task 5 - Vi)
├── reports/                  # Báo cáo, 3 insight, 2 hành động, slide
├── tests/                    # >=8 test cases & kiểm tra độc lập >=3 KPI (Task 5 - Vi)
├── logs/                     # Nhật ký chạy JSONL theo từng run_id
├── requirements.txt          # Thư viện Python chuẩn
└── README.md                 # Hướng dẫn chung toàn dự án
```

## 3. Hướng dẫn sử dụng thiết kế cho các Task tiếp theo (Task 2–5)
- **Duy (Task 2)**: Mở `skills/data_preparation/SKILL.md` và `runner.py`. Triển khai hàm `run_data_preparation(payload)` tuân thủ `input_schema.json` và `output_schema.json`. Đọc dữ liệu gốc từ thư mục dữ liệu (hiện đặt tại thư mục gốc workspace `c:\Users\ad\Bài Giữa môn_Nhóm 6_DA301`), không sửa file gốc; xuất kết quả vào `data/processed/`.
- **Ly (Task 3)**: Nhận `integrated.csv` từ Duy; mở `skills/eda/SKILL.md` và triển khai `run_eda(payload)` trong `skills/eda/runner.py`. Xuất tối thiểu 4 biểu đồ và `hypotheses.json` cho Hằng.
- **Hằng (Task 4)**: Nhận `integrated.csv` từ Duy và `hypotheses.json` từ Ly; triển khai `run_kpi_calculation(payload)` (`skills/kpi_calculation/runner.py`) và `run_business_diagnosis(payload)` (`skills/business_diagnosis/runner.py`). Đảm bảo dùng `Decimal` + `ROUND_HALF_UP` đúng Mục 5 `DATA_DICTIONARY (5).md`.
- **Vi (Task 5)**: Đăng ký 4 hàm Skill vào `agent/orchestrator/orchestrator.py`, viết bộ ≥8 test cases trong `tests/` (bao gồm kiểm tra độc lập ≥3 KPI, thử `replay_batch.csv` 2 lần, bắt lỗi thiếu cột) và xây dựng Website trong `website/` gọi trực tiếp Orchestrator.

## 4. Lưu ý về đường dẫn dữ liệu gốc
Trong workspace hiện tại, các tệp dữ liệu gốc (`source_A.csv`, `source_B.csv`, `units.csv`, `items.csv`, `parties.csv`, `targets.csv`, `context.csv`, `events.csv`, `replay_batch.csv`, `DATA_DICTIONARY (5).md`, `schema_mapping.json`, `manifest.json`) đang nằm tại thư mục gốc workspace (`c:\Users\ad\Bài Giữa môn_Nhóm 6_DA301`). Khi chạy Task 2–5, truyền đường dẫn này vào tham số `raw_dir` (không di chuyển hay ghi đè tệp gốc).
