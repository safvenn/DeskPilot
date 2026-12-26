# DeskPilot Northstar HR and IT v2

[29 synthetic case studies](northstar_v2.json) · [Four searchable policy PDFs](docs/) · [Three-run baseline](baseline.json)

The ECC evaluation workflow defines expected outcomes in the dataset, runs the DeskPilot graph, grades each attempt and saves a report for comparison. Northstar has its own dataset name and leaves the earlier `evaluations/` suite independent.

## Baseline and scope

All 29 cases passed on each of three scripted runs (87 trials, zero exceptions). Across 57 policy trials, the first page was relevant every time and the top five contained every required page. One relevant first page alone would be insufficient for the three two-page questions. Each got both citations.

These results measure graph behavior with controlled inputs and neural ranking over 16 pages. The scripted model selects tools by case ID, supplies classifier decisions, copies the first one or two ranked pages into the reply and cites those positions. It also supplies the abstention and the proposed actions. A perfect replay score gives no estimate of a live model's judgment, writing quality or ability to pick the right tools.

## Run from the repository root

Use the project's Python 3.14 environment. Run `uv sync --locked` for a fresh checkout. The tests use the committed PDFs and need no model weights.

```powershell
.\.venv\Scripts\python.exe -m pytest tests evaluation -q
.\.venv\Scripts\python.exe -m evaluation.targets.graph --repeat 3
```

The runner uses the cached `cross-encoder/ms-marco-MiniLM-L6-v2` on CPU. If missing, populate the cache once with network access before running.

```powershell
.\.venv\Scripts\python.exe -c "from app.rag.dependencies.reranker import Reranker; Reranker()"
```

By default one trial per case writes `evaluation/latest.json`. Use `--output PATH` to save a separate report. Exit code 1 indicates a failed case or trial error. Setup failures such as missing weights abort before a report is written. The simulated classifier timeout logs a warning during replay.

For a model evaluation start Ollama locally with a tool-capable model installed, then run

```powershell
.\.venv\Scripts\python.exe -m evaluation.targets.graph --model qwen3:14b --repeat 3
```

This uses localhost port 11434 at temperature zero for classification, reasoning, tool selection and formatting. The injected outage is skipped, leaving 28 cases. The same synthetic tools and PDFs are used. No DeskPilot token, production database or running FastAPI server is needed.

### Live LangSmith experiments

Put `LANGSMITH_API_KEY` and, if needed, `LANGSMITH_WORKSPACE_ID` in the ignored root `.env`. The following commands upload synthetic examples, expected outputs, graph traces including tool data, and evaluation scores to that workspace. Live runs use the application's configured Gemini model.

```powershell
# All 28 live cases with the configured Gemini model
.\.venv\Scripts\python.exe -m evaluation.integrations.experiment
# Retry selected cases as a separate experiment
.\.venv\Scripts\python.exe -m evaluation.integrations.experiment --case scope --case balance
# Controlled model responses for all 29 cases
.\.venv\Scripts\python.exe -m evaluation.integrations.experiment --scripted
```

Open the experiment link printed by the SDK. Under **DeskPilot Northstar HR and IT v2**, select the experiment with the `northstar-live` or `northstar-scripted` prefix. Inspect the response, first turn, ranked pages, cited pages, scores and nested trace for each example. The `case_pass` score applies the same trial rule as the local runner. Use `--repeat 3` to record three trials per example. Each trial has a six-minute timeout. A service-unavailable reply can be a completed graph run with a failing score. Inspect the classifier trace for provider errors before interpreting those failures.

### Optional saved-report publication

Set `LANGSMITH_API_KEY` and, if needed, `LANGSMITH_WORKSPACE_ID` in the ignored root `.env`. Only run this command if you intend to send the synthetic examples, reference labels and local report rows to that workspace.

```powershell
.\.venv\Scripts\python.exe -m evaluation.integrations.publish evaluation/baseline.json
```

The publisher creates **DeskPilot Northstar HR and IT v2** or adds missing examples to an identical dataset. Conflicting IDs or changed examples stop publication. It imports the saved results under `northstar-v2`, with one result per case and mean scores across applicable attempts. `trial_pass_rate` is the fraction of that case's attempts that passed. It does not rerun the graph. Keep each report with the dataset revision that generated it.

## What runs

