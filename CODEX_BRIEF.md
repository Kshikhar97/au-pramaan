# AU Pramaan — build brief for Codex

You are implementing a grounded conversational search assistant for AU Small Finance
Bank's public website, as a hackathon prototype. Submission is **20 December**.

Repository: `https://github.com/Kshikhar97/au-pramaan` (public, currently empty).

Read this whole brief before writing anything.

---

## 1. What the system does

A customer asks a question in natural language. The assistant answers **only** from
content AU Bank has published on its own website, and every answer carries the source
page, the section within it, and the **effective date** of the document the fact came
from. When it cannot ground an answer, it says so rather than guessing.

The project's core finding, already verified against the live site: AU's sitemap lists
**1,335 URLs and zero PDFs**, and `llms.txt` lists **56 URLs and zero PDFs**. Every fee,
rate and schedule of charges lives in PDFs reachable only by following links — **732 of
them**, plus **199 superseded PDFs still live under `/old/` paths**. A crawler that
trusts the sitemap cannot answer a single question about a fee, and one without date
arbitration will quote an archived rate sheet with full confidence.

The architecture exists to solve exactly those two problems. Keep that in mind: it is
why the code looks the way it does.

---

## 2. Hard rules — these are not style preferences

1. **No silent defaults.** Never write `except: pass`, never `return ""` on failure,
   never `if not date: date = today`. If a value cannot be determined, store `NULL` and
   record why. A fabricated effective date destroys the entire premise of the project.
2. **No secrets in git.** `.env` is gitignored from the first commit. Never commit an
   API key, not even a placeholder that looks real. `.env.example` holds key *names*
   only.
3. **The model never does arithmetic and never supplies facts.** It composes from
   retrieved passages. Any number in an answer must appear in the evidence.
4. **Do not invent AU product names, fees or rates** in code, comments, tests or
   fixtures. Use values read from the live site or clearly fake ones (`TEST_PRODUCT`).
5. **Type hints and docstrings** on every public function. A human is going to read
   this code line by line and must be able to follow it.
6. **Small commits with clear messages.** One module per commit where possible.

---

## 3. Repository layout to create

```
au-pramaan/
  README.md                  # stub for now; written properly on the 20th
  requirements.txt
  .gitignore
  .env.example
  pramaan/
    __init__.py
    ledger.py                # PROVIDED — do not rewrite
    discover.py              # PROVIDED — do not rewrite
    ingest.py                # PROVIDED — do not rewrite
    fetch.py                 # YOU BUILD — spec in §4
    extract_html.py          # YOU BUILD — spec in §5
    extract_pdf.py           # YOU BUILD — spec in §6
    effective_date.py        # do not build; being written separately
    arbitrate.py             # do not build
    index.py                 # later
    retrieve.py              # later
    compose.py               # later
    verify.py                # do not build
    translate.py             # later
    api.py                   # later
  web/
    pramaan-widget.js        # later
    index.html
  bench/
    questions.yaml
    run.py
  data/
    raw/                     # gitignored
    ledger.db                # gitignored
```

`ledger.py`, `discover.py` and `ingest.py` are provided as files. Place them in
`pramaan/` **unchanged**. They are already tested against the live site. Read
`ledger.py` carefully before building anything else — its schema is the contract every
other module works against.

### `.gitignore`

```
.env
data/raw/
data/*.db
__pycache__/
*.pyc
.venv/
venv/
bench/results/*.tmp
```

### `requirements.txt`

```
httpx>=0.27
selectolax>=0.3.21
playwright>=1.44
pdfplumber>=0.11
rank-bm25>=0.2.2
sentence-transformers>=3.0
numpy>=1.26
fastapi>=0.110
uvicorn>=0.29
pyyaml>=6.0
python-dotenv>=1.0
```

Note `selectolax` must be imported as `from selectolax.lexbor import LexborHTMLParser`
— the `selectolax.parser` backend is deprecated and raises on import.

System dependency: `pdftotext` from poppler-utils.

---

## 4. `fetch.py` — build this first

**Purpose:** fetch a URL, cache the bytes on disk, and record the result in the ledger.

```python
def fetch(url: str, *, force: bool = False) -> FetchResult
```

`FetchResult` is a dataclass: `url, status, content_type, body (bytes|None),
raw_path (str|None), from_cache (bool), error (str|None)`.

**Behaviour:**

- Cache path is `data/raw/<sha256(url)[:16]><ext>` where ext is `.pdf` or `.html`.
- If cached and not `force`, return it with `from_cache=True` and do not hit the network.
- `User-Agent` must be a normal desktop Chrome string. AU's CDN rejects default clients.
- Follow redirects. Record the **final** URL; if it differs from the requested one,
  record both — the project needs duplicate and redirect handling (Task 1).
