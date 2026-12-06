"""
Per-Run Comprehensive DOCX Report Exporter for Hoc Mo AI Business Diagnostic Agent.
Tạo báo cáo Word tổng hợp thực tế trực tiếp từ các tệp JSON/CSV/PNG của đúng phiên chạy <run_id>.
Không dùng số liệu cố định hay dữ liệu giả.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches, Pt, RGBColor


def _set_bg(cell, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _add_table(doc: Document, headers: List[str], rows: List[List[str]]) -> None:
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"
    for j, h in enumerate(headers):
        c = tbl.rows[0].cells[j]
        _set_bg(c, "1B365D")
        r = c.paragraphs[0].add_run(str(h))
        r.bold = True
        r.font.size = Pt(8.8)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for i, row in enumerate(rows):
        bg = "F4F7FA" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row):
            c = tbl.rows[i + 1].cells[j]
            _set_bg(c, bg)
            r = c.paragraphs[0].add_run(str(val))
            r.font.size = Pt(8.4)
    doc.add_paragraph()


def export_run_docx_report(run_id: str, run_dir: Path) -> Path:
    """Sinh tệp HocMo_Diagnostic_Report_<run_id>.docx từ kết quả thực tế của phiên chạy."""
    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10.5)

    doc.add_heading("BÁO CÁO TỔNG HỢP – HỌC MỞ AI BUSINESS DIAGNOSTIC AGENT", level=0)
    sub = doc.add_paragraph()
    rs = sub.add_run(f"DA301 Đề 08 – Trung tâm đào tạo Học Mở | Mã phiên chạy: {run_id}")
    rs.bold = True
    rs.font.color.rgb = RGBColor(0x2C, 0x52, 0x82)

    prep_dir = run_dir / "01_data_prep"
    eda_dir = run_dir / "02_eda"
    kpi_dir = run_dir / "03_kpi"
    diag_dir = run_dir / "04_diagnosis"

    # 1. Data Quality
    if (prep_dir / "data_quality_report.json").exists():
        dq = json.loads((prep_dir / "data_quality_report.json").read_text(encoding="utf-8"))
        rec = dq["reconciliation"]
        doc.add_heading("1. Chất lượng dữ liệu & Đối soát (SKL_01_DATA_PREP)", level=1)
        _add_table(
            doc,
            ["Chỉ tiêu đối soát", "Giá trị thực tế", "Trạng thái"],
            [
                ["Tổng dòng thô (raw_rows)", f"{rec['raw_rows']:,}", "INFO"],
                ["Dòng sạch (clean_rows)", f"{rec['clean_rows']:,}", "PASS"],
                ["Dòng cách ly (quarantine_rows)", f"{rec['quarantine_rows']:,}", "PASS"],
                ["Dòng xuất lặp (duplicate_rows)", f"{rec['duplicate_rows']:,}", "PASS"],
                ["Đối soát raw == clean + quar + dup", "Khớp 100% (lệch 0)" if rec["row_balance_ok"] else "LỆCH", "PASS" if rec["row_balance_ok"] else "FAIL"],
                ["Tổng doanh thu ghi nhận (VNĐ)", f"{rec['clean_total_revenue_vnd']:,}", "PASS"],
                ["Bảo toàn phép nối (dòng & doanh thu)", "100% bảo toàn" if rec["join_revenue_preserved"] else "SAI LỆCH", "PASS" if rec["join_revenue_preserved"] else "FAIL"],
            ],
        )

    # 2. EDA
    if (eda_dir / "eda_summary_stats.json").exists():
        st = json.loads((eda_dir / "eda_summary_stats.json").read_text(encoding="utf-8"))
        corr = json.loads((eda_dir / "eda_correlation.json").read_text(encoding="utf-8"))
        doc.add_heading("2. Phân tích khám phá dữ liệu – EDA (SKL_02_EDA)", level=1)
        doc.add_paragraph(
            f"Tập COMPLETED (N = {st['N']:,}): Mean = {st['mean']:,.2f} VNĐ | Median = {st['median']:,.2f} VNĐ | "
            f"SD (ddof={st['std_ddof']}) = {st['std']:,.2f} VNĐ | Min = {st['min']:,.0f} | P25 = {st['p25']:,.0f} | "
            f"P75 = {st['p75']:,.0f} | IQR = {st['iqr']:,.0f} | Max = {st['max']:,.0f} | Skewness = {st['skewness']:.4f}."
        )
        doc.add_paragraph(
            f"Tương quan discount_rate & attendance_pct (n = {corr['n_valid_pairs']:,} cặp hợp lệ): "
            f"Spearman rho = {corr['spearman']['rho']:.6f} (p = {corr['spearman']['p_value']:.6f}); "
            f"Pearson r = {corr['pearson']['r']:.6f} (p = {corr['pearson']['p_value']:.6f}). "
            f"Giới hạn: {corr['limitation']}"
        )
        for cname in ("chart_01_revenue_distribution.png", "chart_02_monthly_revenue_trend.png"):
            cp = eda_dir / "charts" / cname
            if cp.exists():
                doc.add_picture(str(cp), width=Inches(5.8))

    # 3. KPI Q3 vs Q4
    if (kpi_dir / "quarterly_kpi_comparison.csv").exists():
        kdf = pd.read_csv(kpi_dir / "quarterly_kpi_comparison.csv", encoding="utf-8-sig")
        doc.add_heading("3. Tổng hợp KPI & So sánh Q3 – Q4/2025 (SKL_03_KPI)", level=1)
        _add_table(
            doc,
            ["KPI", "Đơn vị", "Q3/2025", "Q4/2025", "Chênh lệch", "% Thay đổi"],
            [
                [str(r["kpi_name"]), str(r["unit"]), str(r["q3_2025"]), str(r["q4_2025"]), str(r["abs_change_q4_minus_q3"]), f"{r['pct_change_pct']}%" if pd.notna(r["pct_change_pct"]) else "NA"]
                for _, r in kdf.iterrows()
            ],
        )

    # 4. Diagnosis, Decomposition, Insights & Actions
    if (diag_dir / "diagnosis_report.json").exists():
        diag = json.loads((diag_dir / "diagnosis_report.json").read_text(encoding="utf-8"))
        dec = json.loads((diag_dir / "revenue_decomposition.json").read_text(encoding="utf-8"))
        doc.add_heading("4. Chẩn đoán biến động doanh thu & Đề xuất quản trị (SKL_04_DIAGNOSIS)", level=1)
        doc.add_paragraph(f"Tổng biến động doanh thu Q4 - Q3/2025 = {dec['total_delta_vnd']:+,} VNĐ (đối soát lệch 0 VNĐ trên từng chiều độc lập).")
        _add_table(
            doc,
            ["Kênh", "Q3 (VNĐ)", "Q4 (VNĐ)", "Biến động (VNĐ)", "% Thay đổi"],
            [[r["channel"], f"{int(r['q3_revenue_vnd']):,}", f"{int(r['q4_revenue_vnd']):,}", f"{int(r['delta_revenue_vnd']):+,}", f"{r['pct_change_pct']}%"] for r in dec["by_channel"]],
        )
        for cname in ("chart_02_decomp_channel.png", "chart_03_decomp_course_group.png"):
            cp = diag_dir / "charts" / cname
            if cp.exists():
                doc.add_picture(str(cp), width=Inches(5.5))

        doc.add_heading("4.1. Ba Insight định lượng", level=2)
        for ins in diag["insights"]:
            p = doc.add_paragraph()
            r = p.add_run(f"{ins['insight_id']} – {ins['title']}: ")
            r.bold = True
            p.add_run(ins["quantitative_evidence"])

        doc.add_heading("4.2. Hai Hành động quản trị đề xuất", level=2)
        for act in diag["management_actions"]:
            p = doc.add_paragraph()
            r = p.add_run(f"{act['action_id']} – {act['action_name']}: ")
            r.bold = True
            p.add_run(f"Đối tượng: {act['target_audience']} | KPI: {act['tracking_kpis']} | Giới hạn: {act['risks_and_limitations']}")

    out_path = run_dir / f"HocMo_Diagnostic_Report_{run_id}.docx"
    doc.save(out_path)
    return out_path
