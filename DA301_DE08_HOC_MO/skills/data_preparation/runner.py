"""
SKL_01_DATA_PREP - Data Preparation Skill (Production Implementation)
DA301 Đề 08 – Trung tâm đào tạo Học Mở (Nhóm 6)
Phụ trách triển khai (Task 2): Duy | Kiến trúc nền tảng (Task 1): Yến

Tuân thủ tuyệt đối:
- DATA_DICTIONARY (5).md & schema_mapping.json & manifest.json
- Input/Output contract của Task 1 (input_schema.json, output_schema.json)
- 3 Checkpoint Human-in-the-loop (CP1 Schema, CP2 Reconciliation/Conflict, CP3 Join & Revenue)
- Tính doanh thu r = ROUND_HALF_UP(quantity * unit_price * (1 - discount_rate)) bằng Decimal
- Không ghi đè dữ liệu gốc; nếu thiếu cột bắt buộc thì HALT và giữ nguyên kết quả hợp lệ trước đó.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

REQUIRED_TX_COLUMNS = [
    "record_id",
    "record_date",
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
]

VALID_CHANNELS = {"DIRECT", "WEBSITE", "PARTNER"}
VALID_STATUSES = {"COMPLETED", "CANCELLED", "RETURNED"}
DATE_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATE_DMY_RE = re.compile(r"^\d{2}/\d{2}/\d{4}$")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _parse_date_strict(val: str) -> Tuple[Optional[str], Optional[str]]:
    """Chấp nhận đúng 2 định dạng: YYYY-MM-DD hoặc DD/MM/YYYY. Trả về (YYYY-MM-DD, error_code)."""
    s = val.strip()
    if s == "":
        return None, "MISSING_RECORD_DATE"
    if DATE_ISO_RE.match(s):
        try:
            dt = datetime.strptime(s, "%Y-%m-%d")
            return dt.strftime("%Y-%m-%d"), None
        except ValueError:
            return None, "INVALID_DATE_VALUE"
    if DATE_DMY_RE.match(s):
        try:
            dt = datetime.strptime(s, "%d/%m/%Y")
            return dt.strftime("%Y-%m-%d"), None
        except ValueError:
            return None, "INVALID_DATE_VALUE"
    return None, "INVALID_DATE_FORMAT"


def _parse_decimal_strict(val: str) -> Optional[Decimal]:
    """Loại bỏ dấu phẩy phân cách hàng nghìn, chuyển sang Decimal chính xác."""
    s = val.strip()
    if s == "":
        return None
    cleaned = s.replace(",", "")
    try:
        d = Decimal(cleaned)
        if not d.is_finite():
            return None
        return d
    except InvalidOperation:
        return None


def _parse_int_strict(val: str) -> Optional[int]:
    """Chuyển quantity sang số nguyên chặt chẽ (chấp nhận dấu phẩy hàng nghìn, từ chối số thập phân lẻ)."""
    d = _parse_decimal_strict(val)
    if d is None:
        return None
    if d != d.to_integral_value():
        return None
    return int(d)


def _compute_revenue_cost_profit(
    status: str, qty: int, unit_price: Decimal, unit_cost: Decimal, discount_rate: Decimal
) -> Tuple[int, int, int, Optional[float]]:
    """Công thức Mục 5 DATA_DICTIONARY.md:
    - COMPLETED: r = ROUND_HALF_UP(quantity * unit_price * (1 - discount_rate)) đến VNĐ nguyên;
                 c = ROUND_HALF_UP(quantity * unit_cost); g = r - c;
                 gross_margin = g / r nếu r > 0 ngược lại None.
    - CANCELLED / RETURNED: r = 0, c = 0, g = 0, gross_margin = None.
    """
    if status != "COMPLETED":
        return 0, 0, 0, None
    raw_rev = Decimal(qty) * unit_price * (Decimal("1") - discount_rate)
    r = int(raw_rev.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    raw_cost = Decimal(qty) * unit_cost
    c = int(raw_cost.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    g = r - c
    gm = float(Decimal(g) / Decimal(r)) if r > 0 else None
    return r, c, g, gm


def _setup_logger(log_path: Optional[Path]) -> logging.Logger:
    logger = logging.getLogger(f"SKL_01_DATA_PREP_{id(log_path)}")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    return logger


def _profile_raw_files(
    raw_dir: Path,
    file_dfs: Dict[str, pd.DataFrame],
    valid_campus: set,
    valid_course: set,
    valid_learner: set,
) -> pd.DataFrame:
    """Tạo bảng khảo sát chất lượng dữ liệu trước làm sạch (không sửa dữ liệu gốc)."""
    rows: List[Dict[str, Any]] = []
    for fname, df in file_dfs.items():
        n = len(df)
        for col in df.columns:
            if col in ("source_file", "source_row"):
                continue
            s = df[col].astype(str)
            s_strip = s.str.strip()
            missing_cnt = int((s_strip == "").sum())
            whitespace_cnt = int((s != s_strip).sum())
            unique_cnt = int(s_strip[s_strip != ""].nunique())
            invalid_cnt = 0
            issue_note = "OK"

            if col in ("record_id", "src_record_id"):
                norm = s_strip.str.upper()
                dup_cnt = int(norm[norm != ""].duplicated().sum())
                if dup_cnt > 0:
                    invalid_cnt = dup_cnt
                    issue_note = f"Trùng record_id nội bộ tệp: {dup_cnt}"
            elif col in ("campus_id", "src_campus_id"):
                norm = s_strip.str.upper()
                case_diff = int(((s_strip != "") & (s_strip != norm)).sum())
                bad_fk = int(((norm != "") & (~norm.isin(valid_campus))).sum())
                invalid_cnt = bad_fk
                notes = []
                if missing_cnt > 0:
                    notes.append(f"Thiếu={missing_cnt}")
                if case_diff > 0:
                    notes.append(f"Chữ thường/chưa chuẩn hoa={case_diff}")
                if bad_fk > 0:
                    notes.append(f"Sai FK units={bad_fk}")
                issue_note = "; ".join(notes) if notes else "OK"
            elif col in ("course_id", "src_course_id"):
                norm = s_strip.str.upper()
                bad_fk = int(((norm != "") & (~norm.isin(valid_course))).sum())
                invalid_cnt = bad_fk
                if bad_fk > 0:
                    issue_note = f"Sai FK items={bad_fk}"
            elif col in ("learner_id", "src_learner_id"):
                norm = s_strip.str.upper()
                bad_fk = int(((norm != "") & (~norm.isin(valid_learner))).sum())
                invalid_cnt = bad_fk
                if bad_fk > 0:
                    issue_note = f"Sai FK parties={bad_fk}"
            elif col in ("record_date", "src_record_date"):
                dmy = int(s_strip.str.match(DATE_DMY_RE).sum())
                bad = 0
                for v in s_strip:
                    if v != "":
                        _, err = _parse_date_strict(v)
                        if err:
                            bad += 1
                invalid_cnt = bad
                notes = []
                if dmy > 0:
                    notes.append(f"Định dạng DD/MM/YYYY cần chuẩn hóa={dmy}")
                if bad > 0:
                    notes.append(f"Ngày không hợp lệ={bad}")
                issue_note = "; ".join(notes) if notes else "OK"
            elif col in ("channel", "src_channel"):
                norm = s_strip.str.upper()
                bad = int(((norm != "") & (~norm.isin(VALID_CHANNELS))).sum())
                case_diff = int(((s_strip != "") & (s_strip != norm)).sum())
                invalid_cnt = bad
                if bad > 0 or case_diff > 0:
                    issue_note = f"Ngoài danh mục={bad}; chưa chuẩn hoa={case_diff}"
            elif col in ("status", "src_status"):
                norm = s_strip.str.upper()
                bad = int(((norm != "") & (~norm.isin(VALID_STATUSES))).sum())
                case_diff = int(((s_strip != "") & (s_strip != norm)).sum())
                invalid_cnt = bad
                if bad > 0 or case_diff > 0:
                    issue_note = f"Ngoài danh mục={bad}; chưa chuẩn hoa={case_diff}"
            elif col in ("quantity", "src_quantity"):
                bad = 0
                for v in s_strip:
                    if v != "":
                        q = _parse_int_strict(v)
                        if q is None or q <= 0:
                            bad += 1
                invalid_cnt = bad
                if bad > 0:
                    issue_note = f"Không phải số nguyên > 0: {bad}"
            elif col in ("unit_price", "src_unit_price", "unit_cost", "src_unit_cost"):
                commas = int(s_strip.str.contains(",", regex=False).sum())
                bad = 0
                for v in s_strip:
                    if v != "":
                        d = _parse_decimal_strict(v)
                        if d is None or d < 0:
                            bad += 1
                invalid_cnt = bad
                notes = []
                if commas > 0:
                    notes.append(f"Có dấu phẩy hàng nghìn={commas}")
                if bad > 0:
                    notes.append(f"Không chuyển số được / âm={bad}")
                issue_note = "; ".join(notes) if notes else "OK"
            elif col in ("discount_rate", "src_discount_rate"):
                bad = 0
                for v in s_strip:
                    if v != "":
                        d = _parse_decimal_strict(v)
                        if d is None or d < Decimal("0") or d > Decimal("1"):
                            bad += 1
                invalid_cnt = bad
                if bad > 0:
                    issue_note = f"Ngoài [0, 1] hoặc lỗi số={bad}"
            elif col in ("attendance_pct", "src_attendance_pct"):
                bad = 0
                for v in s_strip:
                    if v != "":
                        d = _parse_decimal_strict(v)
                        if d is None or d < Decimal("0") or d > Decimal("100"):
                            bad += 1
                invalid_cnt = bad
                if bad > 0:
                    issue_note = f"Ngoài [0, 100] hoặc lỗi số={bad}"

            rows.append(
                {
                    "file": fname,
                    "column": col,
                    "total_rows": n,
                    "missing_count": missing_cnt,
                    "missing_pct": round((missing_cnt / n) * 100, 4) if n else 0.0,
                    "unique_non_empty": unique_cnt,
                    "whitespace_issues": whitespace_cnt,
                    "invalid_or_error_count": invalid_cnt,
                    "invalid_or_error_pct": round((invalid_cnt / n) * 100, 4) if n else 0.0,
                    "notes": issue_note,
                }
            )
    return pd.DataFrame(rows)


def run_data_preparation(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Entrypoint chính thức của SKL_01_DATA_PREP (dùng chung cho Task 2, Orchestrator, Task 5 & Website)."""
    t0 = time.perf_counter()
    run_id = str(payload.get("run_id", f"run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"))
    raw_dir = Path(payload["raw_dir"])
    schema_mapping_path = Path(payload["schema_mapping_path"])
    manifest_path = Path(payload["manifest_path"]) if payload.get("manifest_path") else None
    output_dir = Path(payload["output_dir"])
    run_mode = payload.get("run_mode", "historical_2025")
    replay_file = Path(payload["replay_file"]) if payload.get("replay_file") else None
    existing_state_clean_csv = Path(payload["existing_state_clean_csv"]) if payload.get("existing_state_clean_csv") else None
    strict_conflict_policy = payload.get("strict_conflict_policy", "halt")
    log_path = Path(payload["log_path"]) if payload.get("log_path") else (output_dir / "logs" / "task2_execution.log")
    processed_mirror_dir = Path(payload["processed_mirror_dir"]) if payload.get("processed_mirror_dir") else None

    logger = _setup_logger(log_path)
    warnings: List[str] = []
    errors: List[str] = []
    checkpoints: List[Dict[str, Any]] = []

    logger.info("=== START SKL_01_DATA_PREP | run_id=%s | mode=%s ===", run_id, run_mode)

    # ------------------------------------------------------------------
    # CHECKPOINT 1: KIỂM TRA TỆP, MANIFEST, SCHEMA & KHÓA DANH MỤC
    # ------------------------------------------------------------------
    required_files = [
        "units.csv",
        "items.csv",
        "parties.csv",
        "targets.csv",
        "context.csv",
        "events.csv",
    ]
    if run_mode == "historical_2025":
        tx_files = payload.get("transaction_files") or ["source_A.csv", "source_B.csv"]
        required_files = list(tx_files) + required_files
    elif run_mode == "replay_test":
        if replay_file is None:
            errors.append("ERR_FILE_READ_FAILED: Thiếu tham số replay_file cho chế độ replay_test.")
            return {
                "skill_id": "SKL_01_DATA_PREP",
                "run_id": run_id,
                "status": "HALTED_CHECKPOINT",
                "artifacts": {},
                "reconciliation": {},
                "checkpoint_2_passed": False,
                "checkpoints": [{"checkpoint_id": "CP1_SCHEMA", "decision": "HALT", "errors": errors}],
                "warnings": warnings,
                "errors": errors,
            }
        tx_files = [replay_file.name]
    else:
        errors.append(f"ERR_INVALID_RUN_MODE: run_mode không hợp lệ: {run_mode}")
        return {
            "skill_id": "SKL_01_DATA_PREP",
            "run_id": run_id,
            "status": "FAILED",
            "artifacts": {},
            "reconciliation": {},
            "checkpoint_2_passed": False,
            "warnings": warnings,
            "errors": errors,
        }

    missing_files = []
    for rf in required_files:
        p = replay_file if (run_mode == "replay_test" and rf == replay_file.name) else (raw_dir / rf)
        if not p.exists():
            missing_files.append(str(p))
    if not schema_mapping_path.exists():
        missing_files.append(str(schema_mapping_path))

    if missing_files:
        msg = f"ERR_FILE_READ_FAILED: Không tìm thấy tệp bắt buộc: {missing_files}"
        errors.append(msg)
        logger.error(msg)
        return {
            "skill_id": "SKL_01_DATA_PREP",
            "run_id": run_id,
            "status": "HALTED_CHECKPOINT",
            "artifacts": {},
            "reconciliation": {},
            "checkpoint_2_passed": False,
            "checkpoints": [{"checkpoint_id": "CP1_SCHEMA", "decision": "HALT", "message": msg}],
            "warnings": warnings,
            "errors": errors,
        }

    schema_mapping = json.loads(schema_mapping_path.read_text(encoding="utf-8"))

    # Verify manifest.json SHA-256 if provided (only for historical files)
    manifest_checks: List[Dict[str, Any]] = []
    if manifest_path and manifest_path.exists():
        manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
        for entry in manifest_data:
            fp = raw_dir / entry["file"]
            if fp.exists():
                actual_hash = _sha256_file(fp)
                ok = actual_hash.lower() == entry["sha256"].lower()
                manifest_checks.append(
                    {
                        "file": entry["file"],
                        "expected_rows": entry["rows"],
                        "sha256_match": ok,
                    }
                )
                if not ok:
                    warnings.append(f"WARN_MANIFEST_SHA_MISMATCH: {entry['file']} khác SHA-256 trong manifest.json")
        logger.info("Manifest SHA-256 verified for %d files.", len(manifest_checks))

    # Read dimension & reference tables
    try:
        df_units = pd.read_csv(raw_dir / "units.csv", dtype=str, keep_default_na=False, encoding="utf-8-sig")
        df_items = pd.read_csv(raw_dir / "items.csv", dtype=str, keep_default_na=False, encoding="utf-8-sig")
        df_parties = pd.read_csv(raw_dir / "parties.csv", dtype=str, keep_default_na=False, encoding="utf-8-sig")
        df_targets = pd.read_csv(raw_dir / "targets.csv", dtype=str, keep_default_na=False, encoding="utf-8-sig")
        df_context = pd.read_csv(raw_dir / "context.csv", dtype=str, keep_default_na=False, encoding="utf-8-sig")
        df_events = pd.read_csv(raw_dir / "events.csv", dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except Exception as exc:
        msg = f"ERR_FILE_READ_FAILED: Lỗi đọc bảng danh mục/sự kiện: {exc}"
        errors.append(msg)
        logger.error(msg)
        return {
            "skill_id": "SKL_01_DATA_PREP",
            "run_id": run_id,
            "status": "HALTED_CHECKPOINT",
            "artifacts": {},
            "reconciliation": {},
            "checkpoint_2_passed": False,
            "checkpoints": [{"checkpoint_id": "CP1_SCHEMA", "decision": "HALT", "message": msg}],
            "warnings": warnings,
            "errors": errors,
        }

    # Normalize dimension keys (read-only in memory) and verify uniqueness
    df_units["campus_id"] = df_units["campus_id"].str.strip().str.upper()
    df_items["course_id"] = df_items["course_id"].str.strip().str.upper()
    df_parties["learner_id"] = df_parties["learner_id"].str.strip().str.upper()
    df_targets["month"] = df_targets["month"].str.strip()
    df_targets["campus_id"] = df_targets["campus_id"].str.strip().str.upper()
    df_context["month"] = df_context["month"].str.strip()
    df_context["campus_id"] = df_context["campus_id"].str.strip().str.upper()

    dim_checks = [
        ("units.csv", df_units["campus_id"].duplicated().any()),
        ("items.csv", df_items["course_id"].duplicated().any()),
        ("parties.csv", df_parties["learner_id"].duplicated().any()),
        ("targets.csv", df_targets.duplicated(subset=["month", "campus_id"]).any()),
        ("context.csv", df_context.duplicated(subset=["month", "campus_id"]).any()),
    ]
    for dname, has_dup in dim_checks:
        if has_dup:
            msg = f"ERR_DIM_KEY_NOT_UNIQUE: Khóa chính/khóa ghép bị trùng trong {dname}."
            errors.append(msg)
            logger.error(msg)
            return {
                "skill_id": "SKL_01_DATA_PREP",
                "run_id": run_id,
                "status": "HALTED_CHECKPOINT",
                "artifacts": {},
                "reconciliation": {},
                "checkpoint_2_passed": False,
                "checkpoints": [{"checkpoint_id": "CP1_SCHEMA", "decision": "HALT", "message": msg}],
                "warnings": warnings,
                "errors": errors,
            }

    # Read transaction files & validate required 12 columns after schema_mapping
    raw_file_dfs: Dict[str, pd.DataFrame] = {
        "units.csv": df_units,
        "items.csv": df_items,
        "parties.csv": df_parties,
        "targets.csv": df_targets,
        "context.csv": df_context,
        "events.csv": df_events,
    }
    tx_frames: List[pd.DataFrame] = []
    source_row_counts: Dict[str, int] = {}

    for tf in tx_files:
        tp = replay_file if (run_mode == "replay_test" and replay_file is not None) else (raw_dir / tf)
        try:
            tdf_raw = pd.read_csv(tp, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        except Exception as exc:
            msg = f"ERR_FILE_READ_FAILED: Không thể đọc {tp}: {exc}"
            errors.append(msg)
            logger.error(msg)
            return {
                "skill_id": "SKL_01_DATA_PREP",
                "run_id": run_id,
                "status": "HALTED_CHECKPOINT",
                "artifacts": {},
                "reconciliation": {},
                "checkpoint_2_passed": False,
                "checkpoints": [{"checkpoint_id": "CP1_SCHEMA", "decision": "HALT", "message": msg}],
                "warnings": warnings,
                "errors": errors,
            }

        raw_file_dfs[tf] = tdf_raw.copy()
        source_row_counts[tf] = len(tdf_raw)

        # Apply exact schema mapping if defined for this file
        col_map = schema_mapping.get(tf)
        if col_map:
            tdf = tdf_raw.rename(columns=col_map)
        else:
            tdf = tdf_raw.copy()

        missing_cols = [c for c in REQUIRED_TX_COLUMNS if c not in tdf.columns]
        if missing_cols:
            msg = f"ERR_MISSING_REQUIRED_COLUMN: Tệp {tf} thiếu cột bắt buộc: {missing_cols}. Dừng xử lý và giữ nguyên kết quả hợp lệ trước đó."
            errors.append(msg)
            logger.error(msg)
            return {
                "skill_id": "SKL_01_DATA_PREP",
                "run_id": run_id,
                "status": "HALTED_CHECKPOINT",
                "artifacts": {},
                "reconciliation": {},
                "checkpoint_2_passed": False,
                "checkpoints": [{"checkpoint_id": "CP1_SCHEMA", "decision": "HALT", "message": msg}],
                "warnings": warnings,
                "errors": errors,
            }

        tdf = tdf[REQUIRED_TX_COLUMNS].copy()
        tdf["source_file"] = tf
        tdf["source_row"] = np.arange(1, len(tdf) + 1, dtype=int)
        tx_frames.append(tdf)

    checkpoints.append(
        {
            "checkpoint_id": "CP1_SCHEMA",
            "decision": "CONTINUE",
            "message": f"Đủ tệp, đủ 12 cột bắt buộc sau schema_mapping và khóa danh mục duy nhất ({source_row_counts}).",
        }
    )
    logger.info("CHECKPOINT 1 PASSED: %s", source_row_counts)

    # Create output directory ONLY after CP1 passes (protects previous valid outputs on CP1 failure)
    output_dir.mkdir(parents=True, exist_ok=True)
    if processed_mirror_dir is not None:
        processed_mirror_dir.mkdir(parents=True, exist_ok=True)

    valid_campus = set(df_units["campus_id"].tolist())
    valid_course = set(df_items["course_id"].tolist())
    valid_learner = set(df_parties["learner_id"].tolist())

    # ------------------------------------------------------------------
    # KHẢO SÁT CHẤT LƯỢNG TRƯỚC LÀM SẠCH (READ-ONLY)
    # ------------------------------------------------------------------
    dq_before = _profile_raw_files(raw_dir, raw_file_dfs, valid_campus, valid_course, valid_learner)
    dq_before_path = output_dir / "data_quality_before.csv"
    dq_before.to_csv(dq_before_path, index=False, encoding="utf-8-sig")

    # ------------------------------------------------------------------
    # HỢP NHẤT THÔ, CHUẨN HÓA, KHỬ TRÙNG & CÁCH LY
    # ------------------------------------------------------------------
    raw_tx = pd.concat(tx_frames, ignore_index=True)
    raw_rows = len(raw_tx)

    # Normalize key/text fields into helper columns (keep raw values intact for quarantine/dup traceability)
    norm_df = pd.DataFrame(index=raw_tx.index)
    norm_df["record_id"] = raw_tx["record_id"].str.strip().str.upper()
    norm_df["campus_id"] = raw_tx["campus_id"].str.strip().str.upper()
    norm_df["course_id"] = raw_tx["course_id"].str.strip().str.upper()
    norm_df["learner_id"] = raw_tx["learner_id"].str.strip().str.upper()
    norm_df["channel"] = raw_tx["channel"].str.strip().str.upper()
    norm_df["status"] = raw_tx["status"].str.strip().str.upper()

    # Parse dates & numbers strictly into native Python lists (avoid pandas NaN/float coercion)
    parsed_dates: List[Optional[str]] = []
    date_errors: List[Optional[str]] = []
    for v in raw_tx["record_date"]:
        d_str, d_err = _parse_date_strict(v)
        parsed_dates.append(d_str)
        date_errors.append(d_err)
    norm_df["record_date"] = parsed_dates

    qty_vals: List[Optional[int]] = [_parse_int_strict(v) for v in raw_tx["quantity"]]
    up_vals: List[Optional[Decimal]] = [_parse_decimal_strict(v) for v in raw_tx["unit_price"]]
    uc_vals: List[Optional[Decimal]] = [_parse_decimal_strict(v) for v in raw_tx["unit_cost"]]
    dr_vals: List[Optional[Decimal]] = [_parse_decimal_strict(v) for v in raw_tx["discount_rate"]]
    att_vals: List[Optional[Decimal]] = [_parse_decimal_strict(v) for v in raw_tx["attendance_pct"]]

    norm_df["quantity_val"] = [str(x) if x is not None else "NONE" for x in qty_vals]
    norm_df["unit_price_val"] = [str(x) if x is not None else "NONE" for x in up_vals]
    norm_df["unit_cost_val"] = [str(x) if x is not None else "NONE" for x in uc_vals]
    norm_df["discount_rate_val"] = [str(x) if x is not None else "NONE" for x in dr_vals]
    norm_df["attendance_pct_val"] = [str(x) if x is not None else "NONE" for x in att_vals]

    # Step A: Deduplication on normalized record_id (non-empty)
    # Check for business content conflicts among duplicate record_id groups
    dup_mask_all = (norm_df["record_id"] != "") & norm_df["record_id"].duplicated(keep=False)
    conflicting_rids: set = set()
    compare_cols = [
        "record_date",
        "campus_id",
        "course_id",
        "learner_id",
        "channel",
        "quantity_val",
        "unit_price_val",
        "unit_cost_val",
        "discount_rate_val",
        "status",
        "attendance_pct_val",
    ]
    if dup_mask_all.any():
        dup_sub = norm_df.loc[dup_mask_all, ["record_id"] + compare_cols].copy()
        for c in compare_cols:
            dup_sub[c] = dup_sub[c].astype(str)
        for rid, grp in dup_sub.groupby("record_id", sort=False):
            if len(grp[compare_cols].drop_duplicates()) > 1:
                conflicting_rids.add(rid)

    if conflicting_rids and strict_conflict_policy == "halt":
        msg = f"ERR_CONFLICTING_DUPLICATE: Phát hiện {len(conflicting_rids)} nhóm record_id trùng nhưng khác nội dung nghiệp vụ: {sorted(list(conflicting_rids))[:10]}"
        errors.append(msg)
        logger.error(msg)
        return {
            "skill_id": "SKL_01_DATA_PREP",
            "run_id": run_id,
            "status": "HALTED_CHECKPOINT",
            "artifacts": {},
            "reconciliation": {"conflicting_duplicate_groups": len(conflicting_rids)},
            "checkpoint_2_passed": False,
            "checkpoints": checkpoints + [{"checkpoint_id": "CP2_RECONCILIATION", "decision": "HALT", "message": msg}],
            "warnings": warnings,
            "errors": errors,
        }

    # Partition every single raw row into EXACTLY ONE bucket: clean, quarantine, or duplicates
    seen_valid_rids: set = set()
    prior_clean_df: Optional[pd.DataFrame] = None
    if run_mode == "replay_test" and existing_state_clean_csv is not None and existing_state_clean_csv.exists():
        prior_clean_df = pd.read_csv(existing_state_clean_csv, encoding="utf-8-sig")
        seen_valid_rids.update(prior_clean_df["record_id"].astype(str).str.strip().str.upper().tolist())
        logger.info("Replay mode loaded %d existing record_ids from state copy: %s", len(seen_valid_rids), existing_state_clean_csv)

    clean_records: List[Dict[str, Any]] = []
    quarantine_records: List[Dict[str, Any]] = []
    duplicate_records: List[Dict[str, Any]] = []

    for idx in range(raw_rows):
        raw_row = raw_tx.iloc[idx]
        n_row = norm_df.iloc[idx]
        rid = n_row["record_id"]

        # Conflict group quarantine if policy == quarantine_group
        if rid in conflicting_rids:
            q_rec = raw_row.to_dict()
            q_rec["record_id"] = rid
            q_rec["reason"] = "CONFLICTING_DUPLICATE_RECORD_ID"
            q_rec["error_category"] = "DUPLICATE_CONFLICT"
            quarantine_records.append(q_rec)
            continue

        # Exact/equivalent duplicate check (keep first occurrence, route subsequent to duplicates.csv)
        if rid != "":
            if rid in seen_valid_rids:
                d_rec = raw_row.to_dict()
                d_rec["record_id"] = rid
                d_rec["reason"] = "DUPLICATE_RECORD_ID_EQUIVALENT_CONTENT"
                d_rec["error_category"] = "DUPLICATE"
                duplicate_records.append(d_rec)
                continue
            seen_valid_rids.add(rid)

        # Validation rules (DATA_DICTIONARY Section 2 & 4)
        row_reasons: List[str] = []
        row_cats: List[str] = []

        if rid == "":
            row_reasons.append("MISSING_RECORD_ID")
            row_cats.append("MISSING_KEY")

        # Date validation
        d_str = parsed_dates[idx]
        d_err = date_errors[idx]
        if d_err is not None or d_str is None:
            row_reasons.append(d_err or "INVALID_DATE")
            row_cats.append("INVALID_DATE")
        else:
            if run_mode == "historical_2025":
                if not ("2025-01-01" <= d_str <= "2025-12-31"):
                    row_reasons.append(f"DATE_OUT_OF_HISTORICAL_2025_RANGE:{d_str}")
                    row_cats.append("INVALID_DATE")

        # Foreign keys
        cid = n_row["campus_id"]
        if cid == "":
            row_reasons.append("MISSING_CAMPUS_ID")
            row_cats.append("MISSING_KEY")
        elif cid not in valid_campus:
            row_reasons.append(f"INVALID_FK_CAMPUS_ID:{cid}")
            row_cats.append("INVALID_FOREIGN_KEY")

        course_id = n_row["course_id"]
        if course_id == "":
            row_reasons.append("MISSING_COURSE_ID")
            row_cats.append("MISSING_KEY")
        elif course_id not in valid_course:
            row_reasons.append(f"INVALID_FK_COURSE_ID:{course_id}")
            row_cats.append("INVALID_FOREIGN_KEY")

        learner_id = n_row["learner_id"]
        if learner_id == "":
            row_reasons.append("MISSING_LEARNER_ID")
            row_cats.append("MISSING_KEY")
        elif learner_id not in valid_learner:
            row_reasons.append(f"INVALID_FK_LEARNER_ID:{learner_id}")
            row_cats.append("INVALID_FOREIGN_KEY")

        # Domain enums
        ch = n_row["channel"]
        if ch == "" or ch not in VALID_CHANNELS:
            row_reasons.append(f"INVALID_CHANNEL:{ch}")
            row_cats.append("INVALID_DOMAIN")

        st = n_row["status"]
        if st == "" or st not in VALID_STATUSES:
            row_reasons.append(f"INVALID_STATUS:{st}")
            row_cats.append("INVALID_DOMAIN")

        # Numeric rules
        qty = qty_vals[idx]
        if qty is None:
            row_reasons.append(f"INVALID_QUANTITY_TYPE:{raw_row['quantity']}")
            row_cats.append("INVALID_NUMERIC")
        elif qty <= 0:
            row_reasons.append(f"QUANTITY_LE_ZERO:{qty}")
            row_cats.append("OUT_OF_RANGE")

        up = up_vals[idx]
        if up is None:
            row_reasons.append(f"INVALID_UNIT_PRICE:{raw_row['unit_price']}")
            row_cats.append("INVALID_NUMERIC")
        elif up < Decimal("0"):
            row_reasons.append(f"NEGATIVE_UNIT_PRICE:{up}")
            row_cats.append("OUT_OF_RANGE")

        uc = uc_vals[idx]
        if uc is None:
            row_reasons.append(f"INVALID_UNIT_COST:{raw_row['unit_cost']}")
            row_cats.append("INVALID_NUMERIC")
        elif uc < Decimal("0"):
            row_reasons.append(f"NEGATIVE_UNIT_COST:{uc}")
            row_cats.append("OUT_OF_RANGE")

        dr = dr_vals[idx]
        if dr is None:
            row_reasons.append(f"INVALID_DISCOUNT_RATE:{raw_row['discount_rate']}")
            row_cats.append("INVALID_NUMERIC")
        elif dr < Decimal("0") or dr > Decimal("1"):
            row_reasons.append(f"DISCOUNT_RATE_OUT_OF_RANGE:{dr}")
            row_cats.append("OUT_OF_RANGE")

        att = att_vals[idx]
        if att is None:
            row_reasons.append(f"INVALID_ATTENDANCE_PCT:{raw_row['attendance_pct']}")
            row_cats.append("INVALID_NUMERIC")
        elif att < Decimal("0") or att > Decimal("100"):
            row_reasons.append(f"ATTENDANCE_PCT_OUT_OF_RANGE:{att}")
            row_cats.append("OUT_OF_RANGE")

        if row_reasons:
            q_rec = raw_row.to_dict()
            q_rec["record_id"] = rid
            q_rec["reason"] = "; ".join(row_reasons)
            q_rec["error_category"] = "|".join(dict.fromkeys(row_cats))
            quarantine_records.append(q_rec)
        else:
            rev, cost, gp, gm = _compute_revenue_cost_profit(st, int(qty), up, uc, dr)
            month_str = d_str[:7]
            m_num = int(d_str[5:7])
            q_str = f"{d_str[:4]}-Q{(m_num - 1) // 3 + 1}"
            clean_records.append(
                {
                    "record_id": rid,
                    "record_date": d_str,
                    "month": month_str,
                    "quarter": q_str,
                    "campus_id": cid,
                    "course_id": course_id,
                    "learner_id": learner_id,
                    "channel": ch,
                    "quantity": int(qty),
                    "unit_price": float(up),
                    "unit_cost": float(uc),
                    "discount_rate": float(dr),
                    "status": st,
                    "attendance_pct": float(att),
                    "revenue": rev,
                    "cost": cost,
                    "gross_profit": gp,
                    "gross_margin": gm,
                    "source_file": raw_row["source_file"],
                    "source_row": int(raw_row["source_row"]),
                }
            )

    df_clean_batch = pd.DataFrame(clean_records)
    df_quarantine = pd.DataFrame(quarantine_records)
    df_duplicates = pd.DataFrame(duplicate_records)

    clean_rows = len(df_clean_batch)
    quarantine_rows = len(df_quarantine)
    duplicate_rows = len(df_duplicates)
    row_diff = raw_rows - (clean_rows + quarantine_rows + duplicate_rows)
    row_balance_ok = row_diff == 0

    if prior_clean_df is not None:
        # Merge newly validated replay records onto the state copy (preserving idempotency)
        base_cols = [c for c in prior_clean_df.columns if c not in ("is_outlier_flag", "outlier_reason")]
        if len(df_clean_batch) > 0:
            df_clean = pd.concat([prior_clean_df[base_cols], df_clean_batch[base_cols]], ignore_index=True)
        else:
            df_clean = prior_clean_df[base_cols].copy()
    else:
        df_clean = df_clean_batch

    logger.info(
        "Partition complete: raw=%d, clean=%d, quarantine=%d, duplicates=%d, diff=%d",
        raw_rows,
        clean_rows,
        quarantine_rows,
        duplicate_rows,
        row_diff,
    )

    if not row_balance_ok:
        msg = f"ERR_RECONCILIATION_FAILED: raw_rows ({raw_rows}) != clean ({clean_rows}) + quarantine ({quarantine_rows}) + duplicates ({duplicate_rows}), diff={row_diff}"
        errors.append(msg)
        logger.error(msg)
        return {
            "skill_id": "SKL_01_DATA_PREP",
            "run_id": run_id,
            "status": "HALTED_CHECKPOINT",
            "artifacts": {},
            "reconciliation": {
                "raw_rows": raw_rows,
                "clean_rows": clean_rows,
                "quarantine_rows": quarantine_rows,
                "duplicate_rows": duplicate_rows,
                "row_balance_ok": False,
            },
            "checkpoint_2_passed": False,
            "checkpoints": checkpoints + [{"checkpoint_id": "CP2_RECONCILIATION", "decision": "HALT", "message": msg}],
            "warnings": warnings,
            "errors": errors,
        }

    # ------------------------------------------------------------------
    # PHÁT HIỆN & GẮN CỜ NGOẠI LAI HỢP LỆ (GIỮ NGUYÊN, KHÔNG XÓA)
    # ------------------------------------------------------------------
    comp_rev = df_clean.loc[df_clean["status"] == "COMPLETED", "revenue"]
    q1_rev = float(comp_rev.quantile(0.25)) if len(comp_rev) else 0.0
    q3_rev = float(comp_rev.quantile(0.75)) if len(comp_rev) else 0.0
    iqr_rev = q3_rev - q1_rev
    upper_rev_fence = q3_rev + 1.5 * iqr_rev

    q1_qty = float(df_clean["quantity"].quantile(0.25)) if len(df_clean) else 0.0
    q3_qty = float(df_clean["quantity"].quantile(0.75)) if len(df_clean) else 0.0
    upper_qty_fence = q3_qty + 1.5 * (q3_qty - q1_qty)

    is_rev_outlier = (df_clean["status"] == "COMPLETED") & (df_clean["revenue"] > upper_rev_fence)
    is_qty_outlier = df_clean["quantity"] > upper_qty_fence
    df_clean["is_outlier_flag"] = is_rev_outlier | is_qty_outlier
    df_clean["outlier_reason"] = np.where(
        is_rev_outlier & is_qty_outlier,
        "HIGH_REVENUE_AND_QUANTITY",
        np.where(is_rev_outlier, "HIGH_REVENUE_IQR", np.where(is_qty_outlier, "HIGH_QUANTITY_IQR", "")),
    )

    outlier_count = int(df_clean["is_outlier_flag"].sum())
    if outlier_count > 0:
        warnings.append(
            f"WARN_VALID_OUTLIERS_RETAINED: Phát hiện {outlier_count} giao dịch ngoại lai hợp lệ (revenue > {upper_rev_fence:,.0f} VNĐ hoặc quantity > {upper_qty_fence:,.1f}). Đã gắn cờ và GIỮ NGUYÊN theo quy tắc từ điển."
        )

    # ------------------------------------------------------------------
    # XỬ LÝ EVENTS.CSV (71.824 DÒNG -> GỘP VỀ 1 DÒNG / RECORD_ID)
    # ------------------------------------------------------------------
    ev = df_events.copy()
    ev["event_id"] = ev["event_id"].str.strip().str.upper()
    ev["record_id"] = ev["record_id"].str.strip().str.upper()
    ev["event_type"] = ev["event_type"].str.strip().str.upper()
    ev["event_date"] = ev["event_date"].str.strip()
    ev["event_score_num"] = pd.to_numeric(ev["event_score"].str.strip(), errors="coerce")

    events_raw_rows = len(ev)
    events_dup_id = int(ev["event_id"].duplicated().sum())
    if events_dup_id > 0:
        ev = ev.drop_duplicates(subset=["event_id"], keep="first")

    df_events_agg = (
        ev.groupby("record_id", as_index=False)
        .agg(
            event_count=("event_id", "count"),
            event_score_mean=("event_score_num", "mean"),
            first_event_date=("event_date", "min"),
            last_event_date=("event_date", "max"),
        )
    )
    df_events_agg["event_score_mean"] = df_events_agg["event_score_mean"].round(6)
    assert not df_events_agg["record_id"].duplicated().any(), "events_aggregated phải duy nhất theo record_id"

    clean_rid_set = set(df_clean["record_id"].tolist())
    quarantine_rid_set = set(df_quarantine["record_id"].tolist()) if len(df_quarantine) else set()
    events_unique_rids = len(df_events_agg)
    events_matched_clean = int(df_events_agg["record_id"].isin(clean_rid_set).sum())
    events_on_quarantine = int(df_events_agg["record_id"].isin(quarantine_rid_set).sum())
    events_unmatched_other = events_unique_rids - events_matched_clean - events_on_quarantine

    # ------------------------------------------------------------------
    # HỢP NHẤT DANH MỤC (NHIỀU–MỘT) & EVENTS ĐÃ TỔNG HỢP
    # ------------------------------------------------------------------
    base_rows = len(df_clean)
    base_unique_rids = int(df_clean["record_id"].nunique())
    base_revenue = int(df_clean["revenue"].sum())
    join_validations: List[Dict[str, Any]] = []

    def _record_join_check(step_name: str, joined_df: pd.DataFrame, unmatched_cnt: int) -> None:
        r_after = len(joined_df)
        u_after = int(joined_df["record_id"].nunique())
        rev_after = int(joined_df["revenue"].sum())
        ok = (r_after == base_rows) and (u_after == base_unique_rids) and (rev_after == base_revenue)
        join_validations.append(
            {
                "join_step": step_name,
                "rows_before": base_rows,
                "rows_after": r_after,
                "unique_record_id_before": base_unique_rids,
                "unique_record_id_after": u_after,
                "revenue_before_vnd": base_revenue,
                "revenue_after_vnd": rev_after,
                "unmatched_keys": unmatched_cnt,
                "validation_passed": ok,
            }
        )

    # 1. Join units
    units_clean = df_units[["campus_id", "unit_name", "region"]].copy()
    df_int = df_clean.merge(units_clean, on="campus_id", how="left", validate="many_to_one")
    _record_join_check("clean LEFT JOIN units (campus_id)", df_int, int(df_int["region"].isna().sum()))

    # 2. Join items
    items_clean = df_items[["course_id", "item_name", "category", "standard_price", "sla_days"]].copy()
    items_clean["standard_price"] = pd.to_numeric(items_clean["standard_price"], errors="coerce")
    items_clean["sla_days"] = pd.to_numeric(items_clean["sla_days"], errors="coerce")
    df_int = df_int.merge(items_clean, on="course_id", how="left", validate="many_to_one")
    _record_join_check("integrated LEFT JOIN items (course_id)", df_int, int(df_int["category"].isna().sum()))

    # 3. Join parties
    parties_clean = df_parties[["learner_id", "segment"]].copy()
    df_int = df_int.merge(parties_clean, on="learner_id", how="left", validate="many_to_one")
    _record_join_check("integrated LEFT JOIN parties (learner_id)", df_int, int(df_int["segment"].isna().sum()))

    # 4. Join events_aggregated (NO events -> event_count=0, event_score_mean=NaN/empty)
    df_int = df_int.merge(df_events_agg, on="record_id", how="left", validate="one_to_one")
    no_event_tx = int(df_int["event_count"].isna().sum())
    df_int["event_count"] = df_int["event_count"].fillna(0).astype(int)
    # Keep event_score_mean as NaN (empty in CSV) when no events, per DATA_DICTIONARY Section 4.6
    _record_join_check("integrated LEFT JOIN events_aggregated (record_id)", df_int, no_event_tx)

    # ------------------------------------------------------------------
    # TẠO BẢNG TỔNG HỢP THÁNG–CƠ SỞ (MONTHLY_CAMPUS_SUMMARY) & NỐI TARGETS/CONTEXT
    # ------------------------------------------------------------------
    df_targets_num = df_targets.copy()
    df_targets_num["revenue_target"] = pd.to_numeric(df_targets_num["revenue_target"], errors="coerce")
    df_context_num = df_context.copy()
    df_context_num["promo_index"] = pd.to_numeric(df_context_num["promo_index"], errors="coerce")
    df_context_num["operating_days"] = pd.to_numeric(df_context_num["operating_days"], errors="coerce")

    df_int["is_completed"] = (df_int["status"] == "COMPLETED").astype(int)
    df_int["is_cancelled"] = (df_int["status"] == "CANCELLED").astype(int)
    df_int["is_returned"] = (df_int["status"] == "RETURNED").astype(int)
    df_int["completed_attendance_pct"] = np.where(df_int["status"] == "COMPLETED", df_int["attendance_pct"], np.nan)

    monthly_campus = (
        df_int.groupby(["month", "campus_id", "unit_name", "region"], as_index=False)
        .agg(
            total_tx=("record_id", "count"),
            completed_tx=("is_completed", "sum"),
            cancelled_tx=("is_cancelled", "sum"),
            returned_tx=("is_returned", "sum"),
            total_revenue=("revenue", "sum"),
            total_cost=("cost", "sum"),
            total_gross_profit=("gross_profit", "sum"),
            attendance_pct_mean=("completed_attendance_pct", "mean"),
            attendance_valid_count=("completed_attendance_pct", "count"),
            total_events=("event_count", "sum"),
        )
    )
    monthly_campus["gross_margin_ratio"] = np.where(
        monthly_campus["total_revenue"] > 0,
        monthly_campus["total_gross_profit"] / monthly_campus["total_revenue"],
        np.nan,
    )
    monthly_campus["aov"] = np.where(
        monthly_campus["completed_tx"] > 0,
        monthly_campus["total_revenue"] / monthly_campus["completed_tx"],
        np.nan,
    )

    # Drop temporary helper columns from df_int before saving
    df_int = df_int.drop(columns=["is_completed", "is_cancelled", "is_returned", "completed_attendance_pct"])

    # Join targets & context at (month, campus_id) grain
    mc_rows_before = len(monthly_campus)
    mc_rev_before = int(monthly_campus["total_revenue"].sum())
    mc_tx_before = int(monthly_campus["total_tx"].sum())

    monthly_campus = monthly_campus.merge(
        df_targets_num[["month", "campus_id", "revenue_target"]],
        on=["month", "campus_id"],
        how="left",
        validate="one_to_one",
    ).merge(
        df_context_num[["month", "campus_id", "promo_index", "operating_days"]],
        on=["month", "campus_id"],
        how="left",
        validate="one_to_one",
    )

    monthly_campus["target_attainment_ratio"] = np.where(
        monthly_campus["revenue_target"].notna() & (monthly_campus["revenue_target"] > 0),
        monthly_campus["total_revenue"] / monthly_campus["revenue_target"],
        np.nan,
    )

    mc_rev_after = int(monthly_campus["total_revenue"].sum())
    mc_tx_after = int(monthly_campus["total_tx"].sum())
    mc_target_unmatched = int(monthly_campus["revenue_target"].isna().sum())
    mc_join_ok = (len(monthly_campus) == mc_rows_before) and (mc_rev_after == mc_rev_before) and (mc_tx_after == mc_tx_before)

    join_validations.append(
        {
            "join_step": "monthly_campus_summary LEFT JOIN targets & context (month, campus_id)",
            "rows_before": mc_rows_before,
            "rows_after": len(monthly_campus),
            "unique_record_id_before": mc_tx_before,
            "unique_record_id_after": mc_tx_after,
            "revenue_before_vnd": mc_rev_before,
            "revenue_after_vnd": mc_rev_after,
            "unmatched_keys": mc_target_unmatched,
            "validation_passed": mc_join_ok,
        }
    )

    all_joins_ok = all(j["validation_passed"] for j in join_validations)
    if not all_joins_ok:
        msg = "ERR_JOIN_FANOUT: Phát hiện phép nối làm thay đổi số giao dịch hoặc tổng doanh thu."
        errors.append(msg)
        logger.error(msg)
        return {
            "skill_id": "SKL_01_DATA_PREP",
            "run_id": run_id,
            "status": "HALTED_CHECKPOINT",
            "artifacts": {},
            "reconciliation": {"row_balance_ok": row_balance_ok, "join_row_preserved": False, "join_revenue_preserved": False},
            "checkpoint_2_passed": False,
            "checkpoints": checkpoints + [{"checkpoint_id": "CP3_JOIN_VALIDATION", "decision": "HALT", "message": msg}],
            "warnings": warnings,
            "errors": errors,
        }

    checkpoints.append(
        {
            "checkpoint_id": "CP2_RECONCILIATION",
            "decision": "WARN" if outlier_count > 0 else "CONTINUE",
            "message": f"Đối soát khớp 100%: raw ({raw_rows}) = clean ({clean_rows}) + quarantine ({quarantine_rows}) + dup ({duplicate_rows}). Xung đột trùng mã: {len(conflicting_rids)}. Ngoại lai hợp lệ giữ lại: {outlier_count}.",
        }
    )
    checkpoints.append(
        {
            "checkpoint_id": "CP3_JOIN_VALIDATION",
            "decision": "WARN" if (no_event_tx > 0 or mc_target_unmatched > 0) else "CONTINUE",
            "message": f"Tất cả phép nối bảo toàn 100% số dòng ({base_rows}) và tổng doanh thu ({base_revenue:,} VNĐ). Giao dịch không có event: {no_event_tx}.",
        }
    )

    # ------------------------------------------------------------------
    # XUẤT TỆP ĐẦU RA CHÍNH THỨC
    # ------------------------------------------------------------------
    clean_path = output_dir / "clean.csv"
    quarantine_path = output_dir / "quarantine.csv"
    duplicates_path = output_dir / "duplicates.csv"
    events_agg_path = output_dir / "events_aggregated.csv"
    integrated_path = output_dir / "integrated_transactions.csv"
    monthly_campus_path = output_dir / "monthly_campus_summary.csv"
    reconciliation_path = output_dir / "reconciliation_report.csv"
    join_val_path = output_dir / "join_validation_report.csv"
    outlier_path = output_dir / "outlier_review.csv"
    dq_after_path = output_dir / "data_quality_after.csv"
    quality_json_path = output_dir / "data_quality_report.json"

    df_clean.to_csv(clean_path, index=False, encoding="utf-8-sig")
    df_quarantine.to_csv(quarantine_path, index=False, encoding="utf-8-sig")
    df_duplicates.to_csv(duplicates_path, index=False, encoding="utf-8-sig")
    df_events_agg.to_csv(events_agg_path, index=False, encoding="utf-8-sig")
    df_int.to_csv(integrated_path, index=False, encoding="utf-8-sig")
    monthly_campus.to_csv(monthly_campus_path, index=False, encoding="utf-8-sig")

    # Outlier review file
    df_outliers = df_int[df_int["is_outlier_flag"]].sort_values(by="revenue", ascending=False).copy()
    df_outliers["retention_explanation"] = (
        "Hợp lệ theo đầy đủ quy tắc từ điển (khóa ngoại hợp lệ, quantity>0, giá>=0, discount trong [0,1]); giữ lại để Task 3 (Ly) phân tích chi tiết."
    )
    df_outliers.to_csv(outlier_path, index=False, encoding="utf-8-sig")

    # Reconciliation report CSV
    reconcil_rows = []
    for tf, cnt in source_row_counts.items():
        reconcil_rows.append({"metric": f"raw_rows_{tf}", "value": cnt, "unit": "rows", "status": "INFO"})
    reconcil_rows.extend(
        [
            {"metric": "total_raw_rows", "value": raw_rows, "unit": "rows", "status": "INFO"},
            {"metric": "clean_rows", "value": clean_rows, "unit": "rows", "status": "INFO"},
            {"metric": "quarantine_rows", "value": quarantine_rows, "unit": "rows", "status": "INFO"},
            {"metric": "duplicate_rows", "value": duplicate_rows, "unit": "rows", "status": "INFO"},
            {"metric": "classified_total_rows", "value": clean_rows + quarantine_rows + duplicate_rows, "unit": "rows", "status": "INFO"},
            {"metric": "row_reconciliation_diff", "value": row_diff, "unit": "rows", "status": "PASS" if row_balance_ok else "FAIL"},
            {"metric": "clean_total_revenue_vnd", "value": base_revenue, "unit": "VND", "status": "INFO"},
            {"metric": "integrated_total_revenue_vnd", "value": int(df_int["revenue"].sum()), "unit": "VND", "status": "PASS"},
            {"metric": "monthly_campus_total_revenue_vnd", "value": mc_rev_after, "unit": "VND", "status": "PASS"},
            {"metric": "revenue_reconciliation_diff_vnd", "value": base_revenue - int(df_int["revenue"].sum()), "unit": "VND", "status": "PASS"},
        ]
    )
    pd.DataFrame(reconcil_rows).to_csv(reconciliation_path, index=False, encoding="utf-8-sig")
    pd.DataFrame(join_validations).to_csv(join_val_path, index=False, encoding="utf-8-sig")

    # Data quality AFTER cleaning
    dq_after_rows = []
    for col in df_int.columns:
        na_cnt = int(df_int[col].isna().sum())
        dq_after_rows.append(
            {
                "table": "integrated_transactions.csv",
                "column": col,
                "dtype": str(df_int[col].dtype),
                "total_rows": len(df_int),
                "null_count": na_cnt,
                "null_pct": round((na_cnt / len(df_int)) * 100, 4) if len(df_int) else 0.0,
                "unique_count": int(df_int[col].nunique(dropna=True)),
            }
        )
    pd.DataFrame(dq_after_rows).to_csv(dq_after_path, index=False, encoding="utf-8-sig")

    # Mirror clean/integrated/quarantine/duplicates to data/processed/ if requested
    if processed_mirror_dir is not None:
        df_clean.to_csv(processed_mirror_dir / "clean.csv", index=False, encoding="utf-8-sig")
        df_int.to_csv(processed_mirror_dir / "integrated_transactions.csv", index=False, encoding="utf-8-sig")
        df_int.to_csv(processed_mirror_dir / "integrated.csv", index=False, encoding="utf-8-sig")
        df_quarantine.to_csv(processed_mirror_dir / "quarantine.csv", index=False, encoding="utf-8-sig")
        df_duplicates.to_csv(processed_mirror_dir / "duplicates.csv", index=False, encoding="utf-8-sig")
        df_events_agg.to_csv(processed_mirror_dir / "events_aggregated.csv", index=False, encoding="utf-8-sig")
        monthly_campus.to_csv(processed_mirror_dir / "monthly_campus_summary.csv", index=False, encoding="utf-8-sig")

    # Quarantine breakdown by error_category and reason
    q_by_cat = df_quarantine["error_category"].value_counts().to_dict() if len(df_quarantine) else {}
    q_by_reason = df_quarantine["reason"].value_counts().head(20).to_dict() if len(df_quarantine) else {}
    status_dist = df_clean["status"].value_counts().to_dict() if len(df_clean) else {}

    duration_ms = int((time.perf_counter() - t0) * 1000)

    quality_summary = {
        "run_id": run_id,
        "run_mode": run_mode,
        "duration_ms": duration_ms,
        "manifest_checks": manifest_checks,
        "source_row_counts": source_row_counts,
        "reconciliation": {
            "raw_rows": raw_rows,
            "clean_rows": clean_rows,
            "quarantine_rows": quarantine_rows,
            "duplicate_rows": duplicate_rows,
            "row_balance_ok": row_balance_ok,
            "join_row_preserved": all_joins_ok,
            "join_revenue_preserved": all_joins_ok,
            "conflicting_duplicate_groups": len(conflicting_rids),
            "clean_total_revenue_vnd": base_revenue,
            "clean_total_gross_profit_vnd": int(df_clean["gross_profit"].sum()),
        },
        "clean_status_distribution": status_dist,
        "quarantine_by_category": q_by_cat,
        "quarantine_top_reasons": q_by_reason,
        "outliers": {
            "count": outlier_count,
            "upper_revenue_fence_vnd": round(upper_rev_fence, 2),
            "upper_quantity_fence": round(upper_qty_fence, 2),
            "max_revenue_vnd": int(comp_rev.max()) if len(comp_rev) else 0,
            "max_quantity": int(df_clean["quantity"].max()) if len(df_clean) else 0,
        },
        "events_summary": {
            "raw_events_rows": events_raw_rows,
            "duplicate_event_ids": events_dup_id,
            "unique_event_record_ids": events_unique_rids,
            "matched_clean_transactions": events_matched_clean,
            "events_on_quarantined_transactions": events_on_quarantine,
            "events_unmatched_other": events_unmatched_other,
            "clean_transactions_without_events": no_event_tx,
        },
        "join_validations": join_validations,
        "checkpoints": checkpoints,
        "warnings": warnings,
        "errors": errors,
    }
    quality_json_path.write_text(json.dumps(quality_summary, ensure_ascii=False, indent=2), encoding="utf-8")

    logger.info("=== COMPLETED SKL_01_DATA_PREP in %d ms | clean=%d | rev=%d VND ===", duration_ms, clean_rows, base_revenue)

    return {
        "skill_id": "SKL_01_DATA_PREP",
        "run_id": run_id,
        "status": "SUCCESS",
        "duration_ms": duration_ms,
        "artifacts": {
            "clean_csv": str(clean_path),
            "integrated_csv": str(integrated_path),
            "quarantine_csv": str(quarantine_path),
            "duplicates_csv": str(duplicates_path),
            "events_aggregated_csv": str(events_agg_path),
            "monthly_campus_summary_csv": str(monthly_campus_path),
            "quality_report_json": str(quality_json_path),
            "data_quality_before_csv": str(dq_before_path),
            "data_quality_after_csv": str(dq_after_path),
            "reconciliation_report_csv": str(reconciliation_path),
            "join_validation_report_csv": str(join_val_path),
            "outlier_review_csv": str(outlier_path),
        },
        "reconciliation": quality_summary["reconciliation"],
        "checkpoint_2_passed": True,
        "checkpoints": checkpoints,
        "warnings": warnings,
        "errors": errors,
    }