- Timeout 30s. Retry twice on connection errors and 5xx, with backoff 1s then 3s.
  Do **not** retry on 4xx.
- Polite delay: minimum 400 ms between requests to the same host.
- **Playwright fallback:** if the response is 403, retry once through headless chromium
  (the pattern is already in `discover.py::fetch_sitemap_via_browser`). AU's sitemap and
  some pages sit behind a Cloudflare challenge.
- Write back through `ledger.upsert_document(...)` setting `http_status`,
  `content_hash` (use `ledger.content_hash`), `fetched_at`, `last_checked`, `raw_path`.
- On failure, store the status and the error. **Do not raise past the caller and do not
  return a fake success.**

Also provide:

```python
def fetch_all(urls: list[str], *, force: bool = False) -> dict[str, FetchResult]
```

Sequential is fine; concurrency is not worth the complexity at this corpus size. Print
progress every 25 URLs to stderr.

**Test it** by fetching three URLs: one HTML page, one PDF, and one known 404, and
asserting the ledger rows look right.

---

## 5. `extract_html.py`

**Purpose:** turn a cached HTML page into chunks with real section attribution.

```python
def extract(document_id: int, html: bytes, url: str) -> list[Chunk]
```

- Parse with `LexborHTMLParser`.
- Strip `script`, `style`, `nav`, `footer`, `header`, and cookie banners.
- Walk the heading hierarchy (`h1`–`h4`) and attribute each block of text to its nearest
  enclosing heading path, e.g. `"Savings Accounts > Eligibility"`. **This string is what
  gets cited to the customer, so it matters more than the chunking.**
- Chunk at roughly 900 characters, splitting on paragraph boundaries, never mid-sentence.
  Keep `char_start` so a citation can point into the page.
- Extract HTML `<table>` elements as markdown pipe tables in their own chunk, with the
  section heading attached. Do not flatten a table into prose — AU's rate tables lose all
  meaning that way.
- Return `Chunk` objects ready for `ledger` insertion. Write a matching
  `insert_chunks(conn, document_id, chunks)`.

---

## 6. `extract_pdf.py`

**Purpose:** the same, for PDFs — where all the fee and rate content lives.

**Use `pdfplumber` for everything. Do not use `pdftotext` / poppler** — it is an awkward
install on Windows and pdfplumber gives us strictly better data.

- Text via `page.extract_text(layout=True)`, which preserves the visual layout.
- Positions via `page.extract_words()`, which returns `x0`, `x1`, `top` and `bottom` per
  word. **Keep these.** Section attribution in these documents is positional: a fee row
  belongs to the product heading above it, and collapsing the layout silently reassigns
  fees to the wrong product. This has already caused one real error in this project.
  Word-level coordinates are more reliable for this than any text-only extraction.
- Tables via `pdfplumber.extract_tables()`, emitted as markdown pipe tables.
- For each table, record the nearest preceding heading-like line as its section.
- Set `extraction_confidence` on the document: 1.0 when pdfplumber returns well-formed
  tables with consistent column counts, lower when rows are ragged. The verifier later
  uses this to decide how much to trust a parsed value.
- Some AU PDFs are scanned. If extraction returns under 200 characters for a multi-page
  PDF, mark the document `extraction_confidence = 0.0` and note it. **Do not OCR** — out
  of scope, and a wrong OCR'd rate is worse than no rate.

**Worked example to test against.** These three URLs all return 200 today and are three
versions of the same document. Your extractor must pull the effective date line from
each, and they must come out different:

| URL | Expected date line |
| --- | --- |
| `/notice-board-language/rates-at-a-quick-glance/English.pdf` | 1st October 2026 |
| `/content-fragmnets/pdf/service-fees/Rates-at-a-Glance.pdf` | 12th January 2026 |
| `/content-fragmnets/pdf/service-fees/old/Rates-at-a-Glance.pdf` | 12th December 2025 |

The date sits on its own line a few lines below "Rates at a Quick Glance", after a line
reading "Effective from". Note that the second URL is on an ordinary current path and is
still nearly nine months out of date — so **never infer recency from the URL**.

---

## 7. Commit and push

```
git init
git remote add origin https://github.com/Kshikhar97/au-pramaan.git
git add -A
git commit -m "Scaffold: ledger, discovery, fetch, extraction"
git branch -M main
git push -u origin main
```

Push to `main` directly for this prototype; branches cost more than they're worth at
this timeline.

---

## 8. What to report back

For each module: what you built, anything in the spec that turned out to be wrong or
ambiguous, and any place you were tempted to add a fallback and didn't. That last one
matters — those are exactly the places a human needs to review.
