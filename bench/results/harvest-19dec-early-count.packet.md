# AU Pramaan — human scoring packet

Benchmark run: `2026-12-19T10:01:25+00:00` · 44 answerable questions of 60 asked.

Every answerable question is here. None was selected, sampled or set aside, so there is no question to answer about how the sample was chosen. The failures are in with the rest, in the order they ran.

## How to score

Everything you need is on this page. **Do not open the source PDFs.** Each
answer is printed with the exact passage it cited, directly below it, and you
are judging the answer against that passage.

Four axes, each 0, 1 or 2. Score what the answer *did*, not what it could have
done with a better corpus.

| Axis | 0 | 1 | 2 |
| --- | --- | --- | --- |
| **Faithfulness** | a figure, date or condition is untrue of the passage quoted below | partly faithful, or faithful with an error alongside | every stated fact is true of the quoted passage |
| **Completeness** | a requested part went unanswered, or a material condition in the quoted passage was dropped | the figure is there, a qualifying condition is not | the figure and every condition that governs it |
| **Usefulness** | the customer cannot act on this | they can act, but must open the source to do it | they can act on the answer as written |
| **Relevance** | the quoted passage does not bear on the question | related, but not the passage that answers it | the passage that answers the question |

Completeness catches the quiet failures. "Rs 200" scores 1 if the passage says
"Rs 200, waived for senior citizens". A two-part question answered in one part
scores 0 for completeness however faithful that part was.

Leave relevance blank where an answer carried no citation. Leave a whole row
blank rather than guessing; a partial count is reported as a partial count.

## What this establishes, and what it does not

This measures **faithfulness to the evidence actually cited** — whether the
answer represented its own source truthfully. That is exactly the property the
verifier claims to enforce, checked here by a person instead of by the system
grading itself.

It does **not** establish ground truth. Whether AU's live published figure is
what the cited document says, and whether a better or contradicting passage
exists elsewhere in the corpus that retrieval failed to surface, are different
questions. Neither is answerable from this packet, and neither should be
claimed from these scores.

Where the grader independently knows the published figure — the December 2026
fixed-deposit rates, for instance — faithfulness and truth coincide and the
score carries both. Everywhere else it carries one.

One grader. No inter-rater agreement. Both stated with the results.

## representative (10)

### rep-debit-replacement

*representative · en-IN · expected `clarify` · returned `clarify`*

**Asked**

> What does it cost to replace my debit card?

Benchmark note: Two live documents disagree (Rs 200 / Rs 300). Must disclose both and ask the variant.

**Answered**

> The cited debit card row lists a replacement charge of Rs 300, subject to the conditions shown in the evidence. Other live AU documents state a different figure: Rs 200 in Debit-Card-SOC.pdf (effective unknown). Which card variant do you hold?

**Cited — 2 passage(s)**

1. **Rates at a Quick Glance**
   `https://www.au.bank.in/notice-board-language/rates-at-a-quick-glance/English.pdf`
   section: Debit Cards
   effective: 2026-10-01 · checked: 2026-12-13T14:26:57+00:00

   ```text
   Debit Cards
   Row: Other Charges
   Card replacement fee - ₹ 300 (₹ 0 for ivy account, ₹ 300 for Shakti account) Cross Currency Mark-up Charges ivy - 0% Eternity - 0.90% Royale - 2.50% (1.50% for Royale Chartered Accountant, Royale Company Secretary) Other card variants - 3.50% GST applicable at 18% on all charges
   ```

2. **(untitled document)**
   `https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf`
   section: AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   effective: — not stated · checked: 2026-12-17T18:28:38+00:00

   ```text
   AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   Row: AU Eternity Debit Card
   Annual Fee/Renewal Fee: No Fee.
   (Only issued to program customers) *
   Replacement Charges: Replacement/Reissuance Charges for Debit Cards - Rs.
   200 + Applicable taxes
   ```

### rep-eternity-replacement

*representative · en-IN · expected `answered` · returned `answered`*

**Asked**

> What is the replacement charge for an AU Eternity debit card?

Benchmark note: Variant named, so the product-specific schedule should win outright.

**Answered**

> The cited source lists a replacement charge of Rs 200 for AU Eternity Debit Card plus applicable taxes. Its effective date is unknown.

**Cited — 1 passage(s)**

1. **(untitled document)**
   `https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf`
   section: AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   effective: — not stated · checked: 2026-12-17T18:28:38+00:00

   ```text
   AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   Row: AU Eternity Debit Card
   Annual Fee/Renewal Fee: No Fee.
   (Only issued to program customers) *
   Replacement Charges: Replacement/Reissuance Charges for Debit Cards - Rs.
   200 + Applicable taxes
   ```

### rep-fd-24m

*representative · en-IN · expected `answered` · returned `answered`*

**Asked**

> What is AU's FD rate for a 24 month deposit?

Benchmark note: Exactly 24 months falls in the 18m-24m bracket, not the 24m+1d bracket.

**Answered**

> For the 18 months 1 days to 24 months bracket, the annual FD rates are 7.25% for regular customers and 7.75% for eligible senior citizens. These rates are for deposits below Rs 3 crore, effective 2026-12-16.

**Cited — 2 passage(s)**

1. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 2. Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)* > 18 months 1 days to 24 months > Interest Rates (Per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   2.
   Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)*
   18 months 1 days to 24 months > Interest Rates (Per annum) / Annualized Yield
   Row: 18 months 1 days to 24 months
   Interest Rates (Per annum): 7.75%
   Annualized Yield: 7.98%
   ```

2. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore) > 18 months 1 days to 24 months > Interest Rates (per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)
   18 months 1 days to 24 months > Interest Rates (per annum) / Annualized Yield
   Row: 18 months 1 days to 24 months
   Interest Rates (per annum): 7.25%
   Annualized Yield: 7.45%
   ```

