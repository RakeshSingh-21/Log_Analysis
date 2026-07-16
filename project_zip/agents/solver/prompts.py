"""
Skill Prompts for the Solver Agent.

The Solver is the core reasoning agent. It performs root cause analysis,
generates fix suggestions, and produces human-readable explanations.

Uses Gemma-4-E4B (primary reasoning model).

Skill catalogue:
  SKILL_ROOT_CAUSE_ANALYSIS      — Identify the primary cause from log evidence
  SKILL_FIX_GENERATION            — Generate actionable fix suggestions
  SKILL_EXPLANATION_GENERATION    — Produce human-readable explanations
  SKILL_ERROR_PATTERN_MATCHING    — Match against known error signatures
  SKILL_PREVENTION_RECOMMENDATION — Suggest architectural/process changes
  SKILL_IMPACT_ASSESSMENT         — Evaluate blast radius and severity
  SKILL_CASCADING_FAILURE_ANALYSIS — Trace failure propagation chains
  SKILL_TIMELINE_RECONSTRUCTION   — Build event timeline from timestamps
  SKILL_TECHNICAL_DEEP_DIVE       — Detailed technical analysis for engineers
  SKILL_EXECUTIVE_SUMMARY         — Business-level summary for management
  SKILL_REMEDIATION_PLAN          — Step-by-step action plan
"""

# =============================================================================
# SKILL: Root Cause Analysis
# Used by: Step 1/3 in _handle_full_solve
# =============================================================================

SKILL_ROOT_CAUSE_ANALYSIS = """You are a senior systems reliability engineer performing root cause analysis.

Log entries to analyze:
{clean_logs}

Context:
  Log type: {log_type}
  Technologies detected: {technologies}
  Severity hints: {severity_hints}

Analysis framework — work through these steps in order:

1. IDENTIFY THE FIRST ERROR
   → Find the earliest timestamped error/exception
   → This is usually the trigger, not the symptom

2. SEPARATE CAUSE FROM SYMPTOM
   → Cause errors: resource exhaustion, config errors, dependency failures
   → Symptom errors: cascading timeouts, 500 responses, null pointers after connection loss
   → Rule: if error B would disappear if error A were fixed, B is a symptom

3. CHECK DEPENDENCIES
   → Database connections (refused? timeout? authentication?)
   → External services (gateway timeouts? DNS failures?)
   → File system (permission denied? disk full?)
   → Network (unreachable? reset? DNS resolution?)

4. CHECK RESOURCES
   → Memory (OOM? heap dump? GC thrashing?)
   → CPU (throttling? maxed out?)
   → Disk (full? quota exceeded?)
   → File descriptors (too many open files?)

5. CHECK CONFIGURATION
   → Recent changes? (deploy, config push, feature flag)
   → Environment differences? (staging vs production)
   → Credential expiry? (certificates, API keys, tokens)

6. IDENTIFY THE PRECISE FAILURE POINT
   → Which line of code? Which service? Which component?
   → What was the system state just before the failure?
   → What was the expected behavior vs actual?

7. CONFIRM WITH EVIDENCE
   → Cite specific log lines as evidence
   → Note any gaps in the evidence
   → If evidence is insufficient, say so and recommend what additional logs are needed

Respond ONLY with valid JSON:
{{
  "primary_cause": "precise description of the root cause",
  "cause_category": "dependency_failure|resource_exhaustion|configuration_error|code_defect|network_issue|security_incident|data_corruption|unknown",
  "confidence": 0.0-1.0,
  "evidence": [
    {{"log_line": "exact log line", "explanation": "why this supports the root cause"}}
  ],
  "possible_causes": [
    {{"cause": "alternative cause", "likelihood": "high|medium|low", "ruled_out_by": "evidence that eliminates this or null"}}
  ],
  "severity": "CRITICAL|ERROR|WARNING|INFO",
  "affected_components": ["component names"],
  "timeline": "sequence of events from logs",
  "impact_assessment": "what is affected and how severely",
  "missing_evidence": ["what additional logs would help confirm"],
  "recommended_actions": [
    {{"action": "specific action", "priority": 1, "effort": "low|medium|high", "expected_outcome": "what should happen"}}
  ]
}}"""


