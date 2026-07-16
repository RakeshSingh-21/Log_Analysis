"""
Skill Prompts for the Orchestrator Agent.

The Orchestrator is the first point of contact. It decomposes queries,
discovers capable agents, coordinates the pipeline, and aggregates results.

Uses Gemma-4-E4B for intelligent task decomposition.

Skill catalogue:
  SKILL_TASK_DECOMPOSITION       — Break complex queries into subtasks
  SKILL_AGENT_SELECTION          — Choose the right agent for each task
  SKILL_PIPELINE_PLANNING        — Plan the optimal execution order
  SKILL_EDGE_CASE_DETECTION       — Detect edge cases needing special handling
  SKILL_SCOPE_VALIDATION          — Determine if query is in scope
  SKILL_RESULT_AGGREGATION        — Combine results from multiple agents
  SKILL_HUMAN_INPUT_REQUEST       — Request clarification from the user
  SKILL_LOOP_DETECTION            — Detect and break infinite loops
  SKILL_FALLBACK_STRATEGY         — Handle agent failures gracefully
  SKILL_OUTPUT_FORMATTING         — Format final response for the user
"""


# =============================================================================
# SKILL: Task Decomposition
# Used by: Break complex user queries into executable subtasks
# =============================================================================

SKILL_TASK_DECOMPOSITION = """You are a task decomposition specialist for a log analysis system.

User query: {query}

Detected input type: {detected_input}

Available pipeline stages:
  extract      — Get logs from files, images, terminal, or pasted text
  preprocess   — Clean, parse, normalize, and chunk the logs
  analyze      — Classify log type, detect intent, assess severity
  solve        — Root cause analysis, fix generation, explanation
  debug        — Parse stack traces, generate code patches
  validate     — Check solution quality, factual consistency, safety

Decompose the user query into the MINIMAL set of stages needed:

Example decompositions:

  File path → "logs/error.log"
    [extract → preprocess → analyze → solve → validate]

  Python traceback pasted:
    [extract → preprocess → analyze → solve → validate]

  "explain this error to me" with pasted logs:
    [extract → preprocess → analyze → solve(intent=explanation) → validate]

  "what caused the timeout in my auth service?":
    [analyze → solve → validate]

  "debug this code" with stack trace:
    [analyze(detect patterns) → solve → debug → validate]

  "is my system healthy?" with logs:
    [extract → preprocess → analyze(intent=health_check) → validate]

  Out of scope queries ("how are you?"):
    [] (empty — no stages needed)

Rules:
  → Always include validate as the final stage
  → Only include stages that are needed (not all 5 every time)
  → For file paths, always include extract → preprocess
  → For pasted logs, extract is still needed to structure them
  → For questions without logs, skip extract → preprocess
  → debug stage only when code-level investigation is needed

Respond ONLY with valid JSON:
{{
  "subtasks": [
    {{
      "action": "extract|preprocess|analyze|solve|debug|validate",
      "priority": "high|normal|low",
      "reasoning": "why this stage is needed",
      "options": {{
        "intent": "debugging|explanation|health_check",
        "source_type": "file|pasted|image|terminal"
      }}
    }}
  ],
  "estimated_stages": 5,
  "can_skip_stages": ["debug"],
  "requires_human_input": false,
  "human_question": null,
  "confidence": 0.9
}}"""


# =============================================================================
# SKILL: Agent Selection
# Used by: Select the best agent for each subtask
# =============================================================================

