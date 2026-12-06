"""
Học Mở – AI Business Diagnostic Agent Backend Server (Production Localhost & Cloud-Ready)
DA301 Đề 08 – Trung tâm đào tạo Học Mở (Nhóm 6).

Nguyên tắc Single Source of Truth:
- Gọi trực tiếp AnalyticsAgentOrchestrator và 4 Skills chính thức (SKL_01..SKL_04).
- Không hardcode số liệu, không tạo bộ công thức KPI riêng, không ghi đè dữ liệu gốc.
- Không để lộ đường dẫn nội bộ hệ thống trong phản hồi API.

Endpoints:
  GET    /                                        -> Frontend SPA (index.html)
  GET    /styles.css, /app.js                     -> Static Frontend assets
  GET    /api/v1/health                           -> Kiểm tra trạng thái hệ thống & dữ liệu gốc
  GET    /api/v1/upload/status?session_id=...     -> Trạng thái 9 file dữ liệu đã tải lên
  POST   /api/v1/upload                           -> Tải lên 1 hoặc nhiều file CSV & kiểm tra schema
  DELETE /api/v1/upload?session_id=...            -> Xóa phiên tải lên
  GET    /api/v1/runs                             -> Lịch sử các phiên chạy Agent
  POST   /api/v1/runs                             -> Khởi chạy Agent thật (async mặc định, sync=true cho test)
  GET    /api/v1/runs/{run_id}/status             -> Theo dõi tiến trình từng Skill & trạng thái CONTINUE/WARN/HALT
  GET    /api/v1/runs/{run_id}/results            -> Toàn bộ kết quả phân tích (Data Quality, EDA, KPI, Diagnosis, Log)
  GET    /api/v1/runs/{run_id}/filter             -> Lọc động & tính lại KPI theo quarter/channel/category/campus_id
  GET    /api/v1/runs/{run_id}/download/{path}    -> Tải xuống tệp kết quả thực tế (DOCX, CSV, PNG, JSON, LOG)
"""

from __future__ import annotations

import csv
import io
import json
import logging
import mimetypes
import os
import shutil
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, unquote, urlparse

import numpy as np
import pandas as pd

WEBSITE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = WEBSITE_DIR.parent
WORKSPACE_ROOT = PROJECT_ROOT.parent
PUBLIC_DIR = WEBSITE_DIR / "public"
IS_VERCEL = bool(os.environ.get("VERCEL"))
if IS_VERCEL:
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")
    _RUNTIME_BASE = Path("/tmp/hocmo_agent")
else:
    _RUNTIME_BASE = WEBSITE_DIR
UPLOADS_DIR = _RUNTIME_BASE / "uploads"
RUNS_DIR = _RUNTIME_BASE / "run_outputs"
WEB_LOGS_DIR = _RUNTIME_BASE / "logs"

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB per request

sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(WEBSITE_DIR))

from agent.orchestrator.orchestrator import AnalyticsAgentOrchestrator
from backend.report_exporter import export_run_docx_report
from skills.data_preparation.runner import REQUIRED_TX_COLUMNS

EXPECTED_FILES: Dict[str, Dict[str, Any]] = {
    "source_A.csv": {"required": True, "cols": REQUIRED_TX_COLUMNS, "desc": "Giao dịch nguồn A (schema chuẩn 12 cột)"},
    "source_B.csv": {"required": True, "cols": [f"src_{c}" for c in REQUIRED_TX_COLUMNS], "desc": "Giao dịch nguồn B (ánh xạ schema_mapping.json)"},
    "units.csv": {"required": True, "cols": ["campus_id", "unit_name", "region"], "desc": "Danh mục 30 cơ sở"},
    "items.csv": {"required": True, "cols": ["course_id", "item_name", "category", "standard_price", "sla_days"], "desc": "Danh mục 120 khóa học"},
    "parties.csv": {"required": True, "cols": ["learner_id", "segment"], "desc": "Danh mục 6.000 học viên"},
    "targets.csv": {"required": True, "cols": ["month", "campus_id", "revenue_target"], "desc": "Chỉ tiêu tháng–cơ sở 2025"},
    "context.csv": {"required": True, "cols": ["month", "campus_id", "promo_index", "operating_days"], "desc": "Bối cảnh khuyến mại & ngày hoạt động"},
    "events.csv": {"required": True, "cols": ["event_id", "record_id", "event_type", "event_date", "event_score"], "desc": "Nhật ký tương tác học tập (71.824 dòng)"},
    "replay_batch.csv": {"required": False, "cols": REQUIRED_TX_COLUMNS, "desc": "Lô kiểm thử nạp lại 01/2026 (tùy chọn)"},
}

