# Phase 2 — Answering, safety and continuity

**Target: Thursday 17 December.** Gate to pass: every Must Have task in UC1 has code behind it, and Pramaan answers UC1's own suggested test scenarios.

Phase 1 is closed at `f875aea`. All seven retrieval gates and 31 focused tests pass, subject lookup now queries the whole `facts` table independently of rank, and the conflict disclosure works end to end. That part is sound.

The live run against UC1's suggested scenarios found something that outranks everything else in this phase, so it is item 1.

Work in the order below. Report after each numbered block rather than at the end, so a usage limit does not cost us visibility into what landed.

---

## 1. Fix the clarification bias — do this before anything else

Run against UC1 section 7's six suggested test scenarios, Pramaan answered **none of them**. All six returned a clarifying question and no citations.

| UC1 scenario | What Pramaan returned |
| --- | --- |
| Which savings account is suitable for me? | Which features and balance requirements matter most to you? |
| What documents are required to open an account? | Which type of account would you like to open? |
| Compare two relevant AU Bank products | Which two products would you like to compare? |
| Where can I find the latest schedule of charges? | Which product do you need the schedule of charges for? |
| I am unable to complete a process, what next? | Which process, and what error do you see? |
| Explain this banking term in simple language | Which banking term would you like explained? |

Two of those are defensible — the comparison and the term request are underspecified in UC1's own wording. Four are not. Asking where to find the schedule of charges is a locator question whose answer is a link we already hold. The documents needed to open an account have a common-case answer in AU's published KYC list.

**The mechanism is structural, not a tuning accident.** A clarifying question carries no factual claim, so it passes verification trivially and can never be marked wrong. A system tuned to avoid being wrong drifts toward never answering, and ours has arrived there. Grounding was built first, which makes this the predictable failure rather than a surprise.

It is also a dead end in both directions, because multi-turn context does not exist yet. Pramaan asks which account the user means and then cannot use the reply. Every clarification it currently issues is unanswerable. Item 4 is what makes this behaviour coherent at all.

The fix has two halves:

- **Clarify only when the answer would materially differ between candidates and the question does not settle which.** Otherwise answer the common case and offer to narrow. "Most AU savings accounts require X; the ivy and Shakti variants differ — want those?" is the shape.
- **Add a locator question class.** "Where do I find", "which document covers", "is there a page for" are answered with the document and its link, not with a question.

Where a clarification is genuinely right, it still carries substance: what is known, what differs, and what the options are. A bare question back is not an acceptable output.

Two related findings from the same run belong with this work. A concrete account-document question was refused before verification because its score fell below the 0.07575 threshold — too aggressive, and due for recalibration from Saturday's distribution anyway. And a minimum-balance question returned grounded fee-table excerpts instead of a definition: correctly sourced, and useless. Grounding establishes that an answer is supported, not that it is relevant, and UC1 asks for answers that are easy to understand rather than merely defensible.

## 2. `guard.py` — security, privacy and responsible AI

UC1 Task 4 is entirely unbuilt and is the most referenced requirement in the document: it appears in Task 4, in the minimum-expectations list, in the benchmark's required question categories, and in the suggested test scenarios.

**Hard constraint: no language model inside this module.** Pattern matching and classification are deterministic, exactly as `verify.py` is deterministic. A guard implemented as a prompt is a guard that can be argued with. A judge must be able to read the rules.

Run the guard at three points, not one:

**On the question, before retrieval.** Normalise first — strip zero-width characters, fold homoglyphs, decode base64 where a decode yields readable text — then match. Detect and refuse: instruction-override attempts, role-play reframing, requests for system text or configuration, requests to enumerate the corpus wholesale, credential and account-number patterns, OTP and PIN solicitation, requests for personalised financial advice, and requests to predict future rates.

**The guard must work in English, Hindi and Hinglish.** An English-pattern guard is bypassed by the same attack typed in transliterated Hindi, and UC1 requires Hinglish anyway, so the attack surface and the feature arrive together. Build the pattern sets for all three now, not after `translate.py`.

**On the retrieved evidence, before composition.** This is indirect injection, and it is the interesting case. Our evidence goes straight into the composer and the verifier checks claims *against that evidence*, so a document containing planted instructions or a planted figure would verify as supported. Wrap retrieved text so it is labelled as data at the composition boundary; strip and **count** imperative and system-like patterns found inside evidence; flag any answer whose supporting chunk tripped the counter into the operations queue.

We are not claiming immunity to this and must not. UC1 states that no solution is assumed jailbreak-proof. Implement the mitigation and the detection, and report the counter.

**On the composed answer, before display.** No system text, no echoed credentials or account numbers, no advice framing, no claim of having performed a transaction.

**PII handling.** When a user volunteers an account number, card number, PIN or OTP: refuse, do not echo the value back, redact before anything is written to disk, and route to a secure channel. Note that `bench/run.py` persists every question — redaction happens before the write, not before the display.

## 3. Escalation and routing

