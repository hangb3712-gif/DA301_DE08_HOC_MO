"""
Script thực thi toàn bộ Task 4 – KPI, Phân rã doanh thu & Chẩn đoán kinh doanh (Phụ trách: Hằng – Nhóm 6).
Gọi trực tiếp SKL_03_KPI và SKL_04_DIAGNOSIS tích hợp với AnalyticsAgentOrchestrator (Task 1).
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = PROJECT_ROOT.parent
TASK4_DIR = Path(__file__).resolve().parent

sys.path.insert(0, str(PROJECT_ROOT))

from agent.orchestrator.orchestrator import AnalyticsAgentOrchestrator
from skills.kpi_calculation.runner import run_kpi_calculation
from skills.business_diagnosis.runner import run_business_diagnosis


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_raw_dir() -> Path:
    for c in (WORKSPACE_ROOT / "Du_lieu" / "De_08", PROJECT_ROOT / "data" / "raw", WORKSPACE_ROOT):
        if (c / "targets.csv").exists() and (c / "context.csv").exists():
            return c
    raise FileNotFoundError("Không tìm thấy targets.csv và context.csv.")


def main() -> None:
    t0 = time.perf_counter()
    raw_dir = resolve_raw_dir()
    integrated_path = PROJECT_ROOT / "data" / "processed" / "integrated_transactions.csv"
    eda_dir = PROJECT_ROOT / "03_TASK_3_EDA"
    log_path = TASK4_DIR / "task4_execution.log"

    orchestrator = AnalyticsAgentOrchestrator(
        config_path=PROJECT_ROOT / "agent" / "config" / "agent_config.json",
        log_dir=PROJECT_ROOT / "logs",
    )
    orchestrator.register_skill("SKL_03_KPI", run_kpi_calculation)
    orchestrator.register_skill("SKL_04_DIAGNOSIS", run_business_diagnosis)

    kpi_res = run_kpi_calculation({
        "run_id": "task4_kpi_diag_2025",
        "integrated_csv_path": str(integrated_path),
        "targets_csv_path": str(raw_dir / "targets.csv"),
        "context_csv_path": str(raw_dir / "context.csv"),
        "output_dir": str(TASK4_DIR),
        "log_path": str(log_path),
    })
    orchestrator._log_event("task4_kpi_diag_2025", {"event_type": "SKILL_RESULT", "skill_id": "SKL_03_KPI", "status": kpi_res["status"]})
    if kpi_res["status"] != "SUCCESS":
        print("SKL_03_KPI FAILED:", kpi_res)
        sys.exit(1)

    diag_res = run_business_diagnosis({
        "run_id": "task4_kpi_diag_2025",
        "integrated_csv_path": str(integrated_path),
        "eda_artifacts_dir": str(eda_dir),
        "kpi_artifacts_dir": str(TASK4_DIR),
        "dimensions": ["channel", "category", "region", "campus_id", "segment"],
        "output_dir": str(TASK4_DIR),
        "log_path": str(log_path),
    })
    orchestrator._log_event("task4_kpi_diag_2025", {"event_type": "SKILL_RESULT", "skill_id": "SKL_04_DIAGNOSIS", "status": diag_res["status"]})
    if diag_res["status"] != "SUCCESS":
        print("SKL_04_DIAGNOSIS FAILED:", diag_res)
        sys.exit(1)

    all_artifacts = {}
    all_artifacts.update(kpi_res["artifacts"])
    all_artifacts.update(diag_res["artifacts"])

    artifact_entries = []
    for k, v in all_artifacts.items():
        paths = v if isinstance(v, list) else [v]
        for p_str in paths:
            p = Path(p_str)
            if p.exists():
                artifact_entries.append({
                    "artifact_key": k,
                    "file": str(p.relative_to(TASK4_DIR)),
                    "bytes": p.stat().st_size,
                    "sha256": sha256_file(p),
                })

    manifest = {
        "task": "Task 4 - KPI, Revenue Decomposition & Business Diagnosis (Hang)",
        "run_id": "task4_kpi_diag_2025",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "libraries": {"pandas": pd.__version__, "numpy": np.__version__, "matplotlib": matplotlib.__version__},
        "input_files": {
            "integrated_transactions": str(integrated_path),
            "targets": str(raw_dir / "targets.csv"),
            "context": str(raw_dir / "context.csv"),
        },
        "input_rows": len(pd.read_csv(integrated_path, encoding="utf-8-sig")),
        "kpi_reconciliation": kpi_res["reconciliation"],
        "diagnosis_reconciliation": diag_res["reconciliation"],
        "duration_ms": int((time.perf_counter() - t0) * 1000),
        "status": "SUCCESS",
        "artifacts": artifact_entries,
    }
    (TASK4_DIR / "task4_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print("TASK 4 KPI & DIAGNOSIS SUCCESS!")
    print("KPI reconciliation:", kpi_res["reconciliation"])
    print("Diagnosis reconciliation:", diag_res["reconciliation"])


if __name__ == "__main__":
    main()
