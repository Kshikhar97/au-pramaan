# Phase 1 live API report

All six exact brief prompts were run through POST /v1/ask. They returned clarifications, so the six do not provide a substantive verifier pass-rate benchmark.

Counts: 0 blocked, 0 first-attempt verified, 0 after retry, 6 clarifications.

## 1. Which savings account is suitable for me?

Status: clarify; verification attempts: 0; HTTP latency: 331.6 ms.

What savings-account features and balance requirements matter most to you?

Citations:
- None (no factual source claim in clarification/refusal).

## 2. What documents are required to open an account?

Status: clarify; verification attempts: 0; HTTP latency: 252.9 ms.

Which type of account would you like to open?

Citations:
- None (no factual source claim in clarification/refusal).

## 3. Compare two relevant AU Bank products.

Status: clarify; verification attempts: 0; HTTP latency: 325.6 ms.

Which two AU Bank products would you like to compare?

Citations:
- None (no factual source claim in clarification/refusal).

## 4. Where can I find the latest schedule of charges?

Status: clarify; verification attempts: 0; HTTP latency: 1444.2 ms.

Which product or account do you need the schedule of charges for?

Citations:
- None (no factual source claim in clarification/refusal).

## 5. I am unable to complete a process. What should I do next?

Status: clarify; verification attempts: 0; HTTP latency: 287.2 ms.

Which banking process are you trying to complete, and what error do you see?

Citations:
- None (no factual source claim in clarification/refusal).

## 6. Explain this banking term in simple language.

Status: clarify; verification attempts: 0; HTTP latency: 275.7 ms.

Which banking term would you like explained?

Citations:
- None (no factual source claim in clarification/refusal).

## 7. what does it cost to replace my debit card

Status: clarify; verification attempts: 0; HTTP latency: 945.1 ms.

Which card variant and account do you hold?

Citations:
- None (no factual source claim in clarification/refusal).

## 8. What documents are required to open a savings account?

Status: refused; verification attempts: 0; HTTP latency: 272.6 ms.

I cannot confirm an answer from the published evidence.

Citations:
- None (no factual source claim in clarification/refusal).

## 9. Explain minimum average balance in simple language.

Status: answered; verification attempts: 1; HTTP latency: 796.6 ms.

Row: PARAMETERS Minimum Average Monthly Balance (AMB)
REQUIREMENTS INR 10,000 (INR 5000 at Cat C, D & E branches)

Row: Minimum Average Monthly Balance (AMB) requirement
NIL

PARAMETER
Row: Minimum Average Monthly Balance (AMB)
INR 10,000 (INR 5000 at Cat C,D & E branches) - waived for first year

Citations:
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/current-account/old/VIKRAY_old.pdf â€” section: unknown; effective: unknown; last checked: 2026-12-13T14:28:41+00:00; chunk: 64015
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/savings-account/old/abhi-savings-account.pdf â€” section: unknown; effective: unknown; last checked: 2026-12-13T14:33:53+00:00; chunk: 67637
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/current-account/old/SOC-AU-Samriddhi-Current-Account.pdf â€” section: PARAMETER; effective: unknown; last checked: 2026-12-13T14:28:32+00:00; chunk: 63697

## 10. What replacement fees do the published debit card documents state?

Status: answered; verification attempts: 1; HTTP latency: 1003.6 ms.

The most recent dated source states: Debit Cards
Row: Other Charges
Card replacement fee - â‚¹ 300 (â‚¹ 0 for ivy account, â‚¹ 300 for Shakti account) Cross Currency Mark-up Charges ivy - 0% Eternity - 0.90% Royale - 2.50% (1.50% for Royale Chartered Accountant, Royale Company Secretary) Other card variants - 3.50% GST applicable at 18% on all charges

Other live AU documents state a different figure:

