from fastapi import FastAPI
from fastapi import WebSocket
from fastapi import Request
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

from dashboard.dashboard_state import dashboard_state
from dashboard.websocket_manager import manager

import asyncio


app = FastAPI(title="AI Log Dashboard")

templates = Jinja2Templates(directory="templates")

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def dashboard(request: Request):

    return templates.TemplateResponse(
        name = "dashboard.html",
        request = request,
        context= {
            "request": request
        }
    )


@app.get("/api/dashboard")
async def dashboard_data():

    return dashboard_state.data


@app.websocket("/ws")
async def websocket(websocket: WebSocket):

    await manager.connect(websocket)

    try:

        while True:

            await websocket.receive_text()

    except:

        manager.disconnect(websocket)


async def broadcaster():

    while True:

        await manager.broadcast(dashboard_state.to_dict())

        await asyncio.sleep(1)


@app.on_event("startup")
async def startup():

    asyncio.create_task(broadcaster())