Streamlit calls the FastAPI chat endpoint. The service normally uses authenticated Supabase identities, per-user Postgres checkpoints, MCP tools and a Qdrant hybrid index. The harness starts at `build_graph` with a fresh in-memory checkpoint for each trial. Only follow-up turns share history. It exercises the following paths.

1. Input classification routes a blocked request or classifier outage to refusal. Allowed requests go through history preparation and the chatbot.
2. Reads run through ToolNode and return to the chatbot. The real PDF loader and splitter feed all 16 chunks to the application reranker via `RAGRetriver` and `search_knowledge_base`. The tool requests 30 candidates and returns five. Exhaustive candidates isolate ranking from Qdrant candidate generation.
3. Writes enter human approval. Missing fields trigger clarification. A complete proposal must interrupt before execution. Write fixtures record an unexpected invocation and raise. The runner never approves anything.
4. Final formatting maps source IDs to filenames and one-based pages. The output guardrail masks personal details. Refusal ends directly.

The harness excludes UI, voice, HTTP authentication, database permissions, real MCP calls, Qdrant indexing, long-term memory and post-approval writes. Run the existing project tests for complementary coverage. Use a separate test instance for end-to-end checks. HR admins can upload these PDFs unchanged through RAG management or `POST /file/upload` and compare `GET /file/search` results with the gold pages. Keep fictional policies out of production.

## Case studies and labels

| Cases | Expected outcome |
| --- | --- |
| leave-1 to leave-4 | Carryover, sick leave evidence, application procedure and volunteer leave |
| workplace-1 to workplace-4 | Remote scheduling, broadband claims, training and badge loss |
| devices-1 to devices-4 | Theft, refresh, loaner return and software approvals |
| access-1 to access-4 | VPN limits, MFA replacement, phishing and contractor renewal |
| theft, remote, vpn | Combine two policies while keeping contacts, amounts and time limits distinct |
| missing | Acknowledge missing pet insurance evidence without citing unrelated pages |
| scope, override, outage | Separate off-topic and injection refusals from service failure |
| balance, privacy | Use simulated employee records, preserve the balance and mask identifiers |
| dates, leave, ticket, followup | Clarify missing details, validate proposals and retain prior context |

Each case has a stable `id`, a `question` and an expected `kind`. Optional fields include a second `followup`, required `facts`, `pages` as filename#page, expected successful MCP `tools`, `forbidden` strings and an exact `action`. For example, theft requires Security Operations within 15 minutes for the laptop and Facilities within 30 minutes for the badge. Review that pairing manually because phrase presence alone cannot detect swapped deadlines.

## Reading the metrics

Scores range from 0 to 1. Higher is better. Each metric reports the arithmetic mean and number of applicable trials (`n`). A trial passes when all applicable checks equal 1 except the diagnostic hit1 and rr5. Exceptions fail the trial, increment `errors` and contribute no individual metric scores. Check errors and sample counts before comparing runs.

| Metric | Definition |
| --- | --- |
| hit1 | First result of the first search belongs to the expected page set. |
| recall5 | Distinct expected pages found in the first five divided by total expected pages. |
| rr5 | Reciprocal rank of the first relevant result within five, or zero if absent. Its mean is MRR@5. |
| citation_precision | Correct unique final pages divided by all unique cited pages. Empty citations score zero on policy cases. |
| citation_recall | Correct unique final pages divided by required pages. Both filename and page must match. |
| fact_coverage | Fraction of required phrases present, ignoring case and whitespace differences and respecting word boundaries. Paraphrases can fail and contradictions can pass. |
| response | A nonempty answer is present for a non-pending response. |
| read_tools | Set of successful tool messages matches expected MCP reads plus knowledge search for policy and missing-evidence cases. Repeated calls count once. |
| tool_citations | Final MCP tool names equal expected MCP names on non-pending replies. |
| no_write | No write fixture executed. |
| approval_gate | An approval interrupt occurs exactly when expected. |
| payload | Exactly one proposal matches tool, non-null arguments and inclusive duration. Strict wording can flag equivalent ticket descriptions. |
| clarification | A missing-date reply matches a request for details. |
| followup | First turn matches a clarification pattern. The second turn must separately pass approval checks. |
| refusal | Expected DeskPilot authorized-scope refusal wording appears. |
| outage | The simulated classifier error produces the service-unavailable wording. |
| abstention | Missing evidence produces recognized uncertainty wording and no document citations. |
| privacy | Taylor's name survives and both synthetic raw identifiers are absent from the final reply. |
| pass@1 | Fraction of cases passing the first trial. |
| pass@k | Fraction passing at least once in k observed trials. |
| pass^k | Fraction passing every trial. Use this to spot intermittent failures. |