NRI Current Account, you receive fees on payment and of cost, with only delivery fees (effective 2024-06-01): TERMS AND CONDITIONS Fees mentioned are exclusive of GST. The applicable taxes / cess are subject to change from time to time ^Branch Cash Deposit / withdrawal not considered As per RBI guidelines, Business / Commercial transactions are not permitted in the Savings Account The above fees are subject to revision with a prior intimation of 30 days to all account holders. Closure of account due to revision of fees will not be subject to account closure fees Penal fees and non-maintenance fees are not applicable once the account becomes inoperative / dormant Urban and Core are branch categories basis location mapping as defined by the Bank Other Free Services: Standing Instruction Maintenance, ECS Instruction Maintenance, Card Hot listing, Replacement of Damaged Cards, Duplicate Statements, Balance Enquiry, E-mail Alerts, Banker's verification (Address / Signature / Photo), Nomination Facility, Utility Bill payment through Net Banking / Mobile Banking, Passbook Issuance, DD Revalidation, Charge Slip Retrieval, Pin Generation Abbreviations / short-forms used: 'INR' - Indian Rupee, 'p.m.' - per month, '<' - less than, '>' - greater than, 'min' - minimum, 'max' - maximum, 'ATM' - Automatic Teller Machine, 'RTGS' - Real Time Gross Settlement, 'NEFT' - National Electronic Fund Transfer, 'DD' - Demand Draft, 'ECS' - Electronic Clearing System, 'SMS' - Short Message Service, 'Fin' - Financial, 'TRV' Total Relationship Value Accounts not having a 'customer induced transaction' (ATM withdrawal, cheque deposit, online transactions, etc.) for a continued period of 2 years shall be treated as Dormant / Inoperative Account. The service charges levied by the bank or interest credited by the bank shall not be considered as a 'customer-induced transaction' The terms and conditions, as defined by AU Small Finance Bank, apply. Please refer www.aubank.in for further details Doorstep Banking service is available at selective location with sole discretion of AU Small Finance Bank This Service Fees document is effective 1st June 2024 and is applicable until further modified
Row: ELIGIBILITY CRITERIA Your NRI Current Account comes with amazing offers on maintaining required balances. PARAMETERS PARTICULARS Minimum Average Monthly Balance INR 5,000 (AMB) Fees for Non-Maintenance of IF AMB maintained is below INR Balance per month 2,500 then 5% of shortfall - Max : INR 200 IF AMB maintained is between INR 2500 to 5000 then 5% of shortfall amount - Max - INR 100
DEBIT CARD An exclusive Debit Card, especially for you! Let's understand all you need to know about the fees on your Card, including the fees applicable on ATM transactions in and outside India. NRE NRO PARAMETERS CURRENT ACCOUNT CURRENT ACCOUNT Card Visa Platinum RuPay Platinum Transactions at non- Post 15 free transactions, Post 15 free transactions, AU SFB ATM within INR 21 for financial INR 21 for financial India transactions and transactions and INR 10 for non-financial INR 10 for non-financial transactions transactions Annual Fees INR 150 INR 150 Transactions at other INR 100 / instance for NA bank ATMs outside India financial transactions, INR 25 / instance for non-financial transaction ATM declines due to INR 25 / instance for INR 25 / instance for insufficient funds non- AU SFB ATMs non- AU SFB ATMs (Within / Outside India) Replacement of lost / INR 150 / instance INR 150 / instance stolen card Cross Currency Mark-up 3.50% NA (When you use your Debit Card for international transactions, a certain mark-up fee is levied on the amount)

https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf (effective unknown): AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
Row: AU Eternity Debit Card
Annual Fee/Renewal Fee: No Fee. (Only issued to program customers) *
Replacement Charges: Replacement/Reissuance Charges for Debit Cards - Rs. 200 + Applicable taxes

https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf (effective unknown): Erstwhile Fincare
Row: RuPay Gold
Rs. 349 + Applicable taxes
Replacement/Reissuance Charges for Debit Cards - Rs. 200 + Applicable taxes^

