# DeskPilot

The Streamlit server calls FastAPI over HTTP. Only the backend needs Supabase, model, database and voice credentials. There is no public signup.

## Setup

From the repository root, use Python 3.14 and uv. The separate UI environment keeps Streamlit out of backend deployments.

```powershell
uv sync --locked
uv venv frontend/.venv --python 3.14
uv pip install --python frontend/.venv/Scripts/python.exe -r frontend/requirements.txt
```

Keep backend settings in the ignored root `.env`. Use an existing DeskPilot database provisioned according to [the schema](../SUPABASE_SCHEMA.md) and migrations. An active employee linked to a Supabase login needs an assigned role. Provision the first HR administrator through your trusted database administration process.

| Backend variables | Use |
| --- | --- |
| DATABASE_URL | PostgreSQL session pooler or direct connection with SSL and checkpoint schema access |
| SUPABASE_URL, SUPABASE_KEY | Supabase authentication |
| SUPABASE_SECRET_KEY or SUPABASE_SERVICE_ROLE_KEY | Server-only registration |
| QDRANT_URL, QDRANT_API_KEY | Qdrant with cloud inference |
| GOOGLE_API_KEY or GEMINI_API_KEY, optional GEMINI_MODEL | Agent and guardrails |
| GROQ_API_KEY, ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID | Transcription and speech |

## Run

Open three terminals at the repository root. Reuse existing processes if they already run the current code. The API may need to download the reranker on first startup.

**MCP on port 8001**

```powershell
.\.venv\Scripts\python.exe -m app.mcp_server.mcp_server
```

**FastAPI on port 8000**

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

**Streamlit on puv sync --locked
uv venv frontend/.venv --python 3.14
uv pip install --python frontend/.venv/Scripts/python.exe -r frontend/requirements.txtort 8501**

```powershell
Set-Location frontend
$env:DESKPILOT_API_URL = "http://127.0.0.1:8000"
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Open [DeskPilot](http://127.0.0.1:8501). Launch from the frontend directory to load the theme. The API URL defaults to the value above. Use HTTPS for remote deployments and microphone access. Keep query strings out of proxy logs because the file search and deletion APIs use query parameters.

## Behavior

- Sign-in uses Supabase through FastAPI. The UI holds the bearer token in server-side session state. Logout clears the session locally. Expiry requires a new sign-in.
- Each user has one persistent thread keyed by their authenticated user ID. Text, voice and approvals use that same thread. Chat History shows messages from the current browser session. Reloading or signing out clears the local transcript while PostgreSQL retains the account's memory.
- Record a question and choose **Send recording**. Audio up to 10 MB goes to Groq through the API. ElevenLabs receives the validated answer. Playback is manual. No raw transcript is returned. Decisions apply to the entire displayed action list.
- Apply [the documents migration](../supabase/migrations/20261225120000_rag_documents.sql) once in a transaction before uploading. HR administrators can upload text-bearing PDFs or UTF-8 CSVs. PostgreSQL stores only the document ID, title, authenticated uploader ID, creation time and unique filename. Qdrant stores searchable passages. Keep originals elsewhere for reindexing. The app never reads a local document directory.
- Registration requires the department UUID and optionally a manager employee UUID. The backend assigns the employee role. There is no department or manager directory endpoint.

## Tests

From the repository root, run the backend suite and the Streamlit AppTest checks. The latter use mocked HTTP responses. Set `DESKPILOT_TEST_POSTGRES` only to an isolated local test database to include persistence tests.

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
Set-Location frontend
.\.venv\Scripts\python.exe -m unittest ui_checks
```
