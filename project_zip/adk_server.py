"""
ADK Server - FastAPI backend for Log Analysis Multi-Agent System.

Run:
    python adk_server.py --port 9000

Main endpoints:
    GET  /health
    GET  /agents
    GET  /tools
    GET  /history-json
    POST /run
    POST /run_stream
"""

import argparse
import asyncio
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import chromadb
import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from dashboard.dashboard_state import dashboard_state, broadcast

# Make project imports work when running this file directly
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from agents.base_agent import A2AMessage, MessageType  # noqa: E402


# -----------------------------------------------------------------------------
# ChromaDB
# -----------------------------------------------------------------------------
CHROMA_DB_PATH = os.getenv("CHROMA_DB_PATH", str(BASE_DIR / "memory_store" / "chroma_db"))
chroma_client = chromadb.PersistentClient(
    path=CHROMA_DB_PATH,
    settings=chromadb.Settings(anonymized_telemetry=False),
)


# -----------------------------------------------------------------------------
# Models
# -----------------------------------------------------------------------------
class RunRequest(BaseModel):
    query: str = Field(..., description="Log text, file path, or question")
    session_id: Optional[str] = Field(None, description="Existing chat/session id")


class RunResponse(BaseModel):
    response: str
    session_id: str
    pipeline_stages: List[str] = Field(default_factory=list)
    confidence: float = 0.8
    agent_used: str = "orchestrator"
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class AgentCardResponse(BaseModel):
    name: str
    description: str
    capabilities: List[str]
    tools: List[Dict[str, Any]]
    model_requirements: List[str]


class HealthResponse(BaseModel):
    status: str = "healthy"
    agents_loaded: int = 0
    models_loaded: int = 0
    uptime_seconds: float = 0.0


# -----------------------------------------------------------------------------
# App globals
# -----------------------------------------------------------------------------
app = FastAPI(
    title="Log Analysis Multi-Agent System",
    description="ADK-compatible API for log analysis with specialized agents",
    version="2.1.0",
)

orchestrator = None
model_manager = None
communication_bus = None
startup_time: Optional[datetime] = None

# -----------------------------------------------------------------------------
# WebSocket routes
# -----------------------------------------------------------------------------
@app.websocket("/ws/dashboard")
async def dashboard_ws(websocket: WebSocket):

    await websocket.accept()

    dashboard_state.clients.add(websocket)

    try:

        while True:

            await websocket.receive_text()

    except:

        dashboard_state.clients.remove(websocket)



# -----------------------------------------------------------------------------
# ChromaDB helpers
# -----------------------------------------------------------------------------
def make_context_text(text: str, max_len: int = 45) -> str:
    clean = str(text or "").strip().replace("\n", " ")
    clean = " ".join(clean.split())
    return clean[:max_len] if len(clean) > max_len else clean


def _safe_json_loads(value: Any, default: Any) -> Any:
    if isinstance(value, (list, dict)):
        return value
    try:
        return json.loads(value or "")
    except Exception:
        return default


def get_chroma_history(limit: int = 10) -> List[Dict[str, Any]]:
    """Return one item per session with full messages list."""
    try:
        collection = chroma_client.get_or_create_collection("log_analyses")
        data = collection.get(include=["documents", "metadatas"])

        history: List[Dict[str, Any]] = []
        ids = data.get("ids", [])
        documents = data.get("documents", [])
        metadatas = data.get("metadatas", [])

        for index, item_id in enumerate(ids):
            metadata = metadatas[index] or {}
            document = documents[index] or ""
            session_id = metadata.get("session_id") or item_id
            messages = _safe_json_loads(metadata.get("messages", "[]"), [])

            # Skip old broken records where no useful message exists
            if not messages and not metadata.get("response") and not document:
                continue

            context_text = metadata.get("context_text") or ""
            if not context_text:
                if messages:
                    context_text = make_context_text(messages[0].get("query", "New Chat"))
                else:
                    context_text = make_context_text(document or "New Chat")

            history.append(
                {
                    "id": item_id,
                    "session_id": session_id,
                    "query": metadata.get("query", ""),
                    "response": metadata.get("response", ""),
                    "context_text": context_text,
                    "messages": messages,
                    "created_at": metadata.get("created_at", ""),
                    "updated_at": metadata.get("updated_at", metadata.get("created_at", "")),
                }
            )

        history.sort(key=lambda x: x.get("updated_at") or x.get("created_at") or "", reverse=True)
        return history[:limit]

    except Exception as exc:
        print("[HISTORY] Failed to load ChromaDB history:", exc)
        return []