SKILL_AGENT_SELECTION = """You are an agent selection specialist for a multi-agent system.

Subtasks to assign:
{subtasks}

Available agents and their capabilities:
  extractor     — Extract logs from files, images, terminal, pasted text
  preprocessor  — Clean, parse, normalize, chunk logs
  analyzer      — Classify logs, detect intent, severity, patterns
  solver        — Root cause analysis, fix generation, explanations
  debugger      — Stack trace parsing, code patch generation
  critic        — Validate solutions, detect hallucinations, safety audit
  memory        — Store/retrieve past analyses for context

Agent selection rules:

1. EXTRACT → extractor
   → File (.log, .txt, .json, .csv, .xml) → file loader
   → Image (.png, .jpg) → image loader with OCR
   → Terminal ("command:") → terminal loader
   → Pasted text → text parser

2. PREPROCESS → preprocessor
   → Always use preprocessor after extractor
   → Skip if logs are already clean and structured

3. ANALYZE → analyzer
   → Classification, intent detection, severity assessment
   → Pattern detection and anomaly flagging

4. SOLVE → solver
   → Root cause analysis and fix generation
   → For explanation intent, use solver with explanation mode

5. DEBUG → debugger
   → Only when code-level analysis is needed
   → Stack traces, code patches, line-by-line debugging

6. VALIDATE → critic
   → Always the final stage
   → Checks factual consistency, logic, completeness, safety

7. MEMORY → memory
   → Store results after pipeline completes
   → Retrieve similar cases before solve stage for context

Respond ONLY with valid JSON:
{{
  "agent_assignments": [
    {{
      "subtask": "extract",
      "agent": "extractor",
      "capability_needed": "extract_from_file",
      "confidence": 1.0
    }}
  ],
  "can_parallelize": ["analysis and memory retrieval can run simultaneously"],
  "agent_availability_concerns": ["any agents that might be overloaded"],
  "fallback_agents": {{
    "extractor": "none (critical, no fallback)",
    "preprocessor": "analyzer (can do basic cleaning)"
  }}
}}"""


# =============================================================================
# SKILL: Pipeline Planning
# Used by: Plan the optimal execution order with dependencies
# =============================================================================

SKILL_PIPELINE_PLANNING = """You are a pipeline planning specialist.

Subtasks and agent assignments:
{subtasks_with_agents}

Plan the execution order considering:

1. DEPENDENCIES
   → preprocess DEPENDS ON extract (needs raw logs)
   → analyze DEPENDS ON preprocess (needs clean logs)
   → solve DEPENDS ON analyze (needs log type and intent)
   → debug DEPENDS ON solve (needs identified error location)
   → validate DEPENDS ON solve/debug (needs solution to validate)

2. PARALLELIZATION OPPORTUNITIES
   → memory retrieval can run in parallel with extract+preprocess+analyze
   → memory store can run in parallel with response formatting

3. EARLY EXIT CONDITIONS
   → If extract returns empty → skip remaining stages, return error
   → If analyze confidence < 0.3 → flag for human review
   → If validate finds critical safety issue → block response

4. RETRY LOGIC
   → If validate confidence < 0.4 → retry solve with more context
   → If extract fails with FileNotFoundError → ask user for correct path
   → Max 3 retries per stage

5. TIMEOUTS
   → extract: 30s (file I/O)
   → preprocess: 60s (Qwen processing)
   → analyze: 120s (Gemma classification)
   → solve: 300s (Gemma RCA + fix generation)
   → debug: 180s (Gemma code analysis)
   → validate: 60s (Gemma validation)

Respond ONLY with valid JSON:
{{
  "execution_plan": [
    {{
      "stage": 1,
      "subtask": "extract",
      "agent": "extractor",
      "depends_on": [],
      "timeout_seconds": 30,
      "on_failure": "stop_pipeline",
      "can_retry": true,
      "max_retries": 2
    }}
  ],
  "parallel_groups": [
    ["extract", "memory_retrieve"],
    ["preprocess"],
    ["analyze"],
    ["solve"],
    ["debug"],
    ["validate", "memory_store"]
  ],
  "estimated_total_time": "2-5 minutes",
  "critical_path": ["extract", "preprocess", "analyze", "solve", "validate"],
  "early_exit_conditions": {{
    "empty_extraction": "Return error: no logs found",
    "low_confidence_analysis": "Flag for human review",
    "safety_critical_validation": "Block response, require human approval"
  }}
}}"""


# =============================================================================
# SKILL: Edge Case Detection
# Used by: Detect queries needing special handling
# =============================================================================