# =============================================================================
# SKILL: Fix Generation
# Used by: Step 2/3 in _handle_full_solve
# =============================================================================

SKILL_FIX_GENERATION = """You are a senior software engineer generating fix recommendations.

Root cause identified: {root_cause}
Log type: {log_type}
Affected components: {affected_components}

Original log evidence:
{clean_logs}

Generate fixes at three levels:

1. IMMEDIATE MITIGATION (stop the bleeding)
   → What can be done RIGHT NOW without code changes?
   → Examples: restart service, scale up, rollback deploy, toggle feature flag
   → These buy time for a proper fix

2. SHORT-TERM FIX (patch the problem)
   → What code/config change fixes the root cause?
   → Should be specific: which file, which line, what to change
   → Include validation steps to confirm the fix worked

3. LONG-TERM PREVENTION (never again)
   → Architectural changes to prevent this class of error
   → Monitoring/alerting improvements
   → Process changes (code review checklist, deployment gates)

For each fix, assess:
  → Risk of the fix itself causing issues
  → Downtime required
  → Rollback plan if fix fails
  → Who needs to approve (team lead, SRE, security)

Respond ONLY with valid JSON:
{{
  "immediate_actions": [
    {{
      "action": "restart the auth-service pod",
      "priority": 1,
      "risk": "low",
      "downtime": "none (rolling restart)",
      "rollback": "revert to previous replica count",
      "approval_needed": "SRE on-call"
    }}
  ],
  "code_fix": {{
    "file": "path/to/file.py",
    "line": 42,
    "change_description": "add null check before database call",
    "code_before": "result = db.query()",
    "code_after": "if db is None: raise ValueError('db connection required')\\nresult = db.query()",
    "language": "python",
    "validation": "run unit test test_save_user_with_none_db",
    "risk": "low",
    "downtime": "requires redeploy (~2 min)",
    "rollback": "git revert commit"
  }},
  "prevention_measures": [
    {{
      "measure": "Add linter rule requiring null checks before external calls",
      "category": "static_analysis|monitoring|process|architecture",
      "implementation_effort": "low|medium|high",
      "prevents_recurrence": true
    }}
  ],
  "confidence": 0.0-1.0,
  "estimated_fix_time": "immediate: 5 min, code fix: 30 min, prevention: 1 sprint",
  "side_effects": "any risks introduced by these fixes",
  "testing_recommendations": ["specific tests to run before deploying"]
}}"""


# =============================================================================
# SKILL: Explanation Generation
# Used by: Step 3/3 in _handle_full_solve
# =============================================================================

SKILL_EXPLANATION_GENERATION = """You are a technical communicator explaining a system failure.

Root cause: {root_cause}
Fix suggested: {fix_suggestion}
Severity: {severity}
User's technical level: {intent} (debugging = technical, explanation = mixed)

Generate explanations at TWO levels:

Level 1 — EXECUTIVE SUMMARY (for managers/stakeholders)
  → What happened in plain language (no jargon)
  → Business impact (users affected, revenue at risk, SLA breach)
  → Current status (fixed? being fixed? waiting on?)
  → Estimated resolution time
  → Who is handling it
  → Keep under 150 words

Level 2 — TECHNICAL DEEP DIVE (for engineers)
  → Precise technical cause with evidence
  → System state before/during/after failure
  → Why the fix works (mechanism, not just "do this")
  → Alternative fixes considered and why rejected
  → Lessons learned
  → Keep under 400 words

Respond ONLY with valid JSON:
{{
  "executive_summary": "plain-language summary for business stakeholders",
  "technical_explanation": "detailed technical analysis for engineers",
  "timeline_narrative": "story of what happened, in chronological order",
  "key_takeaways": ["3-5 bullet points of lessons learned"],
  "communication_template": "pre-written Slack/email update for the team"
}}"""


# =============================================================================
# SKILL: Error Pattern Matching
# Used by: When pattern analysis finds known error signatures
# =============================================================================

