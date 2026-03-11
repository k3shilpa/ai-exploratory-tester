"""
AI-Driven Exploratory Testing - FastAPI Backend
Handles: extraction, AI generation, conversion, execution, reporting
"""
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

load_dotenv(override=True)

# ── Fix 1: Make imports work whether you run from project root OR backend/ ────
# Adds both the project root and backend/ to sys.path so all imports resolve.
_THIS_DIR = Path(__file__).parent.resolve()
_PROJECT_ROOT = _THIS_DIR.parent.resolve()
for _p in [str(_THIS_DIR), str(_PROJECT_ROOT)]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

app = FastAPI(title="AI Exploratory Tester", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── WebSocket Connection Manager ─────────────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        dead = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                dead.append(connection)
        for conn in dead:
            self.disconnect(conn)


manager = ConnectionManager()


# ─── Request / Response Models ─────────────────────────────────────────────────

class TestRequest(BaseModel):
    url: str
    options: Optional[dict] = {}

class ResumeRequest(BaseModel):
    step: str          # "convert" | "execute" | "report"
    url: Optional[str] = ""
    options: Optional[dict] = {}


# ─── Health ────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "message": "AI Exploratory Tester running"}


# ─── WebSocket ─────────────────────────────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        # Fix 2: Robust keep-alive — handles all disconnect/error variants cleanly
        while True:
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
            except asyncio.TimeoutError:
                # Send a ping to keep the connection alive
                try:
                    await websocket.send_json({"type": "ping"})
                except Exception:
                    break  # Client gone
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        manager.disconnect(websocket)


# ─── Full Pipeline ──────────────────────────────────────────────────────────────

@app.post("/api/run-full-pipeline")
async def run_full_pipeline(request: TestRequest, background_tasks: BackgroundTasks):
    url = request.url.strip()
    if not url.startswith("http"):
        raise HTTPException(status_code=400, detail="Invalid URL. Must start with http/https")

    # Fix 3: Use FastAPI BackgroundTasks instead of raw asyncio.create_task.
    # BackgroundTasks properly surfaces exceptions and integrates with the request lifecycle.
    background_tasks.add_task(_run_pipeline_async, url)
    return {"status": "started", "message": "Pipeline started. Follow progress via WebSocket."}


# ─── Resume Pipeline ────────────────────────────────────────────────────────────

@app.post("/api/resume-pipeline")
async def resume_pipeline(request: ResumeRequest, background_tasks: BackgroundTasks):
    """Resume pipeline from a specific step using the latest saved intermediate files."""
    valid_steps = {"convert", "execute", "report"}
    if request.step not in valid_steps:
        raise HTTPException(status_code=400, detail=f"step must be one of: {valid_steps}")

    background_tasks.add_task(_resume_pipeline_async, request.step, request.url)
    return {"status": "started", "message": f"Resuming from step: {request.step}"}


# ─── Pipeline Implementation ────────────────────────────────────────────────────

def _count_elements(elements: dict) -> int:
    """Count total elements across all element-list keys (Fix 4: was using wrong key)."""
    list_keys = ["input_fields", "forms", "buttons", "navigation_links",
                 "selects", "checkboxes", "textareas", "all_elements"]
    for key in list_keys:
        val = elements.get(key)
        if isinstance(val, list) and val:
            return len(val)
    # Fallback: sum all list values
    return sum(len(v) for v in elements.values() if isinstance(v, list))


async def _run_pipeline_async(url: str):
    # Fix 5: Use try/except _inside_ the function so errors are broadcast to UI
    # and don't silently vanish in a fire-and-forget task.
    try:
        # Fix 6: Import using the flexible path set up at module load.
        # These work whether the package is called as 'backend.x' or just 'x'.
        from extractor.web_extractor import extract_elements
        from ai.rag_engine import initialize_rag
        from ai.testcase_generator import generate_testcases
        from converter.json_to_spec import convert_to_spec
        from converter.spec_to_impl import generate_step_impl
        from executor.gauge_runner import run_gauge
        from reporter.pdf_generator import generate_pdf_report
    except ImportError:
        from backend.extractor.web_extractor import extract_elements
        from backend.ai.rag_engine import initialize_rag
        from backend.ai.testcase_generator import generate_testcases
        from backend.converter.json_to_spec import convert_to_spec
        from backend.converter.spec_to_impl import generate_step_impl
        from backend.executor.gauge_runner import run_gauge
        from backend.reporter.pdf_generator import generate_pdf_report

    async def emit(stage: str, message: str, data: dict = None, error: bool = False):
        await manager.broadcast({
            "stage": stage,
            "message": message,
            "data": data or {},
            "error": error,
        })

    try:
        # ── Step 1: Extract ──────────────────────────────────────────────────
        await emit("extract", f"🔍 Starting web extraction for: {url}")
        await emit("extract", "🌐 Opening browser and navigating...")
        elements = await extract_elements(url)
        count = _count_elements(elements)
        await emit("extract", "✅ Elements extracted successfully")

        # ── Step 2: RAG Init + Test Generation ───────────────────────────────
        await emit("generate", "🧠 Initializing RAG knowledge base...")
        rag = await initialize_rag(elements)
        await emit("generate", "⚡ Generating test cases with Groq LLaMA3...")
        testcases = await generate_testcases(elements, rag, emit)
        await emit("generate", f"✅ Generated {len(testcases)} test cases", {"count": len(testcases)})

        # ── Step 3: Convert to Gauge ──────────────────────────────────────────
        await emit("convert", "📝 Converting test cases to Gauge .spec files...")
        # Fix 7: Run blocking sync functions in a thread pool — prevents freezing the event loop
        spec_files = await asyncio.to_thread(convert_to_spec, testcases, url)
        await emit("convert", "🔧 Auto-generating step_impl.py...")
        await asyncio.to_thread(generate_step_impl, spec_files, url)
        await emit("convert", f"✅ Created {len(spec_files)} spec files + step_impl.py")

        # ── Step 4: Execute ───────────────────────────────────────────────────
        await emit("execute", "🚀 Running: gauge run specs...")
        results = await run_gauge(emit)
        await emit("execute", "✅ Execution complete", {"results": results})

        # ── Step 5: Generate Report ───────────────────────────────────────────
        await emit("report", "📊 Generating AI-powered PDF report...")
        report_path = await generate_pdf_report(results, url, testcases)
        await emit("report", "✅ Report ready for download", {
            "report_path": str(report_path),
            "results": results,
        })

    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        print(f"\n{'='*60}\nPIPELINE ERROR:\n{error_details}\n{'='*60}\n")
        await emit("error", f"❌ Pipeline failed: {str(e)}", {"traceback": error_details}, error=True)


async def _resume_pipeline_async(step: str, url: str):
    """Resume from convert / execute / report using latest saved files."""
    try:
        from extractor.web_extractor import extract_elements
        from ai.rag_engine import initialize_rag
        from ai.testcase_generator import generate_testcases
        from converter.json_to_spec import convert_to_spec
        from converter.spec_to_impl import generate_step_impl
        from executor.gauge_runner import run_gauge
        from reporter.pdf_generator import generate_pdf_report
    except ImportError:
        from backend.extractor.web_extractor import extract_elements
        from backend.ai.rag_engine import initialize_rag
        from backend.ai.testcase_generator import generate_testcases
        from backend.converter.json_to_spec import convert_to_spec
        from backend.converter.spec_to_impl import generate_step_impl
        from backend.executor.gauge_runner import run_gauge
        from backend.reporter.pdf_generator import generate_pdf_report

    async def emit(stage: str, message: str, data: dict = None, error: bool = False):
        await manager.broadcast({
            "stage": stage,
            "message": message,
            "data": data or {},
            "error": error,
        })

    try:
        tc_dir = Path(os.getenv("TESTCASES_DIR", "./data/testcases"))
        results_dir = Path(os.getenv("RESULTS_DIR", "./data/results"))

        # Load latest test cases from disk
        tc_files = sorted(tc_dir.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
        testcases = []
        if tc_files:
            saved = json.loads(tc_files[0].read_text())
            testcases = saved.get("test_cases", [])

        if step == "convert":
            await emit("convert", "📝 Re-converting test cases to Gauge .spec files...")
            spec_files = await asyncio.to_thread(convert_to_spec, testcases, url)
            await emit("convert", "🔧 Auto-generating step_impl.py...")
            await asyncio.to_thread(generate_step_impl, spec_files, url)
            await emit("convert", f"✅ Created {len(spec_files)} spec files + step_impl.py")
            step = "execute"  # cascade

        if step == "execute":
            await emit("execute", "🚀 Running: gauge run specs...")
            results = await run_gauge(emit)
            await emit("execute", "✅ Execution complete", {"results": results})
            step = "report"  # cascade

        if step == "report":
            # Load latest results
            result_files = sorted(results_dir.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
            results = json.loads(result_files[0].read_text()) if result_files else {}
            await emit("report", "📊 Generating AI-powered PDF report...")
            report_path = await generate_pdf_report(results, url, testcases)
            await emit("report", "✅ Report ready for download", {
                "report_path": str(report_path),
                "results": results,
            })

    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        print(f"\n{'='*60}\nRESUME ERROR:\n{error_details}\n{'='*60}\n")
        await emit("error", f"❌ Resume failed: {str(e)}", {"traceback": error_details}, error=True)


# ─── Download / Results Endpoints ──────────────────────────────────────────────

@app.get("/api/results/latest")
async def get_latest_results():
    results_dir = Path(os.getenv("RESULTS_DIR", "./data/results"))
    files = sorted(results_dir.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
    if not files:
        raise HTTPException(status_code=404, detail="No results found")
    return json.loads(files[0].read_text())


@app.get("/api/download/report")
async def download_report():
    results_dir = Path(os.getenv("RESULTS_DIR", "./data/results"))
    pdfs = sorted(results_dir.glob("*.pdf"), key=lambda f: f.stat().st_mtime, reverse=True)
    if not pdfs:
        raise HTTPException(status_code=404, detail="No PDF report found")
    return FileResponse(pdfs[0], media_type="application/pdf", filename="test_report.pdf")


@app.get("/api/download/testcases")
async def download_testcases():
    tc_dir = Path(os.getenv("TESTCASES_DIR", "./data/testcases"))
    files = sorted(tc_dir.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
    if not files:
        raise HTTPException(status_code=404, detail="No test cases found")
    return FileResponse(files[0], media_type="application/json", filename="testcases.json")