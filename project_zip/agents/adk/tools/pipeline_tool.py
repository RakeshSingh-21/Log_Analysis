# """Pipeline Tools — Full pipeline execution, comparison, and NL queries."""
# import httpx
# from google.adk.tools import ToolContext
#
# API_BASE = "http://127.0.0.1:8000"
#
#
# async def _post(endpoint: str, data: dict, timeout: int = 1200) -> dict:
#     async with httpx.AsyncClient(timeout=timeout) as client:
#         response = await client.post(f"{API_BASE}{endpoint}", json=data)
#         return response.json() if response.status_code == 200 else {"error": response.text}
#
#
# async def full_pipeline(query: str, tool_context: ToolContext) -> str:
#     """
#     Run the complete log analysis pipeline.
#     Handles: files, pasted text, terminal commands, images, and natural language questions.
#
#     Pipeline: extract → preprocess → analyze → solve → validate
#
#     Args:
#         query: Log entries, file path, terminal command (command:...), or image path
#     """
#     tool_context.state["status"] = "running_full_pipeline"
#     result = await _post("/run", {"query": query})
#     return result.get("response", str(result))
#
#
# async def compare_logs(source1: str, source2: str, tool_context: ToolContext) -> str:
#     """
#     Compare two log sources and identify differences.
#
#     Args:
#         source1: First log source (file path or pasted content)
#         source2: Second log source (file path or pasted content)
#     """
#     tool_context.state["status"] = "comparing"
#     query = f"compare these two log sources:\n\nSource 1: {source1[:3000]}\n\nSource 2: {source2[:3000]}"
#     result = await _post("/run", {"query": query})
#     return result.get("response", str(result))
#
#
# async def natural_language_query(question: str, tool_context: ToolContext) -> str:
#     """
#     Handle general natural language questions about logs.
#
#     Examples:
#     - "show me all errors from auth-service"
#     - "what caused the timeout yesterday"
#     - "are there any security issues"
#     - "summarize the production errors from today"
#
#     Args:
#         question: Natural language question about logs
#     """
#     tool_context.state["status"] = "processing_query"
#     result = await _post("/run", {"query": question})
#     return result.get("response", str(result))

from agents.adk.tools.extractor_tools import extract_file
from agents.adk.tools.preprocessor_tool import preprocess_logs
from agents.adk.tools.analyzer_tool import analyze_logs
from agents.adk.tools.solver_tool import solve_error
from dashboard.dashboard_state import dashboard_state


async def full_pipeline(path: str) -> str:
    """
    Run full log pipeline on a file path.

    Args:
        path: Log file path.
    """
    content = extract_file(path)

    if content.startswith("ERROR:"):
        return content

    cleaned = preprocess_logs(content)
    analysis = analyze_logs(cleaned)
    solution = solve_error(cleaned)

    dashboard_state.add_agent("Preprocessor")

    dashboard_state.add_agent("Analyzer")

    dashboard_state.add_agent("Recommendation")

    return f"""
Extracted Real File Content:
{content[:1000]}

Preprocessed Logs:
{cleaned[:1000]}

Analysis:
{analysis}

Solution:
{solution}
""".strip()


def compare_logs(log_a: str, log_b: str) -> str:
    """
    Compare two log texts.

    Args:
        log_a: First log.
        log_b: Second log.
    """
    return f"""
Log A Lines: {len(log_a.splitlines())}
Log B Lines: {len(log_b.splitlines())}

Log A Errors: {log_a.lower().count("error")}
Log B Errors: {log_b.lower().count("error")}
""".strip()


def natural_language_query(query: str) -> str:
    """
    Handle natural language log query.

    Args:
        query: User query.
    """
    return f"""
Received query:
{query}

Please provide a log file path or pasted log content for analysis.
""".strip()
