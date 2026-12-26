<h1 align="center">DeskPilot</h1>
<p align="center"><strong>An HR and IT assistant for employees</strong><br>
Ask about a policy, check your records, and review a proposed change before it runs.</p>

<p align="center">
  <img alt="Python 3.14+" src="https://img.shields.io/badge/Python-3.14%2B-3776AB">
  <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-00897B">
  <img alt="LangGraph" src="https://img.shields.io/badge/Agent-LangGraph-243B53">
  <img alt="Streamlit" src="https://img.shields.io/badge/UI-Streamlit-E04B4B">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#evaluation">Evaluation</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#run-the-app">Run the app</a>
</p>

> **“My laptop won’t start. The power light stays off even when it’s plugged in. Open an IT ticket.”**
>
> DeskPilot prepares a ticket with a title, description and category. Review the details in chat. Approve to submit the ticket or reject to cancel it.

| Try asking | What DeskPilot does |
| --- | --- |
| “Can I carry unused leave into next year?” | Searches uploaded policies and cites the document and page so you can check the wording. |
| “How many sick days do I have left?” | Looks up your balance using your signed-in account. |
| “Apply for sick leave.” | Asks for missing dates before showing a request for approval. Your confirmation submits the request for HR review. |
| “Has anyone replied to my ticket?” | Retrieves your tickets and their public comments. |

Employees can type or record a question. HR administrators can also register employees, review leave and manage the knowledge base. See the [tool guide](app/mcp_server/README.md) for role-specific actions.

## Quick start

The fastest way to try the project is to run its tests against synthetic data. You need Python 3.14 and [uv](https://docs.astral.sh/uv/). The commands below use PowerShell.

```powershell
git clone https://github.com/safvenn/DeskPilot.git
Set-Location DeskPilot
uv sync --locked --all-packages
.\.venv\Scripts\python.exe -m pytest tests evaluation -q
```

The tests can run without model weights. Some integration checks skip when their dependencies are unavailable. Use an isolated test database if you enable PostgreSQL tests with `DESKPILOT_TEST_POSTGRES`.

## Evaluation

**Northstar HR and IT v2** pairs [29 synthetic cases](evaluation/northstar_v2.json) with [four policy PDFs](evaluation/docs/). It checks whether the agent finds evidence, cites the right pages, asks for missing details, refuses out-of-scope requests and pauses before changing records.

| Saved report | Coverage | Outcome |
| --- | --- | --- |
| [Scripted baseline](evaluation/baseline.json) | 29 cases × 3 attempts | **87 passed**, 0 errors. All 29 passed on every attempt. |
| [Live experiment](evaluation/live-results.json) | 28 cases, excluding the simulated classifier outage | **3 passed**, 6 failed, 19 interrupted. The run is incomplete. |

### What the scores mean

The scripted model supplies tool choices, classification decisions and response templates. The real graph and reranker run against all 16 policy pages. This isolates ranking and workflow behavior. **The scripted score does not estimate live model accuracy.**

| Scripted check | Result | Interpretation |
| --- | ---: | --- |
| Hit@1 | 57/57 | The first ranked page was relevant. |
| Recall@5 | 100% | The top five included every required page, including both pages for cross-policy questions. |
| Citation precision and recall | 100% | The cited pages matched the expected pages across 57 policy trials. |
| Approval and write checks | 87/87 | Approval pauses matched expectations and no write tool executed. |

Each trial must pass every applicable check except Hit@1 and reciprocal rank, which are diagnostic. The harness uses in-memory checkpoints and simulated tools. It excludes Qdrant candidate selection, real permissions, the UI, voice and execution after approval.

### Reproduce the benchmark

Run from the repository root. The first command caches the MiniLM reranker and may need network access. The second saves a fresh report without replacing the baseline.

```powershell
.\.venv\Scripts\python.exe -c "from app.rag.dependencies.reranker import Reranker; Reranker()"
.\.venv\Scripts\python.exe -m evaluation.run --repeat 3 --output evaluation/latest.json
```

To test model decisions, start Ollama on `127.0.0.1:11434` with `qwen3:14b` installed, then run the local evaluation. This uses the same synthetic tools and documents.

```powershell
.\.venv\Scripts\python.exe -m evaluation.run --model qwen3:14b --repeat 3 --output evaluation/local.json
```

See the [evaluation guide](evaluation/README.md) for grading rules, failure analysis and optional LangSmith experiments.

## Architecture

```mermaid
flowchart TD
    UI[Streamlit · text and voice] --> API[FastAPI]
    API --> Auth[Supabase Auth]
    API --> Agent[LangGraph]
    Agent --> Memory[(PostgreSQL checkpoints)]
    Agent --> Search[Hybrid search and reranking]
    Search --> Index[(Qdrant)]
    Agent -->|Read| MCP[MCP tools]
    Agent -->|Propose change| Review{User approves?}
    Review -->|Yes| MCP
    Review -->|No| Cancel[Cancel action]
    MCP --> Records[(HR and IT records)]
```

The [agent graph](app/agent/core/graph.py) checks incoming requests and prepares conversation history. The [MCP client](app/agent/tools/mcp_client.py) forwards the signed-in user's token for tool access. Chat and voice share a persistent thread per user. Signing out clears the browser session while PostgreSQL retains the thread.

## Run the app

> [!IMPORTANT]
> The application currently points to a remote Ollama server in [llm.py](app/agent/core/llm.py). Before sending employee data, change `base_url` to a trusted endpoint such as `http://127.0.0.1:11434` and make sure it serves `qwen3:14b`. The local evaluation command sets its own endpoint.

### 1. Prepare the services

- Use an existing DeskPilot Supabase database. The [migrations](supabase/migrations/) assume the HR and IT tables already exist. Apply them in timestamp order, each in a transaction. Link a Supabase login to an active employee with a role. There is no public signup.
- Provide a direct or session-pooled PostgreSQL connection with SSL and permission to create checkpoint tables.
- Configure Qdrant with cloud inference enabled. HR administrators can upload searchable PDFs or UTF-8 CSV files. Keep original files for reindexing.

### 2. Configure the backend

Create an ignored `.env` in the repository root. Keep credentials on the backend.

| Purpose | Variables |
| --- | --- |
| Authentication and storage | `SUPABASE_URL`, `SUPABASE_KEY`, `DATABASE_URL` |
| Employee registration | `SUPABASE_SECRET_KEY` or `SUPABASE_SERVICE_ROLE_KEY` |
| Document search | `QDRANT_URL`, `QDRANT_API_KEY` |
| Optional voice input and playback | `GROQ_API_KEY`, `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` |

### 3. Start three terminals

After the [quick start](#quick-start), open each terminal at the repository root.

**MCP tools · port 8001**

```powershell
.\.venv\Scripts\python.exe -m app.mcp_server.mcp_server
```

**FastAPI · port 8000**

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

**Streamlit · port 8501**

```powershell
Set-Location frontend
..\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Check the [API status](http://127.0.0.1:8000/) for `{"msg":"running"}`, then open [DeskPilot](http://127.0.0.1:8501), sign in and ask **“Which equipment is assigned to me?”** This checks the employee lookup without creating a record.

For endpoint details, open the [local API explorer](http://127.0.0.1:8000/docs). For setup problems, [open an issue](https://github.com/safvenn/DeskPilot/issues) with the command, expected behavior and a redacted error message. Omit credentials, transcripts and employee records.
