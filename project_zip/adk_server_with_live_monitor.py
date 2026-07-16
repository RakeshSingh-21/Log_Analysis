"""
adk_server_with_live_monitor.py
================================

Drop this file into the ROOT of project_zip (next to adk_server.py) and run
IT instead of adk_server.py in Terminal 2. It does NOT edit, patch, or
monkey-patch the behaviour of any existing file — it only imports the
existing, unmodified `adk_server.app` FastAPI object and attaches one
additional background asyncio task to it via the public
`app.add_event_handler(...)` API. Every existing route (`/run`,
`/ws/dashboard`, `/history-json`, etc.) keeps working exactly as before.

WHY THIS FILE IS NECESSARY
---------------------------
Your dashboard page (served by dashboard_server.py on :8005) loads
static/js/dashboard.js, which opens a WebSocket to:

    ws://127.0.0.1:9000/ws/dashboard

That endpoint already lives inside adk_server.py and already streams
`dashboard_state` every time something calls `broadcast()` in THAT SAME
PROCESS. The problem is that when you send a query from Terminal 3
(adk_template_server.py, :8083), the whole agent pipeline
(agents/adk/root_agent.py -> tools -> preprocessor_tool.py /
analyzer_tool.py / pipeline_tool.py) runs INSIDE the :8083 process, not
inside :9000. Since these are two separate OS processes, updates made to
`dashboard_state` in the 8083 process never reach the 9000 process, so the
socket your browser is listening to stays silent.

This script fixes that gap without touching a single existing file: it runs
a background "log analysis" task inside the :9000 process that watches the
things every terminal writes to disk regardless of which one produced
them, and re-broadcasts on the same socket the dashboard is already
connected to:

  1. memory_store/audit/pipeline_<today>.json
     Structured JSON-Lines events (query_start, pipeline_stage_completed,
     errors, etc.) written by utils/audit_logger.py from WHICHEVER process
     is running the pipeline (8083 UI or 9000 API). This is the primary,
     richest live source.

  2. memory_store/logs/system.log
     Plain text log written by utils/logger.py's AgentLogger
     ("%(asctime)s [%(LEVEL)s] [%(name)s] %(message)s").

  3. logs/mcp_client.log and logs/mcp_proxy.log
     Existing MCP-related logs ("TIMESTAMP | LEVEL | logger | message").

  4. Health polling of all three servers:
       Terminal 1  http://127.0.0.1:8088/v1/models  (llama_cpp_server, qwen2.5 --
                                                       this build has no /health,
                                                       so /v1/models is used instead)
       Terminal 2  http://127.0.0.1:9000/health   (adk_server, this process)
       Terminal 3  http://127.0.0.1:8083/health   (adk_template_server)

Every new line/event found updates the SAME `dashboard_state` object that
adk_server.py already imports, and calls the SAME `broadcast()` function it
already uses at the end of `/run` -- so the browser sees it in real time
with no change to dashboard_server.py, dashboard.html, dashboard.js, or
dashboard_state.py.

HOW TO RUN (4 terminals total)
-------------------------------
Terminal 1 (unchanged):
    python -m llama_cpp.server --model <qwen2.5 path> --port 8088

Terminal 2 (NEW -- replaces "python adk_server.py --port 9000"):
    python adk_server_with_live_monitor.py --port 9000

Terminal 3 (unchanged):
    python adk_template_server.py

Terminal 4 (your dashboard, already how you run it):
    uvicorn dashboard.dashboard_server:app --host 127.0.0.1 --port 8005

Then open http://127.0.0.1:8005/ and submit queries from
http://127.0.0.1:8083/ -- the dashboard updates live.
"""

import argparse
import asyncio
import json
import re
from datetime import datetime
from pathlib import Path

import httpx

# --- Import the EXISTING, UNMODIFIED adk_server module -----------------
# Importing (rather than editing) it registers every route it defines,
# including /ws/dashboard, exactly as "python adk_server.py" would.
import adk_server  # noqa: E402

