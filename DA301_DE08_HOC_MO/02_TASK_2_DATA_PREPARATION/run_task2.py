"""
Script thực thi toàn bộ Task 2 – Chuẩn bị, làm sạch và hợp nhất dữ liệu (Phụ trách: Duy).
Gọi trực tiếp SKL_01_DATA_PREP (runner.py) thông qua AnalyticsAgentOrchestrator (Task 1)
để đảm bảo Single Source of Truth cho Task 3, 4, 5 và Website.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = PROJECT_ROOT.parent
TASK2_DIR = Path(__file__).resolve().parent

sys.path.insert(0, str(PROJECT_ROOT))

from agent.orchestrator.orchestrator import AnalyticsAgentOrchestrator
from skills.data_preparation.runner import run_data_preparation


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_raw_dir() -> Path:
    candidates = [
        WORKSPACE_ROOT / "Du_lieu" / "De_08",
        PROJECT_ROOT / "data" / "raw",
        WORKSPACE_ROOT,
    ]
    for c in candidates:
        if (c / "source_A.csv").exists() and (c / "source_B.csv").exists() and (c / "events.csv").exists():
            return c
    raise FileNotFoundError(f"Không tìm thấy bộ dữ liệu Đề 08 tại các đường dẫn đã kiểm tra: {[str(x) for x in candidates]}")


def main() -> None:
    t0 = time.perf_counter()
    raw_dir = resolve_raw_dir()

    orchestrator = AnalyticsAgentOrchestrator(
        config_path=PROJECT_ROOT / "agent" / "config" / "agent_config.json",
        log_dir=PROJECT_ROOT / "logs",
    )
    orchestrator.register_skill("SKL_01_DATA_PREP", run_data_preparation)

    payload = {
        "run_id": "task2_historical_2025",
        "raw_dir": str(raw_dir),
        "schema_mapping_path": str(raw_dir / "schema_mapping.json"),
        "manifest_path": str(raw_dir / "manifest.json"),
        "output_dir": str(TASK2_DIR),
        "processed_mirror_dir": str(PROJECT_ROOT / "data" / "processed"),
        "log_path": str(TASK2_DIR / "logs" / "task2_execution.log"),
        "run_mode": "historical_2025",
        "strict_conflict_policy": "halt",
    }

    result = run_data_preparation(payload)
    orchestrator._log_event(
        payload["run_id"],
        {
            "event_type": "TASK2_RUNNER_SUMMARY",
            "skill_id": "SKL_01_DATA_PREP",
            "status": result["status"],
            "reconciliation": result.get("reconciliation", {}),
            "duration_ms": result.get("duration_ms", 0),
        },
    )

    if result["status"] != "SUCCESS":
        print("TASK 2 HALTED/FAILED:", json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(1)

    # Build task2_manifest.json with row counts & SHA-256 of all generated output files
    manifest_entries = []
    for key, path_str in result["artifacts"].items():
        p = Path(path_str)
        if not p.exists():
            continue
        row_cnt = None
        if p.suffix.lower() == ".csv":
            row_cnt = len(pd.read_csv(p, dtype=str, keep_default_na=False, encoding="utf-8-sig"))
        manifest_entries.append(
            {
                "artifact_key": key,
                "file": p.name,
                "bytes": p.stat().st_size,
                "rows": row_cnt,
                "sha256": sha256_file(p),
            }
        )

    manifest_out = {
        "task": "Task 2 - Data Preparation (Duy)",
        "run_id": payload["run_id"],
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "raw_dir_used": str(raw_dir),
        "status": result["status"],
        "duration_ms": int((time.perf_counter() - t0) * 1000),
        "reconciliation": result["reconciliation"],
        "artifacts": manifest_entries,
    }
    (TASK2_DIR / "task2_manifest.json").write_text(json.dumps(manifest_out, ensure_ascii=False, indent=2), encoding="utf-8")

    print("TASK 2 SUCCESS!")
    print(json.dumps(result["reconciliation"], ensure_ascii=False, indent=2))
    print("Warnings:", result["warnings"])


if __name__ == "__main__":
    main()