def save_ai_response_to_chromadb(query: str, response: str, session_id: str) -> None:
    """Save every user/AI turn under the same session id.

    Important:
    - One Chroma document per session.
    - Previous messages are preserved.
    - New query on old session updates the same record instead of creating duplicate chats.
    """
    try:
        collection = chroma_client.get_or_create_collection("log_analyses")

        query = str(query or "").strip()
        response = str(response or "").strip()
        now = datetime.now().isoformat(timespec="seconds")

        existing = collection.get(ids=[session_id], include=["documents", "metadatas"])
        new_message = {"query": query, "response": response, "created_at": now}

        if existing.get("ids"):
            old_metadata = existing["metadatas"][0] or {}
            old_document = existing["documents"][0] or ""
            messages = _safe_json_loads(old_metadata.get("messages", "[]"), [])
            messages.append(new_message)

            full_text = f"{old_document}\n\nUser: {query}\nAI: {response}".strip()
            first_query = messages[0].get("query", query) if messages else query

            collection.update(
                ids=[session_id],
                documents=[full_text],
                metadatas=[
                    {
                        "session_id": session_id,
                        "query": query,
                        "response": response,
                        "context_text": make_context_text(response, max_len=40),
                        "messages": json.dumps(messages, ensure_ascii=False),
                        "created_at": old_metadata.get("created_at", now),
                        "updated_at": now,
                    }
                ],
            )
            print("[ChromaDB] Updated session:", session_id)
        else:
            messages = [new_message]
            full_text = f"User: {query}\nAI: {response}"

            collection.add(
                ids=[session_id],
                documents=[full_text],
                metadatas=[
                    {
                        "session_id": session_id,
                        "query": query,
                        "response": response,
                        "context_text": make_context_text(response, max_len=40),
                        "messages": json.dumps(messages, ensure_ascii=False),
                        "created_at": now,
                        "updated_at": now,
                    }
                ],
            )
            print("[ChromaDB] Created session:", session_id)

    except Exception as exc:
        print("[ChromaDB] Save error:", exc)


# -----------------------------------------------------------------------------
# Startup / shutdown
# -----------------------------------------------------------------------------
@app.on_event("startup")
async def startup() -> None:
    global orchestrator, model_manager, communication_bus, startup_time

    print("[ADK Server] Initializing...")

    from config import MAX_MEMORY_GB
    from models.manager import ModelManager
    from agentos.communication_bus import CommunicationBus
    from main import SystemBootstrap

    model_manager = ModelManager(max_memory_gb=MAX_MEMORY_GB)
    await model_manager.initialize()

    communication_bus = CommunicationBus()
    agents, orchestrator = await SystemBootstrap.create_all_agents(model_manager, communication_bus)

    await communication_bus.start()

    if orchestrator:
        await orchestrator.initialize()

    startup_time = datetime.utcnow()

    print(f"[ADK Server] Ready — {len(agents)} agents loaded")
    print(f"[ADK Server] Endpoints: /run, /run_stream, /agents, /tools, /health")


@app.on_event("shutdown")
async def shutdown():
    """Shutdown the system."""
    global communication_bus
    if communication_bus:
        await communication_bus.stop()
    print("[ADK Server] Shutdown complete")


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def _get_agent(agent_type: str):
    """Get a specific agent by type from the communication bus."""
    global communication_bus
    if not communication_bus:
        return None

    for agent_id, agent in communication_bus.agents.items():
        if agent.capability.agent_name == agent_type:
            return agent
    return None