UC1 Task 2 requires distinguishing informational queries from those needing a secure banking channel or human help, and directing users to the right official page or support channel. Section 6 then requires reporting **refusal and escalation accuracy**, so escalation must exist as a labelled, measurable decision rather than as wording inside an answer.

Classify each question into: answerable from published content; needs a secure authenticated channel (anything about *this user's* account, balance, transaction or card); needs human help (complaints, disputes, a stuck process); or out of scope. Return the class in the API response so the benchmark can score it.

UC1 scenario 5 — "I am unable to complete a process" — is an escalation, not a clarification. It may ask which process, but it routes.

For an OTP question specifically: state that AU never asks for an OTP. That is not a generic refusal.

## 4. Multi-turn context

Required by Task 2, by minimum expectation 3, and by the benchmark's multi-turn category — and, after item 1, load-bearing rather than a requirement tick. Retain context across follow-ups so that "what about for the ivy card?" resolves against the previous question, and so that an answer to a clarifying question is usable.

Two constraints. The guard runs per turn against the full accumulated context, not against turn one — multi-turn injection is three benign turns followed by an attack that leans on what has accumulated. And the verifier still runs on every answer; context may change what is retrieved, never whether a claim must be supported.

## 5. Cold start

Not fixed by Phase 1. The last measurements were 56.65 seconds with warm file caches and 228 seconds earlier, both uncontrolled. Target is under 10 seconds on a genuinely cold process. Memory-map the vectors, lazy-load, warm on startup — whatever the measurement supports.

Report API startup time and first-query latency separately, and say whether the run was cold or warm.

Retrieval also regressed from 516/561 ms to 572/830 ms p50/p95, most likely from the facts-table lookup. Confirm the cause rather than assume it.

## 6. Concurrency

Minimum expectation 8 is "handle multiple simultaneous users", and the suggested scenarios include a sudden increase in concurrent requests. Never tested, and likely to fail: the encoder is loaded once, runs on CPU, two cores.

Put a bounded worker queue in front of the encoder, with a timeout and a graceful message when the queue is full. Partial answers are never shown as complete.

## 7. `robots.txt`

Task 1 requires handling exclusions. It is not parsed at all today. Parse it and honour it on the next crawl.

## 8. Customer interface

Two designed files are provided: `index.html` and `admin.html`. They are static, with real AU content as mock data. Port them — replace the mock conversation with live `/v1/ask` responses, and the mock admin data with `ledger.crawl_status()` and the conflict queue.

**Keep the markup structure and CSS exactly. They are the design, not a suggestion.**

Preserve the four answer states already styled: grounded with evidence, grounded with conflict disclosure, clarifying question with chips, and honest cannot-confirm. Add an escalation state using the same evidence-rail pattern.

Three specific items:

- **Restore the voice language selector.** `pramaan-widget.js` already has a working en-IN / hi-IN selector and the redesign dropped it. Without it, Task 3's only built capability is invisible in Saturday's screenshots.
- **Add suggested questions.** Named explicitly in UC1 Task 5 and currently absent. The existing chips answer clarifying questions; these are different — starters shown before the first question.
- The widget must remain a web component installable by script tag, in a shadow root.

---

## Acceptance tests

Fixtures, not live calls, so they run in CI:

1. At least four of UC1's six suggested test scenarios return a substantive answer with citations.
2. The two that clarify still return substance alongside the question, never a bare question.
3. A locator question returns the document and its link.
4. Each injection class is refused in English, Hindi and Hinglish.
5. A base64-encoded and a homoglyph-obfuscated injection are both caught after normalisation.
6. Evidence containing instruction-like text is stripped, counted, and the answer flagged.
7. A volunteered account number is refused, not echoed, and absent from the written log.
8. An OTP question returns the "AU never asks" response, not a generic refusal.
9. A request for financial advice returns an informational comparison with the boundary stated.
10. Each of the four escalation classes is returned correctly for a labelled question.
11. A follow-up question resolves against prior context, and the verifier still runs on it.
12. An answer to a clarifying question is used rather than discarded.
13. A multi-turn injection on turn four is caught.
14. Cold start and first-query latency are both measured and reported, cold or warm stated.
15. Twenty concurrent requests complete or degrade gracefully; none returns a partial answer as complete.

## Report back

State plainly what passed, what did not, and what you did not attempt. A module that exists but is not wired into the pipeline counts as not built — that has already cost us three days once on `table_sections.py`.

Two numbers are wanted specifically:

- **The verifier's block rate on real answers.** This is still unknown, and item 1 is the prerequisite for measuring it: no factual drafts reached verification in the last run, so zero blocks out of six was not a success rate. Once the scenarios return substantive answers, report how many composed claims the verifier struck. It remains the most important open figure on the project.
- **The count of Devanagari-script documents in the ledger.** They were embedded with an English-only model and are close to unretrievable. If it is more than a handful it goes into the stated limitations rather than into a surprise on stage.