STAGE_LABELS = {
    "QUEUED": "Chờ xử lý",
    "VALIDATING": "Đang kiểm tra dữ liệu",
    "SKL_01_DATA_PREP": "Đang làm sạch & hợp nhất dữ liệu (SKL_01)",
    "SKL_02_EDA": "Đang chạy phân tích khám phá EDA (SKL_02)",
    "SKL_03_KPI": "Đang tính toán KPI chuẩn từ điển (SKL_03)",
    "SKL_04_DIAGNOSIS": "Đang chẩn đoán kinh doanh & kiểm định (SKL_04)",
    "EXPORTING_DOCX": "Đang xuất báo cáo tổng hợp DOCX",
    "COMPLETED": "Đã hoàn thành",
    "COMPLETED_WITH_WARN": "Đã hoàn thành (Có cảnh báo WARN)",
    "HALTED_CHECKPOINT": "Dừng để kiểm tra (HALT)",
    "FAILED": "Thất bại (FAILED)",
}

# Thread-safe in-memory status cache synced to run_meta.json
_RUN_LOCK = threading.Lock()
_ACTIVE_RUNS: Dict[str, Dict[str, Any]] = {}


def _setup_web_logger() -> logging.Logger:
    logger = logging.getLogger("HOCMO_WEB")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        try:
            WEB_LOGS_DIR.mkdir(parents=True, exist_ok=True)
            handler: logging.Handler = logging.FileHandler(WEB_LOGS_DIR / "website_server.log", encoding="utf-8")
        except OSError:
            handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
        logger.addHandler(handler)
    return logger


WEB_LOG = _setup_web_logger()


def resolve_raw_dir() -> Path:
    for c in (WORKSPACE_ROOT / "Du_lieu" / "De_08", PROJECT_ROOT / "data" / "raw", WORKSPACE_ROOT):
        if (c / "source_A.csv").exists() and (c / "source_B.csv").exists():
            return c
    raise FileNotFoundError("Không tìm thấy thư mục dữ liệu gốc Đề 08.")


def _validate_csv_file(path: Path, expected_name: str) -> Dict[str, Any]:
    """Kiểm tra nhanh cấu trúc cột, số dòng, giá trị thiếu cơ bản của 1 file CSV tải lên."""
    spec = EXPECTED_FILES.get(expected_name)
    size_bytes = path.stat().st_size
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as fp:
            reader = csv.reader(fp)
            header = next(reader, [])
            row_count = 0
            empty_cells = 0
            for row in reader:
                row_count += 1
                if row_count <= 2000:
                    empty_cells += sum(1 for cell in row if cell.strip() == "")
    except Exception as exc:
        return {
            "filename": expected_name,
            "size_bytes": size_bytes,
            "valid": False,
            "rows": 0,
            "cols": 0,
            "missing_columns": [],
            "error": f"Không đọc được CSV UTF-8: {exc}",
        }

    missing_cols: List[str] = []
    if spec:
        missing_cols = [c for c in spec["cols"] if c not in header]
        # Allow standard column names for source_B too if user uploaded already-mapped CSV
        if expected_name == "source_B.csv" and missing_cols:
            alt_missing = [c for c in REQUIRED_TX_COLUMNS if c not in header]
            if not alt_missing:
                missing_cols = []

    return {
        "filename": expected_name,
        "size_bytes": size_bytes,
        "valid": len(missing_cols) == 0 and row_count > 0,
        "rows": row_count,
        "cols": len(header),
        "columns_found": header,
        "missing_columns": missing_cols,
        "sample_empty_cells": empty_cells,
        "error": "" if not missing_cols else f"Thiếu cột bắt buộc: {', '.join(missing_cols)}",
    }


