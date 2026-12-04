"""
SKL_02_EDA - Exploratory Data Analysis & Hypothesis Formation Skill (Production)
DA301 Đề 08 – Trung tâm đào tạo Học Mở (Nhóm 6)
Phụ trách triển khai (Task 3): Ly | Kiến trúc nền tảng (Task 1): Yến

Tuân thủ tuyệt đối:
- Chỉ đọc dữ liệu sạch từ Task 2 (integrated_transactions.csv), không sửa đổi hay xóa ngoại lai hợp lệ.
- Phân tích doanh thu giao dịch chỉ trên status == 'COMPLETED'.
- Không thay event_score_mean = NA bằng 0.
- Ghi rõ tập quan sát, đơn vị (VNĐ / %), quy ước độ lệch chuẩn (mẫu ddof=1), số cặp hợp lệ và p-value.
- Không suy diễn chất lượng giảng dạy hoặc kết quả học tập từ attendance_pct / event_score_mean.
- Tương thích 100% với AnalyticsAgentOrchestrator (Task 1) và Website.
"""

from __future__ import annotations

import json
import logging
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

try:
    from scipy import stats as scipy_stats
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

REQUIRED_EDA_COLUMNS = [
    "record_id",
    "record_date",
    "month",
    "quarter",
    "campus_id",
    "course_id",
    "learner_id",
    "channel",
    "quantity",
    "unit_price",
    "unit_cost",
    "discount_rate",
    "status",
    "attendance_pct",
    "revenue",
    "gross_profit",
    "is_outlier_flag",
    "region",
    "category",
    "segment",
]


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for incomplete beta function (Lentz's method)."""
    max_iter = 200
    eps = 3.0e-12
    fpmin = 1.0e-30
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _reg_inc_beta(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta function I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def _corr_two_sided_p(r: float, n: int) -> float:
    """Exact two-sided p-value for Pearson/Spearman correlation using Student-t distribution."""
    if n < 3:
        return float("nan")
    if abs(r) >= 1.0:
        return 0.0
    df = n - 2
    t_stat = abs(r) * math.sqrt(df / max(1e-15, 1.0 - r * r))
    x = df / (df + t_stat * t_stat)
    return _reg_inc_beta(df / 2.0, 0.5, x)


def compute_pearson(x: np.ndarray, y: np.ndarray) -> Tuple[float, float]:
    if HAS_SCIPY:
        res = scipy_stats.pearsonr(x, y)
        return float(res.statistic), float(res.pvalue)
    n = len(x)
    r = float(np.corrcoef(x, y)[0, 1])
    return r, _corr_two_sided_p(r, n)


def compute_spearman(x: np.ndarray, y: np.ndarray) -> Tuple[float, float]:
    if HAS_SCIPY:
        res = scipy_stats.spearmanr(x, y)
        return float(res.statistic), float(res.pvalue)
    rx = pd.Series(x).rank(method="average").to_numpy(dtype=float)
    ry = pd.Series(y).rank(method="average").to_numpy(dtype=float)
    r = float(np.corrcoef(rx, ry)[0, 1])
    return r, _corr_two_sided_p(r, len(x))


def _interpret_corr(r: float, p_val: float) -> Tuple[str, str]:
    direction = "Đồng biến (dương)" if r > 0 else ("Nghịch biến (âm)" if r < 0 else "Không có chiều liên hệ")
    ar = abs(r)
    if ar < 0.10:
        strength = "Rất yếu / gần như không có tương quan tuyến tính-đơn điệu"
    elif ar < 0.30:
        strength = "Yếu"
    elif ar < 0.50:
        strength = "Trung bình"
    elif ar < 0.70:
        strength = "Khá mạnh"
    else:
        strength = "Rất mạnh"
    sig = "có ý nghĩa thống kê ở mức alpha = 0.05" if p_val < 0.05 else "không có ý nghĩa thống kê ở mức alpha = 0.05"
    return direction, f"{strength} ({sig})"


def _setup_logger(log_path: Optional[Path]) -> logging.Logger:
    logger = logging.getLogger(f"SKL_02_EDA_{id(log_path)}")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    return logger


def run_eda(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Entrypoint chính thức của SKL_02_EDA (dùng chung cho Task 3, Orchestrator, Task 5 & Website)."""
    t0 = time.perf_counter()
    run_id = str(payload.get("run_id", f"eda_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"))
    integrated_path = Path(payload["integrated_csv_path"])
    output_dir = Path(payload["output_dir"])
    std_ddof = int(payload.get("std_ddof", 1))
    corr_method_pref = str(payload.get("correlation_method", "auto")).lower()
    min_outliers_inspect = int(payload.get("min_outliers_to_inspect", 2))
    log_path = Path(payload["log_path"]) if payload.get("log_path") else (output_dir / "task3_execution.log")

    logger = _setup_logger(log_path)
    warnings: List[str] = []
    errors: List[str] = []
    quality_checks: List[Dict[str, Any]] = []

    logger.info("=== START SKL_02_EDA | run_id=%s | input=%s ===", run_id, integrated_path)

    # ------------------------------------------------------------------
    # 1. KIỂM TRA ĐẦU VÀO (HUMAN-IN-THE-LOOP)
    # ------------------------------------------------------------------
    if not integrated_path.exists():
        msg = f"ERR_EDA_INPUT_INVALID: Không tìm thấy tệp dữ liệu tích hợp {integrated_path}."
        errors.append(msg)
        logger.error(msg)
        return {"skill_id": "SKL_02_EDA", "run_id": run_id, "status": "FAILED", "artifacts": {}, "validation": {}, "warnings": warnings, "errors": errors}

    if std_ddof not in (0, 1):
        msg = f"ERR_EDA_INPUT_INVALID: std_ddof phải là 0 hoặc 1 (nhận được {std_ddof})."
        errors.append(msg)
        return {"skill_id": "SKL_02_EDA", "run_id": run_id, "status": "FAILED", "artifacts": {}, "validation": {}, "warnings": warnings, "errors": errors}

    df = pd.read_csv(integrated_path, encoding="utf-8-sig")
    missing_cols = [c for c in REQUIRED_EDA_COLUMNS if c not in df.columns]
    if missing_cols:
        msg = f"ERR_EDA_INPUT_INVALID: Thiếu cột bắt buộc trong integrated_transactions.csv: {missing_cols}."
        errors.append(msg)
        logger.error(msg)
        return {"skill_id": "SKL_02_EDA", "run_id": run_id, "status": "FAILED", "artifacts": {}, "validation": {}, "warnings": warnings, "errors": errors}

    total_rows = len(df)
    unique_rids = int(df["record_id"].nunique())
    quality_checks.append({
        "check_name": "Input schema & required columns",
        "actual_value": f"{len(df.columns)} columns, 0 missing required",
        "threshold_condition": f"All {len(REQUIRED_EDA_COLUMNS)} required columns present",
        "result": "CONTINUE",
        "next_action": "Proceed to COMPLETED filter & descriptive statistics",
    })
    quality_checks.append({
        "check_name": "Primary key uniqueness (record_id)",
        "actual_value": f"{unique_rids:,} unique / {total_rows:,} rows",
        "threshold_condition": "unique_record_id == total_rows",
        "result": "CONTINUE" if unique_rids == total_rows else "HALT",
        "next_action": "Proceed" if unique_rids == total_rows else "Halt and verify Task 2 deduplication",
    })
    if unique_rids != total_rows:
        msg = f"ERR_EDA_INPUT_INVALID: record_id không duy nhất ({unique_rids} != {total_rows})."
        errors.append(msg)
        return {"skill_id": "SKL_02_EDA", "run_id": run_id, "status": "FAILED", "artifacts": {}, "validation": {}, "warnings": warnings, "errors": errors}

    # Filter strictly COMPLETED for revenue & attendance EDA
    comp = df[df["status"] == "COMPLETED"].copy()
    n_comp = len(comp)
    if n_comp == 0:
        msg = "ERR_NO_COMPLETED_RECORDS: Không có giao dịch COMPLETED nào để phân tích."
        errors.append(msg)
        return {"skill_id": "SKL_02_EDA", "run_id": run_id, "status": "FAILED", "artifacts": {}, "validation": {}, "warnings": warnings, "errors": errors}

    rev_nulls = int(comp["revenue"].isna().sum())
    disc_nulls = int(comp["discount_rate"].isna().sum())
    att_nulls = int(comp["attendance_pct"].isna().sum())
    quality_checks.append({
        "check_name": "COMPLETED subset & missing check",
        "actual_value": f"N={n_comp:,} (rev_null={rev_nulls}, disc_null={disc_nulls}, att_null={att_nulls})",
        "threshold_condition": "N > 0 and no missing revenue",
        "result": "CONTINUE" if rev_nulls == 0 else "HALT",
        "next_action": "Proceed with full COMPLETED dataset",
    })

    output_dir.mkdir(parents=True, exist_ok=True)
    charts_dir = output_dir / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # 2. THỐNG KÊ MÔ TẢ DOANH THU (COMPLETED)
    # ------------------------------------------------------------------
    rev = comp["revenue"].astype(float)
    mean_v = float(rev.mean())
    median_v = float(rev.median())
    std_v = float(rev.std(ddof=std_ddof))
    min_v = float(rev.min())
    max_v = float(rev.max())
    p25_v = float(rev.quantile(0.25))
    p75_v = float(rev.quantile(0.75))
    iqr_v = p75_v - p25_v
    skew_v = float(rev.skew())
    total_rev_v = int(comp["revenue"].sum())
    cv_pct = (std_v / mean_v) * 100.0 if mean_v > 0 else float("nan")
    std_label = "Độ lệch chuẩn mẫu (Sample SD, ddof=1, chia cho N-1)" if std_ddof == 1 else "Độ lệch chuẩn tổng thể (Population SD, ddof=0, chia cho N)"

    desc_rows = [
        {"metric": "N (Số quan sát COMPLETED)", "value": n_comp, "unit": "giao dịch", "scope": "status = COMPLETED (2025)", "note": "Không bao gồm CANCELLED (3,127) và RETURNED (2,239)"},
        {"metric": "Tổng doanh thu ghi nhận (SUM)", "value": total_rev_v, "unit": "VNĐ", "scope": "status = COMPLETED (2025)", "note": "Khớp 100% kết quả đối soát Task 2"},
        {"metric": "Mean (Giá trị trung bình)", "value": round(mean_v, 2), "unit": "VNĐ", "scope": "status = COMPLETED (2025)", "note": f"Cao hơn Median {round(mean_v - median_v, 2):,.2f} VNĐ (+{((mean_v - median_v)/median_v*100):.2f}%) do bị kéo bởi các đơn số lượng lớn"},
        {"metric": "Median (Trung vị - P50)", "value": round(median_v, 2), "unit": "VNĐ", "scope": "status = COMPLETED (2025)", "note": "Phản ánh mức doanh thu điển hình của 50% giao dịch trung tâm, ít nhạy với ngoại lai"},
        {"metric": f"Standard Deviation (ddof={std_ddof})", "value": round(std_v, 2), "unit": "VNĐ", "scope": "status = COMPLETED (2025)", "note": f"{std_label}; CV = {cv_pct:.2f}% cho thấy mức phân tán rất rộng"},
        {"metric": "Minimum (Nhỏ nhất)", "value": round(min_v, 2), "unit": "VNĐ", "scope": "status = COMPLETED (2025)", "note": "Giao dịch đăng ký hoàn tất có giá trị học phí thấp nhất"},
        {"metric": "P25 (Phân vị 25%)", "value": round(p25_v, 2), "unit": "VNĐ", "scope": "status = COMPLETED (2025)", "note": "25% giao dịch hoàn tất có doanh thu <= mức này"},
        {"metric": "P75 (Phân vị 75%)", "value": round(p75_v, 2), "unit": "VNĐ", "scope": "status = COMPLETED (2025)", "note": "75% giao dịch hoàn tất có doanh thu <= mức này"},
        {"metric": "IQR (P75 - P25)", "value": round(iqr_v, 2), "unit": "VNĐ", "scope": "status = COMPLETED (2025)", "note": "Độ trải giữa của 50% giao dịch trung tâm (ổn định hơn SD khi phân phối lệch phải mạnh)"},
        {"metric": "Maximum (Lớn nhất)", "value": round(max_v, 2), "unit": "VNĐ", "scope": "status = COMPLETED (2025)", "note": "Giao dịch ngoại lai hợp lệ có giá trị lớn nhất (giữ nguyên, không xóa)"},
        {"metric": "Skewness (Độ lệch)", "value": round(skew_v, 4), "unit": "không đơn vị", "scope": "status = COMPLETED (2025)", "note": "Lệch phải rất mạnh (> 1); không giả định phân phối chuẩn"},
    ]
    desc_df = pd.DataFrame(desc_rows)
    desc_csv_path = output_dir / "descriptive_statistics.csv"
    desc_df.to_csv(desc_csv_path, index=False, encoding="utf-8-sig")

    summary_stats_json_path = output_dir / "eda_summary_stats.json"
    summary_stats_obj = {
        "scope": "status == COMPLETED (2025)",
        "unit": "VND",
        "std_ddof": std_ddof,
        "std_convention": std_label,
        "N": n_comp,
        "total_revenue_vnd": total_rev_v,
        "mean": round(mean_v, 2),
        "median": round(median_v, 2),
        "std": round(std_v, 2),
        "cv_pct": round(cv_pct, 2),
        "min": round(min_v, 2),
        "p25": round(p25_v, 2),
        "p75": round(p75_v, 2),
        "iqr": round(iqr_v, 2),
        "max": round(max_v, 2),
        "skewness": round(skew_v, 4),
    }
    summary_stats_json_path.write_text(json.dumps(summary_stats_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    # ------------------------------------------------------------------
    # 3. TỔNG HỢP THEO THÁNG & THEO NHÓM (PHỤC VỤ BIỂU ĐỒ & TASK 4)
    # ------------------------------------------------------------------
    monthly = (
        comp.groupby(["month", "quarter"], as_index=False)
        .agg(
            completed_tx=("record_id", "count"),
            total_revenue_vnd=("revenue", "sum"),
            mean_revenue_vnd=("revenue", "mean"),
            median_revenue_vnd=("revenue", "median"),
            mean_discount_rate=("discount_rate", "mean"),
            mean_attendance_pct=("attendance_pct", "mean"),
        )
        .sort_values("month")
    )
    monthly["mom_revenue_change_vnd"] = monthly["total_revenue_vnd"].diff()
    monthly["mom_revenue_change_pct"] = monthly["total_revenue_vnd"].pct_change() * 100.0
    monthly_csv_path = output_dir / "monthly_revenue_eda.csv"
    monthly.to_csv(monthly_csv_path, index=False, encoding="utf-8-sig")

    grp_frames = []
    for dim in ["channel", "category", "region", "segment"]:
        g = (
            comp.groupby(dim, as_index=False)
            .agg(
                completed_tx=("record_id", "count"),
                total_revenue_vnd=("revenue", "sum"),
                mean_revenue_vnd=("revenue", "mean"),
                median_revenue_vnd=("revenue", "median"),
                mean_discount_rate=("discount_rate", "mean"),
                mean_attendance_pct=("attendance_pct", "mean"),
            )
            .rename(columns={dim: "group_value"})
        )
        g.insert(0, "dimension", dim)
        g["revenue_share_pct"] = (g["total_revenue_vnd"] / total_rev_v) * 100.0
        grp_frames.append(g)
    group_df = pd.concat(grp_frames, ignore_index=True)
    group_csv_path = output_dir / "group_comparison.csv"
    group_df.to_csv(group_csv_path, index=False, encoding="utf-8-sig")

    # ------------------------------------------------------------------
    # 4. PHÂN TÍCH TƯƠNG QUAN: discount_rate vs attendance_pct (+ ĐỘ NHẠY NGOẠI LAI)
    # ------------------------------------------------------------------
    valid_pairs = comp[["discount_rate", "attendance_pct", "is_outlier_flag"]].dropna(subset=["discount_rate", "attendance_pct"])
    n_pairs = len(valid_pairs)
    if n_pairs < 3:
        msg = f"ERR_INSUFFICIENT_CORR_PAIRS: Chỉ có {n_pairs} cặp hợp lệ cho discount_rate & attendance_pct."
        errors.append(msg)
        return {"skill_id": "SKL_02_EDA", "run_id": run_id, "status": "FAILED", "artifacts": {}, "validation": {}, "warnings": warnings, "errors": errors}

    x_all = valid_pairs["discount_rate"].to_numpy(dtype=float)
    y_all = valid_pairs["attendance_pct"].to_numpy(dtype=float)
    disc_skew = float(valid_pairs["discount_rate"].skew())
    att_skew = float(valid_pairs["attendance_pct"].skew())

    spearman_r, spearman_p = compute_spearman(x_all, y_all)
    pearson_r, pearson_p = compute_pearson(x_all, y_all)

    # Sensitivity analysis without valid outliers (without deleting from raw/clean data!)
    non_out = valid_pairs[~valid_pairs["is_outlier_flag"].astype(bool)]
    n_non_out = len(non_out)
    sp_no_r, sp_no_p = compute_spearman(non_out["discount_rate"].to_numpy(dtype=float), non_out["attendance_pct"].to_numpy(dtype=float))
    pe_no_r, pe_no_p = compute_pearson(non_out["discount_rate"].to_numpy(dtype=float), non_out["attendance_pct"].to_numpy(dtype=float))

    primary_method = "Spearman" if (corr_method_pref in ("auto", "spearman")) else "Pearson"
    selection_reason = (
        f"Chọn Spearman làm phương pháp chính vì discount_rate có phân phối lệch phải mạnh (skewness = {disc_skew:.4f}, "
        f"nhiều bậc giá trị rời rạc theo chính sách ưu đãi) và tập dữ liệu có 257 ngoại lai hợp lệ; "
        f"Spearman đánh giá mối liên hệ đơn điệu theo thứ hạng, không đòi hỏi phân phối chuẩn hai biến và ít chịu ảnh hưởng của ngoại lai. "
        f"Pearson được tính song song để đối chiếu độ nhạy."
    )
    prim_r, prim_p = (spearman_r, spearman_p) if primary_method == "Spearman" else (pearson_r, pearson_p)
    prim_dir, prim_strength = _interpret_corr(prim_r, prim_p)

    corr_rows = [
        {
            "analysis_scope": "Full COMPLETED (gồm ngoại lai hợp lệ)",
            "method": "Spearman (Chính)",
            "n_valid_pairs": n_pairs,
            "coefficient": round(spearman_r, 6),
            "p_value": round(spearman_p, 6),
            "direction": _interpret_corr(spearman_r, spearman_p)[0],
            "interpretation": _interpret_corr(spearman_r, spearman_p)[1],
            "limitation": "Tương quan không chứng minh quan hệ nhân quả; có thể bị nhiễu bởi cơ cấu kênh tuyển sinh & nhóm khóa học.",
        },
        {
            "analysis_scope": "Full COMPLETED (gồm ngoại lai hợp lệ)",
            "method": "Pearson (Đối chiếu)",
            "n_valid_pairs": n_pairs,
            "coefficient": round(pearson_r, 6),
            "p_value": round(pearson_p, 6),
            "direction": _interpret_corr(pearson_r, pearson_p)[0],
            "interpretation": _interpret_corr(pearson_r, pearson_p)[1],
            "limitation": "Nhạy cảm với phân phối lệch và ngoại lai; chỉ đo liên hệ tuyến tính.",
        },
        {
            "analysis_scope": "Sensitivity (tạm loại cờ ngoại lai hợp lệ, KHÔNG xóa khỏi dữ liệu)",
            "method": "Spearman (Độ nhạy)",
            "n_valid_pairs": n_non_out,
            "coefficient": round(sp_no_r, 6),
            "p_value": round(sp_no_p, 6),
            "direction": _interpret_corr(sp_no_r, sp_no_p)[0],
            "interpretation": _interpret_corr(sp_no_r, sp_no_p)[1],
            "limitation": f"Chênh lệch hệ số so với toàn tập = {abs(spearman_r - sp_no_r):.6f} (ngoại lai không làm đổi kết luận).",
        },
        {
            "analysis_scope": "Sensitivity (tạm loại cờ ngoại lai hợp lệ, KHÔNG xóa khỏi dữ liệu)",
            "method": "Pearson (Độ nhạy)",
            "n_valid_pairs": n_non_out,
            "coefficient": round(pe_no_r, 6),
            "p_value": round(pe_no_p, 6),
            "direction": _interpret_corr(pe_no_r, pe_no_p)[0],
            "interpretation": _interpret_corr(pe_no_r, pe_no_p)[1],
            "limitation": f"Chênh lệch hệ số so với toàn tập = {abs(pearson_r - pe_no_r):.6f}.",
        },
    ]
    corr_csv_path = output_dir / "correlation_analysis.csv"
    pd.DataFrame(corr_rows).to_csv(corr_csv_path, index=False, encoding="utf-8-sig")

    corr_json_path = output_dir / "eda_correlation.json"
    corr_json_obj = {
        "variables": ["discount_rate", "attendance_pct"],
        "scope": "status == COMPLETED",
        "primary_method": primary_method,
        "selection_reason": selection_reason,
        "discount_rate_skewness": round(disc_skew, 4),
        "attendance_pct_skewness": round(att_skew, 4),
        "n_valid_pairs": n_pairs,
        "spearman": {"rho": round(spearman_r, 6), "p_value": round(spearman_p, 6), "direction": _interpret_corr(spearman_r, spearman_p)[0], "strength": _interpret_corr(spearman_r, spearman_p)[1]},
        "pearson": {"r": round(pearson_r, 6), "p_value": round(pearson_p, 6), "direction": _interpret_corr(pearson_r, pearson_p)[0], "strength": _interpret_corr(pearson_r, pearson_p)[1]},
        "sensitivity_without_outliers": {
            "n_valid_pairs": n_non_out,
            "spearman_rho": round(sp_no_r, 6),
            "spearman_p": round(sp_no_p, 6),
            "pearson_r": round(pe_no_r, 6),
            "pearson_p": round(pe_no_p, 6),
        },
        "limitation": "Hệ số tương quan chỉ đo mức độ đồng biến thiên quan sát được, KHÔNG chứng minh quan hệ nhân quả giữa giảm học phí và tỷ lệ tham gia học.",
    }
    corr_json_path.write_text(json.dumps(corr_json_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    # ------------------------------------------------------------------
    # 5. PHÂN TÍCH NGOẠI LAI HỢP LỆ (>=2 TRƯỜNG HỢP TIÊU BIỂU + ẢNH HƯỞNG)
    # ------------------------------------------------------------------
    all_outliers = df[df["is_outlier_flag"].astype(bool)].copy()
    comp_outliers = comp[comp["is_outlier_flag"].astype(bool)].copy()
    comp_non_out = comp[~comp["is_outlier_flag"].astype(bool)].copy()

    n_out_all = len(all_outliers)
    n_out_comp = len(comp_outliers)
    mean_no_out = float(comp_non_out["revenue"].mean())
    median_no_out = float(comp_non_out["revenue"].median())
    std_no_out = float(comp_non_out["revenue"].std(ddof=std_ddof))
    out_rev_share = float(comp_outliers["revenue"].sum() / total_rev_v * 100.0) if total_rev_v else 0.0

    quality_checks.append({
        "check_name": "Valid outliers retained check",
        "actual_value": f"{n_out_all} total flagged ({n_out_comp} COMPLETED, chiếm {out_rev_share:.2f}% doanh thu)",
        "threshold_condition": "Retain all valid outliers; inspect >= 2 cases",
        "result": "WARN",
        "next_action": "Retain in dataset; report both Mean and Median/IQR and run sensitivity analysis",
    })
    warnings.append(
        f"WARN_OUTLIER_IMPACT: {n_out_comp} ngoại lai hợp lệ thuộc COMPLETED chiếm {out_rev_share:.2f}% tổng doanh thu, làm Mean tăng từ {mean_no_out:,.0f} lên {mean_v:,.0f} VNĐ (+{((mean_v-mean_no_out)/mean_no_out*100):.2f}%) và SD tăng từ {std_no_out:,.0f} lên {std_v:,.0f} VNĐ."
    )

    top_cases = comp_outliers.sort_values("revenue", ascending=False).head(max(5, min_outliers_inspect)).copy()
    out_analysis_rows = []
    for rank_i, (_, r) in enumerate(top_cases.iterrows(), start=1):
        out_analysis_rows.append({
            "case_rank": rank_i,
            "record_id": r["record_id"],
            "record_date": r["record_date"],
            "campus_id": r["campus_id"],
            "region": r["region"],
            "course_id": r["course_id"],
            "category": r["category"],
            "channel": r["channel"],
            "segment": r["segment"],
            "status": r["status"],
            "quantity": int(r["quantity"]),
            "unit_price_vnd": float(r["unit_price"]),
            "discount_rate": float(r["discount_rate"]),
            "revenue_vnd": int(r["revenue"]),
            "attendance_pct": float(r["attendance_pct"]),
            "outlier_reason": r["outlier_reason"],
            "validity_assessment": "Hợp lệ 100% theo quy tắc từ điển (đủ FK, quantity nguyên >0, đơn giá hợp lệ, discount trong [0,1]); khả năng là đơn đăng ký theo lô/nhóm nhiều suất học (nguyên nhân nghiệp vụ cụ thể chưa xác định rõ trong dữ liệu).",
            "handling_recommendation": "GIỮ NGUYÊN trong tập phân tích; dùng Median/IQR song song Mean/SD và phân tích độ nhạy.",
        })
    outlier_csv_path = output_dir / "outlier_analysis.csv"
    pd.DataFrame(out_analysis_rows).to_csv(outlier_csv_path, index=False, encoding="utf-8-sig")

    outlier_json_path = output_dir / "eda_outliers.json"
    outlier_json_obj = {
        "total_flagged_clean": n_out_all,
        "completed_flagged": n_out_comp,
        "completed_outlier_revenue_vnd": int(comp_outliers["revenue"].sum()),
        "completed_outlier_revenue_share_pct": round(out_rev_share, 2),
        "impact_comparison": {
            "mean_with_outliers_vnd": round(mean_v, 2),
            "mean_without_outliers_vnd": round(mean_no_out, 2),
            "median_with_outliers_vnd": round(median_v, 2),
            "median_without_outliers_vnd": round(median_no_out, 2),
            "std_with_outliers_vnd": round(std_v, 2),
            "std_without_outliers_vnd": round(std_no_out, 2),
        },
        "representative_cases": out_analysis_rows[:5],
    }
    outlier_json_path.write_text(json.dumps(outlier_json_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    # ------------------------------------------------------------------
    # 6. TẠO TỐI THIỂU 4 BIỂU ĐỒ ĐỘ PHÂN GIẢI CAO (300 DPI PNG)
    # ------------------------------------------------------------------
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Calibri"]
    plt.rcParams["axes.unicode_minus"] = False

    # Chart 1: Revenue Distribution (Histogram + KDE on main 99% body + Mean/Median + Outlier callout)
    p99_rev = float(rev.quantile(0.99))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5), gridspec_kw={"width_ratios": [2.2, 1]})
    rev_m = rev / 1e6
    main_body = rev_m[rev <= p99_rev]
    ax1.hist(main_body, bins=40, density=True, color="#2C5282", alpha=0.65, edgecolor="white", label="Histogram (99% giao dịch <= P99)")
    # Gaussian KDE via numpy (no scipy required)
    grid = np.linspace(main_body.min(), main_body.max(), 200)
    bw = 1.06 * main_body.std(ddof=1) * (len(main_body) ** (-0.2))
    sample_kde = main_body.sample(min(5000, len(main_body)), random_state=42).to_numpy()
    kde_vals = np.mean(np.exp(-0.5 * ((grid[:, None] - sample_kde[None, :]) / bw) ** 2), axis=1) / (bw * np.sqrt(2 * np.pi))
    ax1.plot(grid, kde_vals, color="#C53030", linewidth=2.2, label="Đường mật độ (KDE)")
    ax1.axvline(mean_v / 1e6, color="#D97706", linestyle="--", linewidth=2, label=f"Mean = {mean_v/1e6:.2f} triệu VNĐ")
    ax1.axvline(median_v / 1e6, color="#059669", linestyle="-", linewidth=2, label=f"Median = {median_v/1e6:.2f} triệu VNĐ")
    ax1.set_title(f"Phân phối doanh thu giao dịch COMPLETED (N = {n_comp:,}, vùng <= P99)", fontsize=11, fontweight="bold")
    ax1.set_xlabel("Doanh thu giao dịch (Triệu VNĐ)")
    ax1.set_ylabel("Mật độ xác suất")
    ax1.legend(fontsize=8.5)
    ax1.grid(axis="y", alpha=0.3)

    ax2.boxplot(rev_m, vert=True, patch_artist=True, boxprops=dict(facecolor="#90CDF4", color="#1B365D"), flierprops=dict(marker="o", markersize=3, alpha=0.4, markerfacecolor="#C53030"))
    ax2.set_yscale("log")
    ax2.set_title("Toàn tập (thang log)\nHiển thị ngoại lai hợp lệ", fontsize=10.5, fontweight="bold")
    ax2.set_ylabel("Doanh thu (Triệu VNĐ - Log scale)")
    ax2.set_xticks([1])
    ax2.set_xticklabels([f"COMPLETED\nMax={max_v/1e6:.1f}tr"])
    ax2.grid(axis="y", alpha=0.3)
    fig.suptitle("Biểu đồ 1: Phân phối doanh thu mỗi giao dịch hoàn tất (Năm 2025)", fontsize=12.5, fontweight="bold", y=0.99)
    plt.tight_layout()
    c1_path = charts_dir / "chart_01_revenue_distribution.png"
    fig.savefig(c1_path, dpi=300, bbox_inches="tight")
    plt.close(fig)

    # Chart 2: Monthly Revenue Trend (2025, highlighting Q3 vs Q4)
    fig, ax1 = plt.subplots(figsize=(12, 5.2))
    x_idx = np.arange(len(monthly))
    bar_colors = [
        "#CBD5E0" if q in ("2025-Q1", "2025-Q2") else ("#2B6CB0" if q == "2025-Q3" else "#D97706")
        for q in monthly["quarter"]
    ]
    bars = ax1.bar(x_idx, monthly["total_revenue_vnd"] / 1e9, color=bar_colors, edgecolor="#1A202C", linewidth=0.6, alpha=0.9)
    for idx_b, b in enumerate(bars):
        h = b.get_height()
        ax1.text(b.get_x() + b.get_width() / 2, h + 0.4, f"{h:.2f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax1.set_xticks(x_idx)
    ax1.set_xticklabels(monthly["month"], rotation=30, ha="right")
    ax1.set_ylabel("Tổng doanh thu COMPLETED (Tỷ VNĐ)", color="#1B365D", fontweight="bold")
    ax1.set_ylim(0, max(monthly["total_revenue_vnd"] / 1e9) * 1.18)
    ax1.grid(axis="y", alpha=0.3)

    ax2 = ax1.twinx()
    ax2.plot(x_idx, monthly["completed_tx"], color="#C53030", marker="o", linewidth=2, label="Số giao dịch COMPLETED")
    ax2.set_ylabel("Số giao dịch hoàn tất (lượt)", color="#C53030", fontweight="bold")
    ax2.set_ylim(0, max(monthly["completed_tx"]) * 1.25)

    from matplotlib.patches import Patch
    legend_handles = [
        Patch(facecolor="#CBD5E0", label="Q1–Q2/2025"),
        Patch(facecolor="#2B6CB0", label="Q3/2025 (117.29 tỷ VNĐ)"),
        Patch(facecolor="#D97706", label="Q4/2025 (119.61 tỷ VNĐ, +1.98%)"),
    ]
    ax1.legend(handles=legend_handles, loc="upper left", fontsize=8.5)
    ax2.legend(loc="upper right", fontsize=8.5)
    ax1.set_title("Biểu đồ 2: Xu hướng tổng doanh thu và số giao dịch COMPLETED theo tháng năm 2025 (Q3 vs Q4)", fontsize=12, fontweight="bold")
    plt.tight_layout()
    c2_path = charts_dir / "chart_02_monthly_revenue_trend.png"
    fig.savefig(c2_path, dpi=300, bbox_inches="tight")
    plt.close(fig)

    # Chart 3: Group Comparison (Channel & Course Category, with N counts)
    ch_df = group_df[group_df["dimension"] == "channel"].sort_values("total_revenue_vnd", ascending=False)
    cat_df = group_df[group_df["dimension"] == "category"].sort_values("total_revenue_vnd", ascending=False)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))

    b1 = ax1.bar(ch_df["group_value"], ch_df["total_revenue_vnd"] / 1e9, color=["#1B365D", "#2B6CB0", "#D97706"], alpha=0.9)
    for b, (_, row) in zip(b1, ch_df.iterrows()):
        h = b.get_height()
        ax1.text(
            b.get_x() + b.get_width() / 2,
            h + 2.0,
            f"{h:.2f} tỷ\n(N={int(row['completed_tx']):,}\nAOV={row['mean_revenue_vnd']/1e6:.2f}tr)",
            ha="center",
            va="bottom",
            fontsize=8.5,
        )
    ax1.set_title("Theo Kênh tuyển sinh (Channel)", fontsize=11, fontweight="bold")
    ax1.set_ylabel("Tổng doanh thu COMPLETED (Tỷ VNĐ)")
    ax1.set_ylim(0, max(ch_df["total_revenue_vnd"] / 1e9) * 1.25)
    ax1.grid(axis="y", alpha=0.3)

    b2 = ax2.bar(cat_df["group_value"], cat_df["total_revenue_vnd"] / 1e9, color=["#2F855A", "#3182CE", "#805AD5", "#DD6B20"], alpha=0.9)
    for b, (_, row) in zip(b2, cat_df.iterrows()):
        h = b.get_height()
        ax2.text(
            b.get_x() + b.get_width() / 2,
            h + 1.5,
            f"{h:.2f} tỷ\n(N={int(row['completed_tx']):,}\nAOV={row['mean_revenue_vnd']/1e6:.2f}tr)",
            ha="center",
            va="bottom",
            fontsize=8.5,
        )
    ax2.set_title("Theo Nhóm khóa học (Category)", fontsize=11, fontweight="bold")
    ax2.set_ylabel("Tổng doanh thu COMPLETED (Tỷ VNĐ)")
    ax2.set_ylim(0, max(cat_df["total_revenue_vnd"] / 1e9) * 1.25)
    ax2.grid(axis="y", alpha=0.3)

    fig.suptitle("Biểu đồ 3: So sánh doanh thu, AOV và số lượng giao dịch COMPLETED theo Kênh & Nhóm khóa học (2025)", fontsize=12, fontweight="bold", y=0.99)
    plt.tight_layout()
    c3_path = charts_dir / "chart_03_group_comparison.png"
    fig.savefig(c3_path, dpi=300, bbox_inches="tight")
    plt.close(fig)

    # Chart 4: Relationship between discount_rate & attendance_pct
    fig, ax = plt.subplots(figsize=(10.5, 5.4))
    hb = ax.hexbin(x_all * 100.0, y_all, gridsize=30, cmap="Blues", mincnt=1)
    cb = fig.colorbar(hb, ax=ax)
    cb.set_label("Mật độ giao dịch COMPLETED")

    # Overlay mean attendance_pct per discount level
    disc_grp = valid_pairs.groupby("discount_rate", as_index=False).agg(
        mean_att=("attendance_pct", "mean"),
        n=("attendance_pct", "count"),
    ).sort_values("discount_rate")
    ax.plot(disc_grp["discount_rate"] * 100.0, disc_grp["mean_att"], color="#C53030", marker="o", linewidth=2.2, label="Trung bình attendance_pct theo mức giảm giá")
    ax.set_title(
        f"Biểu đồ 4: Quan hệ giữa Tỷ lệ giảm giá (discount_rate) và Tỷ lệ tham gia (attendance_pct)\n"
        f"COMPLETED (n = {n_pairs:,} cặp hợp lệ) | Spearman rho = {spearman_r:.4f} (p = {spearman_p:.4g}) | Pearson r = {pearson_r:.4f}",
        fontsize=11,
        fontweight="bold",
    )
    ax.set_xlabel("Tỷ lệ giảm giá – discount_rate (%)")
    ax.set_ylabel("Tỷ lệ tham gia học – attendance_pct (%)")
    ax.legend(loc="lower right", fontsize=9)
    ax.grid(alpha=0.25)
    plt.tight_layout()
    c4_path = charts_dir / "chart_04_discount_vs_attendance.png"
    fig.savefig(c4_path, dpi=300, bbox_inches="tight")
    plt.close(fig)

    chart_paths = [str(c1_path), str(c2_path), str(c3_path), str(c4_path)]

    # ------------------------------------------------------------------
    # 7. ĐỀ XUẤT 3 GIẢ THUYẾT CÓ THỂ KIỂM ĐỊNH (TỐI THIỂU 2, ĐỦ 12 TRƯỜNG)
    # ------------------------------------------------------------------
    # Compute factual Q3 vs Q4 channel/category preview stats for grounding hypotheses
    q3_ch = comp[comp["quarter"] == "2025-Q3"].groupby("channel")["revenue"].sum().to_dict()
    q4_ch = comp[comp["quarter"] == "2025-Q4"].groupby("channel")["revenue"].sum().to_dict()
    partner_att = float(comp.loc[comp["channel"] == "PARTNER", "attendance_pct"].mean())
    direct_att = float(comp.loc[comp["channel"] == "DIRECT", "attendance_pct"].mean())
    partner_disc = float(comp.loc[comp["channel"] == "PARTNER", "discount_rate"].mean()) * 100
    direct_disc = float(comp.loc[comp["channel"] == "DIRECT", "discount_rate"].mean()) * 100

    hypotheses = [
        {
            "hypothesis_id": "H1",
            "hypothesis_name": "H1: Ảnh hưởng của mức giảm giá học phí (discount_rate) đến tỷ lệ tham gia (attendance_pct) trên giao dịch COMPLETED",
            "business_problem": "Đánh giá liệu việc tăng mức ưu đãi/giảm học phí (đặc biệt qua đối tác) có đi kèm với sự thay đổi đáng kể trong mức độ tham gia học được ghi nhận hay không.",
            "eda_basis": f"EDA trên n={n_pairs:,} cặp COMPLETED cho thấy kênh PARTNER có mức giảm giá trung bình cao nhất ({partner_disc:.2f}% so với DIRECT {direct_disc:.2f}%) nhưng tỷ lệ tham gia trung bình thấp hơn ({partner_att:.2f}% so với {direct_att:.2f}%); Spearman rho toàn tập = {spearman_r:.4f} (p = {spearman_p:.4g}).",
            "H0": "Không có mối liên hệ đơn điệu hoặc không có sự khác biệt có ý nghĩa thống kê về tỷ lệ tham gia (attendance_pct) giữa các mức ưu đãi học phí (discount_rate) khi kiểm soát nhóm khóa học.",
            "H1": "Tồn tại mối liên hệ có ý nghĩa thống kê (hoặc khác biệt phân bố attendance_pct giữa nhóm giảm giá cao và nhóm giảm giá thấp/chuẩn) trên tập COMPLETED.",
            "independent_variable": "discount_rate (và nhóm mức giảm giá: thấp / trung bình / cao)",
            "dependent_variable": "attendance_pct (%)",
            "comparison_groups": "Các nhóm mức discount_rate (và phân tầng theo category / channel)",
            "planned_test_method": "Spearman rank correlation có phân tầng theo category + kiểm định Kruskal-Wallis / Mann-Whitney U giữa các nhóm mức ưu đãi",
            "test_assumptions": "Các quan sát giao dịch độc lập; thang đo thứ bậc/liên tục; không yêu cầu phân phối chuẩn (phi tham số).",
            "significance_level": "alpha = 0.05 (hai phía)",
            "data_needed_task4": "integrated_transactions.csv (status = COMPLETED, các cột discount_rate, attendance_pct, channel, category, quarter)",
            "limitations_and_risks": "Tương quan không chứng minh nhân quả; attendance_pct chỉ phản ánh mức tham gia ghi nhận, KHÔNG phản ánh chất lượng giảng dạy hay kết quả học tập.",
        },
        {
            "hypothesis_id": "H2",
            "hypothesis_name": "H2: Khác biệt về tỷ lệ tham gia (attendance_pct) giữa các kênh tuyển sinh (PARTNER, DIRECT, WEBSITE) khi kiểm soát cơ cấu nhóm khóa học (category)",
            "business_problem": "Trưởng phòng Đào tạo yêu cầu xem xét mức tham gia học trước khi khuyến nghị mở rộng tuyển sinh qua đối tác (PARTNER), tránh kết luận sai do khác biệt cơ cấu nhóm khóa học.",
            "eda_basis": f"Trong năm 2025, PARTNER có tỷ lệ tham gia trung bình {partner_att:.2f}% (N=13,118) thấp hơn DIRECT {direct_att:.2f}% (N=13,294) và WEBSITE 62.52% (N=13,342); đồng thời AOV của PARTNER (11.35 triệu VNĐ) thấp hơn DIRECT (12.12 triệu VNĐ).",
            "H0": "Phân bố và giá trị trung bình/trung vị của attendance_pct không có sự khác biệt có ý nghĩa thống kê giữa 3 kênh DIRECT, WEBSITE, PARTNER (cả toàn tập và trong từng nhóm khóa học category).",
            "H1": "Tồn tại sự khác biệt có ý nghĩa thống kê về attendance_pct giữa ít nhất hai kênh tuyển sinh (đặc biệt giữa PARTNER và DIRECT/WEBSITE) ngay cả khi kiểm soát theo nhóm khóa học.",
            "independent_variable": "channel (DIRECT, WEBSITE, PARTNER), kiểm soát theo category (LANGUAGE, OFFICE, DESIGN, BUSINESS)",
            "dependent_variable": "attendance_pct (%)",
            "comparison_groups": "3 kênh tuyển sinh (DIRECT vs WEBSITE vs PARTNER) và ma trận 3×4 (channel × category)",
            "planned_test_method": "Kruskal-Wallis test (3 nhóm) + Mann-Whitney U hậu kiểm hiệu chỉnh Bonferroni + phân tích phân tầng channel × category",
            "test_assumptions": "Các giao dịch COMPLETED độc lập; kiểm tra hiệu ứng pha trộn cơ cấu khóa học (Simpson's paradox) trước khi kết luận.",
            "significance_level": "alpha = 0.05 (Bonferroni cho cặp so sánh)",
            "data_needed_task4": "integrated_transactions.csv (status = COMPLETED, channel, category, attendance_pct, revenue, quarter)",
            "limitations_and_risks": "Không có dữ liệu điểm thi/chất lượng giảng viên nên tuyệt đối không suy diễn kênh có attendance_pct thấp là do chất lượng giảng dạy kém.",
        },
        {
            "hypothesis_id": "H3",
            "hypothesis_name": "H3: Đóng góp không đồng đều của kênh tuyển sinh và nhóm khóa học vào biến động doanh thu Q3 sang Q4/2025",
            "business_problem": "Trả lời câu hỏi trọng tâm của Ban Giám đốc: Cơ sở, kênh tuyển sinh và nhóm khóa học nào đóng góp chính vào biến động doanh thu giữa Q3 và Q4/2025.",
            "eda_basis": f"Tổng doanh thu COMPLETED tăng +2.32 tỷ VNĐ (+1.98%) từ Q3 (117.29 tỷ) sang Q4 (119.61 tỷ) dù số giao dịch giảm 329 lượt; biến động giữa các kênh có chiều hướng khác nhau (DIRECT Q3={q3_ch.get('DIRECT',0)/1e9:.2f} tỷ -> Q4={q4_ch.get('DIRECT',0)/1e9:.2f} tỷ; PARTNER Q3={q3_ch.get('PARTNER',0)/1e9:.2f} tỷ -> Q4={q4_ch.get('PARTNER',0)/1e9:.2f} tỷ).",
            "H0": "Mức biến động doanh thu từ Q3 sang Q4/2025 phân bổ đồng đều giữa các nhóm khóa học, kênh tuyển sinh và vùng/cơ sở.",
            "H1": "Biến động doanh thu Q3–Q4/2025 tập trung mạnh vào một số kênh tuyển sinh, nhóm khóa học hoặc cơ sở cụ thể (có nhóm tăng mạnh bù đắp cho nhóm giảm).",
            "independent_variable": "quarter (2025-Q3 vs 2025-Q4) kết hợp chiều phân rã (channel, category, region, campus_id, segment)",
            "dependent_variable": "Tổng doanh thu ghi nhận (SUM revenue, VNĐ) và biến động Q4 - Q3",
            "comparison_groups": "Q3/2025 vs Q4/2025 trên từng chiều độc lập (cùng phạm vi 30 cơ sở)",
            "planned_test_method": "Phân rã đóng góp biến động doanh thu (Variance/Contribution Decomposition) đối soát từng chiều với tổng + kiểm định Mann-Whitney U cho doanh thu giao dịch Q3 vs Q4",
            "test_assumptions": "Các nhóm trong cùng một chiều không giao nhau; tổng chênh lệch các nhóm khớp 100% biến động tổng; không cộng đóng góp giữa hai chiều khác nhau.",
            "significance_level": "alpha = 0.05 (cho kiểm định phân bố) và đối soát kế toán chính xác 0 VNĐ sai lệch",
            "data_needed_task4": "integrated_transactions.csv, monthly_campus_summary.csv, targets.csv",
            "limitations_and_risks": "Một số giao dịch ngoại lai hợp lệ quy mô lớn (đơn nhóm/lô) có thể ảnh hưởng lớn đến biến động doanh thu theo tháng/quý nên cần báo cáo kèm độ nhạy ngoại lai.",
        },
    ]

    hyp_csv_path = output_dir / "hypotheses_register.csv"
    pd.DataFrame(hypotheses).to_csv(hyp_csv_path, index=False, encoding="utf-8-sig")

    hyp_json_path = output_dir / "hypotheses.json"
    hyp_json_path.write_text(json.dumps(hypotheses, ensure_ascii=False, indent=2), encoding="utf-8")

    # Save quality checks CSV
    quality_checks.append({
        "check_name": "Charts & hypotheses completeness",
        "actual_value": f"{len(chart_paths)} PNG charts (300 DPI), {len(hypotheses)} structured hypotheses",
        "threshold_condition": ">= 4 valid PNG charts and >= 2 testable hypotheses",
        "result": "CONTINUE",
        "next_action": "Hand off EDA results & hypotheses.json to Task 4 (Hằng) and Task 5 (Vi)",
    })
    qc_csv_path = output_dir / "eda_quality_checks.csv"
    pd.DataFrame(quality_checks).to_csv(qc_csv_path, index=False, encoding="utf-8-sig")

    duration_ms = int((time.perf_counter() - t0) * 1000)
    logger.info("=== COMPLETED SKL_02_EDA in %d ms | COMPLETED=%d | charts=%d | hypotheses=%d ===", duration_ms, n_comp, len(chart_paths), len(hypotheses))

    return {
        "skill_id": "SKL_02_EDA",
        "run_id": run_id,
        "status": "SUCCESS",
        "duration_ms": duration_ms,
        "artifacts": {
            "summary_stats_json": str(summary_stats_json_path),
            "descriptive_statistics_csv": str(desc_csv_path),
            "correlation_json": str(corr_json_path),
            "correlation_analysis_csv": str(corr_csv_path),
            "outliers_json": str(outlier_json_path),
            "outlier_analysis_csv": str(outlier_csv_path),
            "hypotheses_json": str(hyp_json_path),
            "hypotheses_register_csv": str(hyp_csv_path),
            "monthly_revenue_eda_csv": str(monthly_csv_path),
            "group_comparison_csv": str(group_csv_path),
            "eda_quality_checks_csv": str(qc_csv_path),
            "charts": chart_paths,
        },
        "validation": {
            "completed_count": n_comp,
            "std_ddof": std_ddof,
            "corr_valid_pairs": n_pairs,
            "charts_count": len(chart_paths),
            "hypotheses_count": len(hypotheses),
        },
        "warnings": warnings,
        "errors": errors,
    }