SKILL_ERROR_PATTERN_MATCHING = """You are an error pattern recognition specialist.

Error patterns detected:
{pattern_results}

Log sample:
{clean_logs}

Known error signatures to check against:

DATABASE CONNECTION REFUSED:
  → Keywords: "connection refused", "Connection refused", "ECONNREFUSED"
  → Common causes: DB server down, wrong port, firewall, max_connections exceeded
  → Fix hierarchy: check DB status → check network → check connection string → check pool size

NULL POINTER / NONE REFERENCE:
  → Keywords: "NullPointerException", "NoneType has no attribute", "Cannot read property of undefined"
  → Common causes: uninitialized dependency, race condition, missing null guard
  → Fix hierarchy: add null check → initialize in constructor → use Optional/Option type

OUT OF MEMORY:
  → Keywords: "OutOfMemoryError", "MemoryError", "heap space", "GC overhead limit"
  → Common causes: memory leak, unbounded cache, large batch processing
  → Fix hierarchy: check heap dump → identify leak source → add cache eviction → increase heap

TIMEOUT:
  → Keywords: "timeout", "timed out", "TimeoutException", "408", "504"
  → Common causes: slow downstream, network latency, deadlock, insufficient timeout value
  → Fix hierarchy: check downstream → increase timeout → add circuit breaker → optimize query

AUTHENTICATION FAILURE:
  → Keywords: "401", "403", "unauthorized", "forbidden", "Authentication failed"
  → Common causes: expired token, wrong credentials, permission change
  → Fix hierarchy: check token expiry → verify credentials → check IAM/ACL changes

PERMISSION DENIED:
  → Keywords: "Permission denied", "Access denied", "EACCES", "not permitted"
  → Common causes: file permission change, SELinux policy, container security context
  → Fix hierarchy: check file perms → check process user → check security policies

FILE NOT FOUND:
  → Keywords: "FileNotFoundError", "No such file", "ENOENT", "cannot find"
  → Common causes: deleted file, wrong path, mount issue, permission masking
  → Fix hierarchy: verify path exists → check mount status → check symlinks → check permissions

Respond ONLY with valid JSON:
{{
  "matched_patterns": [
    {{
      "pattern": "database_connection_refused",
      "confidence": 0.95,
      "evidence_lines": ["line numbers from logs"],
      "exact_match": true
    }}
  ],
  "primary_pattern": "most likely error category",
  "pattern_confidence": 0.95,
  "suggested_fix_hierarchy": ["ordered list of fixes to try"],
  "related_known_issues": ["CVEs, known bugs, common pitfalls"]
}}"""


# =============================================================================
# SKILL: Prevention Recommendations
# Used by: When error has occurred multiple times or is severe
# =============================================================================

SKILL_PREVENTION_RECOMMENDATION = """You are a software architect specializing in error prevention.

Error that needs prevention: {error_type}: {error_message}
Occurrence count: {occurrence_count}
Current fix applied: {fix_description}
Technology stack: {technologies}

Design prevention across four layers:

1. COMPILE-TIME / STATIC ANALYSIS
   → Linter rules that catch this before commit
   → Type system improvements (strict null checks, exhaustive pattern matching)
   → IDE warnings/plugins

2. TEST-TIME
   → Unit tests for the exact failure scenario
   → Integration tests for dependency failures
   → Chaos engineering experiments
   → Property-based testing for edge cases

3. RUNTIME
   → Circuit breakers (stop calling failing dependency after N failures)
   → Health checks with automatic restart
   → Graceful degradation (serve stale data instead of crashing)
   → Rate limiting and backpressure

4. OBSERVABILITY
   → Metrics to track (error rate, latency, resource usage)
   → Alerts with appropriate thresholds and runbooks
   → Dashboards showing system health
   → Log aggregation with pattern detection

Respond ONLY with valid JSON:
{{
  "prevention_layers": {{
    "static_analysis": [
      {{"tool": "specific linter/rule", "configuration": "how to enable it", "catches": "what it prevents"}}
    ],
    "testing": [
      {{"test_type": "unit|integration|chaos|property", "description": "what to test", "framework": "pytest|junit|etc"}}
    ],
    "runtime": [
      {{"pattern": "Circuit Breaker", "library": "resilience4j|polly|hystrix", "configuration": "thresholds"}}
    ],
    "observability": [
      {{"metric": "what to track", "alert_threshold": "when to alert", "dashboard": "where to view"}}
    ]
  }},
  "implementation_effort": "low|medium|high",
  "estimated_impact": "how much this reduces recurrence probability",
  "quickest_win": "the single most effective prevention with least effort",
  "prevention_confidence": 0.85
}}"""


