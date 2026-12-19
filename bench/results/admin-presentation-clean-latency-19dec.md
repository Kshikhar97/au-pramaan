# Admin presentation and one clean latency run — 19 December 2026

> **WITHHELD FROM PRESENTATION — diagnosis pending.** The measurement below is an archived observation, not an approved deck metric. The changed Hinglish answer is under investigation. Do not copy these latency figures into submission material or substitute a more flattering rerun.

## Delivery and gate

- Merged `f695525` by fast-forward, retaining the corrected discovery-only ingest description, full runbook, `--no-proxy-headers` and shared-token limitations.
- Admin display changes and screenshot: `2b4d117` (pushed).
- Merge gate: **359 passed, 76 subtests passed**.
- Final display gate: **364 passed, 76 subtests passed in 30.43s**.
- No answer-path, concurrency-harness, extraction, ledger-data or embedding changes.

## Admin display

Long sections are displayed as 160-character previews with an explicit “truncated — expand full section” marker. Native details/summary exposes the entire stored value, and open sections retain their expansion across polling. The real problematic section contains 2,084 characters; the browser check expanded it successfully.

Known subject keys receive readable labels, retaining the raw key on hover. Dates are formatted in English/India; timestamps use IST and the exact original value remains on hover. Missing dates remain unknown. Scheduled refresh explicitly says **“Scheduled refresh paused”**; the disabled button reads **“Manual refresh disabled”**, with an explanation that it is intentionally off by configuration.

Live browser checks found no JavaScript errors, preserved all **43 failure/exclusion rows**, and confirmed that operations API payloads before and after viewing/expanding were identical. No live refresh request or AU request was made. External browser requests were blocked, so screenshot fonts use the local fallback. The screenshot shows the first 1,500px; further failure rows continue below it.

![Tidied live admin page](admin-tidied-19dec.png)

## Measurement conditions

**“No browser, editor open and idle, no concurrent workload.”**

The operator confirmed browsers closed. VS Code remained open with the human-scoring packet for idle text editing, with no builds or other active work. The automated screenshot browser and fixture browsers had already closed. No tests, browser/admin checks, builds, git operations or parallel agent work were run alongside the benchmark. Only benchmark progress was polled. This is not a claim of an isolated machine or absence of normal operating-system background activity.

One sequential 60-question run against the already-running single-worker localhost API, with the resident index and encoder ready. No extra pre-run query or replacement run. Scheduled and manual refresh remained disabled. Start: **19 December 2026, 18:07:07 IST** (`2026-12-19T12:37:07+00:00`).

```powershell
python -m bench.run --output data/raw/admin-tidy-19dec/benchmark-clean.json
```

The scorer was run only after the benchmark finished. The frozen question set and scoring expectations were unchanged. The run wrote 60 ledger run records. The operator's scoring packet was neither altered nor staged.

## Results — retain the slow requests

| Metric | Observed |
| --- | --- |
| Questions | 60 |
| Client-observed p50 | **492ms** |
| Client-observed p95 | **11,703ms** |
| First measured request | **19,342ms** |
| Maximum | **31,056ms** |
| HTTP/transport errors | 0 |
| HTTP 429 | 0 |

Percentiles include all 60 requests, without trimming, using the existing scorer: median rounded to milliseconds and sorted sample index `int(60 * .95) - 1` for p95. These are end-to-end client timings, not inference-only timings or API startup times.

| Slow request | Latency |
| --- | --- |
| `rep-debit-replacement` | 19,342ms |
| `hi-fd-24m-1d` | 11,703ms |
| `hin-fd-24m-1d` | 31,056ms |
| `hi-debit-replacement` | 28,105ms |

There was **one changed outcome** against the prior baseline: `hin-fd-24m-1d` previously answered; this run returned `refused` after 31,056ms, with no citations:

> Yeh question abhi supported banking topics ya language vocabulary mein nahi hai. Kripya AU ka official support channel use karein.

This is a failed answer, despite HTTP 200 and zero transport errors. The observed response does not by itself establish the cause of the stall. No diagnosis, timeout change or fallback was added. The remaining 59 response statuses, answer texts and citation arrays match the prior baseline exactly.

| Automatic check | Prior baseline | This run |
| --- | --- | --- |
| Expected status on answerable cases | 20/44 | 19/44 |
| Citation expectation | 4/12 | 4/12 |
| Stated value | 9/11 | 8/11 |
| Cross-language numeric consistency | 9/11 | 8/11 |
| Internally checked / struck claims | 79 / 0 | 77 / 0 |
| Refusal/escalation expectation | 10/16 | 10/16 |

**Do not claim latency equivalence or a subsecond p95 from this run.** The requested stated-condition run reveals long-tail stalls and one failed answer. It has not been replaced with a more flattering rerun. The concurrency harness was not run or changed, and its previously documented assertion failure remains out of scope.

Raw run and scores remain local at `data/raw/admin-tidy-19dec/benchmark-clean.json` and `benchmark-clean.scores.json`; raw JSON and local database files are not staged.
