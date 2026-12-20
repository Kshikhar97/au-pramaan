# Independent ledger verification — 20 December 2026

**The catalogue fix is incomplete: `bench/rating_site.py` still drops `product_url`. The dated-document and Devanagari deck figures are also wrong.** No deck or implementation changes were made.

Reviewed main at `3df873f`, including `29ce7c3` and `71970e7`. Ran the actual `bench.reconcile` module with its connection replaced by a read-only connection to `data/ledger.db`. Independently enumerated document-ID sets, scanned chunk text using Unicode code-point comparisons, and read date-note records. No author-written tests were used as evidence.

## Reconciliation

**736 fetched − 567 indexed = 169 fetched documents without chunks.** Every indexed document is in the fetched set; there are no orphan document IDs. The no-chunk sets are disjoint and exhaustive:

| No-chunk bucket | Documents |
| --- | ---: |
| PDF, confidence 0 | 167 |
| PDF, confidence 0.5 | 1 |
| HTML, confidence 1.0 | 1 |
| **Total** | **169** |

All **226** zero-confidence PDFs have HTTP 200. **59 have chunks**, leaving 167 without chunks. Thus the apparent discrepancy is **226 − 59 + 2 = 169**, not unfetched PDFs inflating this ledger's scanned count. The new HTTP-status filter is correctly scoped but does not change today's number.

Status sets also partition discovery: **736 successful + 1,328 unattempted/status NULL + 41 HTTP 403 + 1 HTTP 404 = 2,106**. Reconciliation's date and Devanagari counts match the independent scan. Each dated document has exactly one extraction-note row; confidence groups do not double-count.

Two code caveats: `indexed` is globally counted, so its subtraction is valid because the subset check passes here. Also, a NULL-confidence no-chunk group would be mislabeled “confidence above 0” and could collide with the positive group's dictionary key; no such NULL group exists in this ledger.

## Deck figures

| Claim | Verdict / ledger value |
| --- | --- |
| 2,106 discovered | **Confirmed.** |
| 732 link-found PDFs | **Confirmed only for successfully fetched PDFs.** There are **733 discovered link-found PDFs**; one returned 404. Say “732 fetched PDFs, all link-found.” |
| 66,886 passages | **Confirmed:** 66,886 chunk rows; all embedded. |
| 109 dated documents | **Wrong: 110.** |
| 29 printed, 73 inferred | **Wrong/incomplete split.** Confidence **0.95: 30; 0.8: 1; 0.6: 6; 0.45: 73**. The 73 filename-inferred dates are confirmed. There are **30 high-confidence printed dates**, plus **7 lower-confidence text-derived dates**; counting all text-derived dates gives **37**, not 29. These are stored extraction judgements, not independent validation of the dates. |
| 54 Devanagari documents | **Wrong for the stated metric: 178 distinct documents contain U+0900–U+097F text**, all fetched PDFs. This does not mean 178 predominantly Hindi documents; the ledger does not store a primary-language classification. |
| 31% of the corpus is scanned images | **Not established from the ledger.** What is confirmed is **226/732 = 30.9% of fetched PDFs have extraction confidence 0**; equivalently 226/736 = 30.7% of all fetched documents. Extraction notes label **165** as likely scanned multi-page PDFs under 200 extracted characters and **61** as having no extractable text. That does not prove every file is a scanned image. Against all 2,106 discovered documents the same numerator is 10.7%, so the denominator must be stated. |

## Citation renderers and admin

- Generated real savings-catalogue output directly through `profile.answer()` against the read-only ledger: **11 citations, each with `product_url`**. The current widget rendered all **11 product-page links**. A packet built in memory surfaced all **11 URLs** and distinguished the discovery page from the offered product page. The existing edited packet also contains the new product-page annotations; it was not overwritten or rescored.
- **Remaining renderer: `bench/rating_site.py:payload` (line 203 onward).** It retains only citation title, section and quote, dropping both `url` and `product_url`. Its actual generated HTML displayed 11 source blocks with **zero product links**. The independent-rater page therefore still hides the destination offered by the catalogue answer. The catalogue fix is not complete.
- **Admin confirmed loading with the narrowed query:** authenticated `/v1/crawl/status` returned 200 and `scanned_documents: 226`; the admin rendered **226**, all **43 failure/exclusion rows**, and no JavaScript errors. Verification used the current API handlers and a fresh browser against the real read-only ledger in-process; the answer engine was unused and background refresh was disabled/stubbed. This was not a restart or claim about the already-running server's imported code.

All browser external requests were blocked. No AU requests, refreshes, extraction, embedding builds, deck edits or scoring edits occurred. Supporting independent counts and renderer checks remain local under `data/raw/ledger-review-20dec/`.