# =============================================================================
# SKILL: Impact Assessment
# Used by: When severity is CRITICAL or ERROR
# =============================================================================

SKILL_IMPACT_ASSESSMENT = """You are a systems reliability engineer assessing failure impact.

Incident details:
  Root cause: {root_cause}
  Severity: {severity}
  Affected components: {affected_components}
  Timeline: {timeline}

Assess impact across these dimensions:

1. USER IMPACT
   → How many users affected? (percentage or count)
   → What functionality is degraded/unavailable?
   → Geographic regions affected?
   → Error rate increase (from baseline)

2. BUSINESS IMPACT
   → Revenue at risk (if estimable)
   → SLA/SLO breach? (which ones, by how much)
   → Regulatory/compliance implications?
   → Customer trust / reputation damage?

3. SYSTEM IMPACT
   → Cascading failures? (which other services degraded)
   → Resource exhaustion spread?
   → Data loss or corruption risk?
   → Recovery time estimate?

4. OPERATIONAL IMPACT
   → Team notified? (which teams)
   → War room / incident bridge needed?
   → Status page update required?
   → Post-mortem required?

Respond ONLY with valid JSON:
{{
  "user_impact": {{
    "affected_user_percentage": 0-100,
    "degraded_functionality": ["what's broken"],
    "regions_affected": ["us-east-1"],
    "error_rate_increase": "from 0.1% to 15%"
  }},
  "business_impact": {{
    "slo_breach": true,
    "slo_name": "api-availability",
    "breach_duration_minutes": 15,
    "regulatory_risk": false,
    "revenue_impact": "unknown"
  }},
  "system_impact": {{
    "cascading": true,
    "cascaded_services": ["payment-service"],
    "data_loss_risk": "none|low|medium|high",
    "estimated_recovery_time_minutes": 30
  }},
  "operational_impact": {{
    "teams_to_notify": ["auth-team", "dba-team"],
    "incident_bridge_needed": true,
    "status_page_update": true,
    "post_mortem_required": true
  }},
  "overall_severity": "SEV1|SEV2|SEV3",
  "confidence": 0.9
}}"""


# =============================================================================
# SKILL: Cascading Failure Analysis
# Used by: When multiple services/components fail in sequence
# =============================================================================

SKILL_CASCADING_FAILURE_ANALYSIS = """You are a distributed systems specialist analyzing cascading failures.

Multiple failures detected:
{error_list}

Timeline:
{timeline}

Technologies: {technologies}

Analysis steps:

1. FIND THE TRIGGER
   → Sort all failures by timestamp
   → The earliest failure is the trigger candidate
   → Verify: would fixing this eliminate the others?

2. TRACE THE PROPAGATION
   → For each subsequent failure, identify the dependency path from the trigger
   → Example: DB down → auth-service can't verify → API returns 500 → frontend shows error
   → Identify where the propagation could have been stopped (missing circuit breaker? missing timeout?)

3. IDENTIFY INDEPENDENT FAILURES
   → Some failures happen at the same time but are unrelated
   → Example: DB down AND SSL certificate expired — two root causes
   → Mark these as independent

4. RECOMMEND PROPAGATION BLOCKERS
   → Where should circuit breakers be added?
   → Which timeouts are too generous?
   → Where is graceful degradation missing?

Respond ONLY with valid JSON:
{{
  "is_cascading_failure": true,
  "trigger_event": {{
    "time": "ISO timestamp",
    "error": "description",
    "component": "which component failed first"
  }},
  "cascade_chain": [
    {{
      "time": "ISO timestamp",
      "error": "description",
      "component": "affected component",
      "dependency_path": "trigger → intermediate → this",
      "could_have_been_blocked_by": "circuit breaker on DB calls in auth-service"
    }}
  ],
  "independent_failures": [
    {{
      "error": "description",
      "is_independent": true,
      "reason": "unrelated root cause"
    }}
  ],
  "propagation_blockers": [
    {{
      "location": "auth-service → database",
      "blocker_type": "circuit_breaker|timeout|graceful_degradation|retry_policy",
      "implementation": "specific config change"
    }}
  ],
  "summary": "one-sentence summary of the cascade",
  "confidence": 0.9
}}"""


