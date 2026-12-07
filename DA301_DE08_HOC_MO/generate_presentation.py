"""
Tạo Slide Thuyết trình PowerPoint (.pptx) cho Bài Giữa Môn DA301 – Đề 08 – Nhóm 6.
Chủ đề: Chẩn đoán Doanh thu Khóa học & Tương tác Học viên – Trung tâm Đào tạo Học Mở.
Tone màu Pastel Minimalist đồng bộ 100% với Website:
  - Blush Rose:  #EDAFB8 (nhấn / cảnh báo nhẹ / deep rose #B55D6E)
  - Soft Cream:  #F7E1D7 / #FAF7F4 (nền ấm thanh lịch)
  - Warm Sand:   #DEDBD2 (viền / chia khối)
  - Sage Green:  #B0C4B1 (tích cực / tăng trưởng / deep sage #4E7A56)
  - Deep Slate:  #4A5759 (chữ chính / tiêu đề / muted #6D7A7C)
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Tuple

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

# --- Palette (exact match to website styles.css) ---
C_BG = RGBColor(0xFA, 0xF7, 0xF4)        # Soft Warm Cream canvas
C_CREAM = RGBColor(0xF7, 0xE1, 0xD7)     # Soft Blush Cream
C_ROSE = RGBColor(0xED, 0xAF, 0xB8)      # Blush Rose
C_ROSE_DARK = RGBColor(0xB5, 0x5D, 0x6E) # Readable Rose text
C_SAND = RGBColor(0xDE, 0xDB, 0xD2)      # Warm Sand
C_SAGE = RGBColor(0xB0, 0xC4, 0xB1)      # Sage Green
C_SAGE_DARK = RGBColor(0x4E, 0x7A, 0x56) # Readable Sage text
C_SLATE = RGBColor(0x4A, 0x57, 0x59)     # Deep Slate primary text
C_MUTED = RGBColor(0x6D, 0x7A, 0x7C)     # Muted Slate
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_ROW_ALT = RGBColor(0xF6, 0xF3, 0xEF)

FONT_MAIN = "Segoe UI"

PROJECT_ROOT = Path(__file__).resolve().parent
EDA_CHARTS = PROJECT_ROOT / "03_TASK_3_EDA" / "charts"
DIAG_CHARTS = PROJECT_ROOT / "04_TASK_4_KPI_DIAGNOSIS" / "charts"
OUT_PPTX = PROJECT_ROOT / "Slide_Thuyet_Trinh_Nhom6_DA301_De08.pptx"


def set_slide_bg(slide, color: RGBColor = C_BG) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    fill_color: RGBColor,
    line_color: Optional[RGBColor] = None,
    line_pt: float = 1.0,
    rounded: bool = True,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    if rounded:
        try:
            shp.adjustments[0] = 0.06
        except Exception:
            pass
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    if line_color is not None:
        shp.line.color.rgb = line_color
        shp.line.width = Pt(line_pt)
    else:
        shp.line.fill.background()
    return shp


def add_textbox(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str,
    font_size: float = 14,
    bold: bool = False,
    color: RGBColor = C_SLATE,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = FONT_MAIN
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def add_bullets(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    items: List[Tuple[str, str]],
    font_size: float = 12.5,
    space_after: float = 6,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.18
        r_dot = p.add_run()
        r_dot.text = "●  "
        r_dot.font.name = FONT_MAIN
        r_dot.font.size = Pt(font_size - 2)
        r_dot.font.color.rgb = C_ROSE_DARK
        if lead:
            r_lead = p.add_run()
            r_lead.text = lead + " "
            r_lead.font.name = FONT_MAIN
            r_lead.font.size = Pt(font_size)
            r_lead.font.bold = True
            r_lead.font.color.rgb = C_SLATE
        r_body = p.add_run()
        r_body.text = body
        r_body.font.name = FONT_MAIN
        r_body.font.size = Pt(font_size)
        r_body.font.color.rgb = C_SLATE
    return tb


def add_header(slide, badge_text: str, title: str, subtitle: str, page_num: int, total_pages: int = 12) -> None:
    # Subtle top accent bar (3 pastel segments)
    add_rect(slide, 0, 0, 4.44, 0.08, C_ROSE, rounded=False)
    add_rect(slide, 4.44, 0, 4.45, 0.08, C_CREAM, rounded=False)
    add_rect(slide, 8.89, 0, 4.44, 0.08, C_SAGE, rounded=False)

    # Pill badge
    pill = add_rect(slide, 0.6, 0.28, 3.0, 0.32, C_CREAM, line_color=C_ROSE, line_pt=0.75, rounded=True)
    pill.adjustments[0] = 0.5
    add_textbox(slide, 0.68, 0.30, 2.84, 0.28, badge_text, font_size=10, bold=True, color=C_SLATE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # Title & subtitle
    add_textbox(slide, 0.6, 0.64, 11.9, 0.52, title, font_size=24, bold=True, color=C_SLATE)
    add_textbox(slide, 0.6, 1.12, 11.9, 0.34, subtitle, font_size=12.5, bold=False, color=C_MUTED)

    # Thin divider
    add_rect(slide, 0.6, 1.48, 12.13, 0.02, C_SAND, rounded=False)

    # Footer
    add_textbox(
        slide,
        0.6,
        7.12,
        9.5,
        0.26,
        "DA301 – Đề 08 | Trung tâm Đào tạo Học Mở | Nhóm 6 – AI Business Diagnostic Agent",
        font_size=9.5,
        color=C_MUTED,
    )
    add_textbox(
        slide,
        11.2,
        7.12,
        1.53,
        0.26,
        f"{page_num:02d} / {total_pages:02d}",
        font_size=9.5,
        bold=True,
        color=C_SLATE,
        align=PP_ALIGN.RIGHT,
    )


def add_kpi_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    label: str,
    value: str,
    note: str,
    accent: RGBColor = C_SAGE,
    val_color: RGBColor = C_SLATE,
) -> None:
    add_rect(slide, left, top, width, height, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
    add_rect(slide, left + 0.14, top + 0.14, width - 0.28, 0.06, accent, rounded=False)
    add_textbox(slide, left + 0.16, top + 0.26, width - 0.32, 0.30, label, font_size=10.5, bold=True, color=C_MUTED)
    add_textbox(slide, left + 0.16, top + 0.54, width - 0.32, 0.48, value, font_size=22, bold=True, color=val_color)
    add_textbox(slide, left + 0.16, top + 1.04, width - 0.32, height - 1.12, note, font_size=10, color=C_MUTED)


def add_styled_table(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    headers: List[str],
    rows: List[List[str]],
    col_widths: Optional[List[float]] = None,
    font_size: float = 10.5,
) -> None:
    tbl_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = tbl_shape.table
    if col_widths:
        for i, w in enumerate(col_widths):
            tbl.columns[i].width = Inches(w)
    for j, h in enumerate(headers):
        cell = tbl.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_SLATE
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
        r = p.add_run()
        r.text = h
        r.font.name = FONT_MAIN
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

    for i, row in enumerate(rows):
        bg = C_ROW_ALT if i % 2 == 1 else C_WHITE
        for j, val in enumerate(row):
            cell = tbl.cell(i + 1, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = str(val)
            r.font.name = FONT_MAIN
            r.font.size = Pt(font_size - 0.3)
            r.font.bold = (j == 0)
            if str(val).startswith("+") and ("%" in str(val) or "tỷ" in str(val)):
                r.font.color.rgb = C_SAGE_DARK
                r.font.bold = True
            elif str(val).startswith("-") and ("%" in str(val) or "tỷ" in str(val) or "đpt" in str(val)):
                r.font.color.rgb = C_ROSE_DARK
                r.font.bold = True
            elif str(val) in ("PASS", "BÁC BỎ H0"):
                r.font.color.rgb = C_SAGE_DARK
                r.font.bold = True
            else:
                r.font.color.rgb = C_SLATE


def add_chart_card(slide, left: float, top: float, width: float, height: float, img_path: Path, caption: str) -> None:
    add_rect(slide, left, top, width, height, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
    if img_path.exists():
        slide.shapes.add_picture(str(img_path), Inches(left + 0.12), Inches(top + 0.10), width=Inches(width - 0.24), height=Inches(height - 0.56))
    add_textbox(slide, left + 0.14, top + height - 0.42, width - 0.28, 0.36, caption, font_size=9.5, bold=False, color=C_MUTED, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)


def build_presentation() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: COVER (Inspired by our Pastel Minimalist Website Hero)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, C_BG)
    # Soft decorative pastel shapes
    c1 = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(-1.2), Inches(-1.4), Inches(5.2), Inches(5.2))
    c1.fill.solid(); c1.fill.fore_color.rgb = C_CREAM; c1.line.fill.background()
    c2 = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(9.8), Inches(3.8), Inches(4.8), Inches(4.8))
    c2.fill.solid(); c2.fill.fore_color.rgb = C_SAGE; c2.line.fill.background()
    c3 = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(10.6), Inches(-1.0), Inches(3.2), Inches(3.2))
    c3.fill.solid(); c3.fill.fore_color.rgb = C_ROSE; c3.line.fill.background()

    # Main frosted card
    add_rect(s1, 0.85, 0.75, 11.63, 6.0, C_WHITE, line_color=C_SAND, line_pt=1.2, rounded=True)
    add_rect(s1, 0.85, 0.75, 11.63, 0.12, C_ROSE, rounded=False)

    # Top badge
    p_badge = add_rect(s1, 4.35, 1.12, 4.63, 0.40, C_CREAM, line_color=C_ROSE, line_pt=0.8, rounded=True)
    p_badge.adjustments[0] = 0.5
    add_textbox(s1, 4.45, 1.15, 4.43, 0.34, "BÀI GIỮA MÔN DA301  •  ĐỀ 08  •  NHÓM 6", font_size=11.5, bold=True, color=C_SLATE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # Main Title
    add_textbox(
        s1, 1.25, 1.72, 10.83, 1.25,
        "Chẩn đoán Doanh thu Khóa học\n& Tương tác Học viên",
        font_size=38, bold=True, color=C_SLATE, align=PP_ALIGN.CENTER,
    )
    add_textbox(
        s1, 1.5, 3.08, 10.33, 0.55,
        "Xây dựng AI Business Diagnostic Agent cho Trung tâm Đào tạo Học Mở (48.480 dòng giao dịch • 71.824 sự kiện • 30 cơ sở)",
        font_size=14.5, color=C_MUTED, align=PP_ALIGN.CENTER,
    )

    # 3-node workflow pill (matching our website hero)
    nodes = [
        ("9 CSV Đề 08", C_BG, C_SAND),
        ("Học Mở AI Agent (4 Skills)", C_SLATE, C_SLATE),
        ("Website & Báo cáo DOCX", C_CREAM, C_ROSE),
    ]
    xs = [2.45, 5.15, 8.25]
    ws = [2.2, 2.6, 2.6]
    for (label, bgc, lhc), x, w in zip(nodes, xs, ws):
        nd = add_rect(s1, x, 3.82, w, 0.54, bgc, line_color=lhc, line_pt=1.0, rounded=True)
        nd.adjustments[0] = 0.35
        add_textbox(s1, x, 3.85, w, 0.48, label, font_size=12, bold=True, color=C_WHITE if bgc == C_SLATE else C_SLATE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_textbox(s1, 4.68, 3.86, 0.45, 0.45, "→", font_size=18, bold=True, color=C_ROSE_DARK, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_textbox(s1, 7.78, 3.86, 0.45, 0.45, "→", font_size=18, bold=True, color=C_ROSE_DARK, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # Team strip (5 members)
    add_rect(s1, 1.35, 4.65, 10.63, 1.28, C_BG, line_color=C_SAND, line_pt=0.8, rounded=True)
    add_textbox(s1, 1.55, 4.74, 10.23, 0.30, "PHÂN CÔNG THÀNH VIÊN NHÓM 6", font_size=10, bold=True, color=C_MUTED, align=PP_ALIGN.CENTER)
    members = [
        ("Yến", "Task 1: Kiến trúc Agent"),
        ("Duy", "Task 2: Làm sạch & Đối soát"),
        ("Ly", "Task 3: Phân tích EDA"),
        ("Hằng", "Task 4: KPI & Chẩn đoán"),
        ("Vi", "Task 5: Kiểm thử & Web"),
    ]
    for idx, (m_name, m_role) in enumerate(members):
        mx = 1.55 + idx * 2.08
        add_rect(s1, mx, 5.08, 1.96, 0.72, C_WHITE, line_color=C_SAND, line_pt=0.75, rounded=True)
        add_textbox(s1, mx + 0.06, 5.12, 1.84, 0.28, m_name, font_size=12, bold=True, color=C_SLATE, align=PP_ALIGN.CENTER)
        add_textbox(s1, mx + 0.06, 5.40, 1.84, 0.34, m_role, font_size=9.2, color=C_MUTED, align=PP_ALIGN.CENTER)

    add_textbox(s1, 1.35, 6.12, 10.63, 0.38, "Live Web Demo: https://da-301-de-08-hoc-mo-fwil.vercel.app  |  GitHub: hangb3712-gif/DA301_DE08_HOC_MO", font_size=10.5, bold=True, color=C_SAGE_DARK, align=PP_ALIGN.CENTER)

    # =========================================================================
    # SLIDE 2: BỐI CẢNH & BÀI TOÁN KINH DOANH
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    set_slide_bg(s2)
    add_header(s2, "01 • BỐI CẢNH & MỤC TIÊU", "Bài toán Chẩn đoán Kinh doanh — Trung tâm Học Mở", "Hệ sinh thái dữ liệu năm 2025 và 3 câu hỏi quản trị cốt lõi Ban Giám đốc đặt ra", 2)

    # Left: Dataset scope cards
    add_kpi_card(s2, 0.6, 1.68, 2.85, 1.52, "QUY MÔ CƠ SỞ & KHÓA HỌC", "30 Cơ sở", "3 vùng BẮC / TRUNG / NAM • 120 khóa thuộc 4 nhóm ngành", C_SAGE)
    add_kpi_card(s2, 3.65, 1.68, 2.85, 1.52, "TẬP KHÁCH HÀNG & KÊNH", "6.000 HV", "3 kênh tuyển sinh: DIRECT, WEBSITE, PARTNER", C_ROSE)
    add_kpi_card(s2, 0.6, 3.40, 2.85, 1.52, "GIAO DỊCH THÔ (2 NGUỒN)", "48.480 dòng", "source_A (24.000) + source_B (24.480) + replay_batch (1.000)", C_CREAM)
    add_kpi_card(s2, 3.65, 3.40, 2.85, 1.52, "NHẬT KÝ TƯƠNG TÁC", "71.824 dòng", "events.csv đo mức tham gia học (attendance_pct)", C_SAND)

    # Left bottom note
    add_rect(s2, 0.6, 5.14, 5.9, 1.72, C_CREAM, line_color=C_ROSE, line_pt=0.9, rounded=True)
    add_textbox(s2, 0.8, 5.26, 5.5, 0.32, "NGUYÊN TẮC THỰC HIỆN (SINGLE SOURCE OF TRUTH)", font_size=11, bold=True, color=C_ROSE_DARK)
    add_bullets(s2, 0.8, 5.60, 5.5, 1.2, [
        ("Dữ liệu gốc bất biến:", "Giữ nguyên 100% 9 tệp CSV gốc khớp SHA-256."),
        ("Không bịa đặt số liệu:", "Mọi KPI, biểu đồ, báo cáo DOCX tính trực tiếp từ Python."),
        ("Định nghĩa chuẩn:", "Doanh thu chỉ ghi nhận trên giao dịch COMPLETED."),
    ], font_size=11, space_after=4)

    # Right: 3 Core Business Questions
    add_rect(s2, 6.75, 1.68, 5.98, 5.18, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
    add_textbox(s2, 7.0, 1.84, 5.5, 0.36, "3 Câu hỏi Chẩn đoán Cốt lõi (Q3 vs Q4/2025)", font_size=16, bold=True, color=C_SLATE)

    questions = [
        ("Câu hỏi 1 — Nghịch lý Doanh thu & Lợi nhuận", "Vì sao doanh thu Q4/2025 tăng nhẹ nhưng lợi nhuận gộp và biên lợi nhuận gộp lại giảm? Yếu tố nào (sản lượng, AOV hay chiết khấu/giá vốn) chi phối?", C_ROSE),
        ("Câu hỏi 2 — Phân rã Kênh, Nhóm khóa & Cơ sở", "Kênh tuyển sinh, nhóm khóa học và cơ sở nào đang kéo tăng hoặc kéo giảm doanh thu Q4? Có nên mở rộng ồ ạt kênh đối tác PARTNER ngay không?", C_SAGE),
        ("Câu hỏi 3 — Chiết khấu & Mức tham gia học", "Giảm giá học phí (discount_rate) hay kênh tuyển sinh có làm thay đổi tỷ lệ tham gia học (attendance_pct) sau khi kiểm soát cơ cấu khóa học?", C_SLATE),
    ]
    for idx, (qt, qb, qcol) in enumerate(questions):
        qy = 2.34 + idx * 1.48
        add_rect(s2, 7.0, qy, 5.48, 1.32, C_BG, line_color=C_SAND, line_pt=0.8, rounded=True)
        add_rect(s2, 7.0, qy, 0.12, 1.32, qcol, rounded=False)
        add_textbox(s2, 7.26, qy + 0.12, 5.06, 0.34, qt, font_size=12.5, bold=True, color=C_SLATE)
        add_textbox(s2, 7.26, qy + 0.46, 5.06, 0.78, qb, font_size=11, color=C_MUTED)

    # =========================================================================
    # SLIDE 3: TASK 1 — KIẾN TRÚC AI AGENT & 4 SKILLS (YẾN)
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    set_slide_bg(s3)
    add_header(s3, "02 • TASK 1 (YẾN)", "Kiến trúc AI Business Diagnostic Agent & 4 Skills", "Thiết kế module hóa theo Orchestrator – Skills – HITL Checkpoints – Full-Stack Web", 3)

    # Top flow diagram: 4 Skill cards connected by arrows
    skills = [
        ("SKL_01", "DATA PREP", "Hợp nhất nguồn A+B,\ncách ly lỗi, đối soát 0,\nkhử trùng & ghép 5 bảng", C_CREAM, C_ROSE),
        ("SKL_02", "EDA", "Thống kê mô tả,\nkiểm định ngoại lai,\ntương quan Spearman/Pearson", C_BG, C_SAND),
        ("SKL_03", "KPI CALC", "Tính 6 KPI chuẩn\ntừ điển, so sánh Q3–Q4,\nbảng cấp tháng–cơ sở", C_SAGE, C_SAGE_DARK),
        ("SKL_04", "DIAGNOSIS", "Phân rã 5 chiều (lệch 0),\nkiểm định H1/H2/H3,\n3 Insights & 2 Actions", C_SLATE, C_SLATE),
    ]
    for i, (sid, sname, sdesc, bgc, borderc) in enumerate(skills):
        sx = 0.6 + i * 3.12
        is_dark = (bgc == C_SLATE)
        add_rect(s3, sx, 1.72, 2.76, 2.25, bgc, line_color=borderc, line_pt=1.2, rounded=True)
        add_textbox(s3, sx + 0.14, 1.84, 2.48, 0.30, f"{sid} • {sname}", font_size=12, bold=True, color=C_WHITE if is_dark else C_SLATE)
        add_textbox(s3, sx + 0.14, 2.22, 2.48, 1.55, sdesc, font_size=11, color=C_CREAM if is_dark else C_SLATE)
        if i < 3:
            add_textbox(s3, sx + 2.78, 2.55, 0.32, 0.45, "→", font_size=20, bold=True, color=C_ROSE_DARK, align=PP_ALIGN.CENTER)

    # Bottom Left: HITL 3 Checkpoints
    add_rect(s3, 0.6, 4.22, 6.25, 2.68, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
    add_textbox(s3, 0.82, 4.36, 5.8, 0.34, "Cơ chế Giám sát Con người (HITL — 3 Chốt Kiểm soát)", font_size=14, bold=True, color=C_SLATE)
    add_bullets(s3, 0.82, 4.78, 5.8, 2.0, [
        ("CP1_SCHEMA (HALT nếu thiếu cột/file):", "Kiểm tra đủ 9 file đầu vào và đúng cấu trúc cột trước khi chạy."),
        ("CP2_RECONCILIATION (HALT nếu lệch dòng):", "Bắt buộc raw == clean + quarantine + duplicate (lệch = 0) và 0 trùng lặp mâu thuẫn."),
        ("CP3_JOIN_VALIDATION (HALT nếu thất thoát):", "Xác minh 5 phép nối trái bảo toàn 100% số dòng và tổng doanh thu; cảnh báo WARN với 257 ngoại lai hợp lệ."),
    ], font_size=11, space_after=6)

    # Bottom Right: Orchestrator & Web integration
    add_rect(s3, 7.05, 4.22, 5.68, 2.68, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
    add_textbox(s3, 7.27, 4.36, 5.24, 0.34, "Tích hợp Orchestrator & Giao diện Web", font_size=14, bold=True, color=C_SLATE)
    add_bullets(s3, 7.27, 4.78, 5.24, 2.0, [
        ("AnalyticsAgentOrchestrator:", "Điều phối tuần tự 4 Skills qua file cấu hình agent_config.json và ghi log chuẩn hóa."),
        ("Hỗ trợ 2 chế độ vận hành:", "Phân tích lịch sử 2025 và Kiểm thử nạp lại (Replay Idempotency) với replay_batch.csv."),
        ("Xuất kết quả tự động:", "Website gọi trực tiếp Orchestrator, lọc động theo Quý/Kênh/Nhóm/Cơ sở và xuất báo cáo Word (.docx)."),
    ], font_size=11, space_after=6)

    # =========================================================================
    # SLIDE 4: TASK 2 — LÀM SẠCH & ĐỐI SOÁT DỮ LIỆU (DUY)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    set_slide_bg(s4)
    add_header(s4, "03 • TASK 2 (DUY)", "Chuẩn bị, Làm sạch & Đối soát Dữ liệu (SKL_01)", "Xử lý toàn bộ 48.480 dòng giao dịch thô và 71.824 dòng sự kiện — đối soát cân bằng tuyệt đối (lệch 0)", 4)

    add_kpi_card(s4, 0.6, 1.66, 2.88, 1.48, "TỔNG DÒNG THÔ (A + B)", "48.480", "source_A: 24.000 + source_B: 24.480", C_SLATE)
    add_kpi_card(s4, 3.68, 1.66, 2.88, 1.48, "DỮ LIỆU SẠCH (CLEAN)", "45.120", "93,07% hợp lệ (39.754 COMPLETED)", C_SAGE, C_SAGE_DARK)
    add_kpi_card(s4, 6.76, 1.66, 2.88, 1.48, "CÁCH LY LỖI (QUARANTINE)", "2.880", "5,94% lỗi có mã lý do rõ ràng", C_ROSE, C_ROSE_DARK)
    add_kpi_card(s4, 9.84, 1.66, 2.89, 1.48, "TRÙNG LẶP (DUPLICATES)", "480", "0,99% lặp nguyên vẹn (0 mâu thuẫn)", C_CREAM)

    # Reconciliation highlight bar
    add_rect(s4, 0.6, 3.32, 12.13, 0.56, C_SLATE, rounded=True)
    add_textbox(
        s4, 0.8, 3.38, 11.73, 0.44,
        "ĐỐI SOÁT 100%:   45.120 (Clean)  +  2.880 (Quarantine)  +  480 (Duplicates)  =  48.480 (Raw)   |   Lệch = 0   |   Doanh thu sạch: 465,72 tỷ VNĐ",
        font_size=12.5, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )

    # Left: Quarantine & Outlier handling
    add_rect(s4, 0.6, 4.08, 5.95, 2.82, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
    add_textbox(s4, 0.82, 4.20, 5.5, 0.34, "Xử lý Dữ liệu Bẩn & Ngoại lai Hợp lệ", font_size=14, bold=True, color=C_SLATE)
    add_bullets(s4, 0.82, 4.58, 5.5, 2.2, [
        ("Ánh xạ schema_mapping.json:", "Chuẩn hóa 12 cột source_B, đồng nhất định dạng ngày ISO và trạng thái giao dịch."),
        ("Cách ly 2.880 dòng lỗi:", "Thiếu mã cơ sở, khóa UNKNOWN, đơn giá dạng chữ, số lượng <= 0, ngày sai định dạng, giảm giá > 1."),
        ("Giữ nguyên 257 ngoại lai hợp lệ:", "Các đơn đăng ký nhóm/doanh nghiệp giá trị cao được giữ nguyên và gắn cờ is_valid_outlier = True để bảo toàn tổng doanh thu."),
    ], font_size=11, space_after=6)

    # Right: 5-join preservation table
    add_rect(s4, 6.75, 4.08, 5.98, 2.82, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
    add_textbox(s4, 6.97, 4.20, 5.54, 0.34, "Kiểm chứng 5 Phép nối Trái (Bảo toàn 100%)", font_size=14, bold=True, color=C_SLATE)
    add_styled_table(
        s4, 6.95, 4.62, 5.58, 2.12,
        ["Bảng ghép nối", "Số dòng sau nối", "Doanh thu (VNĐ)", "Kết quả"],
        [
            ["1. units.csv (30 cơ sở)", "45.120", "465.720.850.973", "PASS"],
            ["2. items.csv (120 khóa)", "45.120", "465.720.850.973", "PASS"],
            ["3. parties.csv (6.000 HV)", "45.120", "465.720.850.973", "PASS"],
            ["4. events_aggregated", "45.120", "465.720.850.973", "PASS"],
            ["5. targets + context", "360 (tháng-CS)", "465.720.850.973", "PASS"],
        ],
        col_widths=[1.85, 1.18, 1.75, 0.80],
        font_size=9.8,
    )

    # =========================================================================
    # SLIDE 5: TASK 3 — PHÂN TÍCH KHÁM PHÁ EDA (LY) - PHÂN PHỐI & XU HƯỚNG
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    set_slide_bg(s5)
    add_header(s5, "04 • TASK 3 (LY)", "Phân tích Khám phá Dữ liệu — Phân phối & Xu hướng (SKL_02)", "Thống kê mô tả trên tập COMPLETED (N = 39.754) và diễn biến doanh thu 12 tháng năm 2025", 5)

    add_kpi_card(s5, 0.6, 1.64, 2.88, 1.24, "TRUNG BÌNH (MEAN)", "11,72 triệu", "VNĐ/GD (cao hơn Median do lệch phải)", C_SAGE)
    add_kpi_card(s5, 3.68, 1.64, 2.88, 1.24, "TRUNG VỊ (MEDIAN)", "10,09 triệu", "VNĐ/GD • P25: 5,27M | P75: 15,82M", C_CREAM)
    add_kpi_card(s5, 6.76, 1.64, 2.88, 1.24, "ĐỘ LỆCH CHUẨN (SD)", "16,73 triệu", "Sample SD (ddof = 1)", C_SAND)
    add_kpi_card(s5, 9.84, 1.64, 2.89, 1.24, "ĐỘ LỆCH (SKEWNESS)", "+23,29", "248 đơn ngoại lai chiếm 6,56% DT", C_ROSE, C_ROSE_DARK)

    add_chart_card(s5, 0.6, 3.04, 5.95, 3.90, EDA_CHARTS / "chart_01_revenue_distribution.png", "Biểu đồ 1: Phân phối doanh thu giao dịch COMPLETED & 248 đơn giá trị lớn hợp lệ")
    add_chart_card(s5, 6.78, 3.04, 5.95, 3.90, EDA_CHARTS / "chart_02_monthly_revenue_trend.png", "Biểu đồ 2: Xu hướng doanh thu theo 12 tháng năm 2025 (Q4 tăng +1,98% so với Q3)")

    # =========================================================================
    # SLIDE 6: TASK 3 — TƯƠNG QUAN GIẢM GIÁ & THAM GIA HỌC (LY)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    set_slide_bg(s6)
    add_header(s6, "05 • TASK 3 (LY)", "Quan hệ Giữa Giảm giá Học phí & Tỷ lệ Tham gia Học", "Kiểm định tương quan trên toàn tập 39.754 giao dịch COMPLETED và phân tích độ nhạy loại ngoại lai", 6)

    add_chart_card(s6, 0.6, 1.68, 6.55, 5.22, EDA_CHARTS / "chart_04_discount_vs_attendance.png", "Biểu đồ 3: Phân tán discount_rate vs attendance_pct (N = 39.754, gần như không tương quan)")

    # Right insights & sensitivity
    add_rect(s6, 7.35, 1.68, 5.38, 2.55, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
    add_textbox(s6, 7.57, 1.82, 4.94, 0.34, "Kết quả Kiểm định Tương quan (H1)", font_size=14.5, bold=True, color=C_SLATE)
    add_styled_table(
        s6, 7.55, 2.24, 4.98, 1.78,
        ["Phương pháp", "Hệ số", "p-value", "Kết luận"],
        [
            ["Spearman (Toàn tập)", "+0,0068", "0,1731", "Không có ý nghĩa"],
            ["Pearson (Toàn tập)", "+0,0071", "0,1563", "Không có ý nghĩa"],
            ["Độ nhạy (Bỏ 248 OL)", "+0,0068", "0,1767", "Kết luận giữ nguyên"],
        ],
        col_widths=[1.82, 0.90, 0.88, 1.38],
        font_size=10,
    )

    add_rect(s6, 7.35, 4.42, 5.38, 2.48, C_CREAM, line_color=C_ROSE, line_pt=0.9, rounded=True)
    add_textbox(s6, 7.57, 4.56, 4.94, 0.34, "Ý nghĩa Quản trị & Giới hạn Phân tích", font_size=14, bold=True, color=C_ROSE_DARK)
    add_bullets(s6, 7.57, 4.96, 4.94, 1.82, [
        ("Chiết khấu không kéo tăng tương tác:", "Kênh PARTNER giảm giá trung bình cao nhất (10,62%) nhưng tỷ lệ tham gia (62,43%) không cao hơn DIRECT (62,78%)."),
        ("Độ tin cậy cao:", "Kết quả nhất quán ngay cả khi loại bỏ 248 đơn ngoại lai."),
        ("Giới hạn:", "Tương quan không chứng minh nhân quả; attendance_pct chưa phản ánh kết quả học tập đầu ra."),
    ], font_size=10.8, space_after=5)

    # =========================================================================
    # SLIDE 7: TASK 4 — BỨC TRANH KPI & NGHỊCH LÝ Q3 vs Q4 (HẰNG)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    set_slide_bg(s7)
    add_header(s7, "06 • TASK 4 (HẰNG)", "Tổng hợp KPI & Nghịch lý Kinh doanh Q3 – Q4/2025 (SKL_03)", "Doanh thu tăng +1,98% nhờ AOV nhưng Lợi nhuận gộp giảm sâu -8,23% và Biên LN gộp mất 4,52 điểm %", 7)

    # Left: 6-KPI Comparison Table
    add_rect(s7, 0.6, 1.66, 6.25, 3.65, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
    add_textbox(s7, 0.80, 1.78, 5.85, 0.34, "Bảng So sánh 6 Chỉ số KPI Chuẩn Từ điển (Q3 vs Q4/2025)", font_size=13.5, bold=True, color=C_SLATE)
    add_styled_table(
        s7, 0.78, 2.18, 5.89, 2.95,
        ["Chỉ tiêu KPI", "Q3/2025", "Q4/2025", "Chênh lệch"],
        [
            ["Doanh thu ghi nhận", "117,29 tỷ", "119,61 tỷ", "+1,98% (+2,32 tỷ)"],
            ["Lợi nhuận gộp", "53,03 tỷ", "48,66 tỷ", "-8,23% (-4,36 tỷ)"],
            ["Biên lợi nhuận gộp", "45,21%", "40,69%", "-4,52 đpt"],
            ["Giá trị TB/Đơn (AOV)", "11,59 triệu", "12,22 triệu", "+5,40% (+626k)"],
            ["Hoàn thành chỉ tiêu", "95,87%", "96,77%", "+0,90 đpt"],
            ["Tỷ lệ tham gia học", "62,52%", "62,62%", "+0,10 đpt"],
        ],
        col_widths=[1.85, 1.15, 1.15, 1.74],
        font_size=10,
    )

    # Left bottom callout
    add_rect(s7, 0.6, 5.48, 6.25, 1.42, C_CREAM, line_color=C_ROSE, line_pt=0.9, rounded=True)
    add_textbox(s7, 0.82, 5.58, 5.82, 0.30, "NHẬN ĐỊNH TRỌNG TÂM (INS_01)", font_size=11.5, bold=True, color=C_ROSE_DARK)
    add_textbox(
        s7, 0.82, 5.90, 5.82, 0.92,
        "Số lượt đăng ký COMPLETED giảm -329 lượt (-3,25%) nhưng AOV tăng +5,40% đã kéo tổng doanh thu Q4 tăng nhẹ +2,32 tỷ VNĐ. Tuy nhiên, chi phí giá vốn/ưu đãi tăng làm Biên lợi nhuận gộp sụt mạnh từ 45,21% xuống 40,69%.",
        font_size=11, color=C_SLATE,
    )

    # Right: Real Chart
    add_chart_card(s7, 7.05, 1.66, 5.68, 5.24, DIAG_CHARTS / "chart_01_kpi_q3_vs_q4.png", "Biểu đồ 4: Đối chiếu trực quan 6 chỉ số KPI giữa Q3 và Q4/2025")

    # =========================================================================
    # SLIDE 8: TASK 4 — PHÂN RÃ BIẾN ĐỘNG DOANH THU (HẰNG)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    set_slide_bg(s8)
    add_header(s8, "07 • TASK 4 (HẰNG)", "Phân rã Biến động Doanh thu Q4 – Q3 (+2,32 tỷ VNĐ)", "Đối soát kế toán lệch 0 VNĐ trên cả 5 chiều: Kênh, Nhóm khóa học, Vùng, Cơ sở và Phân khúc", 8)

    add_chart_card(s8, 0.6, 1.66, 5.95, 3.68, DIAG_CHARTS / "chart_02_decomp_channel.png", "Theo Kênh: DIRECT (+5,84 tỷ) & WEBSITE (+5,40 tỷ) bù cho PARTNER (-8,93 tỷ)")
    add_chart_card(s8, 6.78, 1.66, 5.95, 3.68, DIAG_CHARTS / "chart_03_decomp_course_group.png", "Theo Nhóm khóa: LANGUAGE (+8,10 tỷ) là nhóm DUY NHẤT tăng trưởng")

    # Bottom 3 summary blocks
    blocks = [
        ("Kênh Tuyển sinh", "PARTNER lao dốc -8,93 tỷ (-21,93%), kéo giảm -385,4% biến động ròng dù chiết khấu cao nhất (10,62%). DIRECT (+14,96%) & WEBSITE (+14,40%) gánh toàn bộ tăng trưởng.", C_ROSE),
        ("Nhóm Khóa học", "LANGUAGE bứt phá +8,10 tỷ (+27,57%). Ngược lại, cả 3 nhóm OFFICE (-3,12 tỷ), DESIGN (-1,90 tỷ) và BUSINESS (-0,76 tỷ) đều sụt giảm doanh thu ở Q4.", C_SAGE),
        ("Vùng & Cơ sở (30 CS)", "Miền NAM dẫn dắt (+2,97 tỷ, nổi bật Cơ sở U014 +1,23 tỷ). Miền TRUNG giảm sâu nhất (-1,20 tỷ, Cơ sở U001 giảm -0,70 tỷ). Miền BẮC tăng nhẹ (+0,55 tỷ).", C_SLATE),
    ]
    for i, (bt, bb, bcol) in enumerate(blocks):
        bx = 0.6 + i * 4.11
        add_rect(s8, bx, 5.48, 3.91, 1.46, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
        add_rect(s8, bx, 5.48, 3.91, 0.08, bcol, rounded=False)
        add_textbox(s8, bx + 0.14, 5.60, 3.63, 0.30, bt, font_size=12, bold=True, color=C_SLATE)
        add_textbox(s8, bx + 0.14, 5.90, 3.63, 0.98, bb, font_size=10, color=C_MUTED)

    # =========================================================================
    # SLIDE 9: TASK 4 — KIỂM ĐỊNH 3 GIẢ THUYẾT THỐNG KÊ (HẰNG)
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    set_slide_bg(s9)
    add_header(s9, "08 • TASK 4 (HẰNG)", "Kiểm định 3 Giả thuyết Thống kê H1, H2, H3 (SKL_04)", "Chứng cứ định lượng khách quan — tránh ngộ nhận nguyên nhân về kênh PARTNER", 9)

    # Top: Hypothesis table
    add_styled_table(
        s9, 0.6, 1.66, 12.13, 2.38,
        ["Giả thuyết", "Phương pháp kiểm định", "Chỉ số & p-value", "Kết luận", "Ý nghĩa kinh doanh"],
        [
            [
                "H1: Giảm giá vs Tham gia",
                "Spearman Rank\n(N = 39.754)",
                "rho = +0,0068\np = 0,1731",
                "Chưa bác bỏ H0",
                "Giảm giá sâu không tự động tăng tỷ lệ tham gia học.",
            ],
            [
                "H2: Kênh vs Tham gia\n(kiểm soát category)",
                "OLS + Partial F-test\n+ Bonferroni (3 cặp)",
                "F = 0,9245\np = 0,3967 (eta2≈0)",
                "Chưa bác bỏ H0",
                "PARTNER (62,43%) ≈ DIRECT (62,78%); lệch -0,35 đpt không có ý nghĩa.",
            ],
            [
                "H3: Biến động DT Q3–Q4\n& AOV khác biệt",
                "Phân rã lệch 0 VNĐ\n+ Welch t-test",
                "t = 2,4989\np = 0,0125",
                "BÁC BỎ H0",
                "AOV Q4 tăng có ý nghĩa (+626k/GD); phân hóa cực mạnh theo kênh/khóa.",
            ],
        ],
        col_widths=[2.05, 2.10, 1.85, 1.48, 4.65],
        font_size=10,
    )

    # Bottom: Chart 04 + Takeaway box
    add_chart_card(s9, 0.6, 4.22, 6.45, 2.74, DIAG_CHARTS / "chart_04_channel_participation.png", "Biểu đồ 5: Tỷ lệ tham gia học đồng đều (62,4%–62,8%) trên cả 3 kênh × 4 nhóm khóa")

    add_rect(s9, 7.25, 4.22, 5.48, 2.74, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
    add_rect(s9, 7.25, 4.22, 0.12, 2.74, C_SAGE_DARK, rounded=False)
    add_textbox(s9, 7.54, 4.38, 5.0, 0.36, "Phát hiện Quan trọng cho Ban Giám đốc", font_size=14, bold=True, color=C_SLATE)
    add_bullets(s9, 7.54, 4.80, 5.0, 2.04, [
        ("Giải oan về tương tác:", "Rủi ro của kênh PARTNER KHÔNG nằm ở việc học viên bỏ học nhiều hơn (chênh -0,35 đpt không có ý nghĩa thống kê, p = 0,3967)."),
        ("Đúng gốc rễ vấn đề:", "Điểm yếu thật sự của PARTNER là hiệu suất thương mại suy giảm mạnh (-21,93% DT Q4), chiết khấu cao nhất (10,62%) nhưng AOV thấp nhất (11,35 triệu)."),
        ("Thận trọng khoa học:", "Không suy diễn sang chất lượng giảng dạy vì dữ liệu chưa có điểm thi đầu ra."),
    ], font_size=10.8, space_after=5)

    # =========================================================================
    # SLIDE 10: TASK 4 — 3 INSIGHTS & 2 HÀNH ĐỘNG QUẢN TRỊ (HẰNG)
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    set_slide_bg(s10)
    add_header(s10, "09 • KHUYẾN NGHỊ QUẢN TRỊ", "3 Insight Định lượng & 2 Hành động Quản trị Đề xuất", "Lộ trình hành động cụ thể cho Q1/2026 kèm đơn vị phụ trách, KPI theo dõi và phương pháp đo lường", 10)

    # Top row: 3 Insight cards
    ins_list = [
        ("INS_01 • Nghịch lý Biên LN", "DT Q4 +1,98% (+2,32 tỷ) nhưng LN gộp -8,23% (-4,36 tỷ), Biên LN mất -4,52 đpt → Cần siết giá vốn & chiết khấu song song chỉ tiêu DT.", C_ROSE),
        ("INS_02 • Phân hóa Kênh/Khóa", "DIRECT (+5,84 tỷ), WEBSITE (+5,40 tỷ) & LANGUAGE (+8,10 tỷ) gánh toàn bộ tăng trưởng; PARTNER (-8,93 tỷ) chưa đủ cơ sở mở rộng ồ ạt.", C_SAGE),
        ("INS_03 • Tham gia Đồng đều", "Attendance đồng đều ~62,5% ở cả 3 kênh (p=0,3967) và không phụ thuộc giảm giá (p=0,1731); 11.412 GD sạch chưa có log tương tác.", C_SLATE),
    ]
    for i, (it, ib, icol) in enumerate(ins_list):
        ix = 0.6 + i * 4.11
        add_rect(s10, ix, 1.66, 3.91, 1.62, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
        add_rect(s10, ix, 1.66, 3.91, 0.08, icol, rounded=False)
        add_textbox(s10, ix + 0.14, 1.80, 3.63, 0.30, it, font_size=12, bold=True, color=C_SLATE)
        add_textbox(s10, ix + 0.14, 2.12, 3.63, 1.08, ib, font_size=10.3, color=C_MUTED)

    # Bottom row: 2 Detailed Management Action cards
    # ACT_01
    add_rect(s10, 0.6, 3.48, 5.95, 3.46, C_WHITE, line_color=C_ROSE, line_pt=1.2, rounded=True)
    add_rect(s10, 0.6, 3.48, 5.95, 0.44, C_CREAM, rounded=False)
    add_textbox(s10, 0.80, 3.54, 5.55, 0.32, "ACT_01 • Tái cấu trúc PARTNER & Đẩy LANGUAGE qua DIRECT/WEBSITE", font_size=12, bold=True, color=C_SLATE)
    add_bullets(s10, 0.80, 4.02, 5.55, 2.82, [
        ("Hành động:", "Tạm hoãn mở rộng đối tác đại trà; kiểm toán đối tác & siết ngưỡng giảm giá >10%. Nhân rộng kịch bản bán LANGUAGE trên DIRECT/WEBSITE, ưu tiên hỗ trợ cơ sở giảm sâu (TRUNG: U001, U025)."),
        ("Đơn vị phụ trách:", "Phòng Tuyển sinh & Đối tác + Tài chính + GĐ Cơ sở."),
        ("KPI mục tiêu (Q1/2026):", "Đưa Gross Margin về ≥ 44%; Hoàn thành chỉ tiêu ≥ 98%."),
        ("Đo lường & Rủi ro:", "Difference-in-Differences Q1/2026 vs Q4/2025; cần bổ sung mã partner_id trong CRM."),
    ], font_size=10.5, space_after=5)

    # ACT_02
    add_rect(s10, 6.78, 3.48, 5.95, 3.46, C_WHITE, line_color=C_SAGE_DARK, line_pt=1.2, rounded=True)
    add_rect(s10, 6.78, 3.48, 5.95, 0.44, C_SAGE, rounded=False)
    add_textbox(s10, 6.98, 3.54, 5.55, 0.32, "ACT_02 • Chuẩn hóa Log Tương tác & Cảnh báo Sớm Bỏ buổi", font_size=12, bold=True, color=C_SLATE)
    add_bullets(s10, 6.98, 4.02, 5.55, 2.82, [
        ("Hành động:", "Chuẩn hóa ghi nhận ATTENDANCE cho 100% đơn COMPLETED (xóa 11.412 GD event_count = 0). Cảnh báo sớm & hỗ trợ học bù cho học viên có attendance < 50% trong 2 tuần đầu."),
        ("Đơn vị phụ trách:", "Phòng Đào tạo & Chăm sóc Học viên tại 30 cơ sở."),
        ("KPI mục tiêu (Q1/2026):", "Tăng MEAN(attendance_pct) thêm +3 đến +5 đpt; ≥ 95% GD có log events."),
        ("Đo lường & Rủi ro:", "So sánh trước/sau triển khai; cần thêm khảo sát hài lòng & điểm đánh giá đầu ra."),
    ], font_size=10.5, space_after=5)

    # =========================================================================
    # SLIDE 11: TASK 5 — KIỂM THỬ, ĐỐI CHIẾU ĐỘC LẬP & WEB DEPLOYMENT (VI)
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    set_slide_bg(s11)
    add_header(s11, "10 • TASK 5 (VI)", "Kiểm thử Toàn diện, Đối chiếu Độc lập & Triển khai Web Cloud", "Toàn bộ 9/9 test cases, 5/5 KPI độc lập, 7/7 HITL, 16/16 Website E2E đạt PASS và đã deploy thực tế trên Vercel", 11)

    add_kpi_card(s11, 0.6, 1.66, 2.30, 1.38, "TEST CASES", "9 / 9", "TC01–TC09 đạt 100% PASS", C_SAGE, C_SAGE_DARK)
    add_kpi_card(s11, 3.06, 1.66, 2.30, 1.38, "KPI ĐỘC LẬP", "5 / 5", "csv + Decimal: lệch 0 VNĐ", C_SAGE, C_SAGE_DARK)
    add_kpi_card(s11, 5.52, 1.66, 2.30, 1.38, "REPLAY 2 LẦN", "100% Khớp", "46.120 keys / 476,04 tỷ", C_CREAM)
    add_kpi_card(s11, 7.98, 1.66, 2.30, 1.38, "HITL & WEB E2E", "7/7 & 16/16", "Chặn lỗi & API ổn định", C_ROSE, C_ROSE_DARK)
    add_kpi_card(s11, 10.44, 1.66, 2.29, 1.38, "HIỆU NĂNG", "~13,2 giây", "Toàn bộ 4 Skills + DOCX", C_SLATE)

    # Left: 3 Real bugs found & fixed
    add_rect(s11, 0.6, 3.24, 6.05, 3.68, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
    add_textbox(s11, 0.82, 3.38, 5.6, 0.34, "Minh chứng Sửa lỗi Thực tế (Bug Fix Log)", font_size=14, bold=True, color=C_SLATE)
    add_styled_table(
        s11, 0.80, 3.80, 5.65, 2.90,
        ["Mã lỗi", "Vấn đề phát hiện khi test", "Giải pháp & Kết quả"],
        [
            ["BUG-01", "SKL_01 lỗi TypeError do ép kiểu None → NaN khi nối chuỗi lý do", "Lưu list Python gốc trước khi tạo DataFrame → PASS"],
            ["BUG-02", "Orchestrator thiếu schema_mapping_path khi gọi độc lập", "Bổ sung _build_skill_payload & register_default_skills → PASS"],
            ["BUG-03", "Chưa hỗ trợ nạp lại tích lũy (Replay Idempotency) & tải DOCX trên Vercel", "Thêm existing_state_clean_csv, inline DOCX & auto-rehydrate → PASS"],
        ],
        col_widths=[0.90, 2.35, 2.40],
        font_size=9.5,
    )

    # Right: Live Website Deployment
    add_rect(s11, 6.85, 3.24, 5.88, 3.68, C_WHITE, line_color=C_SAND, line_pt=1.0, rounded=True)
    add_textbox(s11, 7.07, 3.38, 5.44, 0.34, "Triển khai Website AI Agent Trực tuyến (Vercel)", font_size=14, bold=True, color=C_SLATE)
    add_bullets(s11, 7.07, 3.82, 5.44, 2.36, [
        ("Link Production:", "https://da-301-de-08-hoc-mo-fwil.vercel.app (FastAPI + GitHub CI/CD tự động deploy)."),
        ("Giao diện Pastel Minimalist:", "8 tab trực quan (Trang chủ, Tải dữ liệu, Tiến trình, Tổng quan, Phân tích, Chẩn đoán, Chất lượng, Tải báo cáo)."),
        ("Tính năng tương tác thật:", "Tải CSV & kiểm tra schema, chạy trực tiếp 4 Skills, lọc động KPI theo Quý/Kênh/Nhóm/Cơ sở."),
        ("Xuất Báo cáo Word (.docx):", "Sinh file ~705 KB chứa đầy đủ bảng đối soát, KPI, 4 biểu đồ và khuyến nghị quản trị."),
    ], font_size=10.8, space_after=6)
    add_rect(s11, 7.07, 6.26, 5.44, 0.46, C_SAGE, rounded=True)
    add_textbox(s11, 7.15, 6.30, 5.28, 0.38, "Single Source of Truth: Website & Báo cáo dùng chung 100% lõi Python", font_size=10.5, bold=True, color=C_SLATE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # =========================================================================
    # SLIDE 12: TỔNG KẾT & DEMO TRỰC TIẾP
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    set_slide_bg(s12, C_BG)
    add_rect(s12, 0, 0, 4.44, 0.08, C_ROSE, rounded=False)
    add_rect(s12, 4.44, 0, 4.45, 0.08, C_CREAM, rounded=False)
    add_rect(s12, 8.89, 0, 4.44, 0.08, C_SAGE, rounded=False)

    add_rect(s12, 0.85, 0.65, 11.63, 6.2, C_WHITE, line_color=C_SAND, line_pt=1.2, rounded=True)
    add_textbox(s12, 1.25, 0.95, 10.83, 0.65, "Tổng kết & Trình diễn Trực tiếp Hệ thống", font_size=30, bold=True, color=C_SLATE, align=PP_ALIGN.CENTER)
    add_textbox(s12, 1.5, 1.62, 10.33, 0.40, "3 Thông điệp Chốt cho Ban Giám đốc Trung tâm Đào tạo Học Mở", font_size=13.5, color=C_MUTED, align=PP_ALIGN.CENTER)

    takeaways = [
        ("01", "Kiểm soát Biên Lợi nhuận", "Doanh thu Q4 +1,98% nhưng Biên LN giảm -4,52 đpt; cần rà soát chiết khấu & cơ cấu giá vốn ngay.", C_ROSE),
        ("02", "Tái cấu trúc Kênh PARTNER", "Chưa mở rộng ồ ạt PARTNER (-8,93 tỷ Q4); tập trung nhân rộng LANGUAGE trên DIRECT & WEBSITE.", C_SAGE),
        ("03", "Vận hành Bằng AI Agent", "Quy trình 4 Skills đối soát lệch 0, kiểm thử 100% PASS, sẵn sàng demo trực tuyến & xuất DOCX tức thì.", C_SLATE),
    ]
    for i, (num, tt, tb, tcol) in enumerate(takeaways):
        tx = 1.25 + i * 3.68
        add_rect(s12, tx, 2.24, 3.48, 2.20, C_BG, line_color=C_SAND, line_pt=0.9, rounded=True)
        badge = add_rect(s12, tx + 0.18, 2.40, 0.56, 0.40, tcol, rounded=True)
        badge.adjustments[0] = 0.3
        add_textbox(s12, tx + 0.18, 2.42, 0.56, 0.36, num, font_size=12, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_textbox(s12, tx + 0.18, 2.92, 3.12, 0.36, tt, font_size=13, bold=True, color=C_SLATE)
        add_textbox(s12, tx + 0.18, 3.30, 3.12, 1.02, tb, font_size=10.5, color=C_MUTED)

    # Demo guide bar
    add_rect(s12, 1.25, 4.70, 10.83, 1.05, C_CREAM, line_color=C_ROSE, line_pt=0.9, rounded=True)
    add_textbox(s12, 1.45, 4.80, 10.43, 0.32, "KỊCH BẢN DEMO TRỰC TIẾP TRÊN WEBSITE (3 BƯỚC — 2 PHÚT)", font_size=11.5, bold=True, color=C_ROSE_DARK, align=PP_ALIGN.CENTER)
    add_textbox(
        s12, 1.45, 5.14, 10.43, 0.50,
        "1. Mở https://da-301-de-08-hoc-mo-fwil.vercel.app  →   2. Bấm \"Bắt đầu phân tích\" (chạy thật 4 Skills & 3 chốt HITL)  →   3. Lọc động KPI & tải Báo cáo Word (.docx)",
        font_size=11.5, bold=True, color=C_SLATE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )

    add_textbox(s12, 1.25, 6.02, 10.83, 0.52, "Cảm ơn Cô và các bạn đã lắng nghe!  •  Nhóm 6 — DA301 Đề 08 (Q&A)", font_size=16, bold=True, color=C_SLATE, align=PP_ALIGN.CENTER)

    prs.save(OUT_PPTX)
    return OUT_PPTX


if __name__ == "__main__":
    out = build_presentation()
    print(f"GENERATED_PPTX: {out} ({out.stat().st_size:,} bytes)")
