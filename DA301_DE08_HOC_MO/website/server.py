"""
Học Mở – Business Diagnostic Agent Web Server (Frontend + Backend API)
DA301 Đề 08 – Nhóm 6 (Task 5 – Vi).

Kiến trúc Single Source of Truth:
- Backend gọi trực tiếp AnalyticsAgentOrchestrator & 4 Skills chính thức (SKL_01..SKL_04).
- KHÔNG viết lại công thức KPI hay logic xử lý riêng cho giao diện.
- Hỗ trợ:
  GET  /                                      -> Giao diện Web (website/public/index.html)
  GET  /api/v1/health                         -> Kiểm tra sức khỏe dịch vụ
  POST /api/v1/runs                           -> Kích hoạt Agent chạy thật (historical_2025 | replay_test | uploaded CSV)
  POST /api/v1/upload                         -> Tải lên tệp CSV giao dịch (kiểm tra định dạng, dung lượng <=25MB, 12 cột bắt buộc, cô lập không ghi đè dữ liệu gốc)
  GET  /api/v1/runs/{run_id}/results          -> Xem toàn bộ kết quả JSON (Data Quality, EDA, KPI, Decomposition, Hypotheses, Insights, Actions)
  GET  /api/v1/runs/{run_id}/download/{name}  -> Tải xuống tệp kết quả thực tế (CSV, PNG, DOCX, JSON, LOG)
"""

from __future__ import annotations

import csv
import io
import json
import mimetypes
import os
import shutil
import sys
import uuid
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import unquote, urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = PROJECT_ROOT.parent
PUBLIC_DIR = Path(__file__).resolve().parent / "public"
RUNS_DIR = PROJECT_ROOT / "data" / "outputs" / "web_runs"
UPLOADS_DIR = PROJECT_ROOT / "data" / "outputs" / "web_uploads"
MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB limit

sys.path.insert(0, str(PROJECT_ROOT))

from agent.orchestrator.orchestrator import AnalyticsAgentOrchestrator
from skills.data_preparation.runner import REQUIRED_TX_COLUMNS


def resolve_raw_dir() -> Path:
    for c in (WORKSPACE_ROOT / "Du_lieu" / "De_08", PROJECT_ROOT / "data" / "raw", WORKSPACE_ROOT):
        if (c / "source_A.csv").exists() and (c / "source_B.csv").exists():
            return c
    raise FileNotFoundError("Không tìm thấy thư mục dữ liệu gốc Đề 08.")


