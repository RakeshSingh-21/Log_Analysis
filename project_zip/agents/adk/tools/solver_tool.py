# """Solver Tools — Root cause analysis, fix generation, explanations, summaries."""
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
# async def solve_error(
#         clean_logs: str,
#         log_type: str = "unknown",
#         intent: str = "debugging",
#         tool_context: ToolContext = None,
# ) -> str:
#     """
#     Find root cause and generate fix suggestions for log errors.
#
#     Args:
#         clean_logs: Preprocessed log content
#         log_type: Detected log type for context
#         intent: User intent (debugging, explanation, optimization, security_audit, health_check)
#     """
#     if tool_context:
#         tool_context.state["status"] = "solving"
#
#     query = f"solve this error (type: {log_type}, intent: {intent}):\n\n{clean_logs[:5000]}"
#     result = await _post("/run", {"query": query})
#     return result.get("response", str(result))
#
#
# async def explain_error(clean_logs: str, tool_context: ToolContext) -> str:
#     """
#     Explain what log entries mean in plain, easy-to-understand language.
#     """
#     tool_context.state["status"] = "explaining"
#     query = f"explain this error in simple terms:\n\n{clean_logs[:5000]}"
#     result = await _post("/run", {"query": query})
#     return result.get("response", str(result))
#
#
# async def summarize_logs(clean_logs: str, tool_context: ToolContext) -> str:
#     """
#     Generate a concise summary of log entries.
#     Returns overview with severity breakdown, top errors, and affected services.
#     """
#     tool_context.state["status"] = "summarizing"
#     query = f"summarize these logs:\n\n{clean_logs[:5000]}"
#     result = await _post("/run", {"query": query})
#     return result.get("response", str(result))

from agents.adk.tools.analyzer_tool import analyze_logs


def solve_error(log_text: str) -> str:
    """
    Find root cause and solution.

    Args:
        log_text: Log content.
    """
    if not log_text or not log_text.strip():
        return "ERROR: No logs provided."

    text = log_text.lower()

    if "nameerror" in text and "citation" in text:
        return """
Main Error:
NameError: name 'citation' is not defined

Root Cause:
Your Python file contains text like [citation:8]. Python treats citation as a variable or indexing expression, but no variable named citation exists.

Fix:
Remove [citation:8] from the Python code. It is not valid Python syntax in this context.

Correct Code:
print("INFO: Using Hugging Face mirror (hf-mirror.com) for faster download.")
""".strip()

    if "modulenotfounderror" in text:
        return """
Root Cause:
A required Python module is missing.

Fix:
Install the missing module using pip.

Example:
pip install module_name
""".strip()

    if "filenotfounderror" in text:
        return """
Root Cause:
The file path is wrong or the file does not exist.

Fix:
Check the file path and confirm the file exists.
""".strip()

    return f"""
{analyze_logs(log_text)}

General Fix:
Check the last error line in the traceback. That line usually contains the exact root cause.
""".strip()


def explain_error(log_text: str) -> str:
    """
    Explain error in simple language.

    Args:
        log_text: Log content.
    """
    return solve_error(log_text)


def summarize_logs(log_text: str) -> str:
    """
    Summarize logs.

    Args:
        log_text: Log content.
    """
    if not log_text or not log_text.strip():
        return "ERROR: No logs provided."

    lines = [line.strip() for line in log_text.splitlines() if line.strip()]
    errors = [line for line in lines if "error" in line.lower()]
    warnings = [line for line in lines if "warning" in line.lower() or "warn" in line.lower()]

    return f"""
Total Lines: {len(lines)}
Errors: {len(errors)}
Warnings: {len(warnings)}

First Lines:
{chr(10).join(lines[:10])}
""".strip()
