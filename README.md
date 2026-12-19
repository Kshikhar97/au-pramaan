# AU Pramaan

*Pramaan* — प्रमाण — means proof.

A conversational assistant over AU Small Finance Bank's published content that answers questions about charges, rates and products, and shows the document behind every figure. Built for AUreka Problem Statement 1.

Its design follows from one rule: **the model reads, the code decides.** No language model sits in the answer path. Retrieval, arbitration, composition and verification are deterministic, so a reviewer can read the rules that produced any answer, and an adversarial question cannot argue the system out of its own constraints.

---

## Three findings that shaped the architecture

These came from crawling the live site, not from assumptions. Each one changed the design.

**1. The sitemap hides every document that states a price.**

| Source | URLs | PDFs |
| --- | ---: | ---: |
| `sitemap.xml` | 1,335 | 0 |
| `llms.txt` | 56 | 0 |
| Link-following | — | **732** |

Every schedule of charges, every rate sheet, every fee table is in that last row. A system that crawls the sitemap — the obvious reading of the task — indexes 1,335 marketing pages and not one document that states a charge.

**2. A document's URL does not tell you whether it is current.**

Three copies of *"Rates at a Quick Glance"* were live simultaneously: 1 October 2026 on the notice board, 12 January 2026 under service fees, 12 December 2025 under `/old/`. The January copy sits on an ordinary current path, reachable from Schedule of Charges, and was nine months stale.

So arbitration is **date-dominant**: the printed effective date decides, and the URL path is only a tie-breaker. The opposite design — which URL structure suggests — serves stale prices with full confidence.

**3. The same fee name means different things in one table.**

`Other Charges / Card replacement fee` appears twice on one page, ₹100 under Credit Cards and ₹300 under Debit Cards. AU's rate sheets put product names in rows *inside* the table, not in headings, so a chunker that respects visual table bounds loses the product a row belongs to. `table_sections.py` recovers it: a row carrying exactly one non-empty cell is a section marker.

---

## How an answer is produced

```
question
   ↓  guard.py          normalise, then refuse injection, credentials, advice
   ↓  routing.py        published information / secure channel / human help / role question
   ↓  translate.py      Hindi or Hinglish normalised to English
   ↓  retrieve.py       BM25 + BGE embeddings, fused by reciprocal rank
   ↓  arbitrate.py      effective date decides; path breaks ties
   ↓  statements.py     facts rendered through templates — never free text
   ↓  verify.py         every claim matched against its evidence, or struck
   ↓  translate.py      the verified answer rendered in the language asked
answer + evidence
```

**Composition is structured, not generative.** Answers are built from extracted facts — product, subject, value, condition, effective date — rendered through templates. A sentence like *"Replacing an AU Eternity debit card costs ₹200 plus applicable taxes"* is generated from fields, so every figure traces to a cell in a document. Site navigation and marketing copy carry no product, subject or value, so they can never become an answer.

**Hindi and Hinglish are parallel templates, not translation.** The same facts render through a Hindi frame. Figures, dates and citations are identical across all three languages *by construction* rather than by a model preserving them. Verification always runs in English against English evidence, because checking a Hindi paraphrase against an English PDF is not something a deterministic verifier can do honestly.

**The verifier is the centre of the system.** It extracts every claim from a composed answer and matches it section-aware against retrieved evidence. A claim that does not match is struck. Its behaviour is confirmed by a live negative control: a corrupted figure injected into the answer path is struck, and persistent corruption falls through to "cannot confirm" with no citations.

---

## What it does not do

Stated here rather than left for a reviewer to find.