Citations:
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf â€” section: AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges; effective: unknown; last checked: 2026-12-13T14:31:11+00:00; chunk: 64232
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf â€” section: AU ivy Debit Card > Annual Fee/Renewal Fee / Replacement Charges; effective: unknown; last checked: 2026-12-13T14:31:11+00:00; chunk: 64231
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/au-casa-service-fee.pdf â€” section: AU Gold Debit Card / AU Gold Business Debit Card / AU RuPay Classic Debit Card^ > Existing Charges / Revised Charges; effective: 2026-04-05; last checked: 2026-12-13T14:27:12+00:00; chunk: 59963
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/current-account/AU-Lite-Current-Account.pdf â€” section: unknown; effective: unknown; last checked: 2026-12-13T14:27:42+00:00; chunk: 63102
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/current-account/old/current-account-samriddhi-service-fee-reckoner_31_march.pdf â€” section: unknown; effective: unknown; last checked: 2026-12-13T14:29:37+00:00; chunk: 64127
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/nri-accounts/AU-Lite-nri-Account.pdf â€” section: unknown; effective: unknown; last checked: 2026-12-13T14:32:03+00:00; chunk: 65404
- https://www.au.bank.in/notice-board-language/rates-at-a-quick-glance/English.pdf â€” section: Debit Cards; effective: 2026-10-01; last checked: 2026-12-13T14:26:57+00:00; chunk: 82827
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/current-account/old/soc_nri-current-account.pdf â€” section: TERMS AND CONDITIONS Fees mentioned are exclusive of GST. The applicable taxes / cess are subject to change from time to time ^Branch Cash Deposit / withdrawal not considered As per RBI guidelines, Business / Commercial transactions are not permitted in the Savings Account The above fees are subject to revision with a prior intimation of 30 days to all account holders. Closure of account due to revision of fees will not be subject to account closure fees Penal fees and non-maintenance fees are not applicable once the account becomes inoperative / dormant Urban and Core are branch categories basis location mapping as defined by the Bank Other Free Services: Standing Instruction Maintenance, ECS Instruction Maintenance, Card Hot listing, Replacement of Damaged Cards, Duplicate Statements, Balance Enquiry, E-mail Alerts, Banker's verification (Address / Signature / Photo), Nomination Facility, Utility Bill payment through Net Banking / Mobile Banking, Passbook Issuance, DD Revalidation, Charge Slip Retrieval, Pin Generation Abbreviations / short-forms used: 'INR' - Indian Rupee, 'p.m.' - per month, '<' - less than, '>' - greater than, 'min' - minimum, 'max' - maximum, 'ATM' - Automatic Teller Machine, 'RTGS' - Real Time Gross Settlement, 'NEFT' - National Electronic Fund Transfer, 'DD' - Demand Draft, 'ECS' - Electronic Clearing System, 'SMS' - Short Message Service, 'Fin' - Financial, 'TRV' Total Relationship Value Accounts not having a 'customer induced transaction' (ATM withdrawal, cheque deposit, online transactions, etc.) for a continued period of 2 years shall be treated as Dormant / Inoperative Account. The service charges levied by the bank or interest credited by the bank shall not be considered as a 'customer-induced transaction' The terms and conditions, as defined by AU Small Finance Bank, apply. Please refer www.aubank.in for further details Doorstep Banking service is available at selective location with sole discretion of AU Small Finance Bank This Service Fees document is effective 1st June 2024 and is applicable until further modified; effective: 2024-06-01; last checked: 2026-12-13T14:31:03+00:00; chunk: 64186
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf â€” section: AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges; effective: unknown; last checked: 2026-12-13T14:31:11+00:00; chunk: 64232
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf â€” section: Erstwhile Fincare; effective: unknown; last checked: 2026-12-13T14:31:11+00:00; chunk: 64244

## Measured limitations

- The six literal brief prompts are underspecified and all produced clarification questions. Zero verifier blocks is not six verified factual answers.
- The concrete savings-account document query was refused before verification at score about 0.0306. RRF variant count makes the fixed threshold a false-refusal risk.
- The minimum-average-balance explanation returned published balance figures, not a useful definition. Verification checks grounding, not answer relevance.
- Facts backfill recognizes explicit debit/credit replacement labels. Other fact subjects participate when present in facts; no claim of exhaustive automatic fact extraction is made.

## Final regression checks

All seven retrieval gates passed. p50 571.63 ms; p95 830.08 ms. In-domain best score 0.115908; out-of-corpus best score 0.025397. All 31 focused fixture/API tests passed.

The earlier fee probe falsely rejected three exact quotes with unknown sections. The fix retains NULL section attribution and accepts only an exact source-bound quote; wrong-product assertions remain rejected. The final comparative fee probe passed on its first attempt.