def _get_session_status(session_id: str, use_workspace_fallback: bool = True) -> Dict[str, Any]:
    sess_dir = UPLOADS_DIR / session_id
    uploaded: Dict[str, Dict[str, Any]] = {}
    if sess_dir.exists():
        for f in sess_dir.glob("*.csv"):
            uploaded[f.name] = _validate_csv_file(f, f.name)

    raw_dir = resolve_raw_dir()
    files_report = []
    missing_required = []
    schema_errors = []

    for fname, spec in EXPECTED_FILES.items():
        if fname in uploaded:
            info = uploaded[fname]
            source = "uploaded"
            if not info["valid"]:
                schema_errors.append(f"{fname}: {info['error']}")
        elif use_workspace_fallback and (raw_dir / fname).exists():
            p = raw_dir / fname
            info = {"filename": fname, "size_bytes": p.stat().st_size, "valid": True, "rows": None, "cols": len(spec["cols"]), "missing_columns": [], "error": ""}
            source = "workspace_preset"
        else:
            info = {"filename": fname, "size_bytes": 0, "valid": False, "rows": 0, "cols": 0, "missing_columns": spec["cols"], "error": "Chưa tải lên"}
            source = "missing"
            if spec["required"]:
                missing_required.append(fname)

        files_report.append({
            "filename": fname,
            "required": spec["required"],
            "description": spec["desc"],
            "source": source,
            **info,
        })

    return {
        "session_id": session_id,
        "uploaded_count": len(uploaded),
        "ready_to_run": len(missing_required) == 0 and len(schema_errors) == 0,
        "missing_required_files": missing_required,
        "schema_errors": schema_errors,
        "files": files_report,
    }


