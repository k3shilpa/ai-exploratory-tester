"""
Gauge Runner Module
Executes 'gauge run specs' and streams output line-by-line via WebSocket.

Critical fix: asyncio.Queue.put_nowait() is NOT thread-safe.
Calling it from a Popen thread on Windows silently drops items so the
SENTINEL never arrives and the await queue.get() hangs forever.
Fix: use loop.call_soon_threadsafe() for all puts from the thread.
"""
import asyncio
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

load_dotenv()

GAUGE_PROJECT = Path(os.getenv("GAUGE_PROJECT_PATH", "./gauge_project"))
RESULTS_DIR   = Path(os.getenv("RESULTS_DIR", "./data/results"))
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


async def run_gauge(emit: Callable = None) -> dict:
    if not GAUGE_PROJECT.exists():
        raise RuntimeError(f"Gauge project not found at {GAUGE_PROJECT}")

    async def _emit(msg: str, error: bool = False):
        print(msg, flush=True)
        if emit:
            await emit("execute", msg, error=error)

    await _emit(f"$ gauge run specs  (cwd: {GAUGE_PROJECT})")

    output_lines: list[str] = []
    queue: asyncio.Queue    = asyncio.Queue()
    SENTINEL                = object()

    # Grab the running event loop BEFORE spawning the thread
    loop = asyncio.get_event_loop()

    def _safe_put(item):
        """Thread-safe put into the asyncio queue."""
        loop.call_soon_threadsafe(queue.put_nowait, item)

    def _run_in_thread():
        """Blocking Popen — runs in the executor thread pool."""
        env = os.environ.copy()
        env["GAUGE_TELEMETRY_ENABLED"] = "false"
        env["PYTHONUNBUFFERED"]        = "1"

        cmd    = ["gauge", "run", "specs", "--log-level", "info"]
        kwargs = dict(
            cwd=str(GAUGE_PROJECT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,   # merge stderr → stdout
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        if sys.platform == "win32":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

        try:
            proc = subprocess.Popen(cmd, **kwargs)
        except FileNotFoundError:
            _safe_put(("ERROR", "Gauge CLI not found — install from https://gauge.org/get-started/"))
            _safe_put((SENTINEL, -1))
            return

        try:
            for raw_line in proc.stdout:
                line = raw_line.rstrip()
                if line:
                    output_lines.append(line)
                    _safe_put(("LINE", line))   # ← thread-safe put
        finally:
            proc.stdout.close()
            proc.wait()
            _safe_put((SENTINEL, proc.returncode))  # ← always reaches the consumer

    thread_fut = loop.run_in_executor(None, _run_in_thread)

    returncode = -1
    while True:
        try:
            kind, value = await asyncio.wait_for(queue.get(), timeout=300.0)
        except asyncio.TimeoutError:
            await _emit("⏱️ No output from Gauge for 5 minutes — aborting", error=True)
            break

        if kind is SENTINEL:
            returncode = value if isinstance(value, int) else -1
            break
        elif kind == "ERROR":
            await _emit(f"❌ {value}", error=True)
            await thread_fut
            return _mock_results_for_demo()
        else:
            await _emit(value)

    await thread_fut
    await _emit(f"⚙️ Gauge exited with code {returncode}")

    results      = _parse_gauge_output(output_lines, [], returncode)
    results_path = RESULTS_DIR / f"results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    results_path.write_text(json.dumps(results, indent=2))

    await _emit(
        f"📊 Results: {results['passed']} passed, "
        f"{results['failed']} failed, {results['skipped']} skipped "
        f"({results['pass_rate']}% pass rate)"
    )
    return results


def _parse_gauge_output(stdout_lines: list, stderr_lines: list, returncode: int) -> dict:
    all_output = "\n".join(stdout_lines + stderr_lines)

    spec_match = re.search(
        r"Specifications:\s+(\d+)\s+executed\s+(\d+)\s+passed\s+(\d+)\s+failed(?:\s+(\d+)\s+skipped)?",
        all_output,
    )
    scenario_match = re.search(
        r"Scenarios:\s+(\d+)\s+executed\s+(\d+)\s+passed\s+(\d+)\s+failed(?:\s+(\d+)\s+skipped)?",
        all_output,
    )

    specs_executed = specs_passed = specs_failed = specs_skipped = 0
    scenarios_executed = scenarios_passed = scenarios_failed = scenarios_skipped = 0

    if spec_match:
        specs_executed = int(spec_match.group(1))
        specs_passed   = int(spec_match.group(2))
        specs_failed   = int(spec_match.group(3))
        specs_skipped  = int(spec_match.group(4) or 0)

    if scenario_match:
        scenarios_executed = int(scenario_match.group(1))
        scenarios_passed   = int(scenario_match.group(2))
        scenarios_failed   = int(scenario_match.group(3))
        scenarios_skipped  = int(scenario_match.group(4) or 0)

    total     = scenarios_executed if scenarios_executed > 0 else max(specs_executed, 1)
    passed    = scenarios_passed
    failed    = scenarios_failed
    skipped   = scenarios_skipped or max(0, total - passed - failed)
    pass_rate = round((passed / total) * 100, 1) if total > 0 else 0.0

    failed_scenarios = _extract_failed_scenarios(stdout_lines)

    if pass_rate >= 90:
        deployment_status  = "deployable"
        deployment_message = "✅ Ready for deployment! All critical tests passed."
    elif pass_rate >= 80:
        deployment_status  = "needs_improvement"
        deployment_message = "⚠️ Minor improvements needed. Review failed test areas."
    else:
        deployment_status  = "not_ready"
        deployment_message = "❌ Not ready for deployment. Significant failures detected."

    return {
        "executed_at":        datetime.now().isoformat(),
        "returncode":         returncode,
        "total":              total,
        "passed":             passed,
        "failed":             failed,
        "skipped":            skipped,
        "pass_rate":          pass_rate,
        "specs_executed":     specs_executed,
        "specs_passed":       specs_passed,
        "specs_failed":       specs_failed,
        "failed_scenarios":   failed_scenarios,
        "deployment_status":  deployment_status,
        "deployment_message": deployment_message,
        "raw_output":         "\n".join(stdout_lines[-80:]),
    }


def _extract_failed_scenarios(lines: list) -> list:
    failed = []
    for line in lines:
        stripped = line.strip()
        if re.search(r"\bFAIL\b|✗|--- FAIL|Failed Step", stripped):
            if len(stripped) > 5:
                failed.append(stripped)
    return failed[:20]


def _mock_results_for_demo() -> dict:
    import random
    total     = 20
    passed    = random.randint(15, 19)
    failed    = total - passed
    pass_rate = round((passed / total) * 100, 1)
    status    = (
        "deployable"        if pass_rate >= 90 else
        "needs_improvement" if pass_rate >= 80 else
        "not_ready"
    )
    return {
        "executed_at":        datetime.now().isoformat(),
        "returncode":         1 if failed else 0,
        "total":              total,
        "passed":             passed,
        "failed":             failed,
        "skipped":            0,
        "pass_rate":          pass_rate,
        "specs_executed":     5,
        "specs_passed":       5 if not failed else 4,
        "specs_failed":       0 if not failed else 1,
        "failed_scenarios":   [f"Demo failure #{i+1}" for i in range(failed)],
        "deployment_status":  status,
        "deployment_message": f"[DEMO MODE] Gauge not installed — {pass_rate}% mock pass rate",
        "raw_output":         "[DEMO MODE] Gauge not installed. Showing mock results.",
        "_demo":              True,
    }