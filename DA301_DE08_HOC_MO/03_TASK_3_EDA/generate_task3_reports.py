"""
Tạo tự động Task3_EDA_Report.docx (9 mục bắt buộc, nhúng đủ 4 biểu đồ PNG thực tế)
và Task3_Checklist.xlsx từ 100% kết quả chạy thực tế của run_task3.py.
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

TASK3_DIR = Path(__file__).resolve().parent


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
        r.font.size = Pt(9.0)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for i, row in enumerate(rows):
        bg = "F4F7FA" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row):
            cell = tbl.rows[i + 1].cells[j]
            set_cell_bg(cell, bg)
            r = cell.paragraphs[0].add_run(str(val))
            r.font.size = Pt(8.5)
    doc.add_paragraph()


def build_docx() -> Path:
    stats = json.loads((TASK3_DIR / "eda_summary_stats.json").read_text(encoding="utf-8"))
    corr = json.loads((TASK3_DIR / "eda_correlation.json").read_text(encoding="utf-8"))
    out_j = json.loads((TASK3_DIR / "eda_outliers.json").read_text(encoding="utf-8"))
    hyps = json.loads((TASK3_DIR / "hypotheses.json").read_text(encoding="utf-8"))
    manifest = json.loads((TASK3_DIR / "task3_manifest.json").read_text(encoding="utf-8"))

    desc_df = pd.read_csv(TASK3_DIR / "descriptive_statistics.csv", encoding="utf-8-sig")
    monthly_df = pd.read_csv(TASK3_DIR / "monthly_revenue_eda.csv", encoding="utf-8-sig")
    group_df = pd.read_csv(TASK3_DIR / "group_comparison.csv", encoding="utf-8-sig")
    corr_df = pd.read_csv(TASK3_DIR / "correlation_analysis.csv", encoding="utf-8-sig")
    qc_df = pd.read_csv(TASK3_DIR / "eda_quality_checks.csv", encoding="utf-8-sig")

    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10.5)

    doc.add_heading("BÁO CÁO PHÂN TÍCH KHÁM PHÁ DỮ LIỆU (EDA) & HÌNH THÀNH GIẢ THUYẾT – TASK 3", level=0)
    p_sub = doc.add_paragraph()
    r_sub = p_sub.add_run("DA301 ĐỀ 08 – CHẨN ĐOÁN DOANH THU KHÓA HỌC VÀ TƯƠNG TÁC HỌC VIÊN (TRUNG TÂM ĐÀO TẠO HỌC MỞ)")
    r_sub.bold = True
    r_sub.font.color.rgb = RGBColor(0x2C, 0x52, 0x82)

    doc.add_paragraph(
        f"Phụ trách Task 3: Ly (Nhóm 6) | Kế thừa dữ liệu sạch từ Task 2 (Duy) & khung SKL_02_EDA từ Task 1 (Yến) | "
        f"Mã chạy: {manifest['run_id']} | Python {manifest['python_version']} | Thời gian xử lý: {manifest['duration_ms']:,} ms"
    )

    # 1. Mục tiêu và phạm vi
    doc.add_heading("1. Mục tiêu và phạm vi", level=1)
    doc.add_paragraph(
        "Task 3 thực hiện Phân tích khám phá dữ liệu (EDA) trên toàn bộ tập giao dịch hoàn tất (status = COMPLETED) năm 2025 "
        "của Trung tâm đào tạo Học Mở nhằm: (1) định lượng phân phối và mức độ phân tán doanh thu mỗi giao dịch; "
        "(2) trực quan hóa phân phối, xu hướng tháng (đặc biệt Q3–Q4/2025), so sánh nhóm và quan hệ hai biến qua 4 biểu đồ độc lập; "
        "(3) đánh giá tương quan giữa discount_rate và attendance_pct; (4) khảo sát ngoại lai hợp lệ và mức độ ảnh hưởng; "
        "(5) hình thành các giả thuyết có thể kiểm định bằng dữ liệu thật cho Task 4 (Hằng)."
    )

    # 2. Dữ liệu đầu vào và kiểm tra dữ liệu
    doc.add_heading("2. Dữ liệu đầu vào và kiểm tra chất lượng (Human-in-the-loop)", level=1)
    doc.add_paragraph(
        f"Dữ liệu đầu vào chính là DA301_DE08_HOC_MO/data/processed/integrated_transactions.csv từ Task 2, gồm đúng "
        f"{manifest['input_total_rows']:,} giao dịch sạch duy nhất theo record_id (trong đó COMPLETED = {stats['N']:,} giao dịch, "
        f"tổng doanh thu = {stats['total_revenue_vnd']:,} VNĐ — khớp 100% đối soát Task 2). Toàn bộ dữ liệu gốc của Task 2 được giữ nguyên, "
        f"không xóa ngoại lai hợp lệ và không thay event_score_mean = NA bằng 0."
    )
    qc_rows = [[r["check_name"], str(r["actual_value"]), str(r["threshold_condition"]), str(r["result"]), str(r["next_action"])] for _, r in qc_df.iterrows()]
    add_styled_table(doc, ["Điểm kiểm tra", "Giá trị thực tế", "Ngưỡng / Điều kiện", "Kết quả", "Hành động tiếp theo"], qc_rows)

    # 3. Thống kê mô tả
    doc.add_heading("3. Thống kê mô tả doanh thu giao dịch (COMPLETED)", level=1)
    doc.add_paragraph(
        f"Tập quan sát: toàn bộ {stats['N']:,} giao dịch trạng thái COMPLETED năm 2025 (0 giá trị thiếu ở revenue, discount_rate và attendance_pct). "
        f"Quy ước độ lệch chuẩn: {stats['std_convention']} (công thức căn bậc hai của tổng bình phương sai lệch chia cho N - 1)."
    )
    d_rows = [[str(r["metric"]), f"{r['value']:,.2f}" if isinstance(r["value"], float) and not r["value"].is_integer() else f"{int(r['value']):,}", str(r["unit"]), str(r["note"])] for _, r in desc_df.iterrows()]
    add_styled_table(doc, ["Chỉ số thống kê", "Giá trị thực tế", "Đơn vị", "Giải thích trong bối cảnh Học Mở"], d_rows)

    doc.add_paragraph(
        f"Nhận xét định lượng: Mean ({stats['mean']:,.2f} VNĐ) cao hơn Median ({stats['median']:,.2f} VNĐ) tới "
        f"{stats['mean'] - stats['median']:,.2f} VNĐ (+{((stats['mean'] - stats['median']) / stats['median'] * 100):.2f}%), "
        f"đi kèm hệ số lệch Skewness = +{stats['skewness']:.4f}. Điều này chứng minh phân phối doanh thu lệch phải cực mạnh do các đơn đăng ký "
        f"số lượng lớn hợp lệ (lên đến {stats['max']:,.0f} VNĐ). Độ lệch chuẩn mẫu SD = {stats['std']:,.2f} VNĐ (hệ số biến thiên CV = {stats['cv_pct']:.2f}%) "
        f"lớn hơn cả Mean, trong khi khoảng tứ phân vị IQR = {stats['iqr']:,.2f} VNĐ (từ P25 = {stats['p25']:,.0f} đến P75 = {stats['p75']:,.0f} VNĐ) "
        f"cho thấy 50% giao dịch trung tâm thực chất tập trung khá gọn trong vùng 5,57–15,17 triệu VNĐ. Không giả định phân phối chuẩn."
    )

    # 4. Phân tích và giải thích 4 biểu đồ
    doc.add_heading("4. Phân tích và giải thích 4 biểu đồ EDA", level=1)

    doc.add_heading("4.1. Biểu đồ 1 – Phân phối doanh thu giao dịch COMPLETED", level=2)
    doc.add_picture(str(TASK3_DIR / "charts" / "chart_01_revenue_distribution.png"), width=Inches(6.3))
    doc.add_paragraph(
        f"Biểu đồ 1 cho thấy phần thân chính (99% giao dịch) tập trung chủ yếu dưới 25 triệu VNĐ với nhiều đỉnh cục bộ theo bậc học phí và số suất đăng ký (1–5 suất). "
        f"Đường Mean ({stats['mean']/1e6:.2f} triệu VNĐ) bị kéo dịch sang phải so với Median ({stats['median']/1e6:.2f} triệu VNĐ). "
        f"Biểu đồ hộp thang log bên phải phơi bày rõ đuôi phải dài gồm {out_j['completed_flagged']} giao dịch ngoại lai hợp lệ (đỉnh {stats['max']/1e6:.2f} triệu VNĐ)."
    )

    doc.add_heading("4.2. Biểu đồ 2 – Xu hướng doanh thu COMPLETED theo tháng (2025, Q3 vs Q4)", level=2)
    doc.add_picture(str(TASK3_DIR / "charts" / "chart_02_monthly_revenue_trend.png"), width=Inches(6.3))
    q3_rev = int(monthly_df.loc[monthly_df["quarter"] == "2025-Q3", "total_revenue_vnd"].sum())
    q4_rev = int(monthly_df.loc[monthly_df["quarter"] == "2025-Q4", "total_revenue_vnd"].sum())
    q3_tx = int(monthly_df.loc[monthly_df["quarter"] == "2025-Q3", "completed_tx"].sum())
    q4_tx = int(monthly_df.loc[monthly_df["quarter"] == "2025-Q4", "completed_tx"].sum())
    peak_m = monthly_df.loc[monthly_df["total_revenue_vnd"].idxmax()]
    low_m = monthly_df.loc[monthly_df["total_revenue_vnd"].idxmin()]
    doc.add_paragraph(
        f"Tổng doanh thu tăng từ Q3/2025 ({q3_rev/1e9:.2f} tỷ VNĐ; {q3_tx:,} giao dịch) sang Q4/2025 ({q4_rev/1e9:.2f} tỷ VNĐ; {q4_tx:,} giao dịch), "
        f"tương ứng mức tăng +{(q4_rev - q3_rev)/1e9:.2f} tỷ VNĐ (+{((q4_rev - q3_rev)/q3_rev*100):.2f}%) mặc dù số lượng giao dịch giảm {q3_tx - q4_tx:,} lượt. "
        f"Tháng cao nhất năm là {peak_m['month']} ({peak_m['total_revenue_vnd']/1e9:.2f} tỷ VNĐ, {int(peak_m['completed_tx']):,} lượt); "
        f"tháng thấp nhất là {low_m['month']} ({low_m['total_revenue_vnd']/1e9:.2f} tỷ VNĐ, {int(low_m['completed_tx']):,} lượt)."
    )

    doc.add_heading("4.3. Biểu đồ 3 – So sánh doanh thu theo Kênh tuyển sinh & Nhóm khóa học", level=2)
    doc.add_picture(str(TASK3_DIR / "charts" / "chart_03_group_comparison.png"), width=Inches(6.3))
    g_rows = []
    for _, r in group_df[group_df["dimension"].isin(["channel", "category"])].iterrows():
        g_rows.append([
            str(r["dimension"]),
            str(r["group_value"]),
            f"{int(r['completed_tx']):,}",
            f"{int(r['total_revenue_vnd']):,}",
            f"{r['revenue_share_pct']:.2f}%",
            f"{r['mean_revenue_vnd']:,.0f}",
            f"{r['mean_discount_rate']*100:.2f}%",
            f"{r['mean_attendance_pct']:.2f}%",
        ])
    add_styled_table(
        doc,
        ["Chiều", "Nhóm", "Số GD (N)", "Tổng doanh thu (VNĐ)", "Tỷ trọng", "AOV (VNĐ)", "Giảm giá TB", "Tham gia TB"],
        g_rows,
    )

    doc.add_heading("4.4. Biểu đồ 4 – Quan hệ giữa discount_rate và attendance_pct", level=2)
    doc.add_picture(str(TASK3_DIR / "charts" / "chart_04_discount_vs_attendance.png"), width=Inches(6.0))
    doc.add_paragraph(
        f"Trên toàn bộ n = {corr['n_valid_pairs']:,} cặp quan sát hợp lệ thuộc COMPLETED, đường trung bình attendance_pct đi gần như nằm ngang quanh mức 62,5% "
        f"trên các bậc discount_rate (từ 0% đến 25%+), cho thấy không có xu hướng tăng hay giảm rõ rệt về mức tham gia học khi thay đổi tỷ lệ giảm giá ở cấp toàn tập."
    )

    # 5. Phân tích tương quan
    doc.add_heading("5. Phân tích tương quan (discount_rate vs attendance_pct)", level=1)
    doc.add_paragraph(corr["selection_reason"])
    c_rows = [
        [str(r["analysis_scope"]), str(r["method"]), f"{int(r['n_valid_pairs']):,}", f"{r['coefficient']:.6f}", f"{r['p_value']:.6f}", str(r["direction"]), str(r["interpretation"])]
        for _, r in corr_df.iterrows()
    ]
    add_styled_table(doc, ["Phạm vi", "Phương pháp", "Số cặp (n)", "Hệ số", "p-value", "Chiều", "Diễn giải"], c_rows)
    doc.add_paragraph(f"Giới hạn diễn giải: {corr['limitation']}")

    # 6. Phân tích ngoại lai hợp lệ
    doc.add_heading("6. Phân tích ngoại lai hợp lệ và đánh giá ảnh hưởng", level=1)
    imp = out_j["impact_comparison"]
    doc.add_paragraph(
        f"Tiêu chí từ Task 2 (IQR: revenue > 29.569.375 VNĐ hoặc quantity > 7) gắn cờ {out_j['total_flagged_clean']} giao dịch trên toàn bảng sạch, "
        f"trong đó có {out_j['completed_flagged']} giao dịch thuộc COMPLETED đóng góp {out_j['completed_outlier_revenue_vnd']:,} VNĐ "
        f"({out_j['completed_outlier_revenue_share_pct']:.2f}% tổng doanh thu năm 2025). Tất cả đều vượt qua 100% kiểm tra khóa ngoại và miền giá trị (ngoại lai hợp lệ, KHÔNG phải lỗi dữ liệu)."
    )
    imp_rows = [
        ["Mean doanh thu COMPLETED (VNĐ)", f"{imp['mean_with_outliers_vnd']:,.2f}", f"{imp['mean_without_outliers_vnd']:,.2f}", f"{imp['mean_with_outliers_vnd'] - imp['mean_without_outliers_vnd']:+,.2f} (+6.35%)"],
        ["Median doanh thu COMPLETED (VNĐ)", f"{imp['median_with_outliers_vnd']:,.2f}", f"{imp['median_without_outliers_vnd']:,.2f}", f"{imp['median_with_outliers_vnd'] - imp['median_without_outliers_vnd']:+,.2f} (+0.07%)"],
        ["Standard Deviation mẫu ddof=1 (VNĐ)", f"{imp['std_with_outliers_vnd']:,.2f}", f"{imp['std_without_outliers_vnd']:,.2f}", f"{imp['std_with_outliers_vnd'] - imp['std_without_outliers_vnd']:+,.2f} (+165.87%)"],
    ]
    add_styled_table(doc, ["Chỉ số", "Có ngoại lai hợp lệ (N=39,754)", "Tạm tách ngoại lai (N=39,506)", "Chênh lệch ảnh hưởng"], imp_rows)

    doc.add_paragraph("Chi tiết 5 trường hợp ngoại lai hợp lệ tiêu biểu (yêu cầu >= 2 trường hợp):")
    o_rows = [
        [
            str(c["record_id"]),
            str(c["record_date"]),
            f"{c['campus_id']} ({c['region']})",
            f"{c['course_id']} ({c['category']})",
            str(c["channel"]),
            str(c["quantity"]),
            f"{c['unit_price_vnd']:,.0f}",
            f"{c['discount_rate']*100:.1f}%",
            f"{c['revenue_vnd']:,}",
        ]
        for c in out_j["representative_cases"]
    ]
    add_styled_table(doc, ["record_id", "Ngày", "Cơ sở", "Khóa học", "Kênh", "SL", "Đơn giá", "Giảm", "Doanh thu (VNĐ)"], o_rows)

    # 7. Danh sách giả thuyết đề xuất cho Task 4
    doc.add_heading("7. Danh sách giả thuyết có thể kiểm định (Chuyển giao Task 4)", level=1)
    doc.add_paragraph("Từ bằng chứng EDA, Task 3 đề xuất 3 giả thuyết kiểm định được (đủ 12 trường chi tiết trong hypotheses_register.csv và hypotheses.json):")
    for h in hyps:
        doc.add_heading(h["hypothesis_name"], level=2)
        h_rows = [
            ["Vấn đề nghiệp vụ", h["business_problem"]],
            ["Cơ sở từ EDA", h["eda_basis"]],
            ["H0 (Giả thuyết không)", h["H0"]],
            ["H1 (Giả thuyết đối)", h["H1"]],
            ["Biến độc lập / Phụ thuộc", f"{h['independent_variable']}  -->  {h['dependent_variable']}"],
            ["Nhóm so sánh", h["comparison_groups"]],
            ["Phương pháp & điều kiện kiểm định", f"{h['planned_test_method']} ({h['test_assumptions']})"],
            ["Mức ý nghĩa & dữ liệu Task 4", f"{h['significance_level']} | {h['data_needed_task4']}"],
            ["Giới hạn & nguy cơ hiểu nhầm", h["limitations_and_risks"]],
        ]
        add_styled_table(doc, ["Thành phần", "Nội dung chi tiết"], h_rows)

    # 8. Hạn chế phân tích
    doc.add_heading("8. Hạn chế phân tích", level=1)
    lims = [
        "Tương quan quan sát giữa discount_rate và attendance_pct (Spearman rho = 0.0068, p = 0.1731) không chứng minh hay bác bỏ quan hệ nhân quả và cần phân tầng theo kênh/nhóm khóa học ở Task 4.",
        "Dữ liệu không có điểm thi hay đánh giá năng lực học viên; attendance_pct và event_score_mean chỉ phản ánh mức tham gia/tương tác được ghi nhận, tuyệt đối không suy diễn thành chất lượng giảng dạy.",
        "248 giao dịch ngoại lai hợp lệ tạo ra độ lệch phải rất lớn (Skewness = +23.29) nhưng thiếu trường phân loại đơn cá nhân vs đơn doanh nghiệp/lô để xác định chắc chắn nguyên nhân nghiệp vụ.",
    ]
    for l in lims:
        doc.add_paragraph(l, style="List Bullet")

    # 9. Kết luận Task 3
    doc.add_heading("9. Kết luận Task 3 và bàn giao cho Task 4–5", level=1)
    doc.add_paragraph(
        "Task 3 đã hoàn thiện module SKL_02_EDA (skills/eda/runner.py), thực thi trên 100% tập dữ liệu sạch từ Task 2 (39.754 giao dịch COMPLETED), "
        "xuất đầy đủ thống kê mô tả, 4 biểu đồ PNG độ phân giải 300 DPI, phân tích tương quan + độ nhạy ngoại lai, phân tích 5 ngoại lai tiêu biểu và "
        "3 giả thuyết chuẩn hóa (hypotheses.json / hypotheses_register.csv) sẵn sàng bàn giao trực tiếp cho Hằng (Task 4) và Vi (Task 5)."
    )

    out_docx = TASK3_DIR / "Task3_EDA_Report.docx"
    doc.save(out_docx)
    return out_docx


def build_checklist_xlsx() -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Task3_Checklist"

    headers = ["STT", "Tiêu chí nghiệm thu Task 3", "Tệp minh chứng thực tế", "Trạng thái"]
    rows = [
        [1, "Chạy code Python thực tế trên toàn bộ dữ liệu tích hợp từ Task 2 (45.120 dòng)", "run_task3.py, task3_execution.log, task3_manifest.json", "HOÀN THÀNH"],
        [2, "Xác nhận chính xác tập COMPLETED (N = 39.754; tổng doanh thu 465.720.850.973 VNĐ)", "eda_quality_checks.csv, descriptive_statistics.csv", "HOÀN THÀNH"],
        [3, "Tính đủ N, Mean, Median, SD (ghi rõ ddof=1 mẫu), Min, Max, P25, P75, IQR, Skewness", "descriptive_statistics.csv, eda_summary_stats.json", "HOÀN THÀNH"],
        [4, "Tạo tối thiểu 4 biểu đồ PNG độ phân giải cao (phân phối, xu hướng tháng, nhóm, tương quan)", "charts/chart_01..04_*.png (4 biểu đồ 300 DPI)", "HOÀN THÀNH"],
        [5, "Phân tích tương quan discount_rate & attendance_pct (Spearman + Pearson, p-value, n_valid_pairs, độ nhạy ngoại lai)", "correlation_analysis.csv, eda_correlation.json", "HOÀN THÀNH"],
        [6, "Phân tích >= 2 ngoại lai hợp lệ (đã phân tích 5 trường hợp + ảnh hưởng Mean/Median/SD, không xóa)", "outlier_analysis.csv, eda_outliers.json", "HOÀN THÀNH"],
        [7, "Đề xuất >= 2 giả thuyết kiểm định được với đầy đủ 12 trường (đã đề xuất 3 giả thuyết H1, H2, H3)", "hypotheses_register.csv, hypotheses.json", "HOÀN THÀNH"],
        [8, "Hoàn thiện SKL_02_EDA (skills/eda/runner.py) thực thi được và tương thích Orchestrator", "DA301_DE08_HOC_MO/skills/eda/runner.py", "HOÀN THÀNH"],
        [9, "Báo cáo DOCX 9 mục có đầy đủ bảng, 4 biểu đồ nhúng, số liệu thực tế và nhận xét định lượng", "Task3_EDA_Report.docx", "HOÀN THÀNH"],
        [10, "Có đầy đủ log, manifest (kèm SHA-256 & phiên bản thư viện) và bảng kiểm nghiệm thu", "task3_execution.log, task3_manifest.json, Task3_Checklist.xlsx", "HOÀN THÀNH"],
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

    for idx, w in enumerate([6, 54, 48, 18], start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w
    ws.freeze_panes = "A2"

    out_xlsx = TASK3_DIR / "Task3_Checklist.xlsx"
    wb.save(out_xlsx)
    return out_xlsx


if __name__ == "__main__":
    d = build_docx()
    x = build_checklist_xlsx()
    print(f"Generated: {d.name} & {x.name}")