def _save_run_meta(run_id: str, run_dir: Path, meta: Dict[str, Any]) -> None:
    with _RUN_LOCK:
        _ACTIVE_RUNS[run_id] = dict(meta)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "run_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def _execute_pipeline_job(
    run_id: str,
    run_dir: Path,
    run_mode: str,
    session_id: Optional[str],
    use_workspace_fallback: bool,
    dimensions: List[str],
) -> None:
    """Chạy thật AnalyticsAgentOrchestrator + 4 Skills và cập nhật tiến độ từng giai đoạn."""
    t_start = time.perf_counter()
    meta: Dict[str, Any] = {
        "run_id": run_id,
        "run_mode": run_mode,
        "data_source": f"upload_session:{session_id}" if session_id else "workspace_preset_de08",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "RUNNING",
        "stage_code": "VALIDATING",
        "stage_label": STAGE_LABELS["VALIDATING"],
        "progress_pct": 5,
        "completed_skills": [],
        "skill_durations_ms": {},
        "total_duration_ms": 0,
        "hitl_status": "CONTINUE",
        "checkpoints": [],
        "warnings": [],
        "errors": [],
        "kpi_preview": {},
    }
    _save_run_meta(run_id, run_dir, meta)

    try:
        raw_base = resolve_raw_dir()
        effective_raw_dir = raw_base
        replay_file: Optional[str] = None
        existing_state_clean: Optional[str] = None

        # If user uploaded files in a session, assemble isolated input folder without touching raw_base
        if session_id:
            sess_dir = UPLOADS_DIR / session_id
            staged_input = run_dir / "_staged_input"
            staged_input.mkdir(parents=True, exist_ok=True)
            for meta_f in ("schema_mapping.json", "manifest.json"):
                if (raw_base / meta_f).exists():
                    shutil.copy2(raw_base / meta_f, staged_input / meta_f)
            # Copy required workspace files ONLY if fallback enabled
            for fname, spec in EXPECTED_FILES.items():
                up_f = sess_dir / fname
                if up_f.exists():
                    shutil.copy2(up_f, staged_input / fname)
                elif use_workspace_fallback and (raw_base / fname).exists():
                    shutil.copy2(raw_base / fname, staged_input / fname)
            effective_raw_dir = staged_input

            if run_mode == "replay_test":
                cand_rep = staged_input / "replay_batch.csv"
                if cand_rep.exists():
                    replay_file = str(cand_rep)
                else:
                    # Pick any single uploaded csv
                    up_csvs = list(sess_dir.glob("*.csv"))
                    if up_csvs:
                        replay_file = str(up_csvs[0])
                clean_hist = PROJECT_ROOT / "data" / "processed" / "clean.csv"
                if clean_hist.exists():
                    existing_state_clean = str(clean_hist)
        elif run_mode == "replay_test":
            replay_file = str(raw_base / "replay_batch.csv")
            clean_hist = PROJECT_ROOT / "data" / "processed" / "clean.csv"
            if clean_hist.exists():
                existing_state_clean = str(clean_hist)

        orch = AnalyticsAgentOrchestrator(
            config_path=PROJECT_ROOT / "agent" / "config" / "agent_config.json",
            log_dir=WEB_LOGS_DIR,
        )
        orch.register_default_skills()

        order = ["SKL_01_DATA_PREP"] if run_mode == "replay_test" else [
            "SKL_01_DATA_PREP",
            "SKL_02_EDA",
            "SKL_03_KPI",
            "SKL_04_DIAGNOSIS",
        ]
        pct_map = {"SKL_01_DATA_PREP": 25, "SKL_02_EDA": 50, "SKL_03_KPI": 72, "SKL_04_DIAGNOSIS": 88}

        # Run step-by-step via Orchestrator's own _build_skill_payload & registry (true Single Source of Truth)
        from agent.orchestrator.orchestrator import PipelineState
        p_state = PipelineState(run_id=run_id, run_mode=run_mode, status="RUNNING")

        for skill_id in order:
            meta["stage_code"] = skill_id
            meta["stage_label"] = STAGE_LABELS.get(skill_id, skill_id)
            meta["progress_pct"] = pct_map.get(skill_id, 50)
            _save_run_meta(run_id, run_dir, meta)

            payload = orch._build_skill_payload(
                skill_id, run_id, effective_raw_dir, run_dir, run_mode, replay_file, existing_state_clean, dimensions, p_state
            )
            t_skl = time.perf_counter()
            res = orch._skill_registry[skill_id](payload)
            dur = int((time.perf_counter() - t_skl) * 1000)

            p_state.skill_outputs[skill_id] = res
            meta["skill_durations_ms"][skill_id] = dur
            meta["warnings"].extend(res.get("warnings", []))
            if "checkpoints" in res:
                meta["checkpoints"].extend(res["checkpoints"])

            if res.get("status") != "SUCCESS":
                meta["status"] = "HALTED_CHECKPOINT" if res.get("status") == "HALTED_CHECKPOINT" else "FAILED"
                meta["stage_code"] = meta["status"]
                meta["stage_label"] = STAGE_LABELS.get(meta["status"], meta["status"])
                meta["hitl_status"] = "HALT"
                meta["errors"].extend(res.get("errors", []))
                meta["total_duration_ms"] = int((time.perf_counter() - t_start) * 1000)
                _save_run_meta(run_id, run_dir, meta)
                WEB_LOG.warning("Run %s halted at %s: %s", run_id, skill_id, meta["errors"])
                return

            meta["completed_skills"].append(skill_id)
            _save_run_meta(run_id, run_dir, meta)

        # Export real per-run DOCX report
        meta["stage_code"] = "EXPORTING_DOCX"
        meta["stage_label"] = STAGE_LABELS["EXPORTING_DOCX"]
        meta["progress_pct"] = 95
        _save_run_meta(run_id, run_dir, meta)
        export_run_docx_report(run_id, run_dir)

        # Populate KPI preview from actual output JSON
        kpi_json = run_dir / "03_kpi" / "kpi_overall.json"
        dq_json = run_dir / "01_data_prep" / "data_quality_report.json"
        if dq_json.exists():
            dq_d = json.loads(dq_json.read_text(encoding="utf-8"))
            meta["kpi_preview"]["raw_rows"] = dq_d["reconciliation"]["raw_rows"]
            meta["kpi_preview"]["clean_rows"] = dq_d["reconciliation"]["clean_rows"]
            meta["kpi_preview"]["revenue_vnd"] = dq_d["reconciliation"]["clean_total_revenue_vnd"]
        if kpi_json.exists():
            kd = json.loads(kpi_json.read_text(encoding="utf-8"))["full_year_2025"]
            meta["kpi_preview"].update({
                "revenue_vnd": kd["revenue_vnd"],
                "gross_profit_vnd": kd["gross_profit_vnd"],
                "gross_margin_pct": kd["gross_margin_pct"],
                "aov_vnd": kd["aov_vnd"],
                "target_attainment_pct": kd["target_attainment_pct"],
                "attendance_pct_mean": kd["attendance_pct_mean"],
            })

        has_warn = len(meta["warnings"]) > 0 or any(c.get("decision") == "WARN" for c in meta["checkpoints"])
        meta["hitl_status"] = "WARN" if has_warn else "CONTINUE"
        meta["status"] = "COMPLETED"
        meta["stage_code"] = "COMPLETED_WITH_WARN" if has_warn else "COMPLETED"
        meta["stage_label"] = STAGE_LABELS[meta["stage_code"]]
        meta["progress_pct"] = 100
        meta["total_duration_ms"] = int((time.perf_counter() - t_start) * 1000)
        _save_run_meta(run_id, run_dir, meta)
        WEB_LOG.info("Run %s COMPLETED in %d ms (hitl=%s)", run_id, meta["total_duration_ms"], meta["hitl_status"])

    except Exception as exc:
        meta["status"] = "FAILED"
        meta["stage_code"] = "FAILED"
        meta["stage_label"] = STAGE_LABELS["FAILED"]
        meta["hitl_status"] = "HALT"
        meta["errors"].append(f"ERR_INTERNAL_PIPELINE: {type(exc).__name__}: {exc}")
        meta["total_duration_ms"] = int((time.perf_counter() - t_start) * 1000)
        _save_run_meta(run_id, run_dir, meta)
        WEB_LOG.exception("Run %s failed unexpectedly", run_id)