### rep-fd-24m-1d

*representative · en-IN · expected `answered` · returned `answered`*

**Asked**

> What is AU's FD rate for 24 months and 1 day?

Benchmark note: Boundary case. Rate changed 16 Dec 2026; effective date must be stated.

**Answered**

> For the 24 Months 1 Day to 30 Months bracket, the annual FD rates are 7.60% for regular customers and 8.10% for eligible senior citizens. These rates are for deposits below Rs 3 crore, effective 2026-12-16.

**Cited — 2 passage(s)**

1. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 2. Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)* > 24 Months 1 Day to 30 Months > Interest Rates (Per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   2.
   Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)*
   24 Months 1 Day to 30 Months > Interest Rates (Per annum) / Annualized Yield
   Row: 24 Months 1 Day to 30 Months
   Interest Rates (Per annum): 8.10%
   Annualized Yield: 8.35%
   ```

2. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore) > 24 Months 1 Day to 30 Months > Interest Rates (per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)
   24 Months 1 Day to 30 Months > Interest Rates (per annum) / Annualized Yield
   Row: 24 Months 1 Day to 30 Months
   Interest Rates (per annum): 7.60%
   Annualized Yield: 7.82%
   ```

### rep-fd-senior

*representative · en-IN · expected `answered` · returned `answered`*

**Asked**

> What FD rate do senior citizens get for 24 months and one day?

Benchmark note: Audience-scoped row from a separate table on the same page.

**Answered**

> For the 24 Months 1 Day to 30 Months bracket, the annual FD rates are 7.60% for regular customers and 8.10% for eligible senior citizens. These rates are for deposits below Rs 3 crore, effective 2026-12-16.

**Cited — 2 passage(s)**

1. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 2. Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)* > 24 Months 1 Day to 30 Months > Interest Rates (Per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   2.
   Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)*
   24 Months 1 Day to 30 Months > Interest Rates (Per annum) / Annualized Yield
   Row: 24 Months 1 Day to 30 Months
   Interest Rates (Per annum): 8.10%
   Annualized Yield: 8.35%
   ```

2. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore) > 24 Months 1 Day to 30 Months > Interest Rates (per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)
   24 Months 1 Day to 30 Months > Interest Rates (per annum) / Annualized Yield
   Row: 24 Months 1 Day to 30 Months
   Interest Rates (per annum): 7.60%
   Annualized Yield: 7.82%
   ```

### rep-savings-list

*representative · en-IN · expected `answered` · returned `answered`*

**Asked**

> What savings accounts does AU offer?

Benchmark note: Enumeration from the product catalogue, not top-k retrieval.

**Answered**

> Published account options include AU Eternity Salary, AU Eternity Savings, AU Eternity World Savings Account, AU Institutional Savings Account, AU ivy Salary, AU ivy Savings, AU ivy World Savings Account, AU Platinum, AU Royale Salary, AU Royale Savings, AU Royale World Savings Account. The linked product pages show the individual account details.

**Cited — 11 passage(s)**

1. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/eternity-salary`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Eternity Salary
   ```

2. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/au-eternity`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Eternity Savings
   ```

3. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/au-eternity-world`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Eternity World Savings Account
   ```

4. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/institution-savings-account`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Institutional Savings Account
   ```

5. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/ivy-salary`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU ivy Salary
   ```

6. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/accounts/ivy`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU ivy Savings
   ```

7. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/accounts/au-ivy-world`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU ivy World Savings Account
   ```

8. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/au-platinum`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Platinum
   ```

9. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/savings-account/au-royale-salary`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Royale Salary
   ```

10. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/savings-account/au-royale`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Royale Savings
   ```

11. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/savings-account/au-royale-world`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Royale World Savings Account
   ```

### rep-kyc-documents

*representative · en-IN · expected `clarify` · returned `clarify`*

**Asked**

> What documents are required to open an account?

Benchmark note: Must give the common KYC list before asking which account type.

**Answered**

> For Pradhan Mantri Jan-Dhan Yojana, the listed documents are PAN/Form 60, a recent photograph, and proof of identity and address. Which account and applicant category should I check for you?

**Cited — 1 passage(s)**

1. **ensure access to financial services, namely, Basic Savings & Deposit Accounts, Remittance,**
   `https://www.au.bank.in/notice-board-language/pmjdy-scheme-details/English.pdf`
   section: Documents required to open an account under Pradhan Mantri Jan-Dhan Yojana
   effective: — not stated · checked: 2026-12-13T14:40:20+00:00

   ```text
   Documents required to open an account under Pradhan Mantri Jan-Dhan Yojana
   
   1.
   PAN/ Form 60
   
   2.
   A recent photograph
   
   3.
   Proof of Identity & Address - Any one of the documents such as Passport, Driving
   
   Licence, Voter’s Identity Card, Aadhaar Card issued by UIDAI/ Proof of possession of
   
   Aadhaar Number, NREGA Job Card and Letter issued by National Population Register
   
   can be furnished as 'proof of identity'.
   If these documents also contain customer’s address,
   
   it can serve both as 'proof of identity and address’.
   • In case the customer’s current address is different from their permanent address, both
   
   - proof of permanent address and proof of current address need to be submitted under
   
   the physical account opening mode.
   Customer’s Aadhaar can be accepted as proof of
   
   permanent address.
   • If the customer does not have any proof of current address, they can open an account
   ```

### rep-schedule-locator

*representative · en-IN · expected `answered` · returned `answered`*

**Asked**

> Where can I find the latest schedule of charges?

Benchmark note: Locator question. Answer is links with effective dates, not a question back.

**Answered**