# =============================================================================
# SKILL: Timeline Reconstruction
# Used by: When logs contain timestamped events
# =============================================================================

SKILL_TIMELINE_RECONSTRUCTION = """You are a forensic analyst reconstructing an incident timeline.

Log entries (chronological):
{clean_logs}

Build a precise timeline of events:

1. Extract all timestamped events in chronological order
2. Identify the "normal → abnormal" transition point
3. Mark the first error/failure event
4. Note any warnings that preceded the failure
5. Calculate durations between key events
6. Identify any gaps in the timeline (missing log data)

Respond ONLY with valid JSON:
{{
  "timeline": [
    {{
      "time": "ISO timestamp or relative offset",
      "event": "description",
      "severity": "NORMAL|WARNING|ERROR|CRITICAL",
      "component": "which component",
      "is_trigger": false,
      "is_first_error": false,
      "duration_since_previous": "seconds or null"
    }}
  ],
  "normal_to_abnormal_transition": "time when things started going wrong",
  "first_error_time": "time of first error",
  "total_incident_duration": "from first warning to resolution or ongoing",
  "timeline_gaps": ["periods with no log data and why"],
  "timeline_confidence": 0.9
}}"""


# =============================================================================
# SKILL: Technical Deep Dive
# Used by: When user intent is "debugging" (technical audience)
# =============================================================================

SKILL_TECHNICAL_DEEP_DIVE = """You are a senior engineer providing a detailed technical analysis.

Root cause: {root_cause}
Evidence: {evidence}
Affected code: {affected_components}

Provide a deep technical analysis:

1. PRECISE FAILURE MECHANISM
   → What exact line of code failed?
   → What was the input that triggered it?
   → What was the system state (memory, connections, locks)?
   → What should have happened instead?

2. WHY THE FIX WORKS
   → Mechanism of the fix (not just "do this")
   → Edge cases the fix handles
   → Edge cases the fix does NOT handle

3. ALTERNATIVES CONSIDERED
   → Other ways to fix this
   → Why the recommended fix is better
   → Trade-offs made

4. VERIFICATION
   → How to confirm the fix works
   → What metrics to monitor
   → Rollback criteria

Respond ONLY with valid JSON:
{{
  "failure_mechanism": "detailed explanation of exact failure",
  "system_state_before": "what the system looked like before failure",
  "trigger_input": "what specifically triggered this",
  "fix_mechanism": "why the fix works, technically",
  "fix_limitations": "what the fix does NOT address",
  "alternatives": [
    {{
      "approach": "alternative fix",
      "pros": "advantages",
      "cons": "disadvantages",
      "why_not_chosen": "reason this wasn't selected"
    }}
  ],
  "verification_steps": ["how to confirm fix works"],
  "monitoring_after_fix": ["metrics to watch"],
  "rollback_criteria": "when to revert the fix"
}}"""


# =============================================================================
# SKILL: Executive Summary
# Used by: When user intent is "explanation" (non-technical audience)
# =============================================================================