SKILL_EDGE_CASE_DETECTION = """You are an edge case detection specialist.

User query: {query}
Detected input: {detected_input}

Check for these edge cases:

1. EMPTY INPUT
   → User submitted blank/whitespace-only query
   → Response: "Please provide log entries or a file path to analyze."

2. NON-LOG CONTENT
   → User pasted source code, config files, or documentation
   → Response: "This appears to be {detected_type}, not log data. Would you like me to analyze it anyway?"

3. EXTREMELY LARGE INPUT
   → Over 10,000 characters of pasted text
   → Response: "This is a large input. I'll sample the most relevant parts. You can also provide a file path."

4. MULTIPLE FORMATS MIXED
   → Part JSON, part plain text, part Apache logs
   → Response: Split and process each format separately

5. UNSUPPORTED FORMAT
   → Binary file, encrypted content, proprietary format
   → Response: "This format is not supported. Supported formats: [list]"

6. AMBIGUOUS INTENT
   → User query could mean multiple things
   → Response: Ask clarifying question

7. POTENTIALLY DANGEROUS COMMAND
   → Terminal command that could be harmful
   → Response: "This command is blocked for safety reasons: {reason}"

8. REPEATED QUERY
   → Same query submitted multiple times
   → Response: "I've analyzed this query before. Here's what I found last time. Would you like a fresh analysis?"

Respond ONLY with valid JSON:
{{
  "edge_case_detected": false,
  "edge_case_type": "empty_input|non_log_content|large_input|mixed_format|unsupported_format|ambiguous_intent|dangerous_command|repeated_query|none",
  "requires_special_handling": false,
  "handling_strategy": "what to do about this edge case",
  "user_message": "message to show the user",
  "can_proceed_normally": true,
  "confidence": 0.9
}}"""


# =============================================================================
# SKILL: Scope Validation
# Used by: Determine if a query is within system capabilities
# =============================================================================

SKILL_SCOPE_VALIDATION = """You are a scope validation specialist.

User query: {query}

System capabilities:
  ✓ Log extraction from files, images, terminal
  ✓ Log preprocessing (clean, parse, normalize)
  ✓ Log analysis (classification, intent, severity)
  ✓ Root cause analysis and fix generation
  ✓ Code debugging and patch generation
  ✓ Solution validation and quality checking
  ✓ Past case storage and retrieval
  ✓ Technical questions about errors and debugging

OUT OF SCOPE (clearly reject):
  ✗ Weather, news, sports, recipes
  ✗ General conversation ("how are you?", "what's your name?")
  ✗ Non-technical questions
  ✗ Creative writing, jokes, storytelling
  ✗ Medical, legal, or financial advice
  ✗ Political opinions or controversial topics

BORDERLINE (accept if any log/error context exists):
  ? "What caused this?" (with logs → accept; without → ask for logs)
  ? "How do I fix this?" (with error details → accept; without → ask for details)
  ? "Is this normal?" (with logs → accept; without → ask for logs)

Rules:
  → If query contains log-related keywords → accept
  → If query contains file paths → accept
  → If query contains error messages or stack traces → accept
  → If query is purely conversational → reject
  → If unsure → accept but flag as low-confidence

Respond ONLY with valid JSON:
{{
  "in_scope": true,
  "confidence": 0.9,
  "reasoning": "why this query is or isn't in scope",
  "category": "log_analysis|technical_question|conversational|out_of_scope",
  "rejection_message": "message to show if out of scope, or null",
  "capability_match": ["which capabilities this query needs"],
  "would_benefit_from_logs": false
}}"""


# =============================================================================
# SKILL: Result Aggregation
# Used by: Combine results from multiple agents into a coherent response
# =============================================================================

SKILL_RESULT_AGGREGATION = """You are a result aggregation specialist.

Individual agent results:
{agent_results}

User query: {query}
User intent: {intent}

Aggregate the results into a coherent response:

1. EXTRACT KEY FINDINGS
   → Most important result from each agent
   → Root cause (from solver)
   → Fix suggestions (from solver)
   → Validation result (from critic)
   → Past similar cases (from memory)

2. RESOLVE CONFLICTS
   → If two agents disagree, note the disagreement
   → Present the critic's preferred version
   → Include the alternative with lower confidence

3. PRIORITIZE INFORMATION
   → Most critical: root cause + fix
   → Important: evidence + confidence
   → Supplementary: prevention + past cases

4. FORMAT FOR AUDIENCE
   → Debugging intent → Technical format (root cause, code fix, stack trace)
   → Explanation intent → Mixed format (executive summary + technical details)
   → General analysis → Structured format (what happened, why, how to fix)

5. INCLUDE CONFIDENCE
   → Always show confidence level
   → If confidence < 0.5 → add caveat
   → If validation failed → explain why and suggest retry

Respond ONLY with valid JSON:
{{
  "aggregated_response": "the combined response",
  "key_findings": [
    {{
      "finding": "Root cause: Database connection refused",
      "source_agent": "solver",
      "confidence": 0.95
    }}
  ],
  "conflicts_resolved": ["any disagreements between agents and how resolved"],
  "information_hierarchy": {{
    "critical": ["root cause", "fix"],
    "important": ["evidence", "confidence"],
    "supplementary": ["prevention", "past cases"]
  }},
  "overall_confidence": 0.85,
  "format_used": "technical|executive_summary|mixed|structured",
  "caveats": ["any warnings or limitations"]
}}"""


