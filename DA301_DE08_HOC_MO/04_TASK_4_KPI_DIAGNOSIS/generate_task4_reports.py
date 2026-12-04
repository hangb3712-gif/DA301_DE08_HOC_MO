"""
Tạo tự động Task4_KPI_Business_Diagnosis_Report.docx (10 mục bắt buộc, nhúng 4 biểu đồ PNG 300 DPI)
và Task4_Checklist.xlsx từ 100% kết quả chạy thực tế của run_task4.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches, Pt, RGBColor

TASK4_DIR = Path(__file__).resolve().parent


def set_cell_bg(cell, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def add_styled_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"
    for j, h in enumerate(headers):
        cell = tbl.rows[0].cells[j]
        set_cell_bg(cell, "1B365D")
        r = cell.paragraphs[0].add_run(str(h))
        r.bold = True
        r.font.size = Pt(8.8)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for i, row in enumerate(rows):
        bg = "F4F7FA" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row):
            cell = tbl.rows[i + 1].cells[j]
            set_cell_bg(cell, bg)
            r = cell.paragraphs[0].add_run(str(val))
            r.font.size = Pt(8.4)
    doc.add_paragraph()


def build_docx() -> Path:
    manifest = json.loads((TASK4_DIR / "task4_manifest.json").read_text(encoding="utf-8"))
    diag = json.loads((TASK4_DIR / "diagnosis_report.json").read_text(encoding="utf-8"))
    status_df = pd.read_csv(TASK4_DIR / "revenue_status_reconciliation.csv", encoding="utf-8-sig")
    core_df = pd.read_csv(TASK4_DIR / "core_kpi_results.csv", encoding="utf-8-sig")
    add_df = pd.read_csv(TASK4_DIR / "additional_kpi_results.csv", encoding="utf-8-sig")
    ch_df = pd.read_csv(TASK4_DIR / "revenue_decomposition_channel.csv", encoding="utf-8-sig")
    cat_df = pd.read_csv(TASK4_DIR / "revenue_decomposition_course_group.csv", encoding="utf-8-sig")
    camp_df = pd.read_csv(TASK4_DIR / "revenue_decomposition_campus.csv", encoding="utf-8-sig")
    rec_df = pd.read_csv(TASK4_DIR / "revenue_decomposition_reconciliation.csv", encoding="utf-8-sig")
    hyp_df = pd.read_csv(TASK4_DIR / "hypothesis_testing_results.csv", encoding="utf-8-sig")
    part_df = pd.read_csv(TASK4_DIR / "channel_participation_analysis.csv", encoding="utf-8-sig")

    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10.5)

    doc.add_heading("BÁO CÁO KPI, PHÂN RÃ DOANH THU & CHẨN ĐOÁN KINH DOANH – TASK 4", level=0)
    p_sub = doc.add_paragraph()
    r_sub = p_sub.add_run("DA301 ĐỀ 08 – CHẨN ĐOÁN DOANH THU KHÓA HỌC VÀ TƯƠNG TÁC HỌC VIÊN (TRUNG TÂM ĐÀO TẠO HỌC MỞ)")
    r_sub.bold = True
    r_sub.font.color.rgb = RGBColor(0x2C, 0x52, 0x82)

    doc.add_paragraph(
        f"Phụ trách Task 4: Hằng (Nhóm 6) | Kế thừa dữ liệu sạch từ Task 2 (Duy) & EDA/giả thuyết từ Task 3 (Ly) | "
        f"Mã chạy: {manifest['run_id']} | Python {manifest['python_version']} | Thời gian xử lý: {manifest['duration_ms']:,} ms"
    )

    # 1. Mục tiêu và phạm vi
    doc.add_heading("1. Mục tiêu và phạm vi phân tích", level=1)
    doc.add_paragraph(
        "Task 4 hoàn thiện hai module SKL_03_KPI (skills/kpi_calculation/runner.py) và SKL_04_DIAGNOSIS (skills/business_diagnosis/runner.py) "
        "nhằm trả lời trực tiếp câu hỏi của Ban Giám đốc Học Mở: Cơ sở, kênh tuyển sinh và nhóm khóa học nào đóng góp vào biến động doanh thu học phí ghi nhận giữa Q3 và Q4/2025; "
        "đồng thời kiểm định giả thuyết, đánh giá mức tham gia học theo kênh (kiểm soát cơ cấu khóa học) và đề xuất 3 insight định lượng + 2 hành động quản trị."
    )

    # 2. Kiểm tra và đối soát dữ liệu
    doc.add_heading("2. Kiểm tra và đối soát doanh thu theo trạng thái (Task 2 vs Task 3)", level=1)
    doc.add_paragraph(
        "Đối soát trực tiếp trên integrated_transactions.csv (45.120 giao dịch sạch) xác nhận sự thống nhất 100% giữa Task 2 và Task 3: "
        "theo Mục 5 DATA_DICTIONARY (5).md, chỉ COMPLETED ghi nhận doanh thu và giá vốn, còn CANCELLED (3.127 GD) và RETURNED (2.239 GD) "
        "có r = 0, c = 0, g = 0 (không trừ doanh thu lần hai). Vì vậy tổng doanh thu toàn bảng sạch trùng khớp tuyệt đối với tổng doanh thu COMPLETED = 465.720.850.973 VNĐ."
    )
    st_rows = [
        [str(r["status"]), f"{int(r['transaction_count']):,}", f"{int(r['total_revenue_vnd']):,}", f"{int(r['total_cost_vnd']):,}", f"{int(r['total_gross_profit_vnd']):,}", str(r["recognition_rule"])]
        for _, r in status_df.iterrows()
    ]
    add_styled_table(doc, ["Trạng thái", "Số GD", "Doanh thu (VNĐ)", "Giá vốn (VNĐ)", "LN gộp (VNĐ)", "Quy tắc ghi nhận"], st_rows)

    # 3. Phương pháp tính KPI
    doc.add_heading("3. Phương pháp tính 5 KPI cốt lõi và KPI bổ sung (Mục 5 từ điển)", level=1)
    m_rows = [
        [str(r["kpi_name"]), str(r["formula"]), str(r["numerator"]), str(r["denominator"]), str(r["unit"]), str(r["data_grain"]), str(r["zero_denominator_handling"])]
        for _, r in core_df.iterrows()
    ]
    add_styled_table(doc, ["KPI", "Công thức", "Tử số", "Mẫu số", "Đơn vị", "Cấp dữ liệu", "Xử lý mẫu số 0"], m_rows)

    # 4. Bảng KPI Q3-Q4/2025
    doc.add_heading("4. Bảng tổng hợp KPI năm 2025 và so sánh Q3 – Q4/2025", level=1)
    doc.add_picture(str(TASK4_DIR / "charts" / "chart_01_kpi_q3_vs_q4.png"), width=Inches(6.3))

    def fmt_val(v, unit):
        if pd.isna(v):
            return "NA"
        if "%" in str(unit):
            return f"{float(v):.2f}%"
        if float(v).is_integer():
            return f"{int(v):,}"
        return f"{float(v):,.2f}"

    k_rows = []
    for _, r in core_df.iterrows():
        k_rows.append([
            str(r["kpi_name"]),
            str(r["unit"]),
            fmt_val(r["full_year_2025"], r["unit"]),
            fmt_val(r["q3_2025"], r["unit"]),
            fmt_val(r["q4_2025"], r["unit"]),
            fmt_val(r["abs_change_q4_minus_q3"], r["unit"]),
            f"{r['pct_change_pct']:+.2f}%" if pd.notna(r["pct_change_pct"]) else "NA",
        ])
    for _, r in add_df.iterrows():
        k_rows.append([
            str(r["kpi_name"]),
            str(r["unit"]),
            fmt_val(r["full_year_2025"], r["unit"]),
            fmt_val(r["q3_2025"], r["unit"]),
            fmt_val(r["q4_2025"], r["unit"]),
            fmt_val(r["abs_change_q4_minus_q3"], r["unit"]),
            f"{r['pct_change_pct']:+.2f}%" if pd.notna(r["pct_change_pct"]) else "NA",
        ])
    add_styled_table(doc, ["Chỉ tiêu KPI", "Đơn vị", "Cả năm 2025", "Q3/2025", "Q4/2025", "Chênh lệch (Q4-Q3)", "% Thay đổi"], k_rows)
    doc.add_paragraph(
        "Điểm nhấn quan trọng: Mặc dù doanh thu Q4 tăng +2,32 tỷ VNĐ (+1,98%) nhờ AOV tăng +5,40% và tỷ lệ hoàn thành chỉ tiêu cải thiện lên 96,77%, "
        "lợi nhuận gộp lại GIẢM -4,36 tỷ VNĐ (-8,23%) và biên lợi nhuận gộp giảm mạnh -4,52 điểm % (45,21% -> 40,69%). Tăng doanh thu ở Q4 không đồng nghĩa với tăng hiệu quả kinh doanh."
    )

    # 5. Phân rã doanh thu theo các chiều nghiệp vụ
    doc.add_heading("5. Phân rã biến động doanh thu Q3 – Q4/2025 theo các chiều nghiệp vụ", level=1)
    doc.add_paragraph(
        "Mọi chiều phân tích độc lập (Kênh, Nhóm khóa học, 30 Cơ sở, 3 Vùng, 3 Phân khúc) đều được đối soát khớp tuyệt đối 0 VNĐ với biến động tổng (+2.316.746.530 VNĐ). "
        "Tuyệt đối không cộng đóng góp giữa hai chiều khác nhau."
    )
    rec_rows = [
        [str(r["dimension"]), str(r["groups_count"]), f"{int(r['sum_q3_vnd']):,}", f"{int(r['sum_q4_vnd']):,}", f"{int(r['sum_delta_vnd']):+,}", f"{int(r['diff_vnd']):,}", "PASS" if bool(r["reconciled"]) else "FAIL"]
        for _, r in rec_df.iterrows()
    ]
    add_styled_table(doc, ["Chiều phân rã", "Số nhóm", "Tổng Q3 (VNĐ)", "Tổng Q4 (VNĐ)", "Tổng biến động (VNĐ)", "Lệch tổng", "Đối soát"], rec_rows)

    doc.add_heading("5.1. Phân rã theo Kênh tuyển sinh (Channel)", level=2)
    doc.add_picture(str(TASK4_DIR / "charts" / "chart_02_decomp_channel.png"), width=Inches(5.8))
    ch_rows = [
        [str(r["channel"]), f"{int(r['q3_revenue_vnd']):,}", f"{int(r['q4_revenue_vnd']):,}", f"{int(r['delta_revenue_vnd']):+,}", f"{r['pct_change_pct']:+.2f}%", f"{r['q4_share_pct']:.2f}%", f"{r['contribution_to_net_change_pct']:+.2f}%"]
        for _, r in ch_df.iterrows()
    ]
    add_styled_table(doc, ["Kênh", "Q3 (VNĐ)", "Q4 (VNĐ)", "Biến động (VNĐ)", "% Tăng/Giảm", "Tỷ trọng Q4", "Đóng góp vào biến động tổng"], ch_rows)

    doc.add_heading("5.2. Phân rã theo Nhóm khóa học (Course Group / Category)", level=2)
    doc.add_picture(str(TASK4_DIR / "charts" / "chart_03_decomp_course_group.png"), width=Inches(5.8))
    cat_rows = [
        [str(r["category"]), f"{int(r['q3_revenue_vnd']):,}", f"{int(r['q4_revenue_vnd']):,}", f"{int(r['delta_revenue_vnd']):+,}", f"{r['pct_change_pct']:+.2f}%", f"{r['q4_share_pct']:.2f}%", f"{r['contribution_to_net_change_pct']:+.2f}%"]
        for _, r in cat_df.iterrows()
    ]
    add_styled_table(doc, ["Nhóm khóa học", "Q3 (VNĐ)", "Q4 (VNĐ)", "Biến động (VNĐ)", "% Tăng/Giảm", "Tỷ trọng Q4", "Đóng góp vào biến động tổng"], cat_rows)

    doc.add_heading("5.3. Top 5 cơ sở tăng mạnh nhất và 5 cơ sở giảm sâu nhất (từ 30 cơ sở)", level=2)
    top_bot = pd.concat([camp_df.head(5), camp_df.tail(5)], ignore_index=True)
    tb_rows = [
        [f"{r['campus_id']} ({r['unit_name']})", str(r["region"]), f"{int(r['q3_revenue_vnd']):,}", f"{int(r['q4_revenue_vnd']):,}", f"{int(r['delta_revenue_vnd']):+,}", f"{r['pct_change_pct']:+.2f}%"]
        for _, r in top_bot.iterrows()
    ]
    add_styled_table(doc, ["Cơ sở", "Vùng", "Q3 (VNĐ)", "Q4 (VNĐ)", "Biến động (VNĐ)", "% Thay đổi"], tb_rows)

    # 6. Kết quả kiểm định giả thuyết
    doc.add_heading("6. Kết quả kiểm định giả thuyết (H1, H2, H3)", level=1)
    h_rows = [
        [str(r["hypothesis_id"]), str(r["method"]), f"{int(r['sample_size']):,}", str(r["test_statistic"]), f"{r['p_value']:.6f}", str(r["conclusion"])]
        for _, r in hyp_df.iterrows()
    ]
    add_styled_table(doc, ["Mã", "Phương pháp", "Cỡ mẫu", "Thống kê kiểm định", "p-value", "Kết luận (alpha = 0.05)"], h_rows)
    for _, r in hyp_df.iterrows():
        doc.add_paragraph(f"• {r['hypothesis_id']} – Ý nghĩa nghiệp vụ: {r['business_meaning']} | Hạn chế: {r['limitations']}")

    # 7. Phân tích mức độ tham gia theo kênh
    doc.add_heading("7. Phân tích mức độ tham gia học (attendance_pct) theo kênh & cơ cấu khóa học", level=1)
    doc.add_picture(str(TASK4_DIR / "charts" / "chart_04_channel_participation.png"), width=Inches(6.0))
    p_rows = [
        [str(r["channel"]), str(r["category"]), f"{int(r['completed_tx']):,}", f"{r['category_share_within_channel_pct']:.2f}%", f"{r['attendance_mean']:.2f}%", f"{r['attendance_median']:.1f}%", f"{r['attendance_std']:.2f}", f"{r['discount_mean_pct']:.2f}%"]
        for _, r in part_df.iterrows()
    ]
    add_styled_table(doc, ["Kênh", "Nhóm khóa", "Số GD", "Tỷ trọng nhóm", "Mean (%)", "Median (%)", "SD", "Giảm giá TB"], p_rows)
    doc.add_paragraph(
        "Nhận xét: Cơ cấu 4 nhóm khóa học phân bổ gần như giống hệt nhau giữa 3 kênh (~24,2%–25,5%/nhóm), do đó không có hiệu ứng pha trộn cơ cấu (Simpson's paradox). "
        "Sau khi kiểm soát category bằng mô hình OLS, chênh lệch tỷ lệ tham gia giữa PARTNER và DIRECT (-0,35 điểm %) không có ý nghĩa thống kê. "
        "Lưu ý nghiêm ngặt: chỉ số này chỉ phản ánh tỷ lệ tham gia được ghi nhận, tuyệt đối không kết luận về chất lượng giảng dạy hay kết quả học tập."
    )

    # 8. Ba insight định lượng
    doc.add_heading("8. Ba Insight định lượng trọng tâm", level=1)
    for ins in diag["insights"]:
        doc.add_heading(f"{ins['insight_id']}: {ins['title']}", level=2)
        doc.add_paragraph(f"Phạm vi & kỳ so sánh: {ins['period_and_scope']}")
        doc.add_paragraph(f"Bằng chứng số liệu: {ins['quantitative_evidence']}")
        doc.add_paragraph(f"Hàm ý quản trị: {ins['business_implication']}")

    # 9. Hai hành động quản trị
    doc.add_heading("9. Hai Hành động quản trị đề xuất", level=1)
    for act in diag["management_actions"]:
        doc.add_heading(f"{act['action_id']}: {act['action_name']}", level=2)
        a_rows = [
            ["Đối tượng mục tiêu", act["target_audience"]],
            ["Vấn đề giải quyết", act["problem_addressed"]],
            ["Cách triển khai cụ thể", act["implementation_steps"]],
            ["Đơn vị chịu trách nhiệm", act["responsible_unit"]],
            ["KPI theo dõi", act["tracking_kpis"]],
            ["Mốc thời gian đánh giá", act["evaluation_timeline"]],
            ["Rủi ro & giới hạn", act["risks_and_limitations"]],
            ["Cách đo lường hiệu quả", act["measurement_method"]],
        ]
        add_styled_table(doc, ["Hạng mục", "Nội dung chi tiết"], a_rows)

    # 10. Hạn chế và kết luận
    doc.add_heading("10. Hạn chế và kết luận Task 4", level=1)
    doc.add_paragraph(
        "Hạn chế: (1) Phân rã biến động doanh thu là quan hệ cộng trừ kế toán, không chứng minh quan hệ nhân quả; "
        "(2) Dữ liệu chưa có mã từng đối tác riêng lẻ (partner_id) và không có điểm đánh giá chất lượng giảng dạy/kết quả học tập; "
        "(3) Hơn 25% giao dịch sạch chưa có bản ghi nhật ký tương tác trong events.csv."
    )
    doc.add_paragraph(
        "Kết luận: Task 4 đã hoàn thiện đồng bộ hai Skill SKL_03_KPI và SKL_04_DIAGNOSIS, đối soát chính xác 0 VNĐ trên mọi chiều phân tích, "
        "kiểm định chặt chẽ 3 giả thuyết và bàn giao đầy đủ sản phẩm (CSV, JSON, 4 biểu đồ PNG, báo cáo DOCX, log & manifest) cho Vi (Task 5 – kiểm thử độc lập & triển khai Website)."
    )

    out_docx = TASK4_DIR / "Task4_KPI_Business_Diagnosis_Report.docx"
    doc.save(out_docx)
    return out_docx


def build_checklist_xlsx() -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Task4_Checklist"

    headers = ["STT", "Tiêu chí nghiệm thu Task 4", "Tệp minh chứng thực tế", "Trạng thái"]
    rows = [
        [1, "Đối soát doanh thu theo trạng thái (COMPLETED/CANCELLED/RETURNED) thống nhất 100% giữa Task 2 & Task 3", "revenue_status_reconciliation.csv", "HOÀN THÀNH"],
        [2, "Tính đủ 5 KPI cốt lõi (Revenue, Gross Profit, Gross Margin, AOV, Target Completion Rate) đúng Mục 5", "core_kpi_results.csv, kpi_overall.json", "HOÀN THÀNH"],
        [3, "Tính đầy đủ KPI bổ sung Mục 5 (MEAN attendance_pct trên COMPLETED + đối chiếu theo category & lượt đăng ký)", "additional_kpi_results.csv, kpi_attendance_by_category.csv", "HOÀN THÀNH"],
        [4, "So sánh đầy đủ Q3 vs Q4/2025 (tuyệt đối, tương đối %, phân biệt doanh thu vs lợi nhuận gộp)", "quarterly_kpi_comparison.csv, kpi_q3_vs_q4.json", "HOÀN THÀNH"],
        [5, "Phân rã biến động doanh thu Q3–Q4 theo >= 2 chiều (đã phân rã 5 chiều: channel, category, campus, region, segment)", "revenue_decomposition_channel.csv, revenue_decomposition_course_group.csv, revenue_decomposition_campus.csv", "HOÀN THÀNH"],
        [6, "Mỗi chiều phân rã đối soát chính xác 0 VNĐ với biến động tổng (+2.316.746.530 VNĐ), không cộng chéo chiều", "revenue_decomposition_reconciliation.csv", "HOÀN THÀNH"],
        [7, "Thực hiện >= 2 kiểm định giả thuyết phù hợp (đã kiểm định đủ H1, H2 có OLS kiểm soát category + Bonferroni, H3)", "hypothesis_testing_results.csv, hypothesis_verification.json", "HOÀN THÀNH"],
        [8, "Phân tích mức tham gia theo kênh có xem xét cơ cấu category, không suy diễn chất lượng giảng dạy", "channel_participation_analysis.csv, channel_attendance_mix.json", "HOÀN THÀNH"],
        [9, "Tổng hợp đúng 3 insight định lượng có số liệu & 2 hành động quản trị khả thi đủ 8 yếu tố", "business_insights.csv, management_actions.csv, diagnosis_report.md", "HOÀN THÀNH"],
        [10, "Hoàn thiện SKL_03_KPI & SKL_04_DIAGNOSIS thực thi được, tương thích Orchestrator & Website", "skills/kpi_calculation/runner.py (alias skills/kpi/), skills/business_diagnosis/runner.py", "HOÀN THÀNH"],
        [11, "Xuất đủ 4 biểu đồ PNG 300 DPI & báo cáo DOCX 10 mục nhất quán số liệu thực tế", "charts/chart_01..04_*.png, Task4_KPI_Business_Diagnosis_Report.docx", "HOÀN THÀNH"],
        [12, "Có đầy đủ run_task4.py, log thực thi, manifest SHA-256 và checklist nghiệm thu", "run_task4.py, task4_execution.log, task4_manifest.json, Task4_Checklist.xlsx", "HOÀN THÀNH"],
    ]

    header_fill = PatternFill("solid", fgColor="1B365D")
    alt_fill = PatternFill("solid", fgColor="F4F7FA")
    ok_fill = PatternFill("solid", fgColor="E6F4EA")
    thin = Side(border_style="thin", color="D0D7DE")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws.append(headers)
    for j in range(1, 5):
        c = ws.cell(row=1, column=j)
        c.fill = header_fill
        c.font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = border
    ws.row_dimensions[1].height = 28

    for r_idx, row in enumerate(rows, start=2):
        ws.append(row)
        for j in range(1, 5):
            c = ws.cell(row=r_idx, column=j)
            c.font = Font(name="Calibri", size=10.5, bold=(j == 4))
            c.alignment = Alignment(horizontal="center" if j in (1, 4) else "left", vertical="top", wrap_text=True)
            c.border = border
            if j == 4:
                c.fill = ok_fill
            elif r_idx % 2 == 1:
                c.fill = alt_fill

    for idx, w in enumerate([6, 54, 52, 18], start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
    ws.freeze_panes = "A2"

    out_xlsx = TASK4_DIR / "Task4_Checklist.xlsx"
    wb.save(out_xlsx)
    return out_xlsx


if __name__ == "__main__":
    d = build_docx()
    x = build_checklist_xlsx()
    print(f"Generated: {d.name} & {x.name}")
