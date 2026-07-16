# """Memory Tools — Search past analyses, store results, detect trends."""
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
# async def search_memory(query: str, limit: int = 5, tool_context: ToolContext = None) -> str:
#     """
#     Search for past log analyses similar to the current case using vector search.
#
#     Args:
#         query: Error message or log text to find similar past cases for
#         limit: Maximum number of results to return
#     """
#     if tool_context:
#         tool_context.state["status"] = "searching_memory"
#
#     result = await _post("/run", {"query": f"search memory for: {query}"})
#     return result.get("response", str(result))
#
#
# async def store_analysis(
#         log_content: str,
#         analysis: str = "",
#         log_type: str = "unknown",
#         tool_context: ToolContext = None,
# ) -> str:
#     """
#     Save a completed log analysis for future retrieval.
#
#     Args:
#         log_content: Original log text that was analyzed
#         analysis: The analysis results to store
#         log_type: Detected log type for categorization
#     """
#     if tool_context:
#         tool_context.state["status"] = "storing"
#
#     result = await _post("/run", {
#         "query": f"store this analysis (type: {log_type}):\n\nLogs: {log_content[:2000]}\n\nAnalysis: {analysis[:2000]}"
#     })
#     return result.get("response", str(result))
#
#
# async def trend_analysis(
#         error_type: str = "",
#         time_range_start: str = "",
#         time_range_end: str = "",
#         tool_context: ToolContext = None,
# ) -> str:
#     """
#     Detect trends in stored error patterns over time.
#
#     Args:
#         error_type: Specific error type to analyze (e.g., "ConnectionRefused")
#         time_range_start: Start of time range (ISO format)
#         time_range_end: End of time range (ISO format)
#     """
#     if tool_context:
#         tool_context.state["status"] = "analyzing_trends"
#
#     query = f"analyze trends for {error_type}" if error_type else "analyze error trends"
#     if time_range_start:
#         query += f" from {time_range_start}"
#     if time_range_end:
#         query += f" to {time_range_end}"
#
#     result = await _post("/run", {"query": query})
#     return result.get("response", str(result))

_MEMORY = []


def search_memory(query: str) -> str:
    """
    Search simple in-memory past cases.

    Args:
        query: Search text.
    """
    if not _MEMORY:
        return "No memory records found."

    results = []
    for item in _MEMORY:
        if query.lower() in item.lower():
            results.append(item)

    if not results:
        return "No similar memory found."

    return "\n\n".join(results)


def store_analysis(analysis: str) -> str:
    """
    Store analysis in memory.

    Args:
        analysis: Analysis text.
    """
    if not analysis or not analysis.strip():
        return "ERROR: No analysis provided."

    _MEMORY.append(analysis)
    return "Analysis stored in memory."


def trend_analysis(log_text: str) -> str:
    """
    Basic trend analysis.

    Args:
        log_text: Log content.
    """
    if not log_text or not log_text.strip():
        return "ERROR: No logs provided."

    lines = log_text.splitlines()
    error_count = sum(1 for line in lines if "error" in line.lower())
    warning_count = sum(1 for line in lines if "warning" in line.lower())

    return f"""
Trend Analysis:
Total Lines: {len(lines)}
Error Count: {error_count}
Warning Count: {warning_count}
""".strip()