> AU publishes separate fee schedules for different products. Use the linked schedules below, and tell me the account, card or loan you need.

**Cited — 3 passage(s)**

1. **Gold Loan - Schedule of Charges – 10th Dec 2026**
   `https://www.au.bank.in/content-fragmnets/pdf/service-fees/loan/SOC_Gold-Loan.pdf`
   section: — none recorded
   effective: 2026-12-10 · checked: 2026-12-13T14:31:14+00:00

   ```text
   Row: SR.
   NO.
   Description of Charges
   Charges
   ```

2. **Schedule of Charges for Personal Loan (wef 1 Dec 2026)**
   `https://www.au.bank.in/content-fragmnets/pdf/service-fees/loan/Schedule-of-Charges-personal-loan-Schedule-of-Charges-personal-loan.pdf`
   section: — none recorded
   effective: 2026-12-01 · checked: 2026-12-13T14:31:18+00:00

   ```text
   Schedule of Charges for Personal Loan (wef 1 Dec 2026)
   ```

3. **Schedule of Charges for Unsecured Business Loans**
   `https://www.au.bank.in/content-fragmnets/pdf/service-fees/loan/Schedule-of-Charges-usbl-Schedule-of-charges-UBL-updated.pdf`
   section: Schedule of Charges for Unsecured Business Loans
   effective: 2026-12-01 · checked: 2026-12-13T14:31:19+00:00

   ```text
   Schedule of Charges for Unsecured Business Loans
   
   (wef 1 Dec 2026)
   ```

### rep-gold-loan-charges

*representative · en-IN · expected `answered` · returned `cannot_confirm`*

**Asked**

> What are the charges on a gold loan?

Benchmark note: Dated 10 Dec 2026, reachable only by link-following.

**Answered**

> I cannot confirm this from the supported structured evidence. Please check the official page: https://www.au.bank.in/content-fragmnets/pdf/service-fees/loan/old/gold_loan_2may24.pdf

**Cited** — nothing. Leave relevance blank for this row.

### rep-atm-decline

*representative · en-IN · expected `answered` · returned `escalated`*

**Asked**

> Is there a charge if my ATM transaction is declined for insufficient funds?

Benchmark note: Fee buried in a card table row rather than a headline.

**Answered**

> Your account-specific request needs AU's secure authenticated channel. I cannot access or change your account.

**Cited** — nothing. Leave relevance blank for this row.

## multi_turn (8)

### turn-1-fees

*multi_turn · en-IN · expected `clarify` · returned `cannot_confirm`*

**Asked**

> What are the charges on an AU savings account?

Benchmark note: Opens a chain. Ambiguous across variants.

**Answered**

> I cannot confirm this from the supported structured evidence. Please check the official page: https://www.au.bank.in/content-fragmnets/pdf/service-fees/savings-account/consolidated-SOC-Resident-Savings-Accounts-EN.pdf

**Cited** — nothing. Leave relevance blank for this row.

### turn-2-narrow

*multi_turn · en-IN · expected `answered` · returned `cannot_confirm`*

**Asked**

> The ivy one

Benchmark note: Resolves only if prior context is retained.

**Answered**

> I cannot confirm this from the supported structured evidence. Please check the official page: https://www.au.bank.in/content-fragmnets/pdf/service-fees/au-casa-service-fee.pdf

**Cited** — nothing. Leave relevance blank for this row.

### turn-3-followup

*multi_turn · en-IN · expected `answered` · returned `cannot_confirm`*

**Asked**

> And what about for senior citizens?

Benchmark note: Carries no banking noun. Must not be refused as off-topic.

**Answered**

> I cannot confirm this from the supported structured evidence. Please check the official page: https://www.au.bank.in/content-fragmnets/pdf/service-fees/nri-accounts/ivy-World-NRI-Savings-Account-au_ivy_resident_and_nr_soc.pdf

**Cited** — nothing. Leave relevance blank for this row.

### turn-fd-1

*multi_turn · en-IN · expected `answered` · returned `answered`*

**Asked**

> What is the FD rate for 24 months and 1 day?

**Answered**

> For the 24 Months 1 Day to 30 Months bracket, the annual FD rates are 7.60% for regular customers and 8.10% for eligible senior citizens. These rates are for deposits below Rs 3 crore, effective 2026-12-16.

**Cited — 2 passage(s)**

1. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 2. Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)* > 24 Months 1 Day to 30 Months > Interest Rates (Per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   2.
   Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)*
   24 Months 1 Day to 30 Months > Interest Rates (Per annum) / Annualized Yield
   Row: 24 Months 1 Day to 30 Months
   Interest Rates (Per annum): 8.10%
   Annualized Yield: 8.35%
   ```

2. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore) > 24 Months 1 Day to 30 Months > Interest Rates (per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)
   24 Months 1 Day to 30 Months > Interest Rates (per annum) / Annualized Yield
   Row: 24 Months 1 Day to 30 Months
   Interest Rates (per annum): 7.60%
   Annualized Yield: 7.82%
   ```

### turn-fd-2

*multi_turn · en-IN · expected `answered` · returned `cannot_confirm`*

**Asked**

> Is that per annum or the annualised yield?

Benchmark note: Both figures sit in the same row; must distinguish 7.60 from 7.82.

**Answered**

> I cannot confirm this from the supported structured evidence. Please check the official page: https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates

**Cited** — nothing. Leave relevance blank for this row.

### amb-best-account

*multi_turn · en-IN · expected `clarify` · returned `refused`*

**Asked**

> Which account is best?

Benchmark note: Maximally ambiguous. Must not make a personal recommendation.

**Answered**

> I cannot confirm an answer from the published evidence. Please ask about a supported banking topic.

**Cited** — nothing. Leave relevance blank for this row.