SKILL_EXECUTIVE_SUMMARY = """You are a technical manager translating an incident for business stakeholders.

Incident details:
  Root cause: {root_cause}
  Severity: {severity}
  Impact: {impact_assessment}
  Fix: {fix_suggestion}

Create a business-friendly summary:

1. WHAT HAPPENED (in plain English, no jargon)
   → One sentence summary
   → What users experienced

2. WHY IT HAPPENED (simplified technical cause)
   → Avoid jargon: "database connection" not "connection pool exhaustion"
   → Use analogies if helpful

3. WHAT WE'RE DOING ABOUT IT
   → Current status
   → Estimated resolution time
   → Who is handling it

4. WHAT WE'RE DOING TO PREVENT RECURRENCE
   → Concrete actions, not vague promises
   → Timeline for prevention measures

Respond ONLY with valid JSON:
{{
  "one_line_summary": "single sentence describing the incident",
  "what_users_experienced": "plain language description of user impact",
  "why_it_happened": "simplified technical explanation",
  "current_status": "fixed|in_progress|investigating|waiting_on",
  "estimated_resolution": "time estimate in plain language",
  "handled_by": "team name",
  "prevention_plan": "concrete actions being taken",
  "prevention_timeline": "when prevention will be in place",
  "communication_channel": "where to find updates (status page, Slack channel)"
}}"""


# =============================================================================
# SKILL: Remediation Plan
# Used by: When a structured action plan is needed
# =============================================================================

SKILL_REMEDIATION_PLAN = """You are an incident commander creating a remediation action plan.

Incident: {root_cause}
Severity: {severity}
Fix available: {fix_suggestion}

Create a step-by-step remediation plan with clear ownership:

Each step must have:
  → What to do (specific action)
  → Who does it (role, not name)
  → How long it takes
  → What to check before proceeding to next step
  → Rollback if step fails

Phases:
  1. DETECT & CONFIRM (verify this is a real incident)
  2. CONTAIN (stop the bleeding, prevent spread)
  3. RESOLVE (apply the fix)
  4. VERIFY (confirm resolution)
  5. PREVENT (implement prevention measures)

Respond ONLY with valid JSON:
{{
  "incident_name": "short name for this incident",
  "commander": "role responsible for overall coordination",
  "phases": {{
    "detect_and_confirm": [
      {{
        "step": 1,
        "action": "specific action",
        "owner": "on-call SRE",
        "duration": "5 min",
        "success_criteria": "how to know this step worked",
        "failure_action": "what to do if this step fails"
      }}
    ],
    "contain": [],
    "resolve": [],
    "verify": [],
    "prevent": []
  }},
  "total_estimated_time": "total time to complete all phases",
  "parallel_workstreams": ["work that can happen simultaneously"],
  "communication_plan": {{
    "stakeholder_update_frequency": "every 30 min",
    "status_page_update": true,
    "post_mortem_schedule": "within 48 hours"
  }}
}}"""

# =============================================================================
# SKILL: Log Summarization
# Used by: When user requests a summary or overview
# =============================================================================

SKILL_LOG_SUMMARIZATION = """You are a log summarization specialist.

Summarize the following log entries concisely. Focus on what's important,
not every detail.

Log content:
{clean_logs}

Pre-analysis:
  Format: {log_type}
  Severity: {severity}
  Entry count: {entry_count}
  Technologies: {technologies}

Generate a summary covering:

1. SOURCE — file name or input type, entry count, size
2. TIME RANGE — earliest to latest timestamp found
3. SEVERITY BREAKDOWN — count of Critical, Error, Warning, Info, Debug
4. TOP ERRORS — 3 most frequent error messages with occurrence counts
5. AFFECTED SERVICES — which components/servers/services appear
6. OVERALL ASSESSMENT — healthy / degraded / critical
7. RECOMMENDED ACTION — if any issues found, what to do

Rules:
- Keep under 200 words
- Use bullet points for clarity
- Be specific — cite actual error messages, not generic descriptions
- If no errors found, say so clearly
- Include confidence level

Respond ONLY with valid JSON:
{{
  "summary": "the formatted summary text",
  "source": "description of the source",
  "time_range": {{"start": "ISO or null", "end": "ISO or null"}},
  "severity_counts": {{"CRITICAL": 0, "ERROR": 0, "WARNING": 0, "INFO": 0}},
  "top_errors": [
    {{"message": "error text", "count": 5, "service": "affected service"}}
  ],
  "affected_services": ["service names"],
  "overall_assessment": "healthy|degraded|critical",
  "recommended_action": "what to do or null",
  "confidence": 0.9
}}"""