def build_run_results_payload(run_id: str, run_dir: Path, state_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Đọc các tệp JSON/CSV thực tế vừa được Agent sinh ra để trả về cho Frontend."""
    res: Dict[str, Any] = {"run_id": run_id, "state": state_dict, "downloads": []}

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
    if (kpi_dir / "kpi_overall.json").exists():
        res["kpi_overall"] = json.loads((kpi_dir / "kpi_overall.json").read_text(encoding="utf-8"))
    if (kpi_dir / "kpi_q3_vs_q4.json").exists():
        res["kpi_q3_vs_q4"] = json.loads((kpi_dir / "kpi_q3_vs_q4.json").read_text(encoding="utf-8"))
    if (diag_dir / "revenue_decomposition.json").exists():
        res["revenue_decomposition"] = json.loads((diag_dir / "revenue_decomposition.json").read_text(encoding="utf-8"))
    if (diag_dir / "diagnosis_report.json").exists():
        res["diagnosis"] = json.loads((diag_dir / "diagnosis_report.json").read_text(encoding="utf-8"))

    # Collect real downloadable artifacts
    artifact_map: Dict[str, Path] = {}
    for sub in (prep_dir, eda_dir, kpi_dir, diag_dir, eda_dir / "charts", diag_dir / "charts"):
        if sub.exists():
            for f in sorted(sub.iterdir()):
                if f.is_file() and f.suffix.lower() in (".csv", ".json", ".png", ".md", ".log"):
                    rel_key = str(f.relative_to(run_dir)).replace("\\", "/")
                    artifact_map[rel_key] = f
                    res["downloads"].append({"name": f.name, "path": rel_key, "bytes": f.stat().st_size})

    # Also expose official DOCX reports from Tasks 2-4 if present
    for docx_rel in (
        PROJECT_ROOT / "02_TASK_2_DATA_PREPARATION" / "Task2_Data_Quality_Report.docx",
        PROJECT_ROOT / "03_TASK_3_EDA" / "Task3_EDA_Report.docx",
        PROJECT_ROOT / "04_TASK_4_KPI_DIAGNOSIS" / "Task4_KPI_Business_Diagnosis_Report.docx",
    ):
        if docx_rel.exists():
            res["downloads"].append({"name": docx_rel.name, "path": f"reports/{docx_rel.name}", "bytes": docx_rel.stat().st_size})

    return res


class AgentWebHandler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, obj: Any) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(raw)

    def _send_file(self, path: Path, as_attachment: bool = False) -> None:
        if not path.exists() or not path.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Không tìm thấy tệp: {path.name}"})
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

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path in ("/", "/index.html"):
            self._send_file(PUBLIC_DIR / "index.html")
            return

        if path == "/api/v1/health":
            self._send_json(HTTPStatus.OK, {
                "status": "OK",
                "service": "HocMo Business Diagnostic Agent API",
                "version": "1.0.0",
                "skills": ["SKL_01_DATA_PREP", "SKL_02_EDA", "SKL_03_KPI", "SKL_04_DIAGNOSIS"],
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            })
            return

        if path.startswith("/api/v1/runs/"):
            parts = path.strip("/").split("/")
            # /api/v1/runs/<run_id>/results
            if len(parts) == 5 and parts[4] == "results":
                run_id = parts[3]
                run_dir = RUNS_DIR / run_id
                meta_file = run_dir / "run_meta.json"
                if not meta_file.exists():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Không tìm thấy run_id: {run_id}"})
                    return
                state_dict = json.loads(meta_file.read_text(encoding="utf-8"))
                self._send_json(HTTPStatus.OK, build_run_results_payload(run_id, run_dir, state_dict))
                return

            # /api/v1/runs/<run_id>/download/<subpath...>
            if len(parts) >= 6 and parts[4] == "download":
                run_id = parts[3]
                rel = "/".join(parts[5:])
                if ".." in rel:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Đường dẫn không hợp lệ."})
                    return
                if rel.startswith("reports/"):
                    fname = rel.split("/", 1)[1]
                    for folder in ("02_TASK_2_DATA_PREPARATION", "03_TASK_3_EDA", "04_TASK_4_KPI_DIAGNOSIS", "05_TASK_5_TESTING_DEPLOYMENT"):
                        cand = PROJECT_ROOT / folder / fname
                        if cand.exists():
                            self._send_file(cand, as_attachment=True)
                            return
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Không tìm thấy báo cáo."})
                    return
                target = (RUNS_DIR / run_id / rel).resolve()
                if not str(target).startswith(str((RUNS_DIR / run_id).resolve())):
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "Truy cập bị từ chối."})
                    return
                as_attach = target.suffix.lower() != ".png"
                self._send_file(target, as_attachment=as_attach)
                return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Endpoint không tồn tại: {path}"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        content_len = int(self.headers.get("Content-Length", "0"))
        if content_len > MAX_UPLOAD_BYTES:
            self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Kích thước tệp vượt quá giới hạn 25 MB."})
            return
        body = self.rfile.read(content_len) if content_len > 0 else b"{}"

        if path == "/api/v1/upload":
            try:
                data = json.loads(body.decode("utf-8"))
                filename = Path(str(data.get("filename", "uploaded.csv"))).name
                csv_text = str(data.get("content", ""))
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Dữ liệu tải lên không hợp lệ: {exc}"})
                return

            if not filename.lower().endswith(".csv"):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Chỉ chấp nhận định dạng tệp .csv."})
                return
            if not csv_text.strip():
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Tệp CSV rỗng."})
                return

            # Validate header columns
            reader = csv.reader(io.StringIO(csv_text.lstrip("\ufeff")))
            header = next(reader, [])
            missing = [c for c in REQUIRED_TX_COLUMNS if c not in header]
            UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
            upload_id = f"upl_{uuid.uuid4().hex[:8]}"
            saved_path = UPLOADS_DIR / f"{upload_id}_{filename}"
            saved_path.write_text(csv_text, encoding="utf-8-sig")

            self._send_json(HTTPStatus.OK, {
                "upload_id": upload_id,
                "filename": filename,
                "saved_path": str(saved_path),
                "columns_found": header,
                "missing_required_columns": missing,
                "schema_valid": len(missing) == 0,
                "message": "Tệp hợp lệ, sẵn sàng kích hoạt Agent." if not missing else f"Cảnh báo thiếu cột bắt buộc: {missing} (khi chạy Agent sẽ kích hoạt Checkpoint 1 HALT).",
            })
            return

        if path == "/api/v1/runs":
            try:
                req = json.loads(body.decode("utf-8")) if body else {}
            except Exception:
                req = {}

            run_mode = str(req.get("run_mode", "historical_2025"))
            upload_id = req.get("upload_id")
            run_id = f"web_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
            run_dir = RUNS_DIR / run_id
            run_dir.mkdir(parents=True, exist_ok=True)

            raw_dir = resolve_raw_dir()
            replay_file: Optional[str] = None
            existing_state_clean: Optional[str] = None

            if upload_id:
                matches = list(UPLOADS_DIR.glob(f"{upload_id}_*.csv"))
                if not matches:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Không tìm thấy upload_id: {upload_id}"})
                    return
                run_mode = "replay_test"
                replay_file = str(matches[0])
                clean_hist = PROJECT_ROOT / "data" / "processed" / "clean.csv"
                if clean_hist.exists():
                    existing_state_clean = str(clean_hist)
            elif run_mode == "replay_test":
                replay_file = str(raw_dir / "replay_batch.csv")
                clean_hist = PROJECT_ROOT / "data" / "processed" / "clean.csv"
                if clean_hist.exists():
                    existing_state_clean = str(clean_hist)

            orch = AnalyticsAgentOrchestrator(
                config_path=PROJECT_ROOT / "agent" / "config" / "agent_config.json",
                log_dir=PROJECT_ROOT / "logs",
            )
            orch.register_default_skills()

            state = orch.run_pipeline(
                run_id=run_id,
                raw_dir=str(raw_dir),
                output_dir=str(run_dir),
                run_mode=run_mode,
                replay_file=replay_file,
                existing_state_clean_csv=existing_state_clean,
                dimensions=req.get("dimensions") or ["channel", "category", "region", "campus_id", "segment"],
            )

            state_dict = {
                "run_id": state.run_id,
                "run_mode": state.run_mode,
                "status": state.status,
                "current_stage": state.current_stage,
                "completed_skills": state.completed_skills,
                "skill_durations_ms": state.skill_durations_ms,
                "total_duration_ms": state.total_duration_ms,
                "checkpoints": state.checkpoints,
                "warnings": state.warnings,
                "errors": state.errors,
            }
            (run_dir / "run_meta.json").write_text(json.dumps(state_dict, ensure_ascii=False, indent=2), encoding="utf-8")

            payload = build_run_results_payload(run_id, run_dir, state_dict)
            http_code = HTTPStatus.OK if state.status == "COMPLETED" else HTTPStatus.UNPROCESSABLE_ENTITY
            self._send_json(http_code, payload)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Endpoint POST không tồn tại: {path}"})


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((host, port), AgentWebHandler)
    print(f"HocMo Business Diagnostic Agent running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    p = int(os.environ.get("PORT", "8000"))
    h = os.environ.get("HOST", "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1")
    run_server(h, p)
