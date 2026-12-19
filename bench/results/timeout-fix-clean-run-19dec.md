# Timeout-language fix: gate and one clean run — 19 December 2026

## Fix and gate

Fast-forward merged `79cc693` from `origin/fix/harvest-and-html-paragraphs`. No additional answer-path implementation was made locally.

```text
372 passed, 101 subtests passed in 22.53s
```

Incomplete results now preserve their status, route and `complete: false` across languages instead of being replaced by a coverage refusal. The scorer includes `timeout` and `queue_full` in its infrastructure set. The gate exercises the refusal/timeout distinction. No live timeout was forced for this measurement.

## Conditions and readiness evidence

**No browser, editor open and idle, no concurrent workload.** VS Code remained open with the human-scoring packet, as stated by the operator. No browser/admin checks, tests, builds, git operations or parallel agent work ran during the benchmark. Only progress polling occurred. Normal operating-system background activity was not controlled; this is not an isolated-machine claim.

The API was restarted to load the fix, with one resident index, one Uvicorn process, offline model loading, and both manual and scheduled refresh disabled. Startup readiness was polled and saved before the benchmark. No additional test question was sent before the run.

Observed startup values:

| Stage | Observation |
| --- | --- |
| Application index/startup initialization | 2.408s |
| Background encoder warm-up | **66.952s** |
| Startup index loads | 1 |
| Readiness responses recorded | 34 |
| Final health check | `2026-12-19T13:24:25.921256+00:00` |

The final saved health response was:

```json
{"status":"ok","ready":true,"encoder_ready":true,"encoder_error":false}
```

The benchmark then began at **18:54:27 IST** (`2026-12-19T13:24:27+00:00`) and performed its own normal readiness check. The startup wait is outside the request percentiles. This observed warm-up was longer than earlier runs and is reported as measured, without a root-cause claim. No disk-cold test or cache flush was performed.

## Single authorised 60-question run

```powershell
python -m bench.run --output data/raw/timeout-fix-19dec/benchmark.json
```

The scorer ran only after all questions finished. No repeated benchmark was used to select a better number. All 60 measured requests, including the first one, remain in the distribution. The scorer uses the rounded median and its existing sorted-sample p95 definition.

| Request metric | Result |
| --- | --- |
| Count | 60 |
| p50 | **312ms** |
| p95 | **577ms** |
| First request after encoder-ready | **1,238ms** |
| Maximum | **1,238ms** |
| Timeout | 0 |
| Queue full | 0 |
| HTTP 429 | 0 |
| Transport errors | 0 |
| Infrastructure exclusions | 0 |

All 60 answer texts, citation arrays and statuses match `benchmark-early-count.json`, the original successful baseline. This is an observed matching run, not proof that the earlier stalls cannot recur or that the fix improved execution speed.

| Automatic check | Baseline | This run |
| --- | --- | --- |
| Expected status on answerable cases | 20/44 | 20/44 |
| Citation expectation | 4/12 | 4/12 |
| Stated value | 9/11 | 9/11 |
| Refusal/escalation expectation | 10/16 | 10/16 |
| Cross-language numeric consistency | 9/11 | 9/11 |
| Internally checked / struck composed claims | 79 / 0 | 79 / 0 |

## Previously failed Hinglish FD question

Request 52, `hin-fd-24m-1d`: **423ms**, `status: answered`, `route: published_information`, `verified: true`.

> 24 Months 1 Day to 30 Months bracket mein annual FD rate regular customers ke liye 7.60% aur eligible senior citizens ke liye 8.10% hai. Yeh rates Rs 3 crore se kam deposit ke liye 2026-12-16 se effective hain.

Both citations point to the cached official FD page, effective **16 December 2026**, with separate regular/senior table sections:

`https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`

## Still unresolved

The earlier single request had `encoder_ready: true` and still took **7.663s**. This fix corrects failure reporting; it does not explain that execution stall, the previous long-tail requests, or variability in startup warming. They were not investigated further tonight. The prior failed-run report remains explicitly withheld from presentation. This new run does not retroactively turn that failure into startup latency or validate general subsecond performance.

The concurrency harness was not run or changed. No AU request, live refresh call, discovery, extraction or embedding build occurred. The human-scoring packet was not edited or staged. Raw readiness evidence, run JSON, scores and server logs remain local under `data/raw/timeout-fix-19dec/`.
