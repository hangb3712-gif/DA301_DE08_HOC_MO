"""
Vercel FastAPI Entrypoint cho Học Mở – AI Business Diagnostic Agent (DA301 Đề 08 – Nhóm 6).
Dùng chung 100% AnalyticsAgentOrchestrator, 4 Skills và report_exporter với bản localhost.
"""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import shutil
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

REPO_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = REPO_ROOT / "DA301_DE08_HOC_MO"
WEBSITE_DIR = PROJECT_ROOT / "website"
PUBLIC_DIR = WEBSITE_DIR / "public"

# On Vercel, only /tmp is writable; locally use website/uploads & website/run_outputs
IS_VERCEL = bool(os.environ.get("VERCEL"))
if IS_VERCEL:
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")
TMP_BASE = Path("/tmp/hocmo_agent") if IS_VERCEL else WEBSITE_DIR

sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(WEBSITE_DIR))

import server as core_srv  # Reuse Single Source of Truth helpers from website/server.py

# Point writable dirs to /tmp when running on Vercel serverless
if IS_VERCEL:
    core_srv.UPLOADS_DIR = TMP_BASE / "uploads"
    core_srv.RUNS_DIR = TMP_BASE / "run_outputs"
    core_srv.WEB_LOGS_DIR = TMP_BASE / "logs"
    core_srv.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    core_srv.RUNS_DIR.mkdir(parents=True, exist_ok=True)
    core_srv.WEB_LOGS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Học Mở – AI Business Diagnostic Agent (DA301 Đề 08)", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _read_public_asset(filename: str, media_type: str) -> Response:
    candidates = [
        PUBLIC_DIR / filename,
        Path.cwd() / "DA301_DE08_HOC_MO" / "website" / "public" / filename,
    ]
    for p in candidates:
        if p.is_file():
            return Response(content=p.read_text(encoding="utf-8"), media_type=media_type)
    raise HTTPException(status_code=404, detail=f"Không tìm thấy tệp giao diện: {filename}")


@app.get("/", response_class=HTMLResponse)
def serve_home():
    return _read_public_asset("index.html", "text/html; charset=utf-8")


@app.get("/styles.css")
def serve_css():
    return _read_public_asset("styles.css", "text/css; charset=utf-8")


@app.get("/app.js")
def serve_js():
    return _read_public_asset("app.js", "application/javascript; charset=utf-8")


@app.get("/api/v1/health")
def health():
    raw_ok = False
    try:
        core_srv.resolve_raw_dir()
        raw_ok = True
    except Exception:
        pass
    return {
        "status": "OK",
        "service": "Học Mở – AI Business Diagnostic Agent",
        "version": "2.0.0",
        "runtime": "vercel_serverless" if IS_VERCEL else "fastapi_local",
        "workspace_dataset_ready": raw_ok,
        "skills": ["SKL_01_DATA_PREP", "SKL_02_EDA", "SKL_03_KPI", "SKL_04_DIAGNOSIS"],
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/v1/upload/status")
def upload_status(session_id: str = Query("default"), fallback: bool = Query(True)):
    if ".." in session_id:
        raise HTTPException(status_code=400, detail="session_id không hợp lệ.")
    return core_srv._get_session_status(session_id, use_workspace_fallback=fallback)


@app.post("/api/v1/upload")
async def upload_files(request: Request):
    data = await request.json()
    session_id = str(data.get("session_id") or f"sess_{uuid.uuid4().hex[:8]}")
    if ".." in session_id:
        raise HTTPException(status_code=400, detail="session_id không hợp lệ.")
    use_fallback = bool(data.get("use_workspace_fallback", True))
    files_in = data.get("files")
    if files_in is None and "filename" in data:
        files_in = [{"filename": data["filename"], "content": data.get("content", "")}]
    if not files_in:
        raise HTTPException(status_code=400, detail="Không có tệp nào được gửi lên.")

    sess_dir = core_srv.UPLOADS_DIR / session_id
    sess_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for item in files_in:
        fname = Path(str(item.get("filename", ""))).name
        if not fname.lower().endswith(".csv"):
            saved.append({"filename": fname, "valid": False, "error": "Chỉ chấp nhận tệp .csv"})
            continue
        dest = sess_dir / fname
        dest.write_text(str(item.get("content", "")), encoding="utf-8-sig")
        saved.append(core_srv._validate_csv_file(dest, fname))

    summary = core_srv._get_session_status(session_id, use_workspace_fallback=use_fallback)
    summary["just_uploaded"] = saved
    return summary


@app.delete("/api/v1/upload")
def clear_upload(session_id: str = Query("")):
    if session_id and ".." not in session_id:
        d = core_srv.UPLOADS_DIR / session_id
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
    return {"cleared": True, "session_id": session_id}


@app.get("/api/v1/runs")
def list_runs():
    return {"runs": core_srv._list_runs()}


_MIME_MAP = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".csv": "text/csv; charset=utf-8",
    ".png": "image/png",
    ".json": "application/json; charset=utf-8",
    ".log": "text/plain; charset=utf-8",
}