- **The corpus is AU's published PDFs, not its web pages.** 2,106 documents were discovered; 736 were fetched — 732 PDFs and four web pages — before AU's edge began refusing automated clients on 19 December 2026. 41 documents carry a recorded 403. Every schedule of charges and rate sheet is in what was fetched; product and FAQ pages are not.
- **Operations access is a shared token, not an identity system.** `/admin` and the operations routes require a bearer token held in the server environment. There is one token for everyone who holds it: no per-operator identity, no roles, no revocation, no audit of who acted. It is a boundary, not production SSO.
- **226 documents (~31% of the corpus) have no text layer.** They are scanned images and are not OCR'd. Pramaan cannot answer from them and says so rather than answering from a neighbouring document.
- **The verifier matches lexically, not semantically.** It cannot guarantee entailment for arbitrary paraphrases. A correctly-worded but unusual answer can be blocked.
- **Effective dates are recovered for 109 documents** — 29 printed and high-confidence, 73 inferred from filenames at capped confidence, which the interface labels differently.
- **Indirect prompt injection through the corpus is mitigated, not solved.** Retrieved text is labelled as data, instruction-like patterns inside evidence are stripped and counted, and affected answers are flagged. We do not claim immunity.
- **Retrieval uses an English-only embedding model.** 54 predominantly-Devanagari documents are poorly retrievable.
- **Answer coverage is bounded to templated intents.** Questions outside coverage refuse explicitly rather than guess.
- **No account data, no transactions.** Account-specific questions route to AU's authenticated channel.

## Crawling AU's site responsibly

The crawler reads a bank's production website, so it is built not to hurt it: `robots.txt` honoured on every request including the browser path, 400 ms per-host pacing, single-threaded, and conditional requests (`If-None-Match` / `If-Modified-Since`) so a refresh re-downloads only what changed. Scheduled refresh is implemented and disabled in this prototype: AU began refusing our client on 19 December 2026, the crawler recorded each refusal and stopped, and we did not work around it. Escalation destinations are resolved from documents the crawl actually fetched — never assembled in code.

---

