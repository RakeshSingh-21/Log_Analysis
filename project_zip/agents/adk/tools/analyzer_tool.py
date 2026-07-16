# """Analyzer Tools — Classify logs, detect intent, assess severity."""
# import httpx
# from google.adk.tools import ToolContext
#
# API_BASE = "http://127.0.0.1:8000"
#
#
# async def _post(endpoint: str, data: dict, timeout: int = 600) -> dict:
#     async with httpx.AsyncClient(timeout=timeout) as client:
#         response = await client.post(f"{API_BASE}{endpoint}", json=data)
#         return response.json() if response.status_code == 200 else {"error": response.text}
#
#
# async def analyze_logs(clean_logs: str, tool_context: ToolContext) -> str:
#     """
#     Classify log type, detect user intent, assess severity, and identify patterns.
#
#     Returns:
#         Analysis including log_type, severity, intent, patterns, and affected components.
#     """
#     tool_context.state["status"] = "analyzing"
#     result = await _post("/run", {"query": clean_logs})
#     return result.get("response", str(result))

import re
from dashboard.dashboard_state import dashboard_state


async def analyze_logs(log_text: str) -> str:
    """
    Analyze logs and classify type/severity.

    Args:
        log_text: Log content.
    """
    if not log_text or not log_text.strip():
        return "ERROR: No logs provided."

    text = log_text.lower()

    log_type = "Unknown"
    severity = "Low"
    main_error = "Not found"

    if "traceback" in text or ".py" in text or "nameerror" in text:
        log_type = "Python Application Error"
    elif "apache" in text or "status code" in text or "http" in text:
        log_type = "Web Server Log"
    elif "mysql" in text or "sqlalchemy" in text or "database" in text:
        log_type = "Database Error"
    elif "connection refused" in text or "timeout" in text:
        log_type = "Network Error"

    if "traceback" in text or "exception" in text or "error" in text:
        severity = "High"
    elif "warning" in text or "warn" in text:
        severity = "Medium"

    patterns = [
        r"NameError:.*",
        r"TypeError:.*",
        r"ValueError:.*",
        r"ImportError:.*",
        r"ModuleNotFoundError:.*",
        r"FileNotFoundError:.*",
        r"PermissionError:.*",
        r"OperationalError:.*",
        r"IntegrityError:.*",
        r".*status code 500.*",
    ]

    for pattern in patterns:
        match = re.search(pattern, log_text, re.IGNORECASE)
        if match:
            main_error = match.group(0).strip()
            break

    dashboard_state.add_agent("Analyzer")

    return f"""
Log Type: {log_type}
Severity: {severity}
Main Error: {main_error}

Analysis:
The provided log content was analyzed directly. No example or cached log was used.
""".strip()