# Same singleton object adk_server.py itself uses (module is cached by
# Python, so this is literally the same object in memory).
from dashboard.dashboard_state import dashboard_state, broadcast  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent
AUDIT_DIR = BASE_DIR / "memory_store" / "audit"
SYSTEM_LOG = BASE_DIR / "memory_store" / "logs" / "system.log"
MCP_CLIENT_LOG = BASE_DIR / "logs" / "mcp_client.log"
MCP_PROXY_LOG = BASE_DIR / "logs" / "mcp_proxy.log"

HEALTH_TARGETS = {
    # llama_cpp.server (the Python package running Terminal 1) does not
    # implement /health or /metrics -- it only serves the OpenAI-style
    # /v1/... routes, so we use /v1/models as the liveness check instead.
    "Terminal 1 - llama_cpp_server :8088": "http://127.0.0.1:8088/v1/models",
    "Terminal 2 - adk_server :9000": "http://127.0.0.1:9000/health",
    "Terminal 3 - adk_template_server :8083": "http://127.0.0.1:8083/health",
}

# Map raw agent/stage names found in logs/audit events onto the dataset
# labels dashboard.js already charts (Parser, Analyzer, Recommendation,
# Summary) so the existing, unmodified line chart actually fills in.
AGENT_NAME_MAP = {
    "extractor": "Parser",
    "preprocessor": "Parser",
    "preprocess": "Parser",
    "analyzer": "Analyzer",
    "analyze": "Analyzer",
    "solver": "Recommendation",
    "solve": "Recommendation",
    "debugger": "Recommendation",
    "debug": "Recommendation",
    "critic": "Summary",
    "validate": "Summary",
    "memory": "Summary",
    "orchestrator": "Summary",
}

LEVEL_RE = re.compile(r"\b(ERROR|WARNING|WARN|INFO|DEBUG)\b")
MCP_LINE_RE = re.compile(r"^\S+\s+\S+\s*\|\s*(\w+)\s*\|")


# -------------------------------------------------------------------------
# Generic append-only file tailer (no extra dependencies needed)
# -------------------------------------------------------------------------
class FileTailer:
    """Remembers a byte offset and returns only lines appended since the
    last check. Starts at end-of-file so old/historical content is never
    replayed -- only genuinely new, live activity is reported."""

    def __init__(self, path: Path):
        self.path = path
        self.offset = path.stat().st_size if path.exists() else 0

    def read_new_lines(self):
        if not self.path.exists():
            return []
        try:
            size = self.path.stat().st_size
        except FileNotFoundError:
            return []

        if size < self.offset:
            # File was rotated/truncated -- start over from the top.
            self.offset = 0

        lines = []
        try:
            with open(self.path, "r", encoding="utf-8", errors="ignore") as f:
                f.seek(self.offset)
                for line in f:
                    line = line.rstrip("\r\n")
                    if line.strip():
                        lines.append(line)
                self.offset = f.tell()
        except Exception:
            pass
        return lines


def today_audit_path() -> Path:
    today = datetime.utcnow().strftime("%Y-%m-%d")
    return AUDIT_DIR / f"pipeline_{today}.json"


# -------------------------------------------------------------------------
# Individual monitors -- each runs forever as its own asyncio task
# -------------------------------------------------------------------------
async def monitor_audit_trail():
    """Primary live source: structured pipeline events written by
    utils/audit_logger.py, no matter which terminal produced them."""
    current_path = today_audit_path()
    tailer = FileTailer(current_path)

    while True:
        new_path = today_audit_path()
        if new_path != current_path:  # daily rotation
            current_path = new_path
            tailer = FileTailer(current_path)

        changed = False
        for line in tailer.read_new_lines():
            try:
                event = json.loads(line)
            except Exception:
                continue

            event_type = str(event.get("event_type", ""))

            if event_type == "query_start":
                dashboard_state.total_queries += 1
                dashboard_state.add_agent("Parser")
                changed = True
                continue

            agent_type = (
                event.get("agent_type")
                or (event.get("sender") or {}).get("agent_type")
                or ""
            )
            label = AGENT_NAME_MAP.get(str(agent_type).lower())
            if label:
                dashboard_state.add_agent(label)
                changed = True

            status = str(event.get("status", "")).lower()
            error = event.get("error")
            if error or "fail" in event_type.lower() or status == "failed":
                dashboard_state.add_log("ERROR")
                changed = True
            elif status == "completed" or "completed" in event_type.lower():
                dashboard_state.add_log("INFO")
                changed = True

        if changed:
            await broadcast()

        await asyncio.sleep(1.0)