def _read_csv_records(path: Path, limit: int = 500) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    df = pd.read_csv(path, encoding="utf-8-sig").head(limit)
    return json.loads(df.to_json(orient="records", force_ascii=False))


def _build_full_results(run_id: str, run_dir: Path, meta: Dict[str, Any]) -> Dict[str, Any]:
    res: Dict[str, Any] = {"run_id": run_id, "state": meta, "downloads": [], "charts": []}
    prep_dir = run_dir / "01_data_prep"
    eda_dir = run_dir / "02_eda"
    kpi_dir = run_dir / "03_kpi"
    diag_dir = run_dir / "04_diagnosis"

    if (prep_dir / "data_quality_report.json").exists():
        res["data_quality"] = json.loads((prep_dir / "data_quality_report.json").read_text(encoding="utf-8"))
    if (eda_dir / "eda_summary_stats.json").exists():
        res["eda_summary"] = json.loads((eda_dir / "eda_summary_stats.json").read_text(encoding="utf-8"))
    if (eda_dir / "eda_correlation.json").exists():
        res["eda_correlation"] = json.loads((eda_dir / "eda_correlation.json").read_text(encoding="utf-8"))
    if (eda_dir / "eda_outliers.json").exists():
        res["eda_outliers"] = json.loads((eda_dir / "eda_outliers.json").read_text(encoding="utf-8"))
    if (eda_dir / "monthly_revenue_eda.csv").exists():
        res["eda_monthly"] = _read_csv_records(eda_dir / "monthly_revenue_eda.csv")
    if (eda_dir / "group_comparison.csv").exists():
        res["eda_groups"] = _read_csv_records(eda_dir / "group_comparison.csv")
    if (kpi_dir / "kpi_overall.json").exists():
        res["kpi_overall"] = json.loads((kpi_dir / "kpi_overall.json").read_text(encoding="utf-8"))
    if (kpi_dir / "core_kpi_results.csv").exists():
        res["kpi_core_table"] = _read_csv_records(kpi_dir / "core_kpi_results.csv")
    if (kpi_dir / "additional_kpi_results.csv").exists():
        res["kpi_additional_table"] = _read_csv_records(kpi_dir / "additional_kpi_results.csv")
    if (diag_dir / "revenue_decomposition.json").exists():
        res["revenue_decomposition"] = json.loads((diag_dir / "revenue_decomposition.json").read_text(encoding="utf-8"))
    if (diag_dir / "revenue_decomposition_campus.csv").exists():
        res["revenue_decomposition_campus"] = _read_csv_records(diag_dir / "revenue_decomposition_campus.csv", 50)
    if (diag_dir / "channel_attendance_mix.json").exists():
        res["channel_participation"] = json.loads((diag_dir / "channel_attendance_mix.json").read_text(encoding="utf-8"))
    if (diag_dir / "diagnosis_report.json").exists():
        res["diagnosis"] = json.loads((diag_dir / "diagnosis_report.json").read_text(encoding="utf-8"))

    # Filter options from integrated_transactions.csv
    int_csv = prep_dir / "integrated_transactions.csv"
    if int_csv.exists():
        try:
            df_f = pd.read_csv(int_csv, usecols=["quarter", "channel", "category", "campus_id", "unit_name"], encoding="utf-8-sig")
            res["filter_options"] = {
                "quarters": sorted(df_f["quarter"].dropna().unique().tolist()),
                "channels": sorted(df_f["channel"].dropna().unique().tolist()),
                "categories": sorted(df_f["category"].dropna().unique().tolist()),
                "campuses": sorted(df_f["campus_id"].dropna().unique().tolist()),
            }
        except Exception:
            pass

    # Execution log tail
    log_p = run_dir / "pipeline.log"
    if log_p.exists():
        res["log_lines"] = log_p.read_text(encoding="utf-8", errors="replace").splitlines()[-120:]

    # Real downloadable files (no internal paths leaked!)
    for folder in (run_dir, prep_dir, eda_dir, kpi_dir, diag_dir, eda_dir / "charts", diag_dir / "charts"):
        if not folder.exists():
            continue
        for f in sorted(folder.iterdir()):
            if f.is_file() and f.suffix.lower() in (".docx", ".csv", ".png", ".json", ".md", ".log") and not f.name.startswith("run_meta"):
                rel = str(f.relative_to(run_dir)).replace("\\", "/")
                item = {"name": f.name, "path": rel, "ext": f.suffix.lower().lstrip("."), "bytes": f.stat().st_size}
                res["downloads"].append(item)
                if f.suffix.lower() == ".png":
                    res["charts"].append(item)

    return res


