# Log Analysis Multi-Agent System

This project is a FastAPI-based Log Analysis and Log Debugging system. It uses a multi-agent architecture to process logs, analyze errors, suggest fixes, debug issues, validate results, and store/reuse memory through ChromaDB.

The updated version also includes a simple HTML + CSS dashboard so users can run log analysis from the browser without using Postman or API calls manually.

---

## Main Features

- FastAPI backend server
- ADK-compatible API endpoints
- Multi-agent log analysis workflow
- Extractor, Preprocessor, Analyzer, Solver, Debugger, Critic, and Memory tools
- ChromaDB-based memory support
- Local model / ADK integration support
- API documentation using FastAPI `/docs`
- New browser UI using HTML templates and CSS

---

## Updated Project Structure

```text
project_zip/
│
├── adk_server.py
├── agent.py
├── README.md
│
├── templates/
│   └── index.html
│
├── static/
│   └── css/
│       └── style.css
│
├── agents/
│   ├── adk/
│   │   ├── root_agent.py
│   │   ├── server.py
│   │   ├── instructions.py
│   │   └── tools/
│   │       ├── analyzer_tool.py
│   │       ├── critic_tool.py
│   │       ├── debugger_tool.py
│   │       ├── extractor_tools.py
│   │       ├── memory_tool.py
│   │       ├── pipeline_tool.py
│   │       ├── preprocessor_tool.py
│   │       ├── server_tool.py
│   │       └── solver_tool.py
│   │
│   ├── analyzer/
│   ├── critic/
│   ├── debugger/
│   ├── extractor/
│   ├── memory/
│   ├── preprocessor/
│   ├── solver/
│   └── base_agent.py
│
├── agentos/
│   ├── agent_registry.py
│   ├── capability_registry.py
│   ├── communication_bus.py
│   ├── message_protocol.py
│   ├── model_manager.py
│   └── session_manager.py
│
└── memory_store/
```

---

## What Was Changed

Templating was added to the project using FastAPI Jinja2 templates.

### 1. Changed File

```text
adk_server.py
```

The following changes were added:

```python
from fastapi.responses import StreamingResponse, JSONResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
```

Static and template configuration was added:

```python
BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
```

A new dashboard route was added:

```python
@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "query": "",
            "result": None,
            "error": None,
            "session_id": "default",
        },
    )
```

A new HTML form submit route was added:

```python
@app.post("/ui/analyze", response_class=HTMLResponse)
async def analyze_from_ui(request: Request):
    form = await request.form()
    query = str(form.get("query", "")).strip()
    session_id = str(form.get("session_id", "default")).strip() or "default"

    response = await orchestrator.handle_user_query(query)
    return templates.TemplateResponse("index.html", context)
```

This route receives input from the HTML page and sends it to the orchestrator.

---

## Newly Added Files

### 1. HTML Template

```text
templates/index.html
```

Purpose:

- Displays the main dashboard page
- Provides a form to enter log input, file path, or debugging question
- Shows analysis result on the same page
- Shows errors if analysis fails
- Provides links to `/docs`, `/health`, `/agents`, and `/tools`

---

### 2. CSS File

```text
static/css/style.css
```

Purpose:

- Adds styling for the dashboard
- Styles sidebar, form, buttons, cards, result box, and error box
- Keeps frontend simple using only HTML and CSS

---

## How the New UI Works

1. User opens the browser at:

```text
http://127.0.0.1:9000/
```

2. The `/` route loads:

```text
templates/index.html
```

3. CSS is loaded from:

```text
static/css/style.css
```

4. User enters log input or file path in the form.

5. Form submits to:

```text
POST /ui/analyze
```

6. Backend calls:

```python
orchestrator.handle_user_query(query)
```

7. Result is displayed back on the same HTML page.

---

## Existing API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Browser dashboard UI |
| POST | `/ui/analyze` | Submit analysis from HTML form |
| POST | `/run` | Run analysis using API |
| POST | `/run_stream` | Run analysis with streaming response |
| GET | `/agents` | List registered agents |
| GET | `/tools` | List available tools |
| GET | `/health` | Check server health |
| GET | `/docs` | FastAPI Swagger documentation |

---

## How to Run the Project

### 1. Open project folder

```bash
cd project_zip
```

### 2. Create virtual environment

```bash
python -m venv .venv
```

### 3. Activate virtual environment

For Windows PowerShell:

```bash
.venv\Scripts\activate
```

For CMD:

```bash
.venv\Scripts\activate.bat
```

For Linux/Mac:

```bash
source .venv/bin/activate
```

### 4. Install dependencies

If your project has `requirements.txt`:

```bash
pip install -r requirements.txt
```

If dependencies are already installed, skip this step.

### 5. Run FastAPI server

```bash
python adk_server.py --port 9000
```

Or:

```bash
uvicorn adk_server:app --reload --host 127.0.0.1 --port 9000
```

### 6. Open browser

```text
http://127.0.0.1:9000/
```

---

## How to Use the Dashboard

1. Open `http://127.0.0.1:9000/`
2. Enter a session ID, for example:

```text
default
```

3. Enter log input, for example:

```text
ERROR: Null pointer exception at line 45
```

4. Click **Run Analysis**
5. The result will appear below the form.

---

## Example API Request

You can also use the API directly.

```bash
curl -X POST "http://127.0.0.1:9000/run" ^
  -H "Content-Type: application/json" ^
  -d "{\"query\": \"ERROR: Null pointer exception at line 45\", \"session_id\": \"default\"}"
```

For Linux/Mac:

```bash
curl -X POST "http://127.0.0.1:9000/run" \
  -H "Content-Type: application/json" \
  -d '{"query": "ERROR: Null pointer exception at line 45", "session_id": "default"}'
```

---

## Project Workflow

```text
User Input
   ↓
FastAPI Server
   ↓
Orchestrator Agent
   ↓
Extractor Agent / Tool
   ↓
Preprocessor Agent / Tool
   ↓
Analyzer Agent / Tool
   ↓
Solver Agent / Tool
   ↓
Debugger Agent / Tool
   ↓
Critic / Validator
   ↓
Memory Store / ChromaDB
   ↓
Final Response
```

---

## Agent Responsibilities

### Extractor

Extracts log content from file paths, raw text, terminal output, or structured formats.

### Preprocessor

Cleans logs and prepares useful text for analysis.

### Analyzer

Finds issue type, error reason, severity, and possible root cause.

### Solver

Suggests possible solutions and troubleshooting steps.

### Debugger

Provides debugging explanation, fixes, and possible code/config changes.

### Critic

Validates the response quality and checks whether the answer is safe and useful.

### Memory

Stores and retrieves previous issue patterns using ChromaDB.

---

## Notes

- The new frontend uses only HTML and CSS.
- No JavaScript was added.
- API endpoints are still available and unchanged.
- The UI is added on top of the existing backend.
- The main backend logic is still inside `adk_server.py` and agent files.

---

## Daily Status Points

- Added HTML and CSS-based dashboard templating in the FastAPI log analysis project.
- Integrated browser form submission with the existing orchestrator flow using `/ui/analyze`.
- Updated project documentation with setup steps, workflow, endpoints, and template changes.