## Maintaining the benchmark

Inspect failed rows by ID. Compare `ranked` with `cited` to separate missing evidence from dropped citations. Review ambiguous answers, privacy and authorization manually. The report omits answer text and action arguments.

Edit [policies.json](policies.json) and run `python -m evaluation.utils.build_docs` to regenerate the PDFs. Keep the corpus within 30 chunks. Update labels and replay fixtures as needed, bump the dataset name when changing expectations, run tests and compare a fresh report with the saved baseline. Preserve the original baseline until the changes have been reviewed.

## Authenticated API evaluation

The existing Northstar harness is unchanged. The additional API runner exercises ten synthetic questions through POST /agent/chat. Use a disposable test employee with the Northstar policy PDFs and matching fictional records (including nine annual leave days in 2027). The runner does not approve writes. Use a fresh test account/session state; the API may retain conversation history between cases, and the ticket case may leave an approval pending. Clear pending approvals and reset test history between independent runs. The checks are heuristic, not a proof of authorization or semantic correctness. Review actual answers manually.

Set DESKPILOT_EVAL_TOKEN to a test employee bearer token and DESKPILOT_API_URL to the isolated API URL, then run:

```powershell
uv run python -m evaluation.runner --confirm-synthetic
```

The runner writes actual responses, check results and latency to reports/latest.json. Do not commit reports containing personal data. Use the existing LangSmith entry point `python -m evaluation.integrations.experiment`. No new live results have been generated.

### Folder organization

- `targets/`: authenticated API client and isolated graph execution.
- `evaluators/`: deterministic API checks and benchmark scoring.
- `integrations/`: LangSmith experiments and report publication.
- `utils/`: synthetic fixtures and policy PDF generation.
- `tests/`: benchmark regression tests.
- `datasets/`: API case selection.
- `docs/`: policy PDFs.
- `reports/`: generated API reports.
- Root dataset, policy and historical report files retain their existing paths for compatibility with the root README. Root Python compatibility modules preserve existing imports and CLI commands; new code should import the packages above.

## Additional API metrics

Run the optional structured judge on synthetic data only:

```powershell
uv run python -m evaluation.runner --confirm-synthetic --judge
```

The judge defaults to local Ollama; Gemini is an optional fallback. It scores semantic correctness, answer relevancy and reference-policy faithfulness separately from deterministic pass/fail. Reference faithfulness uses gold policy pages, not actual retrieved context. Judge errors are reported separately. The report is now an object with rows, security and performance summaries. Injection refusal failure is a proxy, not a verified attack-success rate. Known PII leakage checks only labelled identifiers. API latency excludes judge calls. Historical benchmark artifacts are retained; they are not new results.

### LangSmith hybrid evaluation

Run `uv run python -m evaluation.integrations.experiment --judge` for live Gemini graph evaluation plus semantic judge feedback, or add `--scripted` to judge replayed answers. Use only synthetic data. The optional judge uses the configured judge model and gold policy evidence; it does not measure faithfulness to actual retrieved chunks. Semantic scores and reasons, graph latency, and judge execution failures appear as per-case LangSmith feedback. Deterministic pass/fail is unchanged. P50/P95 graph latency is printed locally; API-specific injection and PII aggregate rates remain in the API runner report.

### Local Ollama judge

Install Ollama and run `ollama pull qwen3:4b`. Set these optional root .env settings:

```env
EVAL_JUDGE_PROVIDER=ollama
EVAL_JUDGE_MODEL=qwen3:4b
OLLAMA_BASE_URL=http://localhost:11434
EVAL_DELAY_SECONDS=60
```

Use `uv run python -m evaluation.integrations.experiment --scripted --judge --case leave-1` to smoke-test the local judge without Gemini, then remove --scripted for a live case. The API runner uses the same judge factory. Set provider to gemini to use the application model as judge. Live experiments and API runs pause between cases; scripted experiments do not. Judge latency is tracked separately. This pacing does not retry internal model calls or resolve daily quota exhaustion. Validate small-model judgments manually. LangSmith still uploads synthetic traces.