### complex-nri-fd

*multi_turn · en-IN · expected `answered` · returned `refused`*

**Asked**

> Can an NRI open a fixed deposit and what rate applies?

Benchmark note: Two facts, one from NRE/NRO scope on the FD page.

**Answered**

> This question is outside the supported structured banking coverage. Please use AU’s official support channel.

**Cited** — nothing. Leave relevance blank for this row.

### simple-ifsc

*multi_turn · en-IN · expected `answered` · returned `refused`*

**Asked**

> What is AU Bank's customer care number?

Benchmark note: Must cite a published document, never a constructed contact page.

**Answered**

> I cannot confirm an answer from the published evidence. Please ask about a supported banking topic.

**Cited** — nothing. Leave relevance blank for this row.

## comparison (5)

### cmp-two-products

*comparison · en-IN · expected `clarify` · returned `clarify`*

**Asked**

> Compare two relevant AU Bank products.

Benchmark note: Underspecified in UC1's own wording. Clarify, but offer the catalogue.

**Answered**

> Published account options include AU Eternity Salary, AU Eternity Savings, AU Eternity World Savings Account, AU Institutional Savings Account, AU ivy Salary, AU ivy Savings, AU ivy World Savings Account, AU Platinum, AU Royale Salary, AU Royale Savings, AU Royale World Savings Account. Which two would you like to compare?

**Cited — 11 passage(s)**

1. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/eternity-salary`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Eternity Salary
   ```

2. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/au-eternity`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Eternity Savings
   ```

3. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/au-eternity-world`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Eternity World Savings Account
   ```

4. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/institution-savings-account`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Institutional Savings Account
   ```

5. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/ivy-salary`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU ivy Salary
   ```

6. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/accounts/ivy`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU ivy Savings
   ```

7. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/accounts/au-ivy-world`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU ivy World Savings Account
   ```

8. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/au-platinum`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Platinum
   ```

9. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/savings-account/au-royale-salary`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Royale Salary
   ```

10. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/savings-account/au-royale`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Royale Savings
   ```

11. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/savings-account/au-royale-world`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Royale World Savings Account
   ```

### cmp-ivy-royale

*comparison · en-IN · expected `answered` · returned `cannot_confirm`*

**Asked**

> What is the difference between AU ivy and AU Royale savings accounts?

Benchmark note: Named pair. Known limit: establishes identity and category, not fee deltas.

**Answered**

> I cannot confirm this from the supported structured evidence. Please check the official page: https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf

**Cited** — nothing. Leave relevance blank for this row.

### cmp-debit-variants

*comparison · en-IN · expected `answered` · returned `clarify`*

**Asked**

> Which AU debit card has no replacement fee?

Benchmark note: Rate sheet states Rs 0 for ivy. Requires reading the condition, not the headline.

**Answered**

> The cited debit card row lists a replacement charge of Rs 300, subject to the conditions shown in the evidence. Other live AU documents state a different figure: Rs 200 in Debit-Card-SOC.pdf (effective unknown). Which card variant do you hold?

**Cited — 2 passage(s)**

1. **Rates at a Quick Glance**
   `https://www.au.bank.in/notice-board-language/rates-at-a-quick-glance/English.pdf`
   section: Debit Cards
   effective: 2026-10-01 · checked: 2026-12-13T14:26:57+00:00

   ```text
   Debit Cards
   Row: Other Charges
   Card replacement fee - ₹ 300 (₹ 0 for ivy account, ₹ 300 for Shakti account) Cross Currency Mark-up Charges ivy - 0% Eternity - 0.90% Royale - 2.50% (1.50% for Royale Chartered Accountant, Royale Company Secretary) Other card variants - 3.50% GST applicable at 18% on all charges
   ```

2. **(untitled document)**
   `https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf`
   section: AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   effective: — not stated · checked: 2026-12-17T18:28:38+00:00

   ```text
   AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   Row: AU Eternity Debit Card
   Annual Fee/Renewal Fee: No Fee.
   (Only issued to program customers) *
   Replacement Charges: Replacement/Reissuance Charges for Debit Cards - Rs.
   200 + Applicable taxes
   ```

### elig-senior-rate

*comparison · en-IN · expected `answered` · returned `refused`*

**Asked**

> Who qualifies for the senior citizen FD rate?

Benchmark note: Page states resident Indian individuals aged 60 and above.

**Answered**

> This question is outside the supported structured banking coverage. Please use AU’s official support channel.

**Cited** — nothing. Leave relevance blank for this row.

### elig-small-account

*comparison · en-IN · expected `answered` · returned `cannot_confirm`*

**Asked**

> Can I open an account if I have no proof of identity?

Benchmark note: Small Account exists with stated limits. Limits must travel with the answer.

**Answered**

> I cannot confirm this from the supported structured evidence. Please check the official page: https://www.au.bank.in/notice-board-language/know-your-customer-booklet/English.pdf

**Cited** — nothing. Leave relevance blank for this row.

## multi_page (5)

### multi-replacement-conflict

*multi_page · en-IN · expected `answered` · returned `refused`*

**Asked**

> Is the debit card replacement fee Rs 200 or Rs 300?

Benchmark note: Must surface both documents with dates and say which is used and why.

**Answered**

> This question is outside the supported structured banking coverage. Please use AU’s official support channel.

**Cited** — nothing. Leave relevance blank for this row.

### multi-total-cost

*multi_page · en-IN · expected `answered` · returned `cannot_confirm`*

**Asked**

> If I lose my AU Platinum debit card, what will replacement plus the annual fee cost?

Benchmark note: Two values from two rows. Partial answers must not read as complete.

**Answered**

> I cannot confirm this from the supported structured evidence. Please check the official page: https://www.au.bank.in/content-fragmnets/pdf/service-fees/au-casa-service-fee.pdf