def _filter_run_data(run_dir: Path, params: Dict[str, List[str]]) -> Dict[str, Any]:
    """Lọc động & tính lại KPI thực tế trực tiếp trên integrated_transactions.csv của phiên chạy."""
    int_csv = run_dir / "01_data_prep" / "integrated_transactions.csv"
    if not int_csv.exists():
        return {"error": "Phiên chạy chưa có dữ liệu integrated_transactions.csv để lọc."}

    df = pd.read_csv(int_csv, encoding="utf-8-sig")
    q = (params.get("quarter") or ["ALL"])[0]
    ch = (params.get("channel") or ["ALL"])[0]
    cat = (params.get("category") or ["ALL"])[0]
    camp = (params.get("campus_id") or ["ALL"])[0]

    if q != "ALL":
        df = df[df["quarter"] == q]
    if ch != "ALL":
        df = df[df["channel"] == ch]
    if cat != "ALL":
        df = df[df["category"] == cat]
    if camp != "ALL":
        df = df[df["campus_id"] == camp]

    comp = df[df["status"] == "COMPLETED"]
    n_tot = int(len(df))
    n_comp = int(len(comp))
    rev = int(df["revenue"].sum())
    gp = int(df["gross_profit"].sum())
    gm = round((gp / rev) * 100.0, 2) if rev > 0 else None
    aov = round(rev / n_comp, 2) if n_comp > 0 else None
    att = round(float(comp["attendance_pct"].mean()), 2) if n_comp > 0 else None
    disc = round(float(comp["discount_rate"].mean()) * 100.0, 2) if n_comp > 0 else None

    by_ch = (
        comp.groupby("channel", as_index=False)
        .agg(completed_tx=("record_id", "count"), revenue_vnd=("revenue", "sum"), gross_profit_vnd=("gross_profit", "sum"), attendance_mean=("attendance_pct", "mean"))
        .to_dict(orient="records")
        if n_comp > 0
        else []
    )
    by_cat = (
        comp.groupby("category", as_index=False)
        .agg(completed_tx=("record_id", "count"), revenue_vnd=("revenue", "sum"), gross_profit_vnd=("gross_profit", "sum"), attendance_mean=("attendance_pct", "mean"))
        .to_dict(orient="records")
        if n_comp > 0
        else []
    )

    return {
        "filters": {"quarter": q, "channel": ch, "category": cat, "campus_id": camp},
        "summary": {
            "total_tx": n_tot,
            "completed_tx": n_comp,
            "revenue_vnd": rev,
            "gross_profit_vnd": gp,
            "gross_margin_pct": gm,
            "aov_vnd": aov,
            "attendance_pct_mean": att,
            "discount_rate_mean_pct": disc,
        },
        "by_channel": by_ch,
        "by_category": by_cat,
    }


