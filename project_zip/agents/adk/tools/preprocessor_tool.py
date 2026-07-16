# """Preprocessor Tools — Clean, parse, normalize, and filter logs."""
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
# async def preprocess_logs(raw_logs: str, tool_context: ToolContext) -> str:
#     """
#     Clean, parse, normalize, and chunk raw log entries.
#     Returns structured, clean logs ready for analysis.
#     """
#     tool_context.state["status"] = "preprocessing"
#     result = await _post("/run", {"query": raw_logs})
#     return result.get("response", str(result))
#
#
# async def filter_logs(
#         clean_logs: str,
#         level: str = None,
#         service: str = None,
#         time_range_start: str = None,
#         time_range_end: str = None,
#         tool_context: ToolContext = None,
# ) -> str:
#     """
#     Filter preprocessed logs by severity level, service name, or time range.
#
#     Args:
#         clean_logs: Preprocessed log content
#         level: Filter by severity (ERROR, WARN, INFO, DEBUG)
#         service: Filter by service name
#         time_range_start: Start time (ISO format)
#         time_range_end: End time (ISO format)
#     """
#     if tool_context:
#         tool_context.state["status"] = "filtering"
#
#     # Build filter query
#     filters = []
#     if level:
#         filters.append(f"level:{level}")
#     if service:
#         filters.append(f"service:{service}")
#     if time_range_start:
#         filters.append(f"from:{time_range_start}")
#     if time_range_end:
#         filters.append(f"to:{time_range_end}")
#
#     query = f"filter logs: {', '.join(filters)}\n\n{clean_logs[:5000]}"
#     result = await _post("/run", {"query": query})
#     return result.get("response", str(result))


import re
from dashboard.dashboard_state import dashboard_state


async def preprocess_logs(log_text: str) -> str:
    """
    Clean and normalize log text.

    Args:
        log_text: Raw log content.
    """
    if not log_text or not log_text.strip():
        return "ERROR: No logs provided."

    lines = []
    dashboard_state.total_logs = 0
    dashboard_state.errors = 0
    dashboard_state.warnings = 0
    dashboard_state.info = 0
    dashboard_state.debug = 0


    for line in log_text.splitlines():
        clean = line.strip()
        if clean:
            lines.append(clean)

            dashboard_state.total_logs += 1        #New Line Added Start

            lower = clean.lower()

            if "error" in lower:
                dashboard_state.errors += 1

            elif "warning" in lower or "warn" in lower:
                dashboard_state.warnings += 1

            elif "info" in lower:
                dashboard_state.info += 1

            else:
                dashboard_state.debug += 1

        
        
    dashboard_state.add_agent("Preprocessor")
    await dashboard_state.broadcast()                   #New line Added here and end here

    return "\n".join(lines)


async def filter_logs(log_text: str, level: str = "error") -> str:
    """
    Filter logs by level.

    Args:
        log_text: Raw log content.
        level: error, warning, info.
    """
    if not log_text or not log_text.strip():
        return "ERROR: No logs provided."

    level = level.lower()
    matched = []

    for line in log_text.splitlines():
        if level in line.lower():
            matched.append(line)

    if not matched:
        return f"No logs found for level: {level}"

    return "\n".join(matched)