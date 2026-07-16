"""
ADK Template UI Server

Run this after backend is running:
    python adk_server.py --port 9000
    python adk_template_server.py

Open:
    http://127.0.0.1:8083
"""

import os
import uuid
from pathlib import Path
from typing import Any, Dict, List

import requests
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

BASE_DIR = Path(__file__).resolve().parent
ADK_BACKEND_URL = os.getenv("ADK_BACKEND_URL", "http://127.0.0.1:9000")

app = FastAPI(title="ADK Log Analyzer UI")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def get_backend_history() -> List[Dict[str, Any]]:
    try:
        res = requests.get(f"{ADK_BACKEND_URL}/history-json", timeout=10)
        res.raise_for_status()
        return res.json().get("history", [])
    except Exception as exc:
        print("[UI] Failed to load backend history:", exc)
        return []


def find_session(history: List[Dict[str, Any]], session_id: str) -> Dict[str, Any] | None:
    for item in history:
        if item.get("session_id") == session_id:
            return item
    return None


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(
        name = "index.html",
        request = request, 
        context = {
            "request": request,
            "session_id": str(uuid.uuid4()),
            "history": get_backend_history(),
            "messages": [],
            "error": None,
        },
    )


@app.get("/c/{session_id}", response_class=HTMLResponse)
async def load_session(request: Request, session_id: str):
    history = get_backend_history()
    selected = find_session(history, session_id)

    return templates.TemplateResponse(
        name = "index.html",
        request = request,
        context = {
            "request": request,
            "query":  "",
            "result": None,
            "error": None,
            "session_id": session_id,
            "history": history,
            "messages": selected.get("messages", []) if selected else [],
            "error": None if selected else "Session not found. You can continue with this session id.",
        },
    )


# @app.post("/run")
# async def proxy_run(request: Request):
#     body = await request.json()
#     query = str(body.get("query", "")).strip()
#     session_id = body.get("session_id") or str(uuid.uuid4())

#     if not query:
#         return JSONResponse({"detail": "Query is required", "session_id": session_id}, status_code=400)

#     try:
#         res = requests.post(
#             f"{ADK_BACKEND_URL}/run",
#             json={"query": query, "session_id": session_id},
#         )
#         return JSONResponse(res.json(), status_code=res.status_code)
#     except Exception as exc:
#         return JSONResponse(
#             {"response": f"ADK backend call failed: {exc}", "session_id": session_id},
#             status_code=500,
#         )

@app.post("/run")
async def proxy_run(request: Request):
    body = await request.json()

    query = body.get("query", "")
    session_id = body.get("session_id") or str(uuid.uuid4())

    try:
        from agents.adk.root_agent import run_root_agent

        response = await run_root_agent(
            query=query,
            session_id=session_id
        )

        return JSONResponse({
            "response": response,
            "session_id": session_id
        })

    except Exception as e:
        return JSONResponse(
            {
                "response": f"Root agent failed: {e}",
                "session_id": session_id
            },
            status_code=500
        )

@app.get("/history-json")
async def proxy_history_json():
    try:
        res = requests.get(f"{ADK_BACKEND_URL}/history-json")
        res.raise_for_status()
        return res.json()
    except Exception as exc:
        return {"history": [], "error": str(exc)}
    

@app.delete("/history/{session_id}")
async def proxy_delete_history(session_id: str):
    try:
        res = requests.delete(f"{ADK_BACKEND_URL}/history/{session_id}")
        return JSONResponse(res.json(), status_code=res.status_forcode)
    except Exception as exc:
        return JSONResponse({"status": "error", "message": str(exc)}, status_code=500)
    

@app.post("/history/{session_id}/rename")
async def proxy_rename_history(session_id: str, request: Request):
    try:
        body = await request.json()

        res = requests.post(
            f"{ADK_BACKEND_URL}/history/{session_id}/rename",
            json=body,
        )

        return JSONResponse(res.json(), status_code=res.status_code)

    except Exception as exc:
        return JSONResponse({"status": "error", "message": str(exc)}, status_code=500)


@app.get("/health")
async def ui_health():
    try:
        res = requests.get(f"{ADK_BACKEND_URL}/health")
        return {"ui": "healthy", "backend": res.json()}
    except Exception as exc:
        return {"ui": "healthy", "backend_error": str(exc)}


if __name__ == "__main__":
    uvicorn.run("adk_template_server:app", host="127.0.0.1", port=8083, reload=False)
