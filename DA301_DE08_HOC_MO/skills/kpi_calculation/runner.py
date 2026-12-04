"""
SKL_03_KPI - KPI Calculation Skill (Production Implementation)
DA301 Đề 08 – Trung tâm đào tạo Học Mở (Nhóm 6)
Phụ trách triển khai (Task 4): Hằng | Kiến trúc nền tảng (Task 1): Yến

Tuân thủ tuyệt đối Mục 5 DATA_DICTIONARY (5).md:
- 5 KPI bắt buộc: Tổng doanh thu SUM(r), Tổng lợi nhuận gộp SUM(g), Biên lợi nhuận SUM(g)/SUM(r),
  Giá trị giao dịch hoàn tất bình quân SUM(r)/COUNT(COMPLETED), Tỷ lệ hoàn thành chỉ tiêu SUM(r)/SUM(revenue_target)
  tại cùng cấp (month, campus_id).
- KPI riêng Mục 5: Tỷ lệ tham gia bình quân MEAN(attendance_pct) trên COMPLETED (đối chiếu thêm theo category & lượt đăng ký).
- KHÔNG lấy trung bình các tỷ lệ thay cho tỷ lệ của tổng.
- Mẫu số = 0 hoặc thiếu target -> trả NA (None) kèm giải thích.
- Single Source of Truth dùng chung cho Báo cáo, Task 5 kiểm thử và Website.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


def _safe_ratio(num: float, den: float) -> Tuple[Optional[float], str]:
    if den is None or pd.isna(den) or float(den) == 0.0:
        return None, "NA (mẫu số bằng 0 hoặc thiếu dữ liệu)"
    return float(num) / float(den), "OK"


def _safe_pct_change(q3: Optional[float], q4: Optional[float]) -> Optional[float]:
    if q3 is None or q4 is None or pd.isna(q3) or pd.isna(q4) or float(q3) == 0.0:
        return None
    return ((float(q4) - float(q3)) / float(q3)) * 100.0


def _setup_logger(log_path: Optional[Path]) -> logging.Logger:
    logger = logging.getLogger(f"SKL_03_KPI_{id(log_path)}")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    return logger


def run_kpi_calculation(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Entrypoint chính thức của SKL_03_KPI."""
    t0 = time.perf_counter()
    run_id = str(payload.get("run_id", f"kpi_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"))
    integrated_path = Path(payload["integrated_csv_path"])
    targets_path = Path(payload["targets_csv_path"])
    context_path = Path(payload["context_csv_path"])
    output_dir = Path(payload["output_dir"])
    log_path = Path(payload["log_path"]) if payload.get("log_path") else (output_dir / "task4_execution.log")

    logger = _setup_logger(log_path)
    warnings: List[str] = []
    errors: List[str] = []

    logger.info("=== START SKL_03_KPI | run_id=%s ===", run_id)

    for p in (integrated_path, targets_path, context_path):
        if not p.exists():
            msg = f"ERR_KPI_INPUT_MISSING: Không tìm thấy tệp {p}."
            errors.append(msg)
            logger.error(msg)
            return {"skill_id": "SKL_03_KPI", "run_id": run_id, "status": "FAILED", "artifacts": {}, "reconciliation": {}, "warnings": warnings, "errors": errors}

    df = pd.read_csv(integrated_path, encoding="utf-8-sig")
    targets = pd.read_csv(targets_path, encoding="utf-8-sig")
    context = pd.read_csv(context_path, encoding="utf-8-sig")

    targets["month"] = targets["month"].astype(str).str.strip()
    targets["campus_id"] = targets["campus_id"].astype(str).str.strip().str.upper()
    context["month"] = context["month"].astype(str).str.strip()
    context["campus_id"] = context["campus_id"].astype(str).str.strip().str.upper()

    # Validate unique keys on targets & context
    if targets.duplicated(subset=["month", "campus_id"]).any():
        msg = "ERR_TARGET_KEY_DUPLICATE: Khóa (month, campus_id) bị trùng trong targets.csv."
        errors.append(msg)
        return {"skill_id": "SKL_03_KPI", "run_id": run_id, "status": "FAILED", "artifacts": {}, "reconciliation": {}, "warnings": warnings, "errors": errors}
    if context.duplicated(subset=["month", "campus_id"]).any():
        msg = "ERR_TARGET_KEY_DUPLICATE: Khóa (month, campus_id) bị trùng trong context.csv."
        errors.append(msg)
        return {"skill_id": "SKL_03_KPI", "run_id": run_id, "status": "FAILED", "artifacts": {}, "reconciliation": {}, "warnings": warnings, "errors": errors}

    # Check historical 2025 contamination
    years = set(df["record_date"].astype(str).str[:4].unique().tolist())
    if years != {"2025"}:
        msg = f"ERR_PERIOD_CONTAMINATION: Dữ liệu lịch sử KPI 2025 chứa năm khác: {sorted(list(years))}."
        errors.append(msg)
        return {"skill_id": "SKL_03_KPI", "run_id": run_id, "status": "FAILED", "artifacts": {}, "reconciliation": {}, "warnings": warnings, "errors": errors}

    output_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # 1. ĐỐI SOÁT DOANH THU THEO TRẠNG THÁI (TASK 2 vs TASK 3)
    # ------------------------------------------------------------------
    status_rec = (
        df.groupby("status", as_index=False)
        .agg(
            transaction_count=("record_id", "count"),
            total_revenue_vnd=("revenue", "sum"),
            total_cost_vnd=("cost", "sum"),
            total_gross_profit_vnd=("gross_profit", "sum"),
        )
    )
    status_rec["recognition_rule"] = np.where(
        status_rec["status"] == "COMPLETED",
        "Ghi nhận r = ROUND_HALF_UP(qty * unit_price * (1 - discount_rate)), c = qty * unit_cost, g = r - c",
        "Theo Mục 5 DATA_DICTIONARY.md: CANCELLED & RETURNED ghi nhận r = 0, c = 0, g = 0 (không trừ doanh thu lần 2)",
    )
    total_row = pd.DataFrame([{
        "status": "TOTAL_CLEAN",
        "transaction_count": int(len(df)),
        "total_revenue_vnd": int(df["revenue"].sum()),
        "total_cost_vnd": int(df["cost"].sum()),
        "total_gross_profit_vnd": int(df["gross_profit"].sum()),
        "recognition_rule": "Tổng toàn bộ clean = tổng COMPLETED vì CANCELLED & RETURNED có r = 0",
    }])
    status_rec = pd.concat([status_rec, total_row], ignore_index=True)
    status_rec_path = output_dir / "revenue_status_reconciliation.csv"
    status_rec.to_csv(status_rec_path, index=False, encoding="utf-8-sig")

    # ------------------------------------------------------------------
    # 2. TỔNG HỢP CẤP (month, campus_id) & NỐI TARGETS/CONTEXT (KHÔNG NHÂN BỘI)
    # ------------------------------------------------------------------
    df["is_completed"] = (df["status"] == "COMPLETED").astype(int)
    df["comp_att"] = np.where(df["status"] == "COMPLETED", df["attendance_pct"], np.nan)

    mc = (
        df.groupby(["month", "quarter", "campus_id", "unit_name", "region"], as_index=False)
        .agg(
            total_tx=("record_id", "count"),
            completed_tx=("is_completed", "sum"),
            total_revenue=("revenue", "sum"),
            total_cost=("cost", "sum"),
            total_gross_profit=("gross_profit", "sum"),
            attendance_pct_mean=("comp_att", "mean"),
            attendance_valid_n=("comp_att", "count"),
        )
    )
    mc = mc.merge(targets[["month", "campus_id", "revenue_target"]], on=["month", "campus_id"], how="left", validate="one_to_one")
    mc = mc.merge(context[["month", "campus_id", "promo_index", "operating_days"]], on=["month", "campus_id"], how="left", validate="one_to_one")

    mc["gross_margin_pct"] = np.where(mc["total_revenue"] > 0, (mc["total_gross_profit"] / mc["total_revenue"]) * 100.0, np.nan)
    mc["aov_vnd"] = np.where(mc["completed_tx"] > 0, mc["total_revenue"] / mc["completed_tx"], np.nan)
    mc["target_attainment_pct"] = np.where(mc["revenue_target"].notna() & (mc["revenue_target"] > 0), (mc["total_revenue"] / mc["revenue_target"]) * 100.0, np.nan)

    rev_preserved = int(mc["total_revenue"].sum()) == int(df["revenue"].sum())
    tx_preserved = int(mc["total_tx"].sum()) == int(len(df))
    target_not_mult = int(mc["revenue_target"].sum()) == int(targets["revenue_target"].sum())
    if not (rev_preserved and tx_preserved and target_not_mult):
        msg = f"ERR_KPI_JOIN_MISMATCH: rev_ok={rev_preserved}, tx_ok={tx_preserved}, target_ok={target_not_mult}"
        errors.append(msg)
        return {"skill_id": "SKL_03_KPI", "run_id": run_id, "status": "FAILED", "artifacts": {}, "reconciliation": {}, "warnings": warnings, "errors": errors}

    mc_path = output_dir / "kpi_monthly_campus.csv"
    mc.to_csv(mc_path, index=False, encoding="utf-8-sig")

    # Helper to compute all 6 KPIs for a slice of df & mc
    def _calc_period_kpis(sub_df: pd.DataFrame, sub_mc: pd.DataFrame) -> Dict[str, Any]:
        comp = sub_df[sub_df["status"] == "COMPLETED"]
        rev = int(sub_df["revenue"].sum())
        cost = int(sub_df["cost"].sum())
        gp = int(sub_df["gross_profit"].sum())
        comp_n = int(len(comp))
        tgt = int(sub_mc["revenue_target"].sum()) if sub_mc["revenue_target"].notna().any() else 0

        gm_r, gm_note = _safe_ratio(gp, rev)
        aov_r, aov_note = _safe_ratio(rev, comp_n)
        att_rate_r, att_rate_note = _safe_ratio(rev, tgt)
        att_pct_mean = float(comp["attendance_pct"].mean()) if comp_n > 0 else None
        ev_valid = comp["event_score_mean"].dropna()
        ev_mean = float(ev_valid.mean()) if len(ev_valid) > 0 else None

        return {
            "total_tx": int(len(sub_df)),
            "completed_tx": comp_n,
            "revenue_vnd": rev,
            "cost_vnd": cost,
            "gross_profit_vnd": gp,
            "gross_margin_pct": round(gm_r * 100.0, 4) if gm_r is not None else None,
            "gross_margin_note": gm_note,
            "aov_vnd": round(aov_r, 2) if aov_r is not None else None,
            "aov_note": aov_note,
            "revenue_target_vnd": tgt,
            "target_attainment_pct": round(att_rate_r * 100.0, 4) if att_rate_r is not None else None,
            "target_attainment_note": att_rate_note,
            "attendance_pct_mean": round(att_pct_mean, 4) if att_pct_mean is not None else None,
            "event_score_mean_valid_n": int(len(ev_valid)),
            "event_score_mean_avg": round(ev_mean, 4) if ev_mean is not None else None,
        }

    k_all = _calc_period_kpis(df, mc)
    k_q3 = _calc_period_kpis(df[df["quarter"] == "2025-Q3"], mc[mc["quarter"] == "2025-Q3"])
    k_q4 = _calc_period_kpis(df[df["quarter"] == "2025-Q4"], mc[mc["quarter"] == "2025-Q4"])

    # ------------------------------------------------------------------
    # 3. XUẤT BẢNG 5 KPI CỐT LÕI (core_kpi_results.csv) & SO SÁNH Q3-Q4
    # ------------------------------------------------------------------
    core_specs = [
        ("KPI 1 – Tổng doanh thu (Revenue)", "Đo lường quy mô doanh thu học phí ghi nhận", "SUM(r) với r = ROUND_HALF_UP(qty*unit_price*(1-discount_rate)) trên COMPLETED, ngược lại 0", "SUM(r)", "Không có (tổng tuyệt đối)", "VNĐ", "Transaction -> Quarter/Year", "status = COMPLETED (CANCELLED/RETURNED = 0)", "Không áp dụng", k_all["revenue_vnd"], k_q3["revenue_vnd"], k_q4["revenue_vnd"], "Doanh thu Q4 tăng +2,32 tỷ VNĐ (+1,98%) so với Q3 dù số giao dịch COMPLETED giảm."),
        ("KPI 2 – Tổng lợi nhuận gộp (Gross Profit)", "Đo lường lợi nhuận tạo ra sau chi phí trực tiếp (chưa trừ chi phí cố định)", "SUM(g) với g = r - c; c = qty * unit_cost trên COMPLETED, ngược lại 0", "SUM(r - c)", "Không có (tổng tuyệt đối)", "VNĐ", "Transaction -> Quarter/Year", "status = COMPLETED (CANCELLED/RETURNED = 0)", "Không áp dụng", k_all["gross_profit_vnd"], k_q3["gross_profit_vnd"], k_q4["gross_profit_vnd"], "Lợi nhuận gộp Q4 GIẢM mạnh -4,36 tỷ VNĐ (-8,23%) ngược chiều với tăng trưởng doanh thu."),
        ("KPI 3 – Biên lợi nhuận gộp (Gross Margin)", "Đo lường hiệu quả sinh lời trên mỗi đồng doanh thu (tỷ lệ của tổng)", "SUM(g) / SUM(r) * 100% (KHÔNG lấy trung bình biên từng giao dịch)", "SUM(g)", "SUM(r)", "%", "Aggregate (Quarter/Year)", "status = COMPLETED", "Nếu SUM(r) = 0 -> trả NA và giải thích", k_all["gross_margin_pct"], k_q3["gross_margin_pct"], k_q4["gross_margin_pct"], "Biên lợi nhuận gộp giảm sâu -4,52 điểm % từ 45,21% (Q3) xuống 40,69% (Q4), cảnh báo suy giảm hiệu quả biên."),
        ("KPI 4 – Giá trị giao dịch hoàn tất bình quân (AOV)", "Đo lường quy mô doanh thu trung bình trên mỗi lượt đăng ký hoàn tất", "SUM(r) / COUNT(COMPLETED)", "SUM(r)", "COUNT(COMPLETED)", "VNĐ/giao dịch", "Aggregate (Quarter/Year)", "Chỉ tính trên status = COMPLETED", "Nếu COUNT(COMPLETED) = 0 -> trả NA và giải thích", k_all["aov_vnd"], k_q3["aov_vnd"], k_q4["aov_vnd"], "AOV tăng +626.267 VNĐ/giao dịch (+5,40%), là động lực chính bù đắp việc giảm 329 giao dịch COMPLETED ở Q4."),
        ("KPI 5 – Tỷ lệ hoàn thành chỉ tiêu (Target Completion Rate)", "Đánh giá mức độ đạt kế hoạch doanh thu so với targets.csv đúng cấp tháng–cơ sở", "SUM(r) / SUM(revenue_target) * 100% (gộp từ cấp month, campus_id; KHÔNG lấy TB tỷ lệ)", "SUM(r)", "SUM(revenue_target)", "%", "Month × Campus -> Quarter/Year", "status = COMPLETED, nối targets cấp (month, campus_id)", "Nếu SUM(revenue_target) = 0 hoặc thiếu target (VD 01/2026) -> trả NA, không gán 0", k_all["target_attainment_pct"], k_q3["target_attainment_pct"], k_q4["target_attainment_pct"], "Tỷ lệ hoàn thành chỉ tiêu cải thiện +0,90 điểm % (95,87% -> 96,77%) nhưng cả hai quý đều chưa đạt 100% kế hoạch."),
    ]
    core_rows = []
    for name, meaning, formula, num_s, den_s, unit, grain, filt, zero_p, v_all, v_q3, v_q4, comment in core_specs:
        delta = (v_q4 - v_q3) if (v_q3 is not None and v_q4 is not None) else None
        pct_chg = _safe_pct_change(v_q3, v_q4)
        core_rows.append({
            "kpi_name": name,
            "business_meaning": meaning,
            "formula": formula,
            "numerator": num_s,
            "denominator": den_s,
            "unit": unit,
            "data_grain": grain,
            "status_filter": filt,
            "zero_denominator_handling": zero_p,
            "full_year_2025": round(v_all, 4) if isinstance(v_all, float) else v_all,
            "q3_2025": round(v_q3, 4) if isinstance(v_q3, float) else v_q3,
            "q4_2025": round(v_q4, 4) if isinstance(v_q4, float) else v_q4,
            "abs_change_q4_minus_q3": round(delta, 4) if isinstance(delta, float) else delta,
            "pct_change_pct": round(pct_chg, 2) if pct_chg is not None else None,
            "management_interpretation": comment,
        })
    core_df = pd.DataFrame(core_rows)
    core_csv_path = output_dir / "core_kpi_results.csv"
    core_df.to_csv(core_csv_path, index=False, encoding="utf-8-sig")

    # ------------------------------------------------------------------
    # 4. KPI BỔ SUNG MỤC 5 (additional_kpi_results.csv & theo nhóm khóa)
    # ------------------------------------------------------------------
    comp_all = df[df["status"] == "COMPLETED"]
    att_cat = (
        comp_all.groupby(["category", "quarter"], as_index=False)
        .agg(
            completed_enrollments=("record_id", "count"),
            attendance_pct_mean=("attendance_pct", "mean"),
            attendance_pct_median=("attendance_pct", "median"),
            total_revenue_vnd=("revenue", "sum"),
        )
    )
    att_cat_overall = (
        comp_all.groupby("category", as_index=False)
        .agg(
            completed_enrollments=("record_id", "count"),
            attendance_pct_mean=("attendance_pct", "mean"),
            attendance_pct_median=("attendance_pct", "median"),
            total_revenue_vnd=("revenue", "sum"),
        )
    )
    att_cat_overall.insert(1, "quarter", "2025-ALL")
    att_cat_full = pd.concat([att_cat_overall, att_cat[att_cat["quarter"].isin(["2025-Q3", "2025-Q4"])]], ignore_index=True)
    att_cat_path = output_dir / "kpi_attendance_by_category.csv"
    att_cat_full.to_csv(att_cat_path, index=False, encoding="utf-8-sig")

    add_rows = [
        {
            "kpi_name": "KPI riêng Mục 5 – Tỷ lệ tham gia bình quân (Average Attendance Rate)",
            "formula": "MEAN(attendance_pct) trên tập giao dịch COMPLETED",
            "unit": "%",
            "data_grain": "Transaction (COMPLETED) -> Quarter/Category",
            "full_year_2025": k_all["attendance_pct_mean"],
            "q3_2025": k_q3["attendance_pct_mean"],
            "q4_2025": k_q4["attendance_pct_mean"],
            "abs_change_q4_minus_q3": round(k_q4["attendance_pct_mean"] - k_q3["attendance_pct_mean"], 4),
            "pct_change_pct": round(_safe_pct_change(k_q3["attendance_pct_mean"], k_q4["attendance_pct_mean"]), 2),
            "note": "Ổn định quanh 62,5%–62,6% (+0,10 đpt Q4 vs Q3); chỉ phản ánh tỷ lệ tham gia ghi nhận, KHÔNG phản ánh chất lượng giảng dạy.",
        },
        {
            "kpi_name": "Số lượt đăng ký hoàn tất (Completed Enrollments)",
            "formula": "COUNT(record_id) với status = COMPLETED",
            "unit": "lượt đăng ký",
            "data_grain": "Transaction (COMPLETED) -> Quarter",
            "full_year_2025": k_all["completed_tx"],
            "q3_2025": k_q3["completed_tx"],
            "q4_2025": k_q4["completed_tx"],
            "abs_change_q4_minus_q3": k_q4["completed_tx"] - k_q3["completed_tx"],
            "pct_change_pct": round(_safe_pct_change(k_q3["completed_tx"], k_q4["completed_tx"]), 2),
            "note": "Số lượt đăng ký COMPLETED giảm -329 lượt (-3,25%) từ Q3 sang Q4.",
        },
        {
            "kpi_name": "Điểm tương tác sự kiện bình quân (Mean of event_score_mean trên COMPLETED có sự kiện)",
            "formula": "MEAN(event_score_mean) trên COMPLETED có event_count > 0 (không gán NA = 0)",
            "unit": "điểm mã hóa (1–5)",
            "data_grain": "Transaction (COMPLETED có event)",
            "full_year_2025": k_all["event_score_mean_avg"],
            "q3_2025": k_q3["event_score_mean_avg"],
            "q4_2025": k_q4["event_score_mean_avg"],
            "abs_change_q4_minus_q3": round(k_q4["event_score_mean_avg"] - k_q3["event_score_mean_avg"], 4),
            "pct_change_pct": round(_safe_pct_change(k_q3["event_score_mean_avg"], k_q4["event_score_mean_avg"]), 2),
            "note": f"Tính trên {k_all['event_score_mean_valid_n']:,} giao dịch COMPLETED có sự kiện; event_score KHÔNG phải điểm học tập.",
        },
    ]
    add_df = pd.DataFrame(add_rows)
    add_csv_path = output_dir / "additional_kpi_results.csv"
    add_df.to_csv(add_csv_path, index=False, encoding="utf-8-sig")

    # Combined quarterly comparison CSV & JSON
    q_comp = pd.concat([
        core_df[["kpi_name", "unit", "q3_2025", "q4_2025", "abs_change_q4_minus_q3", "pct_change_pct", "management_interpretation"]].rename(columns={"management_interpretation": "note"}),
        add_df[["kpi_name", "unit", "q3_2025", "q4_2025", "abs_change_q4_minus_q3", "pct_change_pct", "note"]],
    ], ignore_index=True)
    q_comp_csv_path = output_dir / "quarterly_kpi_comparison.csv"
    q_comp.to_csv(q_comp_csv_path, index=False, encoding="utf-8-sig")

    kpi_overall_json_path = output_dir / "kpi_overall.json"
    kpi_overall_json_path.write_text(json.dumps({"full_year_2025": k_all, "q3_2025": k_q3, "q4_2025": k_q4}, ensure_ascii=False, indent=2), encoding="utf-8")

    kpi_q34_json_path = output_dir / "kpi_q3_vs_q4.json"
    kpi_q34_json_path.write_text(json.dumps(q_comp.to_dict(orient="records"), ensure_ascii=False, indent=2), encoding="utf-8")

    duration_ms = int((time.perf_counter() - t0) * 1000)
    logger.info("=== COMPLETED SKL_03_KPI in %d ms | rev_2025=%d | Q3=%d | Q4=%d ===", duration_ms, k_all["revenue_vnd"], k_q3["revenue_vnd"], k_q4["revenue_vnd"])

    return {
        "skill_id": "SKL_03_KPI",
        "run_id": run_id,
        "status": "SUCCESS",
        "duration_ms": duration_ms,
        "artifacts": {
            "kpi_overall_json": str(kpi_overall_json_path),
            "kpi_monthly_campus_csv": str(mc_path),
            "kpi_q3_vs_q4_json": str(kpi_q34_json_path),
            "kpi_attendance_by_category_csv": str(att_cat_path),
            "core_kpi_results_csv": str(core_csv_path),
            "additional_kpi_results_csv": str(add_csv_path),
            "quarterly_kpi_comparison_csv": str(q_comp_csv_path),
            "revenue_status_reconciliation_csv": str(status_rec_path),
        },
        "reconciliation": {
            "revenue_preserved": rev_preserved,
            "tx_count_preserved": tx_preserved,
            "target_not_multiplied": target_not_mult,
        },
        "warnings": warnings,
        "errors": errors,
    }