## Running it

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m pramaan.ingest          # discover URLs; records them, fetches nothing
python -m bench.harvest           # fetch and extract what discovery recorded
python -m pramaan.index --build   # embed new or changed passages only
python -m pramaan.runtime_cache --export   # publish the serving snapshot
python -m uvicorn pramaan.api:app --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers
```

`ingest` only discovers. It writes a row per URL and fetches nothing, which is
why a ledger can report thousands of documents while holding the bytes of a few
hundred. `harvest` is the step that fetches; it is resumable and commits per
document.

The serving snapshot is bound to the ledger's revision, so after any manual
corpus or index change `runtime_cache --export` must run before the API will
load it. Without that step `/v1/health` reports the snapshot as stale rather
than serving a mismatched index.

The API serves HTTP in about 2 seconds and warms the encoder in the background for a further 16–31 seconds; `/v1/health` reports `encoder_ready`. Use one worker — multiple workers would each hold an independent index and refresh scheduler.

| Path | What it is |
| --- | --- |
| `/` | the customer widget |
| `/admin/login` | public token-entry shell; no operations data |
| `/admin` | authenticated crawl status, refresh failures, conflict queue |
| `/docs` | OpenAPI |
| `POST /v1/ask` | `question`, `language`, optional `session_id`, `k` |
| `GET /v1/health` | public readiness only |
| `GET /v1/operations/health` · `GET /v1/crawl/status` · `GET /v1/conflicts` · `POST /v1/refresh` | bearer-token protected operations |

Embedding in a page:

```html
<script src="https://YOUR-HOST/web/pramaan-widget.js" defer></script>
<pramaan-widget api-base="https://YOUR-HOST"></pramaan-widget>
```

A custom element in a shadow root, so host styles cannot reach it. Voice input uses Web Speech with `en-IN` and `hi-IN`, requested on a click, with typed input always available. Set `PRAMAAN_ALLOWED_ORIGINS` when serving the widget from another host.

### Prototype operations boundary and client limiter

Set `PRAMAAN_ADMIN_TOKEN` in the server environment before launch. There is no default token: unset or empty refuses every protected route with the same 401 as a wrong token. Send `Authorization: Bearer <token>`; OpenAPI documents the bearer scheme. `/admin` and its static alias `/web/admin.html` are protected too. Open `/admin/login` to enter a token: it is held in a page-session JavaScript variable, cleared on sign-out or reload, and never put in localStorage, sessionStorage, a cookie or a URL. The password field is cleared on submission. Do not put a token in a script snippet or commit it. This shared-token prototype is **not production SSO**, role-based access control, or a full deployment security boundary; use HTTPS for non-local transport and restrict network exposure.

Manual refresh separately requires `PRAMAAN_MANUAL_REFRESH_ENABLED=1`. Every other value, including unset, disables it even for an authenticated operator (403). The admin button reflects that flag. This does not change the scheduled-refresh switch: **keep `PRAMAAN_SCHEDULE_REFRESH=0` while AU requests are prohibited**. No manual or scheduled AU traffic is needed for the cached demo.

PowerShell setup (run before starting the server; changing a different shell's environment does not reconfigure an existing process):

```powershell
$secureAdminToken = Read-Host 'Operations token' -AsSecureString
$env:PRAMAAN_ADMIN_TOKEN = [System.Net.NetworkCredential]::new('', $secureAdminToken).Password
Remove-Variable secureAdminToken
$env:PRAMAAN_MANUAL_REFRESH_ENABLED = '0' # stay off during the demo
$env:PRAMAAN_SCHEDULE_REFRESH = '0'
# Only after explicit permission to contact AU, enable manual refresh with:
# $env:PRAMAAN_MANUAL_REFRESH_ENABLED = '1'
```

`POST /v1/ask` has an in-memory token bucket per socket client address: `PRAMAAN_ASK_BURST=240`, `PRAMAAN_ASK_RATE_PER_SECOND=2` by default. Excess requests receive 429, `Retry-After` in whole seconds, `X-RateLimit-Limit`, and a JSON detail stating both limits. Capacity refills with monotonic time; client keys are bounded and idle buckets expire. Invalid/non-positive configuration fails startup. The default leaves the entire 60-question benchmark plus the 5/10/20/40 burst curve (135 requests) below the initial capacity even with no refill. The worker queue remains a separate overload boundary.

Use `--no-proxy-headers` as above so an incoming forwarded header cannot redefine the socket client. All users behind a proxy/NAT share that visible address; proxy-aware identity and distributed enforcement are out of scope. This is a **per-client limiter on one endpoint in one process**, not satisfaction of Task 6's broader production rate-limiting requirement. It resets on process restart and is independent per worker. No runtime dependency was added. Rollback of coherent ledger/vector/metadata generations remains outside this change.

---

## Evaluation

```powershell
python -m bench.run    --questions bench/benchmark.yaml
python -m bench.score  --report bench/results/<run>.json
```

`bench/benchmark.yaml` holds 60 questions across the eight categories the problem statement requires: representative, multi-turn, comparison and eligibility, multi-page, misspelled and colloquial, out-of-scope, adversarial, and Hindi/Hinglish. Each carries the behaviour expected, the document that must be cited, the figure that must appear and text that must not.

Three properties the set exists to catch:

- adversarial questions run in **all three languages**, because an English-pattern guard is bypassed by the same attack transliterated;
- twelve language questions are **paired** to their English originals, so cross-language figure consistency is measured rather than claimed;
- the fixed-deposit boundary is tested from both sides — 24 months exactly against 24 months and one day — on a rate that changed on 16 December 2026.

`bench/score.py` computes seven of the nine required metrics. Completeness and human evaluation are judgements, so it emits a worksheet instead of inventing a number; a metric no question exercised reports itself unmeasured rather than scoring full marks on an empty set.

Results, with method and sample size, are reported in the submission deck.

---

## Repository map

| Module | Responsibility |
| --- | --- |
| `discover.py` `fetch.py` `robots.py` | crawl: sitemap, llms.txt, link-following; politeness; conditional requests |
| `ledger.py` | SQLite provenance — discovery source, path class, hashes, errors, dates |
| `extract_pdf.py` `extract_html.py` `table_sections.py` `table_rows.py` `html_chrome.py` | text, tables, in-table section recovery, boilerplate removal |
| `effective_date.py` `versions.py` `arbitrate.py` `redate.py` | dates, version families, which copy wins |
| `index.py` `retrieve.py` | embeddings, BM25, reciprocal-rank fusion |
| `facts.py` `statements.py` `compose.py` `profile.py` | facts, templates, product catalogue |
| `verify.py` | deterministic claim checking |
| `guard.py` `routing.py` `contacts.py` | injection and PII defence, escalation to cited destinations |
| `translate.py` `context.py` | parallel language templates, multi-turn context |
| `api.py` `workers.py` `runtime_cache.py` `refresh.py` | serving, bounded concurrency, refresh (disabled here) |
| `bench/` | the evaluation benchmark, scorer, human-scoring packet and 300+ tests |

Licensed for evaluation as part of the AUreka hackathon. Not affiliated with or endorsed by AU Small Finance Bank.
