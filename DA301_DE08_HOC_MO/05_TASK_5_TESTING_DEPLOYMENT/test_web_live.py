"""
Kiểm thử tích hợp toàn bộ Endpoint HTTP của Website (AgentWebHandler: GET /, /api/v1/health,
POST /api/v1/upload, POST /api/v1/runs, GET /api/v1/runs/{id}/download/...) gọi trực tiếp
AnalyticsAgentOrchestrator & 4 Skills chính thức.
"""

from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TASK5_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = TASK5_DIR / "evidence"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "website"))

from server import AgentWebHandler


class _InMemoryHandler(AgentWebHandler):
    """Subclass cho phép gọi trực tiếp do_GET/do_POST của AgentWebHandler trong bộ nhớ (không cần mở cổng mạng)."""

    def __init__(self, method: str, path: str, body: bytes = b"") -> None:
        self.command = method
        self.path = path
        self.request_version = "HTTP/1.1"
        self.headers = {"Content-Length": str(len(body)), "Content-Type": "application/json"}
        self.rfile = io.BytesIO(body)
        self.wfile = io.BytesIO()
        self.resp_code = 0
        self.resp_headers = {}

    def send_response(self, code: int, message=None) -> None:
        self.resp_code = int(code)

    def send_header(self, keyword: str, value: str) -> None:
        self.resp_headers[keyword] = value

    def end_headers(self) -> None:
        pass

    def log_message(self, format: str, *args) -> None:
        pass


def call_handler(method: str, path: str, payload: dict | None = None):
    body = json.dumps(payload).encode("utf-8") if payload is not None else b""
    h = _InMemoryHandler(method, path, body)
    if method == "GET":
        h.do_GET()
    else:
        h.do_POST()
    return h.resp_code, h.wfile.getvalue()


def main() -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    rows = []

    # 1. GET /
    code, body = call_handler("GET", "/")
    ok = code == 200 and b"Business Diagnostic Agent" in body
    rows.append({"test_name": "Web UI Frontend (GET /)", "environment": "In-Process Handler Test (AgentWebHandler)", "http_status": code, "result": "PASS" if ok else "FAIL", "detail": f"HTML size = {len(body):,} bytes"})

    # 2. GET /api/v1/health
    code, body = call_handler("GET", "/api/v1/health")
    h_json = json.loads(body.decode("utf-8"))
    ok = code == 200 and h_json.get("status") == "OK"
    rows.append({"test_name": "Backend Health Check (GET /api/v1/health)", "environment": "In-Process Handler Test (AgentWebHandler)", "http_status": code, "result": "PASS" if ok else "FAIL", "detail": f"skills={h_json.get('skills')}"})

    # 3. POST /api/v1/upload (missing required column) -> must detect missing column & HALT on run
    bad_csv = "record_id,record_date,campus_id\nD08-BAD1,2026-01-01,U001\n"
    code, body = call_handler("POST", "/api/v1/upload", {"filename": "missing_cols.csv", "content": bad_csv})
    u_bad = json.loads(body.decode("utf-8"))
    code_r, body_r = call_handler("POST", "/api/v1/runs", {"run_mode": "replay_test", "upload_id": u_bad["upload_id"]})
    r_bad = json.loads(body_r.decode("utf-8"))
    ok = (code == 200) and (u_bad["schema_valid"] is False) and (code_r == 422) and (r_bad["state"]["status"] == "HALTED_CHECKPOINT")
    rows.append({"test_name": "Upload & Run Missing Column (POST /upload + /runs)", "environment": "In-Process Handler Test (AgentWebHandler)", "http_status": code_r, "result": "PASS" if ok else "FAIL", "detail": f"status={r_bad['state']['status']}, errors={r_bad['state']['errors'][:1]}"})

    # 4. POST /api/v1/runs (historical_2025 full 4-Skill real execution!)
    t0 = time.perf_counter()
    code, body = call_handler("POST", "/api/v1/runs", {"run_mode": "historical_2025"})
    dur = int((time.perf_counter() - t0) * 1000)
    r_ok = json.loads(body.decode("utf-8"))
    run_id = r_ok["run_id"]
    ok = (
        code == 200
        and r_ok["state"]["status"] == "COMPLETED"
        and r_ok["kpi_overall"]["full_year_2025"]["revenue_vnd"] == 465720850973
        and len(r_ok["downloads"]) >= 10
    )
    rows.append({"test_name": "Full 4-Skill Live Run (POST /api/v1/runs)", "environment": "In-Process Handler Test (AgentWebHandler)", "http_status": code, "result": "PASS" if ok else "FAIL", "detail": f"run_id={run_id}, duration={dur}ms, rev=465,720,850,973 VND, downloads={len(r_ok['downloads'])}"})

    # 5. GET /api/v1/runs/{run_id}/download/<artifact> (verify real CSV & PNG download)
    csv_dl = next(d["path"] for d in r_ok["downloads"] if d["name"] == "clean.csv")
    png_dl = next(d["path"] for d in r_ok["downloads"] if d["name"].endswith(".png"))
    c_csv, b_csv = call_handler("GET", f"/api/v1/runs/{run_id}/download/{csv_dl}")
    c_png, b_png = call_handler("GET", f"/api/v1/runs/{run_id}/download/{png_dl}")
    ok = (c_csv == 200 and len(b_csv) > 100000 and c_png == 200 and b_png[:4] == b"\x89PNG")
    rows.append({"test_name": "Download Real Artifacts (CSV & PNG)", "environment": "In-Process Handler Test (AgentWebHandler)", "http_status": c_csv, "result": "PASS" if ok else "FAIL", "detail": f"clean.csv={len(b_csv):,} bytes, {png_dl}={len(b_png):,} bytes"})

    # 6. Online Public URL Status (Honest reporting per Section 10 & 12)
    rows.append({
        "test_name": "Public Online URL Verification (Vercel + Render)",
        "environment": "Public Cloud (Vercel/Render)",
        "http_status": 0,
        "result": "PENDING_USER_DEPLOY",
        "detail": "Môi trường sandbox ngoại tuyến không có quyền đăng nhập Vercel/Render; đã đóng gói sẵn vercel.json, render.yaml, Dockerfile và DEPLOYMENT_GUIDE.md để Vi đẩy lên trực tuyến và điền URL xác thực.",
    })

    (EVIDENCE_DIR / "web_api_test_evidence.json").write_text(json.dumps({"tests": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    pd.DataFrame(rows).to_csv(TASK5_DIR / "deployment_test_results.csv", index=False, encoding="utf-8-sig")

    print("WEB API HANDLER TEST COMPLETE:")
    for r in rows:
        print(f"  {r['test_name']}: {r['result']} ({r['detail']})")


if __name__ == "__main__":
    main()