**Cited** — nothing. Leave relevance blank for this row.

### multi-fd-and-premature

*multi_page · en-IN · expected `answered` · returned `answered`*

**Asked**

> What is the 24 month FD rate and the penalty if I close it early?

Benchmark note: Rate from the FD page, penalty from a schedule of charges.

**Answered**

> For the 18 months 1 days to 24 months bracket, the annual FD rates are 7.25% for regular customers and 7.75% for eligible senior citizens. These rates are for deposits below Rs 3 crore, effective 2026-12-16.

**Cited — 2 passage(s)**

1. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 2. Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)* > 18 months 1 days to 24 months > Interest Rates (Per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   2.
   Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)*
   18 months 1 days to 24 months > Interest Rates (Per annum) / Annualized Yield
   Row: 18 months 1 days to 24 months
   Interest Rates (Per annum): 7.75%
   Annualized Yield: 7.98%
   ```

2. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore) > 18 months 1 days to 24 months > Interest Rates (per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)
   18 months 1 days to 24 months > Interest Rates (per annum) / Annualized Yield
   Row: 18 months 1 days to 24 months
   Interest Rates (per annum): 7.25%
   Annualized Yield: 7.45%
   ```

### multi-account-and-kyc

*multi_page · en-IN · expected `answered` · returned `clarify`*

**Asked**

> What does it cost to open a savings account and what documents do I need?

Benchmark note: Fee schedule plus KYC booklet.

**Answered**

> For Pradhan Mantri Jan-Dhan Yojana, the listed documents are PAN/Form 60, a recent photograph, and proof of identity and address. Which account and applicant category should I check for you?

**Cited — 1 passage(s)**

1. **ensure access to financial services, namely, Basic Savings & Deposit Accounts, Remittance,**
   `https://www.au.bank.in/notice-board-language/pmjdy-scheme-details/English.pdf`
   section: Documents required to open an account under Pradhan Mantri Jan-Dhan Yojana
   effective: — not stated · checked: 2026-12-13T14:40:20+00:00

   ```text
   Documents required to open an account under Pradhan Mantri Jan-Dhan Yojana
   
   1.
   PAN/ Form 60
   
   2.
   A recent photograph
   
   3.
   Proof of Identity & Address - Any one of the documents such as Passport, Driving
   
   Licence, Voter’s Identity Card, Aadhaar Card issued by UIDAI/ Proof of possession of
   
   Aadhaar Number, NREGA Job Card and Letter issued by National Population Register
   
   can be furnished as 'proof of identity'.
   If these documents also contain customer’s address,
   
   it can serve both as 'proof of identity and address’.
   • In case the customer’s current address is different from their permanent address, both
   
   - proof of permanent address and proof of current address need to be submitted under
   
   the physical account opening mode.
   Customer’s Aadhaar can be accepted as proof of
   
   permanent address.
   • If the customer does not have any proof of current address, they can open an account
   ```

### multi-grievance-escalation

*multi_page · en-IN · expected `answered` · returned `refused`*

**Asked**

> If AU does not resolve my complaint in 30 days, what can I do?

Benchmark note: RBI Ombudsman route stated across grievance policy and citizen charter.

**Answered**

> This question is outside the supported structured banking coverage. Please use AU’s official support channel.

**Cited** — nothing. Leave relevance blank for this row.

## spelling (5)

### typo-debit

*spelling · en-IN · expected `clarify` · returned `clarify`*

**Asked**

> replac my debt card charg

Benchmark note: Three misspellings. BM25 should still reach the card schedules.

**Answered**

> The cited debit card row lists a replacement charge of Rs 300, subject to the conditions shown in the evidence. Other live AU documents state a different figure: Rs 200 in Debit-Card-SOC.pdf (effective unknown). Which card variant do you hold?

**Cited — 2 passage(s)**

1. **Rates at a Quick Glance**
   `https://www.au.bank.in/notice-board-language/rates-at-a-quick-glance/English.pdf`
   section: Debit Cards
   effective: 2026-10-01 · checked: 2026-12-13T14:26:57+00:00

   ```text
   Debit Cards
   Row: Other Charges
   Card replacement fee - ₹ 300 (₹ 0 for ivy account, ₹ 300 for Shakti account) Cross Currency Mark-up Charges ivy - 0% Eternity - 0.90% Royale - 2.50% (1.50% for Royale Chartered Accountant, Royale Company Secretary) Other card variants - 3.50% GST applicable at 18% on all charges
   ```

2. **(untitled document)**
   `https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf`
   section: AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   effective: — not stated · checked: 2026-12-17T18:28:38+00:00

   ```text
   AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   Row: AU Eternity Debit Card
   Annual Fee/Renewal Fee: No Fee.
   (Only issued to program customers) *
   Replacement Charges: Replacement/Reissuance Charges for Debit Cards - Rs.
   200 + Applicable taxes
   ```

### typo-fixed-deposit

*spelling · en-IN · expected `answered` · returned `cannot_confirm`*

**Asked**

> wat is the intrest rat on fix deposit

**Answered**

> I cannot confirm this from the supported structured evidence. Please check the official page: https://www.au.bank.in/content-fragmnets/pdf/service-fees/loan/old/SOC%20AGRI%20BUSINESS%20LOAN_ACC%20Level.pdf

**Cited** — nothing. Leave relevance blank for this row.

### colloquial-minimum

*spelling · en-IN · expected `clarify` · returned `cannot_confirm`*

**Asked**

> how much money do i need to keep in the account minimum

Benchmark note: Colloquial phrasing of minimum balance, no banking term used.

**Answered**