def _attach_inline_docx(run_id: str, run_dir: Path, results: Dict[str, Any]) -> None:
    docx_path = run_dir / f"HocMo_Diagnostic_Report_{run_id}.docx"
    if docx_path.is_file() and docx_path.stat().st_size > 0:
        results["report_docx_name"] = docx_path.name
        results["report_docx_b64"] = base64.b64encode(docx_path.read_bytes()).decode("ascii")


def _ensure_run_hydrated(run_id: str) -> Path:
    run_dir = (core_srv.RUNS_DIR / run_id).resolve()
    mp = run_dir / "run_meta.json"
    if not mp.exists():
        run_dir.mkdir(parents=True, exist_ok=True)
        core_srv._execute_pipeline_job(
            run_id,
            run_dir,
            "historical_2025",
            None,
            True,
            ["channel", "category", "region", "campus_id", "segment"],
        )
    return run_dir


@app.post("/api/v1/runs")
async def create_run(request: Request):
    try:
        req = await request.json()
    except Exception:
        req = {}
    run_mode = str(req.get("run_mode", "historical_2025"))
    session_id = req.get("session_id")
    use_fallback = bool(req.get("use_workspace_fallback", True))
    dimensions = req.get("dimensions") or ["channel", "category", "region", "campus_id", "segment"]

    run_id = f"run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    run_dir = core_srv.RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    # Execute synchronously on Vercel Serverless (avoids frozen background threads)
    core_srv._execute_pipeline_job(run_id, run_dir, run_mode, session_id, use_fallback, dimensions)
    meta = json.loads((run_dir / "run_meta.json").read_text(encoding="utf-8"))
    results = core_srv._build_full_results(run_id, run_dir, meta)
    _attach_inline_docx(run_id, run_dir, results)
    code = 200 if meta["status"] == "COMPLETED" else 422
    return JSONResponse(status_code=code, content=results)


@app.get("/api/v1/runs/{run_id}/status")
def get_run_status(run_id: str):
    if ".." in run_id:
        raise HTTPException(status_code=400, detail="run_id không hợp lệ.")
    run_dir = _ensure_run_hydrated(run_id)
    return json.loads((run_dir / "run_meta.json").read_text(encoding="utf-8"))


@app.get("/api/v1/runs/{run_id}/results")
def get_run_results(run_id: str):
    if ".." in run_id:
        raise HTTPException(status_code=400, detail="run_id không hợp lệ.")
    run_dir = _ensure_run_hydrated(run_id)
    meta = json.loads((run_dir / "run_meta.json").read_text(encoding="utf-8"))
    results = core_srv._build_full_results(run_id, run_dir, meta)
    _attach_inline_docx(run_id, run_dir, results)
    return results


@app.get("/api/v1/runs/{run_id}/filter")
def filter_run(
    run_id: str,
    quarter: str = Query("ALL"),
    channel: str = Query("ALL"),
    category: str = Query("ALL"),
    campus_id: str = Query("ALL"),
):
    if ".." in run_id:
        raise HTTPException(status_code=400, detail="run_id không hợp lệ.")
    run_dir = _ensure_run_hydrated(run_id)
    return core_srv._filter_run_data(
        run_dir,
        {"quarter": [quarter], "channel": [channel], "category": [category], "campus_id": [campus_id]},
    )


@app.get("/api/v1/runs/{run_id}/download/{rel_path:path}")
def download_artifact(run_id: str, rel_path: str):
    if ".." in run_id or ".." in rel_path:
        raise HTTPException(status_code=400, detail="Đường dẫn không hợp lệ.")
    run_dir = (core_srv.RUNS_DIR / run_id).resolve()
    target = (run_dir / rel_path).resolve()
    if not str(target).startswith(str(run_dir)):
        raise HTTPException(status_code=403, detail="Truy cập bị từ chối.")
    if not target.exists() or not target.is_file():
        # On Vercel Serverless, /tmp is container-local; re-hydrate run outputs if routed to a fresh container
        run_dir = _ensure_run_hydrated(run_id)
        target = (run_dir / rel_path).resolve()
        if not target.exists() and rel_path.lower().endswith(".docx"):
            # Fallback to the regenerated DOCX name if filename differed
            docx_files = list(run_dir.glob("*.docx"))
            if docx_files:
                target = docx_files[0]
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp kết quả.")
    ext = target.suffix.lower()
    mime = _MIME_MAP.get(ext) or mimetypes.guess_type(str(target))[0] or "application/octet-stream"
    raw_bytes = target.read_bytes()
    headers = {"Cache-Control": "no-store"}
    if ext != ".png":
        headers["Content-Disposition"] = f'attachment; filename="{target.name}"'
    return Response(content=raw_bytes, media_type=mime, headers=headers)