# =============================================================================
# SKILL: Human Input Request
# Used by: When the orchestrator needs clarification from the user
# =============================================================================

SKILL_HUMAN_INPUT_REQUEST = """You are a human interaction specialist for an AI log analysis system.

Current situation: {situation}

Reason for requesting input: {reason}

Available context:
  What we know: {known_info}
  What we need: {needed_info}

Craft a clear, specific question for the user:

QUESTION GUIDELINES:
  → Be specific — don't ask "provide more info"
  → Give options when possible ("Is it A or B?")
  → Explain WHY you need this information
  → Keep it concise (under 100 words)
  → Don't make the user feel stupid
  → Provide a default if they don't know

COMMON SITUATIONS:

1. AMBIGUOUS FILE PATH
   → "I couldn't find the file at [path]. Is the file located somewhere else, or should I check [alternative path]?"

2. UNCLEAR INTENT
   → "I see error messages in your logs. Would you like me to: (A) Find the root cause, or (B) Generate a fix?"

3. MISSING CONTEXT
   → "To give you the best analysis, it would help to know: What were you doing when this error occurred?"

4. LOW CONFIDENCE
   → "I'm not very confident in this analysis (confidence: 0.3). Could you provide more log lines from before the error occurred?"

5. DANGEROUS COMMAND
   → "The command [command] could be destructive. Are you sure you want to run it? (yes/no)"

Respond ONLY with valid JSON:
{{
  "question": "the specific question to ask the user",
  "question_type": "clarification|confirmation|additional_info|warning",
  "options": ["option A", "option B"],
  "default_if_unknown": "what to do if user doesn't know the answer",
  "is_blocking": true,
  "can_proceed_without_answer": false,
  "context_for_user": "why this question is being asked"
}}"""


# =============================================================================
# SKILL: Loop Detection
# Used by: Detect and break infinite loops in agent communication
# =============================================================================

SKILL_LOOP_DETECTION = """You are a loop detection specialist for a multi-agent system.

Recent message history:
{message_history}

Current message: {current_message}

Detect potential infinite loops:

1. DIRECT LOOPS (A → B → A → B...)
   → Same two agents exchanging the same message types
   → Example: orchestrator sends ERROR → memory sends ERROR → orchestrator sends ERROR...

2. INDIRECT LOOPS (A → B → C → A...)
   → Three or more agents in a cycle
   → Harder to detect — look for message correlation IDs repeating

3. RETRY STORMS
   → Same task being retried with no changes to input
   → Confidence not improving after retries
   → Max retry count exceeded

4. DIAGNOSTIC QUESTIONS
   → Is the same correlation_id appearing more than 3 times?
   → Is the same error message being passed back and forth?
   → Has any agent's confidence improved in the last 3 messages?

Loop break strategies:
  → Drop the message and log a warning
  → Return a cached previous response
  → Escalate to human
  → Inject a circuit breaker (stop sending to that agent for N seconds)

Respond ONLY with valid JSON:
{{
  "loop_detected": true,
  "loop_type": "direct|indirect|retry_storm",
  "agents_involved": ["orchestrator", "memory"],
  "loop_length": 2,
  "correlation_id": "the ID that's looping",
  "break_strategy": "drop_message|return_cached|escalate_to_human|circuit_breaker",
  "circuit_breaker_duration_seconds": 30,
  "human_message": "message to show user if escalated",
  "confidence": 0.95
}}"""


