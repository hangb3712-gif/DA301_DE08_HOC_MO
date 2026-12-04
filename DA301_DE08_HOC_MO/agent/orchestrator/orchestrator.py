"""
Agent Orchestrator (Production) - DA301 Đề 08 (Trung tâm đào tạo Học Mở).
Kiến trúc nền tảng: Task 1 (Yến) | Tích hợp & sửa lỗi: Task 5 (Vi).

Điều phối tuần tự 4 Skills chính thức:
- SKL_01_DATA_PREP (Task 2 - Duy)
- SKL_02_EDA (Task 3 - Ly)
- SKL_03_KPI (Task 4 - Hằng)
- SKL_04_DIAGNOSIS (Task 4 - Hằng)

Đảm bảo:
- Single Source of Truth cho cả CLI và Website.
- Không ghi đè dữ liệu gốc; lỗi ở bất kỳ bước nào sẽ dừng an toàn và bảo toàn kết quả hợp lệ trước đó.
- Ghi nhật ký JSONL chi tiết thời gian chạy, trạng thái và kết quả từng Checkpoint.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


@dataclass
class CheckpointResult:
    checkpoint_id: str
    passed: bool
    decision: str  # "CONTINUE" | "WARN" | "HALT"
    message: str
    details: Dict[str, Any] = field(default_factory=dict)
    requires_human_approval: bool = False


@dataclass
class PipelineState:
    run_id: str
    run_mode: str = "historical_2025"
    status: str = "INITIALIZED"  # INITIALIZED | RUNNING | HALTED_CHECKPOINT | COMPLETED | FAILED
    current_stage: str = "Data Input"
    completed_skills: List[str] = field(default_factory=list)
    skill_outputs: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    skill_durations_ms: Dict[str, int] = field(default_factory=dict)
    total_duration_ms: int = 0
    checkpoints: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


class AnalyticsAgentOrchestrator:
    """Bộ điều phối trung tâm cho Data Analytics Agent Đề 08."""

    def __init__(self, config_path: Path, log_dir: Path) -> None:
        self.config_path = Path(config_path)
        self.config: Dict[str, Any] = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self._skill_registry: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {}

    def register_skill(self, skill_id: str, handler: Callable[[Dict[str, Any]], Dict[str, Any]]) -> None:
        """Đăng ký hàm thực thi cho một Skill theo mã định danh chuẩn."""
        self._skill_registry[skill_id] = handler

    def register_default_skills(self) -> None:
        """Đăng ký đồng bộ cả 4 Skills chính thức của dự án."""
        from skills.data_preparation.runner import run_data_preparation
        from skills.eda.runner import run_eda
        from skills.kpi_calculation.runner import run_kpi_calculation
        from skills.business_diagnosis.runner import run_business_diagnosis

        self.register_skill("SKL_01_DATA_PREP", run_data_preparation)
        self.register_skill("SKL_02_EDA", run_eda)
        self.register_skill("SKL_03_KPI", run_kpi_calculation)
        self.register_skill("SKL_04_DIAGNOSIS", run_business_diagnosis)

    def _log_event(self, run_id: str, event: Dict[str, Any]) -> None:
        log_file = self.log_dir / f"run_{run_id}.jsonl"
        record = {"timestamp": datetime.now(timezone.utc).isoformat(), "run_id": run_id, **event}
        with log_file.open("a", encoding="utf-8") as fp:
            fp.write(json.dumps(record, ensure_ascii=False) + "\n")

    def evaluate_checkpoint(self, checkpoint: CheckpointResult, state: PipelineState) -> bool:
        state.checkpoints.append(asdict(checkpoint))
        self._log_event(state.run_id, {"event_type": "CHECKPOINT", **asdict(checkpoint)})
        if checkpoint.decision == "HALT" or not checkpoint.passed:
            state.status = "HALTED_CHECKPOINT"
            state.errors.append(f"[{checkpoint.checkpoint_id}] {checkpoint.message}")
            return False
        if checkpoint.decision == "WARN":
            state.warnings.append(f"[{checkpoint.checkpoint_id}] {checkpoint.message}")
        return True

    def _build_skill_payload(
        self,
        skill_id: str,
        run_id: str,
        raw_dir: Path,
        output_dir: Path,
        run_mode: str,
        replay_file: Optional[str],
        existing_state_clean_csv: Optional[str],
        dimensions: List[str],
        state: PipelineState,
    ) -> Dict[str, Any]:
        """Xây dựng payload chuẩn khớp input_schema.json cho từng Skill."""
        prep_dir = output_dir / "01_data_prep"
        eda_dir = output_dir / "02_eda"
        kpi_dir = output_dir / "03_kpi"
        diag_dir = output_dir / "04_diagnosis"

        if skill_id == "SKL_01_DATA_PREP":
            manifest_p = raw_dir / "manifest.json"
            return {
                "run_id": run_id,
                "raw_dir": str(raw_dir),
                "schema_mapping_path": str(raw_dir / "schema_mapping.json"),
                "manifest_path": str(manifest_p) if manifest_p.exists() else None,
                "output_dir": str(prep_dir),
                "run_mode": run_mode,
                "replay_file": replay_file,
                "existing_state_clean_csv": existing_state_clean_csv,
                "strict_conflict_policy": "halt",
                "log_path": str(output_dir / "pipeline.log"),
            }

        prep_out = state.skill_outputs.get("SKL_01_DATA_PREP", {})
        integrated_csv = prep_out.get("artifacts", {}).get("integrated_csv", str(prep_dir / "integrated_transactions.csv"))

        if skill_id == "SKL_02_EDA":
            return {
                "run_id": run_id,
                "integrated_csv_path": integrated_csv,
                "output_dir": str(eda_dir),
                "std_ddof": int(self.config.get("kpi_rules", {}).get("std_ddof", 1)),
                "correlation_method": "auto",
                "min_outliers_to_inspect": 2,
                "log_path": str(output_dir / "pipeline.log"),
            }

        if skill_id == "SKL_03_KPI":
            return {
                "run_id": run_id,
                "integrated_csv_path": integrated_csv,
                "targets_csv_path": str(raw_dir / "targets.csv"),
                "context_csv_path": str(raw_dir / "context.csv"),
                "output_dir": str(kpi_dir),
                "compare_periods": self.config.get("kpi_rules", {}).get("compare_periods", {"base": "2025-Q3", "current": "2025-Q4"}),
                "log_path": str(output_dir / "pipeline.log"),
            }

        if skill_id == "SKL_04_DIAGNOSIS":
            return {
                "run_id": run_id,
                "integrated_csv_path": integrated_csv,
                "eda_artifacts_dir": str(eda_dir),
                "kpi_artifacts_dir": str(kpi_dir),
                "dimensions": dimensions,
                "output_dir": str(diag_dir),
                "log_path": str(output_dir / "pipeline.log"),
            }

        return {"run_id": run_id, "raw_dir": str(raw_dir), "output_dir": str(output_dir)}

    def run_pipeline(
        self,
        run_id: str,
        raw_dir: str,
        output_dir: str,
        run_mode: str = "historical_2025",
        replay_file: Optional[str] = None,
        existing_state_clean_csv: Optional[str] = None,
        dimensions: Optional[List[str]] = None,
        resume_from: Optional[str] = None,
    ) -> PipelineState:
        """Thực thi tuần tự toàn bộ 4 Skills kèm 3 Checkpoint bắt buộc và bảo vệ kết quả hợp lệ."""
        t_start = time.perf_counter()
        raw_path = Path(raw_dir)
        out_path = Path(output_dir)
        dims = dimensions or ["channel", "category", "region", "campus_id", "segment"]

        state = PipelineState(run_id=run_id, run_mode=run_mode, status="RUNNING")
        self._log_event(run_id, {"event_type": "PIPELINE_START", "run_mode": run_mode, "resume_from": resume_from})

        order = self.config.get("pipeline_order", ["SKL_01_DATA_PREP", "SKL_02_EDA", "SKL_03_KPI", "SKL_04_DIAGNOSIS"])
        if run_mode == "replay_test":
            # Replay mode chỉ chạy chuẩn bị & đối soát dữ liệu trên bản sao trạng thái, không ghi đè KPI 2025
            order = ["SKL_01_DATA_PREP"]

        start_idx = order.index(resume_from) if (resume_from and resume_from in order) else 0

        for skill_id in order[start_idx:]:
            if skill_id not in self._skill_registry:
                state.status = "FAILED"
                msg = f"Skill {skill_id} chưa được đăng ký vào Orchestrator."
                state.errors.append(msg)
                self._log_event(run_id, {"event_type": "ERROR", "skill_id": skill_id, "message": msg})
                state.total_duration_ms = int((time.perf_counter() - t_start) * 1000)
                return state

            state.current_stage = skill_id
            payload = self._build_skill_payload(
                skill_id, run_id, raw_path, out_path, run_mode, replay_file, existing_state_clean_csv, dims, state
            )

            t_skl = time.perf_counter()
            try:
                result = self._skill_registry[skill_id](payload)
            except Exception as exc:
                state.status = "FAILED"
                msg = f"ERR_SKILL_RUNTIME ({skill_id}): {type(exc).__name__}: {exc}"
                state.errors.append(msg)
                state.skill_durations_ms[skill_id] = int((time.perf_counter() - t_skl) * 1000)
                self._log_event(run_id, {"event_type": "SKILL_EXCEPTION", "skill_id": skill_id, "message": msg})
                state.total_duration_ms = int((time.perf_counter() - t_start) * 1000)
                return state

            dur_ms = int((time.perf_counter() - t_skl) * 1000)
            state.skill_durations_ms[skill_id] = dur_ms
            state.skill_outputs[skill_id] = result
            state.warnings.extend(result.get("warnings", []))
            if "checkpoints" in result:
                state.checkpoints.extend(result["checkpoints"])

            self._log_event(
                run_id,
                {"event_type": "SKILL_RESULT", "skill_id": skill_id, "status": result.get("status"), "duration_ms": dur_ms},
            )

            if result.get("status") != "SUCCESS":
                state.status = "HALTED_CHECKPOINT" if result.get("status") == "HALTED_CHECKPOINT" else "FAILED"
                state.errors.extend(result.get("errors", []))
                state.total_duration_ms = int((time.perf_counter() - t_start) * 1000)
                return state

            state.completed_skills.append(skill_id)

        state.status = "COMPLETED"
        state.total_duration_ms = int((time.perf_counter() - t_start) * 1000)
        self._log_event(
            run_id,
            {"event_type": "PIPELINE_COMPLETED", "completed_skills": state.completed_skills, "total_duration_ms": state.total_duration_ms},
        )
        return state
