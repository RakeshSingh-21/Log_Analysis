# """Critic Tools — Validate solution quality and safety."""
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
# async def validate_solution(
#         solution: str,
#         original_logs: str = "",
#         tool_context: ToolContext = None,
# ) -> str:
#     """
#     Validate a proposed solution for factual consistency, logical coherence,
#     completeness, safety, and hallucinations.
#
#     Args:
#         solution: The proposed solution to validate
#         original_logs: Original log content for evidence checking
#     """
#     if tool_context:
#         tool_context.state["status"] = "validating"
#
#     query = f"validate this solution:\n\n{solution[:3000]}\n\nOriginal logs:\n{original_logs[:3000]}"
#     result = await _post("/run", {"query": query})
#     return result.get("response", str(result))

def validate_solution(solution: str) -> str:
    """
    Validate proposed solution.

    Args:
        solution: Solution text.
    """
    if not solution or not solution.strip():
        return "ERROR: No solution provided."

    unsafe_words = ["delete system32", "format c:", "shutdown /s"]

    for word in unsafe_words:
        if word in solution.lower():
            return "Unsafe solution detected."

    return "Solution looks safe and valid."
