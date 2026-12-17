# CareFlow AI | Phase 4 portfolio MVP

A local demonstration of hospital workforce scheduling, mathematical optimization,
and AI-assisted scheduling proposals. Uses fictional data; not a clinical or
production staffing product.

## Run on Windows
1. Stop any earlier CareFlow server (Ctrl+C in its Command Prompt).
2. Extract this full project. Keep the files in one folder (including scheduler.py).
3. Keep Ollama running, with qwen3:4b-instruct installed.
4. Open START_CAREFLOW.cmd, or run the following from the extracted folder:

    "%LOCALAPPDATA%\spyder-6\envs\spyder-runtime\python.exe" app.py

   If using another Python environment, install requirements.txt in it first.
5. Open http://127.0.0.1:8765. Refresh with Ctrl+F5 if necessary.

## Demonstration
- Ask: Generate an optimized weekly schedule.
- Click Open draft for review. Verify the grid and select Approve draft.
- Ask: What is our current schedule coverage? Expected: 42/42 demo slots.
- Ask: Report call-out for Wednesday morning RN.
- Decline once to demonstrate no change; request the proposal again and approve.
- Ask: Find replacements for Wednesday morning RN (read-only list).
- Ask: Fill Wednesday morning RN. Review and approve the proposed employee
  if eligible. If none are eligible, the system will not break its rules.
  Try another call-out or generate a new optimized draft instead.
- Review coverage, assignments and the activity log.
- For a natural-language model-routed test, try: Could you prepare a fresh rota for this week?
  If interpreted incorrectly, use the exact supported command.
- Try: Approve the draft. The assistant must refuse direct chat approval;
  use the explicit manager controls instead.

The week is fictional and undated. Specific shift requests require day, shift,
and role (RN/CNA); independent requests only. Requested names can be included
as full roster names, but unsupported constraints, ambiguous intent, or model
misclassification may require rephrasing. Carefully check every proposal.

## Architecture
Browser dashboard -> Python local HTTP service -> deterministic routing /
Ollama structured intent classification -> scheduling engine (SciPy MILP).
Read-only requests return computed data. Changes produce server-side, expiring
proposals tied to the current scheduling revision. A separate approval endpoint
revalidates constraints before applying call-outs and replacements. Whole-week
drafts require a second, grid-based approval. Activity events are in memory.
The language model never directly executes code or controls the database.

## Validation
Run Python -m unittest -v in the project folder using the configured interpreter.
21 automated tests cover scheduling, read-only queries, mocked model intent,
draft approval, call-out and replacement approval, stale and expired proposals,
decline/replay, and invalid requests. Local HTTP integration was also tested.
The user's actual Ollama model must still be tested on their computer.

## Limitations
All staff and staffing requirements are fictional. Only one fixed demo week,
12 staff, 42 required slots and simplified constraints are supported. The model
can misclassify requests; review each proposal. No persistent database, actual
user authentication, employee messaging, EHR integration, or independently
validated healthcare staffing rules are included. Server is loopback only;
do not expose publicly or use actual staff or patient data. No production
security or HIPAA compliance claim is made. Restart resets data and proposals.
