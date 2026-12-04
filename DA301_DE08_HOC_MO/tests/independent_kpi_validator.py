"""
Independent KPI Validator (Task 5 - Vi)
Tính toán độc lập 5 KPI cốt lõi bằng thư viện chuẩn Python (csv + decimal.Decimal ROUND_HALF_UP),
KHÔNG dùng pandas và KHÔNG dùng lại bất kỳ hàm nào từ SKL_03_KPI (Task 4).
"""

from __future__ import annotations

import csv
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List


def validate_kpis_independently(
    clean_csv_path: Path,
    targets_csv_path: Path,
    task4_kpi_overall_json: Path,
    output_csv_path: Path,
) -> List[Dict[str, Any]]:
    """Đọc trực tiếp clean.csv & targets.csv bằng csv.DictReader + Decimal, đối chiếu với Task 4."""
    rev_total = Decimal("0")
    cost_total = Decimal("0")
    gp_total = Decimal("0")
    completed_cnt = 0
    non_completed_rev = Decimal("0")

    with clean_csv_path.open("r", encoding="utf-8-sig", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            st = row["status"].strip().upper()
            if st == "COMPLETED":
                completed_cnt += 1
                qty = Decimal(row["quantity"].strip())
                up = Decimal(row["unit_price"].strip())
                uc = Decimal(row["unit_cost"].strip())
                dr = Decimal(row["discount_rate"].strip())
                r = (qty * up * (Decimal("1") - dr)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
                c = (qty * uc).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
                rev_total += r
                cost_total += c
                gp_total += (r - c)
            else:
                non_completed_rev += Decimal(row["revenue"].strip())

    target_total = Decimal("0")
    target_rows = 0
    with targets_csv_path.open("r", encoding="utf-8-sig", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            target_rows += 1
            target_total += Decimal(row["revenue_target"].strip())

    gm_pct = (gp_total / rev_total) * Decimal("100")
    aov = rev_total / Decimal(completed_cnt)
    target_att_pct = (rev_total / target_total) * Decimal("100")

    t4 = json.loads(task4_kpi_overall_json.read_text(encoding="utf-8"))["full_year_2025"]

    comparisons = [
        {
            "kpi_name": "KPI 1 – Total Revenue (VNĐ)",
            "formula": "SUM(ROUND_HALF_UP(qty * unit_price * (1 - discount_rate))) on COMPLETED",
            "scope": "2025 Full Year (COMPLETED only; non-completed rev = 0)",
            "observations_n": completed_cnt,
            "pipeline_value": float(t4["revenue_vnd"]),
            "independent_value": float(rev_total),
            "abs_diff": abs(float(t4["revenue_vnd"]) - float(rev_total)),
            "rel_diff_pct": 0.0 if float(rev_total) == 0 else abs(float(t4["revenue_vnd"]) - float(rev_total)) / float(rev_total) * 100.0,
            "tolerance": "0 VND (exact match)",
            "conclusion": "PASS" if int(t4["revenue_vnd"]) == int(rev_total) and non_completed_rev == 0 else "FAIL",
        },
        {
            "kpi_name": "KPI 2 – Total Gross Profit (VNĐ)",
            "formula": "SUM(r - c) on COMPLETED",
            "scope": "2025 Full Year (COMPLETED only)",
            "observations_n": completed_cnt,
            "pipeline_value": float(t4["gross_profit_vnd"]),
            "independent_value": float(gp_total),
            "abs_diff": abs(float(t4["gross_profit_vnd"]) - float(gp_total)),
            "rel_diff_pct": abs(float(t4["gross_profit_vnd"]) - float(gp_total)) / float(gp_total) * 100.0,
            "tolerance": "0 VND (exact match)",
            "conclusion": "PASS" if int(t4["gross_profit_vnd"]) == int(gp_total) else "FAIL",
        },
        {
            "kpi_name": "KPI 3 – Gross Margin (%)",
            "formula": "SUM(g) / SUM(r) * 100 (ratio of totals, NOT mean of ratios)",
            "scope": "2025 Full Year (COMPLETED only)",
            "observations_n": completed_cnt,
            "pipeline_value": round(float(t4["gross_margin_pct"]), 4),
            "independent_value": round(float(gm_pct), 4),
            "abs_diff": round(abs(float(t4["gross_margin_pct"]) - float(gm_pct)), 6),
            "rel_diff_pct": round(abs(float(t4["gross_margin_pct"]) - float(gm_pct)) / float(gm_pct) * 100.0, 6),
            "tolerance": "<= 0.0005 percentage points",
            "conclusion": "PASS" if abs(float(t4["gross_margin_pct"]) - float(gm_pct)) <= 0.0005 else "FAIL",
        },
        {
            "kpi_name": "KPI 4 – Average Completed Transaction Value / AOV (VNĐ)",
            "formula": "SUM(r) / COUNT(COMPLETED)",
            "scope": "2025 Full Year (COMPLETED only)",
            "observations_n": completed_cnt,
            "pipeline_value": round(float(t4["aov_vnd"]), 2),
            "independent_value": round(float(aov), 2),
            "abs_diff": round(abs(float(t4["aov_vnd"]) - float(aov)), 4),
            "rel_diff_pct": round(abs(float(t4["aov_vnd"]) - float(aov)) / float(aov) * 100.0, 6),
            "tolerance": "<= 0.01 VND",
            "conclusion": "PASS" if abs(float(t4["aov_vnd"]) - float(aov)) <= 0.01 else "FAIL",
        },
        {
            "kpi_name": "KPI 5 – Target Completion Rate (%)",
            "formula": "SUM(r) / SUM(revenue_target) * 100 (month × campus grain)",
            "scope": f"2025 Full Year ({target_rows} month-campus targets)",
            "observations_n": target_rows,
            "pipeline_value": round(float(t4["target_attainment_pct"]), 4),
            "independent_value": round(float(target_att_pct), 4),
            "abs_diff": round(abs(float(t4["target_attainment_pct"]) - float(target_att_pct)), 6),
            "rel_diff_pct": round(abs(float(t4["target_attainment_pct"]) - float(target_att_pct)) / float(target_att_pct) * 100.0, 6),
            "tolerance": "<= 0.0005 percentage points",
            "conclusion": "PASS" if abs(float(t4["target_attainment_pct"]) - float(target_att_pct)) <= 0.0005 else "FAIL",
        },
    ]

    output_csv_path.parent.mkdir(parents=True, exist_ok=True)
    with output_csv_path.open("w", encoding="utf-8-sig", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(comparisons[0].keys()))
        writer.writeheader()
        writer.writerows(comparisons)

    return comparisons


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    ws = root.parent
    res = validate_kpis_independently(
        root / "data" / "processed" / "clean.csv",
        ws / "targets.csv",
        root / "04_TASK_4_KPI_DIAGNOSIS" / "kpi_overall.json",
        Path(__file__).resolve().parent / "independent_kpi_validation.csv",
    )
    for r in res:
        print(f"{r['kpi_name']}: pipeline={r['pipeline_value']} | indep={r['independent_value']} | diff={r['abs_diff']} -> {r['conclusion']}")