async def monitor_text_log(path: Path, is_mcp_format: bool = False):
    """Tails a plain-text log file and buckets lines into
    ERROR/WARNING/INFO/DEBUG counts."""
    tailer = FileTailer(path)
    while True:
        changed = False
        for line in tailer.read_new_lines():
            level = None
            if is_mcp_format:
                m = MCP_LINE_RE.match(line)
                if m:
                    level = m.group(1).upper()
            if not level:
                m = LEVEL_RE.search(line)
                if m:
                    level = m.group(1).upper()
            if level:
                dashboard_state.add_log(level)
                changed = True

        if changed:
            await broadcast()

        await asyncio.sleep(1.0)


async def monitor_health():
    """Polls all three servers' /health endpoints and reports state
    changes (up<->down) into the live activity feed."""
    last_status = {name: None for name in HEALTH_TARGETS}

    async with httpx.AsyncClient(timeout=3.0) as client:
        while True:
            changed = False
            for name, url in HEALTH_TARGETS.items():
                up = False
                try:
                    r = await client.get(url)
                    up = r.status_code == 200
                except Exception:
                    up = False

                if last_status[name] != up:
                    last_status[name] = up
                    state_txt = "UP" if up else "DOWN"
                    dashboard_state.add_agent(f"{name} {state_txt}")
                    changed = True

            if changed:
                await broadcast()

            await asyncio.sleep(5.0)


async def start_background_monitor():
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    (BASE_DIR / "memory_store" / "logs").mkdir(parents=True, exist_ok=True)

    print("[LiveMonitor] Background log analysis started -- watching "
          "audit trail, system.log, mcp logs, and health of :8088/:9000/:8083")

    asyncio.create_task(monitor_audit_trail())
    asyncio.create_task(monitor_text_log(SYSTEM_LOG))
    asyncio.create_task(monitor_text_log(MCP_CLIENT_LOG, is_mcp_format=True))
    asyncio.create_task(monitor_text_log(MCP_PROXY_LOG, is_mcp_format=True))
    asyncio.create_task(monitor_health())


# NOTE: newer Starlette/FastAPI versions removed `app.add_event_handler`.
# Instead of hooking into FastAPI's startup-event system at all, we run the
# uvicorn server and our background monitor as two concurrent asyncio tasks
# in the same event loop below. adk_server.py's own @app.on_event("startup")
# handler (agent/model init) is untouched and still fires normally when
# uvicorn starts serving the app -- this is purely an alternate way of
# scheduling our extra task, not a change to adk_server.py's behavior.


async def _run_everything(host: str, port: int):
    import uvicorn

    config = uvicorn.Config(adk_server.app, host=host, port=port)
    server = uvicorn.Server(config)

    await asyncio.gather(
        server.serve(),
        start_background_monitor(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="adk_server.py + background live dashboard feed"
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9000)
    args = parser.parse_args()

    print(f"""
============================================================
 ADK Server + Live Dashboard Monitor
============================================================
Server: http://{args.host}:{args.port}
Docs:   http://{args.host}:{args.port}/docs
Dashboard socket this feeds: ws://{args.host}:{args.port}/ws/dashboard
""")

    asyncio.run(_run_everything(args.host, args.port))
