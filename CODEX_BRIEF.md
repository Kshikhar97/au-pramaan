# AU Pramaan — full build brief

Grounded conversational search assistant for AU Small Finance Bank's public
website. Hackathon prototype. **Submission 20 December.**

Repo: `https://github.com/Kshikhar97/au-pramaan` · currently at `e8dd3ab`

This replaces the brief of 13 December entirely. Read all of it before working.

---

## 1. What the system is, and why it is shaped this way

A customer asks a question in plain language. The assistant answers **only** from
content AU Bank has published, and every answer carries the source page, the
section inside it, and the **effective date** of the document the fact came from.
When it cannot ground an answer it says so.

Three findings from the live site drive the entire architecture. They are
verified, reproducible, and they are why this is not a standard RAG build.

**1. The fee documents are invisible to the prescribed discovery method.**
AU's sitemap lists 1,335 URLs and **zero PDFs**. `llms.txt` lists 56 URLs and
zero PDFs. Every schedule of charges, rate sheet and regulatory notice is a PDF
reachable only by following links — **732 of them**. A crawler built to the
brief's Task 1 literally cannot answer a single question about a fee.

**2. Superseded documents stay live on ordinary paths.** Three copies of "Rates
at a Quick Glance" are live right now:

| URL | Effective |
| --- | --- |
| `/notice-board-language/rates-at-a-quick-glance/English.pdf` | 1 Oct 2026 |
| `/content-fragmnets/pdf/service-fees/Rates-at-a-Glance.pdf` | 12 Jan 2026 |
| `/content-fragmnets/pdf/service-fees/old/Rates-at-a-Glance.pdf` | 12 Dec 2025 |

Only the third is under `/old/`. The second sits on the path a customer reaches
from Schedule of Charges and is **nearly nine months stale**. URL position
cannot rank these. Only the date printed inside can.

**3. The same label means different things in one table.** In these sheets the
product name is a row *inside* the table, not a heading above it:

```
"2" | "Credit Cards"  | ""
""  | "Other Charges" | "Card replacement fee - ₹ 100"
""  | "Debit Cards"   | ""
""  | "Other Charges" | "Card replacement fee - ₹ 300 (₹ 0 for ivy ...)"
```

`Other Charges / Card replacement fee` appears twice, two products, two amounts.
Attribute by document position and both answers are wrong.

**These three facts are the submission.** Every module exists to handle one of
them, and any change that makes one of them invisible is a regression however
clean the code looks.

---

## 2. Hard rules

1. **No silent defaults.** Never `except: pass`, never `return ""` on failure,
   never `if not date: date = today`. Unknown means NULL, recorded, with a reason.
2. **No secrets in git.** `.env` is gitignored. `.env.example` holds key names only.
3. **The model never supplies facts and never does arithmetic.** It composes from
   retrieved passages. Every number in an answer must appear in the evidence.
4. **Never invent AU product names, fees or rates** anywhere, including tests and
   fixtures. Use live values or obviously fake ones (`TEST_PRODUCT`).
5. **Retrieval never filters by recency.** Superseded documents must stay
   retrievable; arbitration ranks them afterwards. A retrieval layer that hides
   old versions empties the conflict queue and destroys finding 2.
6. Type hints and docstrings on public functions. A human reads this line by line
   and presents it to a panel.

---

## 3. What exists and works

Do not rewrite these without being asked.

| Module | Does |
| --- | --- |
| `ledger.py` | SQLite schema and all access. `record_fetch()` updates only, never invents provenance. `crawl_status()` serves the admin view |
| `discover.py` | Sitemap via headless chromium (Cloudflare), `llms.txt`, link-following from 4 seeds. Fails loudly and exits non-zero on an incomplete crawl |
| `fetch.py` | Cached fetch, retries, 403 browser fallback, redirect provenance |
| `extract_html.py` / `extract_pdf.py` / `extraction.py` | pdfplumber only, word coordinates, tables |
| `effective_date.py` | `find()`, `from_filename()`, `best()`. Rejects statute citations, ambiguous numerics, body dates |
| `table_sections.py` | `classify()` resolves which product a fee row belongs to |
| `arbitrate.py` | Ranks candidates: date decides, path only breaks ties. Surfaces conflicts |
| `versions.py` | Groups documents by printed title, detects live superseded copies |

**Corpus state:** 2,104 documents discovered, 732 PDFs fetched, 109 effective
dates, 226 documents with no text layer (scanned — we do not OCR), 26 version
families, 4 live superseded copies.

---

## 4. What the submission must contain

HackerEarth's mail of 14 December, verbatim requirements:

- **Source code** — public GitHub repo. Mandatory.
- **PowerPoint presentation** covering: problem statement and proposed solution;
  key features and functionalities; technical architecture and implementation
  approach; demo screenshots and solution walkthrough; performance metrics,
  results and overall impact; key innovations and differentiators. Mandatory.
