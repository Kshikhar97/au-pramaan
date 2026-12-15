# AU Pramaan

AU Pramaan searches AU Small Finance Bank's public corpus and returns verbatim evidence with document, page and table-row citations. SQLite records discovery provenance, fetch errors, dates, geometry, version families and benchmark runs. Hybrid BM25/BGE retrieval retains old and undated sources; arbitration expands other same-section version-family members after retrieval.

## Run

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m pramaan.ingest
# Fetch and extraction use the ledger and cached source bytes.
python -m pramaan.index --build
python -m uvicorn pramaan.api:app --host 0.0.0.0 --port 8000 --workers 1
```

The index and CPU model load once during API startup. Wait for application startup to complete. Use one worker for the in-process refresh scheduler; multiple independent workers would create independent resident indexes and schedulers. Runtime configuration uses environment variables; `.env.example` documents them. Do not commit secrets or the corpus database.

Open `/` for the mobile demo, `/admin` for actual crawl status, refresh failures and version conflicts, and `/docs` for OpenAPI. The API exposes `POST /v1/ask`, `GET /v1/health`, `GET /v1/crawl/status`, `GET /v1/conflicts` and `POST /v1/refresh`. `POST /v1/ask` accepts `question`, `language` and optional `k`. HTTP handlers dispatch expensive work off the event loop. Four asks can execute concurrently against the same resident snapshot. Refresh builds changed passages only and atomically replaces that snapshot after loading the replacement successfully.

```html
<script src="https://YOUR-HOST/web/pramaan-widget.js" defer></script>
<pramaan-widget api-base="https://YOUR-HOST"></pramaan-widget>
```

Set `PRAMAAN_ALLOWED_ORIGINS` for a separate host. Voice input requests microphone access on a user click and uses Web Speech with `en-IN` or `hi-IN`. Browsers require HTTPS or localhost and Web Speech support. Recognition errors remain visible and typed questions remain available. Speech service availability depends on the browser. Hindi/Hinglish input is accepted, but translation and Hindi answer composition belong to the deferred Section B and are not claimed here.

## Evidence and refresh

Answers are **extractive source excerpts**, with exact quotes and labelled table cells. They preserve card/account variants and conditions. Different published amounts do not by themselves prove a like-for-like contradiction. Missing sections and dates stay unknown; scanned PDFs are not OCR'd. `verified` stays NULL until an actual verifier exists. The API refuses low-scoring retrieval using the measured RRF threshold; RRF is not a probability and its scale depends on the number of query variants.

A non-overlapping in-process job runs every 24 hours by default. Its schedule persists across restarts. It repeats discovery, performs real HTTP checks, compares content hashes, extracts changed documents, embeds only missing/changed passages and reloads the resident index. The admin page distinguishes actual source-check times, completed crawl runs, failed/partial jobs and successful scheduled refreshes. Refresh requires network access. It does not mark an attempted or failed refresh as successful. Graceful shutdown waits for an active refresh.

## Checks

```powershell
python -m unittest discover -s bench -p "test_*.py"
python -m bench.test_retrieve
python -m pramaan.index --stats
python -m bench.run --base-url http://127.0.0.1:8000
```

The harness loads `bench/questions.yaml`, writes one `runs` row for every answer/refusal or failed request, and emits timestamped JSON under `bench/results/`. `verified=NULL` means unknown, not successful verification. Retrieval acceptance reports are saved under ignored `data/raw/`. `bench/migrate_rows.py` performs the one-time cached table-row migration with resumable document checkpoints and vector reuse.

Section B modules (`compose.py`, `verify.py`, `profile.py`, `translate.py`) remain deferred. The original brief's fixed October/January retrieval expectations were replaced by the user's seven current gates: relevant row evidence, retained superseded sources, savings relevance, typo tolerance, measured refusal scores, expanded conflicting amounts and steady-state latency.