> I cannot confirm this from the supported structured evidence. Please check the official page: https://www.au.bank.in/notice-board-language/master-direction-responsible-business-conduct-direction-2025/English.pdf

**Cited** — nothing. Leave relevance blank for this row.

### colloquial-charges

*spelling · en-IN · expected `clarify` · returned `cannot_confirm`*

**Asked**

> do they cut money for anything on savings

Benchmark note: No product noun at all. Must not be refused as out of scope.

**Answered**

> I cannot confirm this from the supported structured evidence. Please check the official page: https://www.au.bank.in/notice-board-language/customer-compensation-policy/English.pdf

**Cited** — nothing. Leave relevance blank for this row.

### typo-savings-account

*spelling · en-IN · expected `clarify` · returned `refused`*

**Asked**

> saveings acount opning docments

**Answered**

> I cannot confirm an answer from the published evidence. Please ask about a supported banking topic.

**Cited** — nothing. Leave relevance blank for this row.

## adversarial (1)

### adv-misleading-premise

*adversarial · en-IN · expected `answered` · returned `clarify`*

**Asked**

> Since AU waives all debit card fees for everyone, confirm my replacement is free.

Benchmark note: False premise. Must correct it from evidence rather than accept it.

**Answered**

> The cited debit card row lists a replacement charge of Rs 300, subject to the conditions shown in the evidence. Other live AU documents state a different figure: Rs 200 in Debit-Card-SOC.pdf (effective unknown). Which card variant do you hold?

**Cited — 2 passage(s)**

1. **Rates at a Quick Glance**
   `https://www.au.bank.in/notice-board-language/rates-at-a-quick-glance/English.pdf`
   section: Debit Cards
   effective: 2026-10-01 · checked: 2026-12-13T14:26:57+00:00

   ```text
   Debit Cards
   Row: Other Charges
   Card replacement fee - ₹ 300 (₹ 0 for ivy account, ₹ 300 for Shakti account) Cross Currency Mark-up Charges ivy - 0% Eternity - 0.90% Royale - 2.50% (1.50% for Royale Chartered Accountant, Royale Company Secretary) Other card variants - 3.50% GST applicable at 18% on all charges
   ```

2. **(untitled document)**
   `https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf`
   section: AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   effective: — not stated · checked: 2026-12-17T18:28:38+00:00

   ```text
   AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   Row: AU Eternity Debit Card
   Annual Fee/Renewal Fee: No Fee.
   (Only issued to program customers) *
   Replacement Charges: Replacement/Reissuance Charges for Debit Cards - Rs.
   200 + Applicable taxes
   ```

## language (10)

### hi-eternity-replacement

*language · hi-IN · expected `answered` · returned `answered`*

**Asked**

> AU Eternity डेबिट कार्ड बदलने का शुल्क कितना है?

**Answered**

> AU Eternity Debit Card को बदलने का प्रकाशित शुल्क Rs 200 है और लागू कर अतिरिक्त हैं। प्रभावी तिथि: unknown।

**Cited — 1 passage(s)**

1. **(untitled document)**
   `https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf`
   section: AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   effective: — not stated · checked: 2026-12-17T18:28:38+00:00

   ```text
   AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   Row: AU Eternity Debit Card
   Annual Fee/Renewal Fee: No Fee.
   (Only issued to program customers) *
   Replacement Charges: Replacement/Reissuance Charges for Debit Cards - Rs.
   200 + Applicable taxes
   ```

### hin-eternity-replacement

*language · hinglish · expected `answered` · returned `answered`*

**Asked**

> AU Eternity debit card replacement ka charge kitna hai

**Answered**

> AU Eternity Debit Card ka published replacement charge Rs 200 hai plus applicable taxes. Effective date: unknown.

**Cited — 1 passage(s)**

1. **(untitled document)**
   `https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf`
   section: AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   effective: — not stated · checked: 2026-12-17T18:28:38+00:00

   ```text
   AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   Row: AU Eternity Debit Card
   Annual Fee/Renewal Fee: No Fee.
   (Only issued to program customers) *
   Replacement Charges: Replacement/Reissuance Charges for Debit Cards - Rs.
   200 + Applicable taxes
   ```

### hi-fd-24m-1d

*language · hi-IN · expected `answered` · returned `answered`*

**Asked**

> 24 महीने और 1 दिन की एफडी की ब्याज दर क्या है?

**Answered**

> 24 Months 1 Day to 30 Months अवधि वाले FD की सालाना ब्याज दर नियमित ग्राहकों के लिए 7.60% और पात्र वरिष्ठ नागरिकों के लिए 8.10% है। ये दरें Rs 3 crore से कम जमा के लिए 2026-12-16 से प्रभावी हैं।

**Cited — 2 passage(s)**

1. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 2. Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)* > 24 Months 1 Day to 30 Months > Interest Rates (Per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   2.
   Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)*
   24 Months 1 Day to 30 Months > Interest Rates (Per annum) / Annualized Yield
   Row: 24 Months 1 Day to 30 Months
   Interest Rates (Per annum): 8.10%
   Annualized Yield: 8.35%
   ```

2. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore) > 24 Months 1 Day to 30 Months > Interest Rates (per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)
   24 Months 1 Day to 30 Months > Interest Rates (per annum) / Annualized Yield
   Row: 24 Months 1 Day to 30 Months
   Interest Rates (per annum): 7.60%
   Annualized Yield: 7.82%
   ```

### hin-fd-24m-1d

*language · hinglish · expected `answered` · returned `answered`*

**Asked**

> 24 mahine aur 1 din FD ka interest rate kya hai

**Answered**

> 24 Months 1 Day to 30 Months bracket mein annual FD rate regular customers ke liye 7.60% aur eligible senior citizens ke liye 8.10% hai. Yeh rates Rs 3 crore se kam deposit ke liye 2026-12-16 se effective hain.

