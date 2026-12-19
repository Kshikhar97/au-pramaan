# Operations authentication and per-client limiter — 19 December 2026

## Changes and scope

- Merged widget filename fallback `71b8c2a` (merge `a51dc38`) and explicit state labels `424b449` (merge `0f9aad2`). The later human-evaluation commits already present on main were preserved.
- `pramaan/access.py`: environment-only operations bearer token, constant-time comparison, uniform 401, no fallback credential; bounded in-memory client token bucket.
- `pramaan/api.py`: protect `/admin`, `/web/admin.html`, `/v1/crawl/status`, `/v1/conflicts`, `/v1/refresh`; prevent Windows static filename aliases bypassing the protected document. Leave ask and readiness public. Add protected `/v1/operations/health` for corpus counts, queue/request counts, startup/warm timings and uptime. Public health contains only `status`, `ready`, `encoder_ready`, and a boolean `encoder_error`.
- Manual refresh requires authentication AND `PRAMAAN_MANUAL_REFRESH_ENABLED=1`; unset and all other values disable it. The scheduler switch is separate.
- `web/admin-login.html`, `web/admin.js`, `web/admin.html`: public inert token-entry shell at `/admin/login`, authenticated page load and authenticated operations requests. Token is held only in a page-session JavaScript variable, cleared from the password field on submission and cleared on reload/sign-out. No storage, cookie or URL token. Disabled refresh is shown explicitly.
- `.env.example` and README document the prototype boundary, switches, limiter, trusted-address limitations and PowerShell setup. No production SSO, comprehensive production rate limiting, or coherent-generation rollback is claimed.
- No runtime dependency added. No answer composition, guard, verifier, refusal threshold, retrieval, extraction, embeddings or benchmark expectations changed. The customer widget received only the upstream display commits.

## Gate and browser checks

Initial widget gate: 289 passed / 62 subtests. Second widget gate: 297 passed / 72 subtests. Final gate: 348 passed / 76 subtests. This includes later upstream human-evaluation tests that landed while work was paused, plus the new access-control tests.

Tests cover each protected route with absent, wrong and unset tokens; empty token and wrong scheme; constant-time comparison; query/cookie rejection; static filename aliases; public readiness/ask; default-off and explicit-off refresh; auth still required when enabled; enabled refresh dispatch to a stub only; configurable limits; exhaustion, Retry-After and refill; independent clients and bounded key cleanup; forwarded-header spoofing; invalid configuration; and OpenAPI bearer documentation.

A fresh browser context (no stale widget cache) loaded real authenticated admin data, showed the disabled refresh button, confirmed no token in DOM/storage/cookies/URL, and required re-entry after reload. The public mobile widget showed the conflict label without authentication. No JavaScript errors. External browser requests were blocked. Screenshots and raw checks remain local in `data/raw/auth-19dec/`.

## Full 60-question benchmark versus the prior run

Input baseline: `data/raw/harvest-19dec/benchmark-early-count.json`.
New run: `data/raw/auth-19dec/benchmark-auth.json`.
All 60 answer texts, citation arrays, statuses and verifier counts match exactly. Zero transport errors, zero rate-limit responses. The full run wrote 60 new ledger runs, as intended by the benchmark.

| Metric | Prior | After |
| --- | --- | --- |
| Expected status on answerable cases (scorer's answer_correctness) | 20/44 | 20/44 |
| Citation expectation | 4/12 | 4/12 |
| Citations carry source URL | 24/24 | 24/24 |
| Stated value | 9/11 | 9/11 |
| Internally checked / struck composed claims | 79 / 0 | 79 / 0 |
| Refusal/escalation expectation | 10/16 | 10/16 |
| Forbidden content absent | 5/5 | 5/5 |
| Cross-language numeric consistency | 9/11 | 9/11 |
| Exact expected status, all questions | 30/60 | 30/60 |
| Transport errors / HTTP 429 | 0 / 0 | 0 / 0 |
| Warm sequential p50 | 322ms | 368ms |
| Warm sequential p95 | 585ms | 823ms |

Quality outcomes match, latency does not. The new benchmark's first requests overlapped the browser check; no equal-performance claim is made. These are observed client timings, not an estimate of limiter overhead. The corrected upstream scorer labels source-URL presence separately from retrieval relevance; both runs were compared using the same scorer. Completeness/relevance/human evaluation were not newly graded by this work. The existing human-scored packet was not altered or staged.

## Actual 5/10/20/40 burst checks

Default bucket: 240 request burst, refill 2 requests/second. The benchmark plus all bursts total 135 requests, below capacity even with no refill. Addresses are socket clients; launch with `--no-proxy-headers`. Proxies/NAT can share a bucket; multiple processes would have independent buckets.

Ran `bench.concurrency_curve.measure()` at each original size and with its original question, recording unchanged HTTP responses around the harness. Its assertion fails at every size because `cannot_confirm` is outside its allowed success statuses. That is an answer-coverage/harness mismatch, not a successful answer-capacity result; no answer rule or benchmark expectation was patched to hide it. The instrumentation caught the assertion to measure all four sizes and did not alter requests or responses.

| Concurrent | HTTP 200 | cannot_confirm | queue_full | HTTP 429 | All-request p50 / p95 |
| --- | --- | --- | --- | --- | --- |
| 5 | 5 | 5 | 0 | 0 | 12064 / 13191 ms |
| 10 | 10 | 10 | 0 | 0 | 3951 / 6264 ms |
| 20 | 20 | 10 | 10 | 0 | 537 / 4843 ms |
| 40 | 40 | 10 | 30 | 0 | 386 / 4907 ms |

All 75 burst requests reached the API without limiter rejection; existing queue capacity rejected 10/20 and 30/40 at the application layer (HTTP 200 with `queue_full`). The latencies include queueing and local machine load; they are not a sustained-throughput claim. The original concurrency harness is **not passing**, and no verified minimum-balance answer is claimed.

## PowerShell configuration

Set these in the shell that launches the API, then restart it; another shell's environment cannot reconfigure an already running process:

```powershell
$secureAdminToken = Read-Host 'Operations token' -AsSecureString
$env:PRAMAAN_ADMIN_TOKEN = [System.Net.NetworkCredential]::new('', $secureAdminToken).Password
Remove-Variable secureAdminToken
$env:PRAMAAN_MANUAL_REFRESH_ENABLED = '0'
$env:PRAMAAN_SCHEDULE_REFRESH = '0'
$env:PRAMAAN_ASK_BURST = '240'
$env:PRAMAAN_ASK_RATE_PER_SECOND = '2'
python -m uvicorn pramaan.api:app --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers
```

Manual refresh would require setting `PRAMAAN_MANUAL_REFRESH_ENABLED='1'` before launch, **only after explicit permission to contact AU**. Keep it 0 for the demo. The local browser test used an ephemeral environment token, never written to a tracked file or printed.

## Network and refresh assurance

**No request to the live `/v1/refresh` route was made.** Route authorization/flag tests used a fake refresh service in TestClient; only the stub was dispatched. No AU request, discovery, fetch, extraction or embedding build ran. The live server was launched with manual and scheduled refresh disabled and local model loading offline.

Unrelated modified scoring packet, local databases, raw JSON, screenshots, `ledger_docs.csv` and scratch output are excluded from this commit.
