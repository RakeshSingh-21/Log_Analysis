# """Debugger Tools — Stack trace parsing and code patch generation."""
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
# async def debug_trace(
#         stack_trace: str,
#         language: str = "auto",
#         tool_context: ToolContext = None,
# ) -> str:
#     """
#     Parse a stack trace and generate code patches with language-specific analysis.
#
#     Args:
#         stack_trace: Full stack trace text to analyze
#         language: Programming language (python, java, javascript, typescript, go, auto)
#     """
#     if tool_context:
#         tool_context.state["status"] = "debugging"
#
#     query = f"debug this {language} stack trace:\n\n{stack_trace[:5000]}"
#     result = await _post("/run", {"query": query})
#     return result.get("response", str(result))

import re


def debug_trace(log_text: str) -> str:
    """
    Debug Python traceback.

    Args:
        log_text: Python traceback text.
    """
    if not log_text or not log_text.strip():
        return "ERROR: No traceback provided."

    error_line = "Not found"
    file_line = "Not found"

    for line in log_text.splitlines():
        if line.strip().startswith("File "):
            file_line = line.strip()

    patterns = [
        r"NameError:.*",
        r"TypeError:.*",
        r"ValueError:.*",
        r"ImportError:.*",
        r"ModuleNotFoundError:.*",
        r"FileNotFoundError:.*",
    ]

    for pattern in patterns:
        match = re.search(pattern, log_text)
        if match:
            error_line = match.group(0)
            break

    if "NameError" in error_line and "citation" in error_line:
        fix = """
Remove [citation:8] from your Python code.

Wrong:
print("INFO: Using Hugging Face mirror (hf-mirror.com) for faster download.") [citation:8]

Correct:
print("INFO: Using Hugging Face mirror (hf-mirror.com) for faster download.")
"""
    else:
        fix = "Check the variable/module/function mentioned in the final traceback line."

    return f"""
Traceback Location:
{file_line}

Main Error:
{error_line}

Fix:
{fix}
""".strip()