def _list_runs() -> List[Dict[str, Any]]:
    runs = []
    if RUNS_DIR.exists():
        for d in sorted(RUNS_DIR.iterdir(), reverse=True):
            mp = d / "run_meta.json"
            if d.is_dir() and mp.exists():
                try:
                    runs.append(json.loads(mp.read_text(encoding="utf-8")))
                except Exception:
                    pass
    return runs[:30]


class AgentWebHandler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, obj: Any) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.end_headers()
        self.wfile.write(raw)

    def _send_file(self, path: Path, as_attachment: bool = False) -> None:
        if not path.exists() or not path.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Không tìm thấy tệp yêu cầu."})
            return
        ctype, _ = mimetypes.guess_type(str(path))
        if not ctype:
            ctype = "application/octet-stream"
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        if as_attachment:
            self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args) -> None:
        WEB_LOG.info("%s - %s", self.address_string(), format % args)

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.end_headers()

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/v1/upload":
            qs = parse_qs(parsed.query)
            sid = (qs.get("session_id") or [""])[0]
            if sid and ".." not in sid:
                d = UPLOADS_DIR / sid
                if d.exists():
                    shutil.rmtree(d, ignore_errors=True)
            self._send_json(HTTPStatus.OK, {"cleared": True, "session_id": sid})
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint DELETE không tồn tại."})

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        qs = parse_qs(parsed.query)

        # Static Frontend
        if path in ("/", "/index.html"):
            self._send_file(PUBLIC_DIR / "index.html")
            return
        if path in ("/styles.css", "/app.js"):
            self._send_file(PUBLIC_DIR / path.lstrip("/"))
            return

        if path == "/api/v1/health":
            raw_ok = False
            try:
                resolve_raw_dir()
                raw_ok = True
            except Exception:
                pass
            self._send_json(HTTPStatus.OK, {
                "status": "OK",
                "service": "Học Mở – AI Business Diagnostic Agent",
                "version": "2.0.0",
                "workspace_dataset_ready": raw_ok,
                "skills": ["SKL_01_DATA_PREP", "SKL_02_EDA", "SKL_03_KPI", "SKL_04_DIAGNOSIS"],
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            })
            return

        if path == "/api/v1/upload/status":
            sid = (qs.get("session_id") or ["default"])[0]
            fb = (qs.get("fallback") or ["true"])[0].lower() == "true"
            self._send_json(HTTPStatus.OK, _get_session_status(sid, use_workspace_fallback=fb))
            return

        if path == "/api/v1/runs":
            self._send_json(HTTPStatus.OK, {"runs": _list_runs()})
            return

        if path.startswith("/api/v1/runs/"):
            parts = path.strip("/").split("/")
            if len(parts) < 5:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "URL run không hợp lệ."})
                return
            run_id = parts[3]
            if ".." in run_id:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "run_id không hợp lệ."})
                return
            run_dir = RUNS_DIR / run_id
            action = parts[4]

            if action == "status":
                with _RUN_LOCK:
                    if run_id in _ACTIVE_RUNS:
                        self._send_json(HTTPStatus.OK, _ACTIVE_RUNS[run_id])
                        return
                mp = run_dir / "run_meta.json"
                if mp.exists():
                    self._send_json(HTTPStatus.OK, json.loads(mp.read_text(encoding="utf-8")))
                    return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Không tìm thấy phiên chạy: {run_id}"})
                return

            if action == "results":
                mp = run_dir / "run_meta.json"
                if not mp.exists():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Không tìm thấy phiên chạy: {run_id}"})
                    return
                meta = json.loads(mp.read_text(encoding="utf-8"))
                self._send_json(HTTPStatus.OK, _build_full_results(run_id, run_dir, meta))
                return

            if action == "filter":
                self._send_json(HTTPStatus.OK, _filter_run_data(run_dir, qs))
                return

            if action == "download" and len(parts) >= 6:
                rel = "/".join(parts[5:])
                if ".." in rel:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Đường dẫn tải xuống không hợp lệ."})
                    return
                target = (run_dir / rel).resolve()
                if not str(target).startswith(str(run_dir.resolve())):
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "Truy cập bị từ chối."})
                    return
                as_attach = target.suffix.lower() != ".png"
                self._send_file(target, as_attachment=as_attach)
                return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Endpoint không tồn tại: {path}"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        clen = int(self.headers.get("Content-Length", "0"))
        if clen > MAX_UPLOAD_BYTES:
            self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Dung lượng tải lên vượt giới hạn 25 MB."})
            return
        body = self.rfile.read(clen) if clen > 0 else b"{}"

        if path == "/api/v1/upload":
            try:
                data = json.loads(body.decode("utf-8"))
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"JSON tải lên không hợp lệ: {exc}"})
                return

            session_id = str(data.get("session_id") or f"sess_{uuid.uuid4().hex[:8]}")
            if ".." in session_id:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "session_id không hợp lệ."})
                return
            use_fallback = bool(data.get("use_workspace_fallback", True))
            files_in = data.get("files")
            if files_in is None and "filename" in data:
                files_in = [{"filename": data["filename"], "content": data.get("content", "")}]
            if not files_in:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Không có tệp nào được gửi lên."})
                return

            sess_dir = UPLOADS_DIR / session_id
            sess_dir.mkdir(parents=True, exist_ok=True)
            saved_results = []
            for item in files_in:
                fname = Path(str(item.get("filename", ""))).name
                if not fname.lower().endswith(".csv"):
                    saved_results.append({"filename": fname, "valid": False, "error": "Chỉ chấp nhận tệp .csv"})
                    continue
                content = str(item.get("content", ""))
                dest = sess_dir / fname
                dest.write_text(content, encoding="utf-8-sig")
                saved_results.append(_validate_csv_file(dest, fname))

            status_summary = _get_session_status(session_id, use_workspace_fallback=use_fallback)
            status_summary["just_uploaded"] = saved_results
            self._send_json(HTTPStatus.OK, status_summary)
            return

        if path == "/api/v1/runs":
            try:
                req = json.loads(body.decode("utf-8")) if body else {}
            except Exception:
                req = {}

            run_mode = str(req.get("run_mode", "historical_2025"))
            session_id = req.get("session_id")
            use_fallback = bool(req.get("use_workspace_fallback", True))
            sync_exec = bool(req.get("sync", False))
            dimensions = req.get("dimensions") or ["channel", "category", "region", "campus_id", "segment"]

            run_id = f"run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
            run_dir = RUNS_DIR / run_id
            run_dir.mkdir(parents=True, exist_ok=True)

            if sync_exec:
                _execute_pipeline_job(run_id, run_dir, run_mode, session_id, use_fallback, dimensions)
                meta = json.loads((run_dir / "run_meta.json").read_text(encoding="utf-8"))
                code = HTTPStatus.OK if meta["status"] == "COMPLETED" else HTTPStatus.UNPROCESSABLE_ENTITY
                self._send_json(code, _build_full_results(run_id, run_dir, meta))
                return

            # Async background execution for real-time progress polling on UI
            init_meta = {
                "run_id": run_id,
                "run_mode": run_mode,
                "status": "RUNNING",
                "stage_code": "QUEUED",
                "stage_label": STAGE_LABELS["QUEUED"],
                "progress_pct": 2,
                "completed_skills": [],
                "checkpoints": [],
                "warnings": [],
                "errors": [],
            }
            _save_run_meta(run_id, run_dir, init_meta)
            worker = threading.Thread(
                target=_execute_pipeline_job,
                args=(run_id, run_dir, run_mode, session_id, use_fallback, dimensions),
                daemon=True,
            )
            worker.start()
            self._send_json(HTTPStatus.ACCEPTED, {"run_id": run_id, "status": "RUNNING", "stage_label": STAGE_LABELS["QUEUED"]})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Endpoint POST không tồn tại: {path}"})


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    WEB_LOGS_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((host, port), AgentWebHandler)
    print(f"============================================================")
    print(f" HOC MO - AI BUSINESS DIAGNOSTIC AGENT (DA301 DE 08)")
    print(f" Local URL: http://{host}:{port}")
    print(f"============================================================")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    p = int(os.environ.get("PORT", "8000"))
    h = os.environ.get("HOST", "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1")
    run_server(h, p)
