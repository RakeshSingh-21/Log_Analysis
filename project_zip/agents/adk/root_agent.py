"""
ADK Root Agent — Entry point for the Log Analysis Multi-Agent System.
Defines the orchestrator agent with all available tools.
"""
from google.adk.agents import LlmAgent
from google.adk.models import LiteLlm

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agents.adk.server import start_model_server, get_model_url
from agents.adk.instructions import ORCHESTRATOR_INSTRUCTION
from agents.adk.tools import ALL_TOOLS


# Start model server before creating agent
start_model_server()

# Create the ADK orchestrator agent
root_agent = LlmAgent(
    name="log_analysis_orchestrator",
    description=(
        "Multi-agent log analysis system powered by local Gemma model. "
        "Analyze logs from files, images, terminal output, or pasted text. "
        "Provides root cause analysis, fix suggestions, code patches, "
        "summaries, comparisons, and trend analysis."
    ),
    model=LiteLlm(
        model="openai/qwen2.5:3b",
        api_base="http://127.0.0.1:8088/v1",
        api_key="not-needed",
    ),
    instruction=ORCHESTRATOR_INSTRUCTION,
    tools=ALL_TOOLS,

)

APP_NAME = "log_analysis_final"
USER_ID = "ui_user"

session_service = InMemorySessionService()

runner = Runner(
    agent=root_agent,
    app_name=APP_NAME,
    session_service=session_service,
)


async def run_root_agent(query: str, session_id: str) -> str:
    try:
        await session_service.create_session(
            app_name=APP_NAME,
            user_id=USER_ID,
            session_id=session_id,
        )
    except Exception:
        pass

    message = f"""
SESSION_ID: {session_id}

USER_QUERY:
{query}
"""

    content = types.Content(
        role="user",
        parts=[types.Part(text=message)]
    )

    final_text = ""

    async for event in runner.run_async(
        user_id=USER_ID,
        session_id=session_id,
        new_message=content,
    ):
        if event.is_final_response():
            if event.content and event.content.parts:
                final_text = event.content.parts[0].text

    return final_text or "No response from root agent."