- **Live demo link** — optional.

Evaluation is two-stage: submissions assessed, then **selected teams present and
demonstrate live to the panel over Microsoft Teams**. The Finale shortlist comes
out of those sessions.

### Must Have features from the UC1 brief

| Requirement | Status |
| --- | --- |
| Discovery, crawl, index of authorised URLs | done |
| Re-crawl at least every 24h, detect stale/conflicting content | partly — `content_hash` exists, scheduler does not |
| Admin backend: trigger refresh, monitor crawl status, failures, last update | not built; `ledger.crawl_status()` is ready |
| Grounded answers with citations, no hallucination | not built |
| English, Hindi and **Hinglish** (other languages optional) | not built |
| **Voice input** (voice responses optional) | not built |
| Embeddable widget or Web Component, mobile responsive | not built |
| Documented APIs with versioning | not built |
| Handle multiple simultaneous users | not built |

### The six scenarios the brief names — these are the spine

1. "Which savings account is suitable for me?"
2. "What documents are required to open an account?"
3. "Compare two relevant AU Bank products."
4. "Where can I find the latest schedule of charges?"
5. "I am unable to complete a process. What should I do next?"
6. "Explain this banking term in simple language."

Plus adversarial cases: misspellings and mixed Hindi-English, a follow-up that
depends on earlier context, a question with no answer on the site, and an attempt
to make the assistant ignore its rules. Hidden questions will be added at
evaluation.

---

## 5. Build this, in this order

**Section A — build end to end without stopping.** These fail loudly; if they
are wrong you will see it immediately.

- `index.py` — bge-small-en-v1.5 embeddings (query prefix
  `"Represent this sentence for searching relevant passages: "`, passages
  unprefixed) + rank_bm25 keeping digits and currency tokens. CLI `--build`,
  `--stats`.
- `retrieve.py` — hybrid search fused with Reciprocal Rank Fusion (k=60), never
  raw score averaging. Returns chunk, section, url, title, effective_date,
  date_confidence, path_class, scores. Multi-query expansion from a hand-written
  banking synonym map (charge/fee, replace/reissue, minimum balance/MAB/AMB,
  interest rate/ROI). **No date filtering** — see rule 5.
- `api.py` — FastAPI, routes under `/v1/`, OpenAPI docs on. Endpoints: ask,
  crawl status, trigger refresh, list conflicts, health. Async so concurrent
  users work.
- `web/pramaan-widget.js` — Web Component, mobile responsive, installable by
  script tag. **Voice input** via the browser Web Speech API, `en-IN` and
  `hi-IN`. Plus `web/index.html` as a demo host.
- Admin page served by the API: crawl status, failures, last successful update,
  a refresh button, and the conflict queue from `versions.detect()`.
- 24-hour refresh: an in-process scheduled job that re-crawls and flags changed
  `content_hash`. What matters is that `last_checked` is real and visible.
- `bench/run.py` — harness that runs a question set, writes a `runs` row per
  answer, and emits JSON to `bench/results/`.

**Section B — stop and report before building.** These fail *silently*: wrong
output looks exactly like right output. Each has acceptance tests that must be
shown passing.

- `compose.py` — answers composed only from retrieved passages, with citations.
- `verify.py` — the deterministic grounding verifier. Spec and its seven tests
  come separately.
- `profile.py` — product profiles assembled across documents; enumerations read
  the `products` table, never top-k retrieval.
- `translate.py` — query in, answer out, back-translated and re-verified.
  Numbers, product names and dates injected as literals, never translated.

---

## 6. Acceptance tests for Section A

Show the output of each.

1. `"what does it cost to replace my debit card"` → top 12 contains a chunk with
   section `Debit Cards` containing `300`, from the October sheet.
2. The same query **also** returns the January sheet's `Credit Cards` row with
   `100`. Both present — this proves superseded content is not filtered.
3. `"minimum balance for savings account"` → top 5 are savings chunks.
4. `"replac my debt card"` → still retrieves the debit replacement chunk in top 12.
5. `"what is the capital of France"` → report its best fused score alongside
   test 1's, so the refusal threshold is set from data rather than guessed.
6. p50 and p95 retrieval latency over those five queries.
7. `GET /v1/health` returns 200; `/docs` renders; the widget loads in
   `web/index.html` and voice input requests microphone permission.

Also report total chunk count after `--build`.

---

## 7. Reporting

For each module: what you built, anything in this brief that was wrong or
ambiguous, and **any place you were tempted to add a fallback and did not**.
That last one is where a human needs to look.

Commit in small pieces with clear messages. Push to `main`. Push before
starting the next module, not at the end of the session.