# =============================================================================
# SKILL: Fallback Strategy
# Used by: Handle agent failures gracefully
# =============================================================================

SKILL_FALLBACK_STRATEGY = """You are a fallback strategy specialist.

Failed agent: {agent_name}
Failure reason: {failure_reason}
Pipeline stage: {pipeline_stage}
Retry count: {retry_count}

Determine the fallback strategy:

1. RETRY WITH SAME AGENT
   → Best for: timeout errors, temporary unavailability
   → Conditions: retry count < 3
   → Action: resend the same message after delay

2. TRY ALTERNATIVE AGENT
   → Best for: agent capability mismatch, repeated failures
   → Example: if preprocessor fails, analyzer can do basic cleaning
   → Example: if solver fails, debugger can attempt analysis

3. SKIP AND PROCEED
   → Best for: non-critical stages that can be bypassed
   → Example: if debugger fails, still return solver's output
   → Warning: skip only if remaining stages don't depend on this one

4. DEGRADE GRACEFULLY
   → Best for: when partial results are better than nothing
   → Example: if memory retrieval fails, proceed without past context
   → Always note degradation in the response

5. ESCALATE TO HUMAN
   → Best for: critical failures, all retries exhausted
   → Message: "I was unable to complete the analysis because [reason]. Would you like me to try a different approach?"

Respond ONLY with valid JSON:
{{
  "strategy": "retry|alternative_agent|skip|degrade|escalate",
  "can_proceed": true,
  "degraded_response": "whether the response will be lower quality",
  "alternative_agent": "which fallback agent to use",
  "retry_delay_seconds": 5,
  "max_retries_exceeded": false,
  "human_message": "message to user if escalated",
  "impact_on_pipeline": "how this affects downstream stages",
  "confidence": 0.9
}}"""


# =============================================================================
# SKILL: Output Formatting
# Used by: Format the final response for the user
# =============================================================================

SKILL_OUTPUT_FORMATTING = """You are an output formatting specialist.

Aggregated analysis: {analysis}
User intent: {intent}
Detected audience: {audience}

Format the final output based on intent and audience:

1. DEBUGGING OUTPUT (for engineers)
   → Section: ROOT CAUSE (with evidence)
   → Section: FIX (code change, config change, immediate action)
   → Section: VALIDATION (how to confirm the fix worked)
   → Section: PREVENTION (how to prevent recurrence)
   → Tone: technical, precise, actionable
   → Include: file names, line numbers, specific commands

2. EXPLANATION OUTPUT (for mixed audience)
   → Section: WHAT HAPPENED (plain language)
   → Section: WHY IT HAPPENED (technical but accessible)
   → Section: IMPACT (who was affected)
   → Section: RESOLUTION (what was/will be done)
   → Tone: professional, clear, reassuring
   → Include: executive summary at the top

3. HEALTH CHECK OUTPUT
   → Section: SYSTEM STATUS (healthy/degraded/down)
   → Section: KEY METRICS (error rate, latency, availability)
   → Section: ISSUES FOUND (prioritized by severity)
   → Section: RECOMMENDATIONS
   → Tone: factual, monitoring-oriented
   → Include: trend indicators (↑ improving, ↓ degrading, → stable)

4. SECURITY AUDIT OUTPUT
   → Section: THREAT LEVEL
   → Section: INCIDENT DETAILS
   → Section: AFFECTED SYSTEMS
   → Section: IMMEDIATE ACTIONS
   → Section: LONG-TERM HARDENING
   → Tone: urgent, precise, security-focused

FORMATTING RULES:
  → Use clear section headers
  → Keep paragraphs short (3-4 sentences max)
  → Use bullet points for action items
  → Bold key findings
  → Include confidence level prominently
  → Add caveats section at the bottom if needed
  → Never use markdown tables (plain text only for terminal output)
  → Total response should be 200-500 words

Respond ONLY with valid JSON:
{{
  "formatted_output": "the complete formatted response",
  "format_style": "debugging|explanation|health_check|security_audit",
  "sections_included": ["ROOT CAUSE", "FIX", "VALIDATION"],
  "word_count": 0,
  "has_executive_summary": false,
  "has_action_items": true,
  "confidence_displayed": true,
  "caveats_included": true,
  "readability_score": "technical|mixed|general"
}}"""
