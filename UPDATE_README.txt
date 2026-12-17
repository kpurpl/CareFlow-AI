CareFlow Chat Update — installation

1. Stop the running CareFlow app in Command Prompt (Ctrl+C).
2. Exit agent.py in Spyder if it is running.
3. Extract this ZIP. Copy the contents of CareFlow_Chat_Update into
   C:\HospitalAI\CareFlow_MVP, merging static and replacing app.py, agent.py,
   and static\index.html when prompted. Keep your existing scheduler.py.
4. Ensure Ollama is running and qwen3:4b-instruct is installed.
5. In Command Prompt:
   cd /d C:\HospitalAI\CareFlow_MVP
   "%LOCALAPPDATA%\spyder-6\envs\spyder-runtime\python.exe" app.py
6. Open http://127.0.0.1:8765 and do a hard refresh (Ctrl+F5).
7. Generate and approve a draft; restarting resets the in-memory schedule.
8. Try the CareFlow AI panel: Coverage, Staff roster, Check assignment.
   The first two do not need the model; assignment interpretation uses Ollama.

No new Python packages needed beyond the original SciPy dependency. The updated
agent calls the local Ollama API using Python's standard library.
Chat is read-only and uses approved, not draft, schedules. Manager buttons
still handle changes. The assistant supports independent questions, not
multi-turn context. Do not use real staff or patient information. The demo
does not provide actual authentication, persistent storage, or security
validation. Unit tests and the HTTP endpoints passed locally; the model
response was mocked in the assignment unit test, so verify real Ollama
inference on your own machine.