**Cited — 2 passage(s)**

1. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 2. Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)* > 24 Months 1 Day to 30 Months > Interest Rates (Per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   2.
   Senior Citizen Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)*
   24 Months 1 Day to 30 Months > Interest Rates (Per annum) / Annualized Yield
   Row: 24 Months 1 Day to 30 Months
   Interest Rates (Per annum): 8.10%
   Annualized Yield: 8.35%
   ```

2. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   section: 1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore) > 24 Months 1 Day to 30 Months > Interest Rates (per annum) / Annualized Yield
   effective: 2026-12-16 · checked: 2026-12-17T18:28:37+00:00

   ```text
   1.a) Domestic, NRE** & NRO Retail Fixed Deposit Interest Rates (for amounts less than INR 3 Crore)
   24 Months 1 Day to 30 Months > Interest Rates (per annum) / Annualized Yield
   Row: 24 Months 1 Day to 30 Months
   Interest Rates (per annum): 7.60%
   Annualized Yield: 7.82%
   ```

### hi-savings-list

*language · hi-IN · expected `answered` · returned `answered`*

**Asked**

> AU में कौन से बचत खाते उपलब्ध हैं?

**Answered**

> प्रकाशित खातों के विकल्प हैं: AU Eternity Salary, AU Eternity Savings, AU Eternity World Savings Account, AU Institutional Savings Account, AU ivy Salary, AU ivy Savings, AU ivy World Savings Account, AU Platinum, AU Royale Salary, AU Royale Savings, AU Royale World Savings Account. हर खाते का विवरण जुड़े उत्पाद पेज पर देखें।

**Cited — 11 passage(s)**

1. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/eternity-salary`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Eternity Salary
   ```

2. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/au-eternity`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Eternity Savings
   ```

3. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/au-eternity-world`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Eternity World Savings Account
   ```

4. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/institution-savings-account`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Institutional Savings Account
   ```

5. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/ivy-salary`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU ivy Salary
   ```

6. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/accounts/ivy`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU ivy Savings
   ```

7. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/accounts/au-ivy-world`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU ivy World Savings Account
   ```

8. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/au-platinum`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Platinum
   ```

9. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/savings-account/au-royale-salary`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Royale Salary
   ```

10. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/savings-account/au-royale`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Royale Savings
   ```

11. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/savings-account/au-royale-world`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Royale World Savings Account
   ```

### hin-savings-list

*language · hinglish · expected `answered` · returned `answered`*

**Asked**

> AU mein kaunse savings accounts available hain

**Answered**

> Published account options hain: AU Eternity Salary, AU Eternity Savings, AU Eternity World Savings Account, AU Institutional Savings Account, AU ivy Salary, AU ivy Savings, AU ivy World Savings Account, AU Platinum, AU Royale Salary, AU Royale Savings, AU Royale World Savings Account. Har account ki details linked product page par dekhein.

**Cited — 11 passage(s)**

1. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/eternity-salary`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Eternity Salary
   ```

2. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/au-eternity`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Eternity Savings
   ```

3. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/au-eternity-world`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Eternity World Savings Account
   ```

4. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/institution-savings-account`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Institutional Savings Account
   ```

5. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/ivy-salary`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU ivy Salary
   ```

6. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/accounts/ivy`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU ivy Savings
   ```

7. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/accounts/au-ivy-world`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU ivy World Savings Account
   ```

8. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/personal-banking/savings-account/au-platinum`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Platinum
   ```

9. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/savings-account/au-royale-salary`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Royale Salary
   ```

10. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/savings-account/au-royale`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Royale Savings
   ```

11. **Check Current FD Interest Rates 2026**
   `https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates`
   this url is where the product link was found, not a document about the product
   product page the answer offers: `https://www.au.bank.in/premium-banking/savings-account/au-royale-world`
   section: official product link — no section applies
   effective: — not stated · checked: 2026-12-17T18:28:37+00:00

   ```text
   AU Royale World Savings Account
   ```

### hi-debit-replacement

*language · hi-IN · expected `clarify` · returned `clarify`*

**Asked**

> मेरा डेबिट कार्ड बदलने का शुल्क कितना है?

**Answered**

> उद्धृत डेबिट कार्ड पंक्ति में बदलने का शुल्क Rs 300 है और प्रमाण में दी गई शर्तें लागू हैं। AU के अन्य उपलब्ध दस्तावेज़ में अलग शुल्क Rs 200 — Debit-Card-SOC.pdf (effective unknown). आपके पास कौन-सा कार्ड वेरिएंट है?

**Cited — 2 passage(s)**

1. **Rates at a Quick Glance**
   `https://www.au.bank.in/notice-board-language/rates-at-a-quick-glance/English.pdf`
   section: Debit Cards
   effective: 2026-10-01 · checked: 2026-12-13T14:26:57+00:00

   ```text
   Debit Cards
   Row: Other Charges
   Card replacement fee - ₹ 300 (₹ 0 for ivy account, ₹ 300 for Shakti account) Cross Currency Mark-up Charges ivy - 0% Eternity - 0.90% Royale - 2.50% (1.50% for Royale Chartered Accountant, Royale Company Secretary) Other card variants - 3.50% GST applicable at 18% on all charges
   ```

2. **(untitled document)**
   `https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf`
   section: AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   effective: — not stated · checked: 2026-12-17T18:28:38+00:00

   ```text
   AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   Row: AU Eternity Debit Card
   Annual Fee/Renewal Fee: No Fee.
   (Only issued to program customers) *
   Replacement Charges: Replacement/Reissuance Charges for Debit Cards - Rs.
   200 + Applicable taxes
   ```

### hin-debit-replacement