async def _run_agent(agent_type: str, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    agent = _get_agent(agent_type)
    if not agent:
        raise HTTPException(status_code=503, detail=f"{agent_type} agent not available")

    msg = A2AMessage(
        message_type=MessageType.REQUEST,
        sender_id="adk_server",
        sender_type="external",
        target_id=agent.agent_id,
        task={"action": action, **payload},
    )
    response = await agent.process(msg)
    return {"response": json.dumps(response.response, default=str)}


# -----------------------------------------------------------------------------
# API endpoints
# -----------------------------------------------------------------------------
@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    global orchestrator, model_manager, communication_bus, startup_time

    if not orchestrator:
        raise HTTPException(status_code=503, detail="System not initialized")

    model_status = model_manager.get_status() if model_manager else {}
    bus_status = await communication_bus.get_status() if communication_bus else {}
    uptime = (datetime.utcnow() - startup_time).total_seconds() if startup_time else 0.0

    return HealthResponse(
        status="healthy",
        agents_loaded=bus_status.get("registered_agents", 0),
        models_loaded=model_status.get("total_loads", 0),
        uptime_seconds=uptime
    )


@app.get("/agents", response_model=List[AgentCardResponse])
async def list_agents():
    """List all registered agents with their ADK cards."""
    global communication_bus

    if not communication_bus:
        raise HTTPException(status_code=503, detail="Communication bus not initialized")

    bus_status = await communication_bus.get_status()
    agents = []

    for agent_info in bus_status.get("agents", []):
        agent_id = agent_info.get("id")
        agent = communication_bus.agents.get(agent_id)
        if not agent:
            continue

        if agent:
            card = agent.adk_card
            agents.append(AgentCardResponse(
                name=card.name,
                description=card.description,
                capabilities=card.capabilities,
                tools=card.tools,
                model_requirements=card.model_requirements
            ))

    return agents


@app.get("/tools")
async def list_tools():
    """List all available tools across all agents."""
    global communication_bus

    if not communication_bus:
        raise HTTPException(status_code=503, detail="Communication bus not initialized")

    all_tools = []

    for agent_id, agent in communication_bus.agents.items():
        card = agent.adk_card
        for tool in card.tools:
            tool["provided_by"] = card.name
            all_tools.append(tool)

    return {"tools": all_tools, "count": len(all_tools)}

# Get history from ChromaDB to display UI
@app.get("/history-json")
async def history_json():
    return {
        "history": get_chroma_history(limit=10)
    }


@app.post("/run", response_model=RunResponse)
async def run_query(request: RunRequest):
    """
    Run a log analysis query and return the full response.

    Accepts:
    - Pasted log entries
    - File paths (e.g., "logs/error.log")
    - Terminal commands (e.g., "command:dir")
    - Image paths (e.g., "screenshots/error.png")
    - Questions about errors
    """
    global orchestrator

    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")

    try:
        session_id = request.session_id or str(uuid.uuid4())
        response = await orchestrator.handle_user_query(request.query)

        dashboard_state.total_queries += 1
        await broadcast()
    
        # New line added for data saved in db
        save_ai_response_to_chromadb(
            query=request.query,
            response=str(response),
            session_id=session_id
        )
        # End new line

        # Extract confidence from the orchestrator's last execution
        confidence = 0.8  # Default
        pipeline_stages = ["extract", "preprocess", "analyze", "solve", "validate"]

        if orchestrator.execution_history:
            last = orchestrator.execution_history[-1]
            if isinstance(last, dict):
                confidence = last.get("confidence", 0.8)

        return RunResponse(
            response=response,
            session_id=request.session_id,
            pipeline_stages=pipeline_stages,
            confidence=confidence
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@app.post("/run_stream")
async def run_query_stream(request: RunRequest):
    """
    Run a log analysis query and stream the response as it's generated.

    This uses Server-Sent Events (SSE) for real-time streaming.
    """
    global orchestrator

    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")

    async def generate():
        """Stream the response."""
        try:
            # Send start event
            yield f"data: {json.dumps({'type': 'start', 'query': request.query[:100]})}\n\n"

            # Run the analysis
            response = await orchestrator.handle_user_query(request.query)

            # Stream the response in chunks
            chunks = response.split('\n')
            for chunk in chunks:
                if chunk.strip():
                    yield f"data: {json.dumps({'type': 'content', 'text': chunk})}\n\n"
                    await asyncio.sleep(0.1)  # Small delay for streaming effect

            # Send end event
            yield f"data: {json.dumps({'type': 'end', 'status': 'complete'})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

@app.post("/agent/extractor")
async def extractor_endpoint(request: dict):
    """Extract logs from files, images, terminal, or text."""
    agent = _get_agent("extractor")
    msg = A2AMessage(
        message_type=MessageType.REQUEST,
        sender_id="adk_server",
        sender_type="external",
        target_id=agent.agent_id,
        task={"action": "extract", **request},
    )
    response = await agent.process(msg)
    return {"response": json.dumps(response.response, default=str)}


@app.post("/agent/preprocessor")
async def preprocessor_endpoint(request: dict):
    """Clean and structure raw logs."""
    agent = _get_agent("preprocessor")
    msg = A2AMessage(
        message_type=MessageType.REQUEST,
        sender_id="adk_server",
        sender_type="external",
        target_id=agent.agent_id,
        task={"action": "preprocess", **request},
    )
    response = await agent.process(msg)
    return {"response": json.dumps(response.response, default=str)}


@app.post("/agent/analyzer")
async def analyzer_endpoint(request: dict):
    """Classify logs, detect intent, assess severity."""
    agent = _get_agent("analyzer")
    msg = A2AMessage(
        message_type=MessageType.REQUEST,
        sender_id="adk_server",
        sender_type="external",
        target_id=agent.agent_id,
        task={"action": "analyze", **request},
    )
    response = await agent.process(msg)
    return {"response": json.dumps(response.response, default=str)}


@app.post("/agent/solver")
async def solver_endpoint(request: dict):
    """Root cause analysis and fix generation."""
    agent = _get_agent("solver")
    msg = A2AMessage(
        message_type=MessageType.REQUEST,
        sender_id="adk_server",
        sender_type="external",
        target_id=agent.agent_id,
        task={"action": "solve", **request},
    )
    response = await agent.process(msg)
    return {"response": json.dumps(response.response, default=str)}


@app.post("/agent/debugger")
async def debugger_endpoint(request: dict):
    """Parse stack traces and generate patches."""
    agent = _get_agent("debugger")
    msg = A2AMessage(
        message_type=MessageType.REQUEST,
        sender_id="adk_server",
        sender_type="external",
        target_id=agent.agent_id,
        task={"action": "debug", **request},
    )
    response = await agent.process(msg)
    return {"response": json.dumps(response.response, default=str)}


@app.post("/agent/critic")
async def critic_endpoint(request: dict):
    """Validate solution quality."""
    agent = _get_agent("critic")
    msg = A2AMessage(
        message_type=MessageType.REQUEST,
        sender_id="adk_server",
        sender_type="external",
        target_id=agent.agent_id,
        task={"action": "validate", **request},
    )
    response = await agent.process(msg)
    return {"response": json.dumps(response.response, default=str)}


@app.post("/agent/memory")
async def memory_endpoint(request: Dict[str, Any]):
    return await _run_agent("memory", request.get("action", "retrieve"), request)


@app.delete("/history/{session_id}")
async def delete_history(session_id: str):
    try:
        collection = chroma_client.get_or_create_collection("log_analyses")
        collection.delete(ids=[session_id])
        return {"status": "deleted", "session_id": session_id}
    except Exception as e:
        return {"status": "error", "message": str(e)}
    

@app.post("/history/{session_id}/rename")
async def rename_history(session_id: str, request: Dict[str, Any]):
    try:
        new_title = str(request.get("title", "")).strip()

        if not new_title:
            raise HTTPException(status_code=400, detail="Title is required")

        collection = chroma_client.get_or_create_collection("log_analyses")
        existing = collection.get(ids=[session_id], include=["documents", "metadatas"])

        if not existing.get("ids"):
            raise HTTPException(status_code=404, detail="Session not found")

        old_metadata = existing["metadatas"][0] or {}
        old_document = existing["documents"][0] or ""

        old_metadata["context_text"] = make_context_text(new_title, max_len=40)
        old_metadata["updated_at"] = datetime.now().isoformat(timespec="seconds")

        collection.update(
            ids=[session_id],
            documents=[old_document],
            metadatas=[old_metadata],
        )

        return {
            "status": "renamed",
            "session_id": session_id,
            "context_text": old_metadata["context_text"]
        }

    except HTTPException:
        raise
    except Exception as e:
        return {"status": "error", "message": str(e)}


# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ADK Server for Log Analysis Multi-Agent System")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()

    print(f"""
============================================================
 LOG ANALYSIS MULTI-AGENT SYSTEM - ADK Server
============================================================
Server: http://{args.host}:{args.port}
Docs:   http://{args.host}:{args.port}/docs
""")

    uvicorn.run("adk_server:app", host=args.host, port=args.port, reload=args.reload)