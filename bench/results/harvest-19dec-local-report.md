# Local cached-corpus run — 19 December 2026

The site-wide refusal measurement was followed by local processing only. No further AU requests, browser retries or full harvest. The stale two-page chrome filter remains backed up and inactive. API scheduled refresh is disabled; model access is offline.

## Test gate and merged fix

`243 passed, 60 subtests passed in 15.15s`; merged and pushed `6542b22`.

## Cached HTML re-extraction

```json
{
  "chrome": {
    "trained": false,
    "pages": 4,
    "reason": "fewer than 25 cached pages; a filter trained on this few deletes real content as boilerplate",
    "existing_filter_left_in_place": false
  },
  "extract": {
    "extracted": 3,
    "empty": 1,
    "failed": 0,
    "chunks": 80,
    "attempted": 4,
    "failures": [],
    "by_section": {
      "interest-rates": {
        "pages_with_content": 1,
        "chunks": 45
      },
      "tnc": {
        "pages_with_content": 1,
        "chunks": 34
      },
      "(root)": {
        "pages_with_content": 1,
        "chunks": 1
      },
      "support": {
        "pages_with_nothing": 1
      }
    }
  },
  "corpus": {
    "fetched": {
      "link/pdf": 732,
      "sitemap/html": 4
    },
    "documents": 2106,
    "still_unfetched": 1328,
    "chunks": 66886,
    "awaiting_embedding": 39
  }
}
```

FD page: `Check Current FD Interest Rates 2026`; 45 chunks; effective 2026-12-16. The latest failed refresh record was retained.

Documents whose `http_status` is 403: **41**.

## Incremental embeddings

The first minute emitted the work-count line but no completed batches. Startup/model loading dominated; no steady-state encoding rate is inferred.

```text
Encoding 39 changed/new chunks; reusing 66847 vectors
Embedded 32/39 passages (110.1s)
Embedded 39/39 passages (111.5s)
```

Final stats:

```json
{
  "model": "BAAI/bge-small-en-v1.5",
  "device": "cpu",
  "normalized": true,
  "chunk_count": 66886,
  "embedding_dimension": 384,
  "build_seconds": 126.28260310000041,
  "fingerprint": "eaef87fa2e5ed420cdf69fee79c2ecfa9420b34db50c8ddec0603430bca64865",
  "built_at": "2026-12-19T09:38:22+00:00",
  "query_prefix": "Represent this sentence for searching relevant passages: ",
  "embedded_chunks": 66886,
  "embedding_bytes": 102736896,
  "keyword_bytes": 6259657,
  "index_payload_bytes": 108996553,
  "ledger_bytes": 3576578048,
  "ledger_sidecar_bytes": 280000,
  "on_disk_bytes": 3583118095
}
```

## Benchmark

Pending the refreshed local serving snapshot and fresh 60-question API run. No benchmark result is claimed yet.
