"""
Kiểm thử End-to-End 16 hạng mục bắt buộc của Website AI Business Diagnostic Agent (DA301 Đề 08).
Chạy thực tế trên toàn bộ 48.480 giao dịch + 71.824 sự kiện thông qua AgentWebHandler,
AnalyticsAgentOrchestrator và 4 Skills chính thức.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import time
from pathlib import Path

import pandas as pd

TESTS_DIR = Path(__file__).resolve().parent
WEBSITE_DIR = TESTS_DIR.parent
PROJECT_ROOT = WEBSITE_DIR.parent
WORKSPACE_ROOT = PROJECT_ROOT.parent

sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(WEBSITE_DIR))

from server import AgentWebHandler


class _TestHandler(AgentWebHandler):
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


def req(method: str, path: str, payload: dict | None = None):
    body = json.dumps(payload).encode("utf-8") if payload is not None else b""
    h = _TestHandler(method, path, body)
    if method == "GET":
        h.do_GET()
    elif method == "POST":
        h.do_POST()
    elif method == "DELETE":
        h.do_DELETE()
    return h.resp_code, h.wfile.getvalue()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    t0 = time.perf_counter()
    results = []

    def rec(tid: int, name: str, passed: bool, detail: str):
        results.append({"id": tid, "test": name, "status": "PASS" if passed else "FAIL", "detail": detail})
        print(f"  [{tid:02d}] {'PASS' if passed else 'FAIL'} | {name} -> {detail}")

    # 1. Open homepage + static assets
    c_html, b_html = req("GET", "/")
    c_css, b_css = req("GET", "/styles.css")
    c_js, b_js = req("GET", "/app.js")
    rec(1, "Mở trang chủ & tải tài nguyên tĩnh", c_html == 200 and c_css == 200 and c_js == 200 and ("học mở" in b_html.decode("utf-8", errors="ignore").lower()), f"HTML={len(b_html):,}B, CSS={len(b_css):,}B, JS={len(b_js):,}B")

    # 2. Upload valid multi-file CSVs
    u_units = (WORKSPACE_ROOT / "units.csv").read_text(encoding="utf-8-sig")
    u_items = (WORKSPACE_ROOT / "items.csv").read_text(encoding="utf-8-sig")
    c_up, b_up = req("POST", "/api/v1/upload", {
        "session_id": "e2e_valid_sess",
        "use_workspace_fallback": True,
        "files": [{"filename": "units.csv", "content": u_units}, {"filename": "items.csv", "content": u_items}],
    })
    d_up = json.loads(b_up.decode("utf-8"))
    rec(2, "Upload nhiều file CSV hợp lệ", c_up == 200 and d_up["uploaded_count"] == 2 and d_up["ready_to_run"] is True, f"uploaded={d_up['uploaded_count']}, ready={d_up['ready_to_run']}")

    # 3. Detect missing required files (fallback=False)
    c_ms, b_ms = req("GET", "/api/v1/upload/status?session_id=e2e_valid_sess&fallback=false")
    d_ms = json.loads(b_ms.decode("utf-8"))
    rec(3, "Phát hiện file bắt buộc bị thiếu", c_ms == 200 and d_ms["ready_to_run"] is False and "source_A.csv" in d_ms["missing_required_files"], f"missing={len(d_ms['missing_required_files'])} files: {d_ms['missing_required_files'][:4]}")

    # 4. Detect missing required column -> HALT
    bad_csv = "record_id,record_date,campus_id\nD08-X1,2025-07-01,U001\n"
    c_bc, b_bc = req("POST", "/api/v1/upload", {
        "session_id": "e2e_bad_col",
        "use_workspace_fallback": True,
        "files": [{"filename": "source_A.csv", "content": bad_csv}],
    })
    d_bc = json.loads(b_bc.decode("utf-8"))
    c_halt, b_halt = req("POST", "/api/v1/runs", {
        "run_mode": "historical_2025",
        "session_id": "e2e_bad_col",
        "use_workspace_fallback": True,
        "sync": True,
    })
    d_halt = json.loads(b_halt.decode("utf-8"))
    rec(4, "Phát hiện thiếu cột bắt buộc & kích hoạt HALT", (not d_bc["ready_to_run"]) and c_halt == 422 and d_halt["state"]["hitl_status"] == "HALT", f"http={c_halt}, hitl={d_halt['state']['hitl_status']}, err={d_halt['state']['errors'][:1]}")

    # 5-10. Full 4-Skill real execution on 48,480 rows + 71,824 events
    c_run1, b_run1 = req("POST", "/api/v1/runs", {"run_mode": "historical_2025", "sync": True})
    r1 = json.loads(b_run1.decode("utf-8"))
    run1_id = r1["run_id"]
    st1 = r1["state"]
    skills_done = st1["completed_skills"]

    rec(5, "Chạy thực tế SKL_01_DATA_PREP (48.480 dòng + 71.824 sự kiện)", "SKL_01_DATA_PREP" in skills_done and r1["data_quality"]["reconciliation"]["row_balance_ok"], f"clean={r1['data_quality']['reconciliation']['clean_rows']:,}, diff=0")
    rec(6, "Chạy thực tế SKL_02_EDA", "SKL_02_EDA" in skills_done and r1["eda_summary"]["N"] == 39754, f"N={r1['eda_summary']['N']:,}, Spearman={r1['eda_correlation']['spearman']['rho']}")
    rec(7, "Chạy thực tế SKL_03_KPI", "SKL_03_KPI" in skills_done and r1["kpi_overall"]["full_year_2025"]["revenue_vnd"] == 465720850973, f"rev={r1['kpi_overall']['full_year_2025']['revenue_vnd']:,} VND, GM={r1['kpi_overall']['full_year_2025']['gross_margin_pct']}%")
    rec(8, "Chạy thực tế SKL_04_DIAGNOSIS", "SKL_04_DIAGNOSIS" in skills_done and len(r1["diagnosis"]["insights"]) == 3 and len(r1["diagnosis"]["management_actions"]) == 2, f"delta={r1['revenue_decomposition']['total_delta_vnd']:+,} VND, 3 insights + 2 actions")
    rec(9, "Orchestrator điều phối đúng thứ tự 4 Skills", skills_done == ["SKL_01_DATA_PREP", "SKL_02_EDA", "SKL_03_KPI", "SKL_04_DIAGNOSIS"], f"order={' -> '.join(skills_done)}, total={st1['total_duration_ms']}ms")

    cp_decisions = {c["decision"] for c in st1.get("checkpoints", [])}
    rec(10, "Hiển thị đủ cơ chế CONTINUE / WARN / HALT", ("CONTINUE" in cp_decisions) and ("WARN" in cp_decisions) and (d_halt["state"]["hitl_status"] == "HALT"), f"full_run_decisions={sorted(list(cp_decisions))}, bad_col=HALT")

    # 11. Dashboard metrics & Dynamic Filter API
    c_flt, b_flt = req("GET", f"/api/v1/runs/{run1_id}/filter?quarter=2025-Q4&channel=PARTNER&category=ALL&campus_id=ALL")
    d_flt = json.loads(b_flt.decode("utf-8"))
    rec(11, "Dashboard số liệu thật & Bộ lọc động Backend", c_flt == 200 and d_flt["summary"]["revenue_vnd"] == 31791188662, f"Q4 PARTNER rev={d_flt['summary']['revenue_vnd']:,} VND (khớp 100% Task 4)")

    # 12. Real PNG charts
    charts = r1.get("charts", [])
    c_png, b_png = req("GET", f"/api/v1/runs/{run1_id}/download/{charts[0]['path']}") if charts else (404, b"")
    rec(12, "Hiển thị & tải biểu đồ PNG thật (8 biểu đồ)", len(charts) == 8 and c_png == 200 and b_png[:4] == b"\x89PNG", f"charts_count={len(charts)}, sample={charts[0]['name']} ({len(b_png):,}B)")

    # 13. Download CSV
    csv_item = next(d for d in r1["downloads"] if d["name"] == "clean.csv")
    c_csv, b_csv = req("GET", f"/api/v1/runs/{run1_id}/download/{csv_item['path']}")
    rec(13, "Tải xuống tệp CSV thực tế (clean.csv)", c_csv == 200 and len(b_csv) > 1_000_000, f"clean.csv = {len(b_csv):,} bytes")

    # 14. Download per-run DOCX report
    docx_item = next(d for d in r1["downloads"] if d["ext"] == "docx")
    c_doc, b_doc = req("GET", f"/api/v1/runs/{run1_id}/download/{docx_item['path']}")
    rec(14, "Tải xuống báo cáo tổng hợp DOCX sinh theo phiên", c_doc == 200 and b_doc[:4] == b"PK\x03\x04" and len(b_doc) > 50_000, f"{docx_item['name']} = {len(b_doc):,} bytes (valid OOXML)")

    # 15. Raw data untouched (SHA-256 vs manifest.json)
    manifest = json.loads((WORKSPACE_ROOT / "manifest.json").read_text(encoding="utf-8"))
    raw_ok = all(sha256_file(WORKSPACE_ROOT / m["file"]).lower() == m["sha256"].lower() for m in manifest)
    rec(15, "Dữ liệu gốc nguyên vẹn 100% (SHA-256 manifest.json)", raw_ok, f"9/9 raw CSV SHA-256 verified={raw_ok}")

    # 16. Second isolated run does NOT overwrite run1
    c_run2, b_run2 = req("POST", "/api/v1/runs", {"run_mode": "replay_test", "sync": True})
    r2 = json.loads(b_run2.decode("utf-8"))
    c_chk1, b_chk1 = req("GET", f"/api/v1/runs/{run1_id}/results")
    chk1 = json.loads(b_chk1.decode("utf-8"))
    rec(16, "Chạy phiên mới (replay) không ghi đè kết quả phiên cũ", c_run2 == 200 and r2["run_id"] != run1_id and c_chk1 == 200 and chk1["kpi_overall"]["full_year_2025"]["revenue_vnd"] == 465720850973, f"run1={run1_id} preserved; run2={r2['run_id']} ({r2['state']['status']})")

    # Cleanup temp test upload sessions
    req("DELETE", "/api/v1/upload?session_id=e2e_valid_sess")
    req("DELETE", "/api/v1/upload?session_id=e2e_bad_col")

    passed_n = sum(1 for x in results if x["status"] == "PASS")
    summary = {
        "total_tests": len(results),
        "passed": passed_n,
        "failed": len(results) - passed_n,
        "duration_ms": int((time.perf_counter() - t0) * 1000),
        "latest_verified_run_id": run1_id,
        "results": results,
    }
    (TESTS_DIR / "e2e_results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nE2E SUMMARY: {passed_n}/{len(results)} PASS in {summary['duration_ms']:,} ms")
    if passed_n != len(results):
        sys.exit(1)


if __name__ == "__main__":
    main()