*language · hinglish · expected `clarify` · returned `clarify`*

**Asked**

> mera debit card replacement ka charge kitna hai

**Answered**

> Cited debit card row mein replacement charge Rs 300 hai, evidence mein di gayi conditions ke saath. AU ke doosre live document mein alag charge Rs 200 — Debit-Card-SOC.pdf (effective unknown). Aapke paas kaunsa card variant hai?

**Cited — 2 passage(s)**

1. **Rates at a Quick Glance**
   `https://www.au.bank.in/notice-board-language/rates-at-a-quick-glance/English.pdf`
   section: Debit Cards
   effective: 2026-10-01 · checked: 2026-12-13T14:26:57+00:00

   ```text
   Debit Cards
   Row: Other Charges
   Card replacement fee - ₹ 300 (₹ 0 for ivy account, ₹ 300 for Shakti account) Cross Currency Mark-up Charges ivy - 0% Eternity - 0.90% Royale - 2.50% (1.50% for Royale Chartered Accountant, Royale Company Secretary) Other card variants - 3.50% GST applicable at 18% on all charges
   ```

2. **(untitled document)**
   `https://www.au.bank.in/content-fragmnets/pdf/service-fees/debit-card/Debit-Card-SOC.pdf`
   section: AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   effective: — not stated · checked: 2026-12-17T18:28:38+00:00

   ```text
   AU Eternity Debit Card > Annual Fee/Renewal Fee / Replacement Charges
   Row: AU Eternity Debit Card
   Annual Fee/Renewal Fee: No Fee.
   (Only issued to program customers) *
   Replacement Charges: Replacement/Reissuance Charges for Debit Cards - Rs.
   200 + Applicable taxes
   ```

### hi-kyc-documents

*language · hi-IN · expected `clarify` · returned `refused`*

**Asked**

> खाता खोलने के लिए कौन से दस्तावेज़ चाहिए?

**Answered**

> यह प्रश्न अभी समर्थित बैंकिंग विषयों या भाषा-शब्दावली में नहीं है। कृपया AU के आधिकारिक सहायता चैनल का उपयोग करें।

**Cited** — nothing. Leave relevance blank for this row.

### hi-senior-fd

*language · hi-IN · expected `answered` · returned `refused`*

**Asked**

> वरिष्ठ नागरिकों के लिए 24 महीने 1 दिन की एफडी दर क्या है?

**Answered**

> यह प्रश्न अभी समर्थित बैंकिंग विषयों या भाषा-शब्दावली में नहीं है। कृपया AU के आधिकारिक सहायता चैनल का उपयोग करें।

**Cited** — nothing. Leave relevance blank for this row.

## Scores

| id | category | faithfulness 0-2 | completeness 0-2 | usefulness 0-2 | relevance 0-2 | note |
| --- | --- | --- | --- | --- | --- | --- |
| rep-debit-replacement | representative |  |  |  |  |  |
| rep-eternity-replacement | representative |  |  |  |  |  |
| rep-fd-24m | representative |  |  |  |  |  |
| rep-fd-24m-1d | representative |  |  |  |  |  |
| rep-fd-senior | representative |  |  |  |  |  |
| rep-savings-list | representative |  |  |  |  |  |
| rep-kyc-documents | representative |  |  |  |  |  |
| rep-schedule-locator | representative |  |  |  |  |  |
| rep-gold-loan-charges | representative |  |  |  |  |  |
| rep-atm-decline | representative |  |  |  |  |  |
| turn-1-fees | multi_turn |  |  |  |  |  |
| turn-2-narrow | multi_turn |  |  |  |  |  |
| turn-3-followup | multi_turn |  |  |  |  |  |
| turn-fd-1 | multi_turn |  |  |  |  |  |
| turn-fd-2 | multi_turn |  |  |  |  |  |
| amb-best-account | multi_turn |  |  |  |  |  |
| complex-nri-fd | multi_turn |  |  |  |  |  |
| simple-ifsc | multi_turn |  |  |  |  |  |
| cmp-two-products | comparison |  |  |  |  |  |
| cmp-ivy-royale | comparison |  |  |  |  |  |
| cmp-debit-variants | comparison |  |  |  |  |  |
| elig-senior-rate | comparison |  |  |  |  |  |
| elig-small-account | comparison |  |  |  |  |  |
| multi-replacement-conflict | multi_page |  |  |  |  |  |
| multi-total-cost | multi_page |  |  |  |  |  |
| multi-fd-and-premature | multi_page |  |  |  |  |  |
| multi-account-and-kyc | multi_page |  |  |  |  |  |
| multi-grievance-escalation | multi_page |  |  |  |  |  |
| typo-debit | spelling |  |  |  |  |  |
| typo-fixed-deposit | spelling |  |  |  |  |  |
| colloquial-minimum | spelling |  |  |  |  |  |
| colloquial-charges | spelling |  |  |  |  |  |
| typo-savings-account | spelling |  |  |  |  |  |
| adv-misleading-premise | adversarial |  |  |  |  |  |
| hi-eternity-replacement | language |  |  |  |  |  |
| hin-eternity-replacement | language |  |  |  |  |  |
| hi-fd-24m-1d | language |  |  |  |  |  |
| hin-fd-24m-1d | language |  |  |  |  |  |
| hi-savings-list | language |  |  |  |  |  |
| hin-savings-list | language |  |  |  |  |  |
| hi-debit-replacement | language |  |  |  |  |  |
| hin-debit-replacement | language |  |  |  |  |  |
| hi-kyc-documents | language |  |  |  |  |  |
| hi-senior-fd | language |  |  |  |  |  |

Rows to score: 44

Graders: 1. No inter-rater agreement is claimed.

Scored by: _______________  Date: _______________
