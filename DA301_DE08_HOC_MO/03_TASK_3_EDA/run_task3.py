"""
Script thực thi toàn bộ Task 3 – EDA & Hình thành giả thuyết (Phụ trách: Ly – Nhóm 6).
Gọi trực tiếp SKL_02_EDA (skills/eda/runner.py) tích hợp với AnalyticsAgentOrchestrator (Task 1)
trên dữ liệu sạch từ Task 2 (DA301_DE08_HOC_MO/data/processed/integrated_transactions.csv).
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
TASK3_DIR = Path(__file__).resolve().parent

sys.path.insert(0, str(PROJECT_ROOT))

from agent.orchestrator.orchestrator import AnalyticsAgentOrchestrator
from skills.eda.runner import run_eda


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    t0 = time.perf_counter()
    integrated_path = PROJECT_ROOT / "data" / "processed" / "integrated_transactions.csv"
    if not integrated_path.exists():
        raise FileNotFoundError(f"Không tìm thấy dữ liệu đầu vào từ Task 2: {integrated_path}")

    orchestrator = AnalyticsAgentOrchestrator(
        config_path=PROJECT_ROOT / "agent" / "config" / "agent_config.json",
        log_dir=PROJECT_ROOT / "logs",
    )
    orchestrator.register_skill("SKL_02_EDA", run_eda)

    payload = {
        "run_id": "task3_eda_2025",
        "integrated_csv_path": str(integrated_path),
        "output_dir": str(TASK3_DIR),
        "log_path": str(TASK3_DIR / "task3_execution.log"),
        "std_ddof": 1,
        "correlation_method": "auto",
        "min_outliers_to_inspect": 2,
    }

    result = run_eda(payload)
    orchestrator._log_event(
        payload["run_id"],
        {
            "event_type": "TASK3_EDA_SUMMARY",
            "skill_id": "SKL_02_EDA",
            "status": result["status"],
            "validation": result.get("validation", {}),
            "duration_ms": result.get("duration_ms", 0),
        },
    )

    if result["status"] != "SUCCESS":
        print("TASK 3 FAILED:", json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(1)

    # Build task3_manifest.json
    artifact_entries = []
    for k, v in result["artifacts"].items():
        paths = v if isinstance(v, list) else [v]
        for p_str in paths:
            p = Path(p_str)
            if p.exists():
                artifact_entries.append(
                    {
                        "artifact_key": k,
                        "file": str(p.relative_to(TASK3_DIR)),
                        "bytes": p.stat().st_size,
                        "sha256": sha256_file(p),
                    }
                )

    input_rows = len(pd.read_csv(integrated_path, encoding="utf-8-sig"))
    manifest = {
        "task": "Task 3 - EDA & Hypothesis Formation (Ly)",
        "run_id": payload["run_id"],
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "libraries": {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "matplotlib": matplotlib.__version__,
        },
        "input_file": str(integrated_path),
        "input_sha256": sha256_file(integrated_path),
        "input_total_rows": input_rows,
        "validation": result["validation"],
        "duration_ms": int((time.perf_counter() - t0) * 1000),
        "status": result["status"],
        "artifacts": artifact_entries,
    }
    (TASK3_DIR / "task3_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print("TASK 3 EDA SUCCESS!")
    print(json.dumps(result["validation"], ensure_ascii=False, indent=2))
    print("Warnings:", result["warnings"])


if __name__ == "__main__":
    main()
