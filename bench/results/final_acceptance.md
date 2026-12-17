# Final acceptance report — 18 December 2026

## A. Background warm-up

Warm disk, fresh process: API/index startup 2.112 s; background encoder warm 16.316 s; first real query after encoder-ready 900.863 ms. No request triggered warming. Index loaded once. HTTP availability precedes encoder readiness; requests during warming receive the explicit warming response. A later validation restart measured 1.786 s startup and 31.734 s background warm while other checks were active. Neither run was disk-cold.

## B. Concurrency curve

Barrier-synchronised bursts, warm encoder, same resident API. Latencies below apply to answered requests, not fast rejections.

| Concurrent | Answered | Rejected | Answer p50 | Answer p95 |
|---:|---:|---:|---:|---:|
| 5 | 5 | 0 | 1.356 s | 2.269 s |
| 10 | 10 | 0 | 2.458 s | 4.116 s |
| 20 | 10 | 10 | 2.583 s | 4.323 s |
| 40 | 10 | 30 | 2.918 s | 4.697 s |

Ten is the largest tested simultaneous burst with no rejection, not a sustained requests-per-second measurement. No unexpected failures or partial answers. Queue-full responses at 20: p50 53.6 ms / p95 62.0 ms; at 40: 87.1 / 119.8 ms.

## 5. Conditional refresh

ETag and Last-Modified are stored and sent on refresh. HTTP 304 skips the body, hash and extraction; existing successful evidence and fetched timestamp remain, last_checked advances. Failed refreshes retain cached evidence while recording the new failure. The two-source live check demonstrated PDF 304: 51,115 body bytes avoided (100% of that PDF payload). Headers/TLS excluded. The HTML request failed with Chromium ERR_ABORTED; it is not counted as saved bandwidth. Subsequent local real-Chromium test captured actual HTTP 304 via CDP and skipped its body. The corrected HTML path has not been re-tested against AU. No repeated 733-PDF crawl or corpus-wide savings percentage is claimed.

## 6. Live ground truth

The FD page was fetched successfully. Cached source hash: `342a1eeefebac9b4`; extracted printed date: `16th December, 2026` -> `2026-12-16`. The split HTML ordinal caused a wrong older date before the regression fix. Admin now shows the real initial-capture event and date. There was no December 13 cached FD body/hash, so a December 13 -> December 16 content change cannot be proven. The new 55 extracted passages were not inserted or embedded under the embedding freeze.

Exact AVP response (out_of_scope, refused, no citations):

> I cannot confirm that appointment from AU’s published banking information. I will not infer an AVP appointment from senior-management listings.

## 7. Final API/browser and verifier checks

All 100 fixture tests pass. Live /v1/ask returns a verified debit-fee answer with citations; OpenAPI, real crawl status, content event and resident index checks passed. 66,837 chunks, all embedded; 36,869 sectioned. Phone 390x844, shadow root, real citations and admin passed with no browser errors. en-IN and hi-IN requested audio access using a synthetic microphone; real transcription was not tested.

Six live brief scenarios: 6 verified first attempt, 0 retry, 0 blocked; 24 composed claims checked, 0 struck. They comprise 3 answered, 2 substantive clarifications and 1 escalation with evidence. Each wrote a runs row (13–18). This zero is supported by the live negative control: three corrupted Rs 250 claims struck on first attempt, corrected retry passed; persistent corruption struck six across two attempts and produced cannot-confirm with no citations.

Language limitation from prior corpus audit: 93 extracted documents contain Devanagari letters, 84 have at least 50, and 54 are majority Devanagari. The English-only embedding model limits their retrieval; scanned/unextracted documents are unknown.

## Six real responses and citations

### suitability

A.
Financial Inclusion

A.1 Access to Banking Services – Basic Savings Bank Deposit Account

86.
The Basic Savings Bank Deposit (BSBD) Account is designed as a savings

account to offer certain minimum facilities, free of charge, to the holders of such

accounts.
A bank shall offer the following basic minimum facilities under the BSBD

Account, free of charge, without imposing any requirement for maintaining a minimum

balance.
(1) The deposit of cash at bank branch as well as ATMs / CDMs

(2) Receipt / credit of money through any electronic channel or by means of deposit

/ collection of cheques drawn by Central / State Government agencies and

departments

(3) No limit on number and value of deposits that can be made in a month

(4) Minimum of four withdrawals in a month, including ATM withdrawals

(5) ATM Card or ATM-cum-Debit Card.

Mutual Funds on

WhatsApp

Tax

benefits

Curated Basket

of Investments

Explore More

Higher Interest

Rate

Monthly Interest

Payments

100+ Offers on

Debit Card

Open Account

Higher

Interest Rate

Benefits for Senior

Citizens

Choose Interest

Payout Tenure

Book Now

These are published features, not a personal recommendation. I can narrow the comparison to your priorities.

- https://www.au.bank.in/notice-board-language/master-direction-responsible-business-conduct-direction-2025/English.pdf — section: A. Financial Inclusion; effective: unknown; checked: 2026-12-13T14:38:54+00:00
- https://www.au.bank.in — section: Explore all products > Mutual Funds; effective: unknown; checked: 2026-12-13T14:26:56+00:00
- https://www.au.bank.in — section: Explore all products > Savings Account; effective: unknown; checked: 2026-12-13T14:26:56+00:00
- https://www.au.bank.in — section: Explore all products > Fixed Deposit; effective: unknown; checked: 2026-12-13T14:26:56+00:00

### opening-documents

01 04 How can I open a bank Why do banks require proof of identity and account?
address?
It is very simple.
To Banks require your proof of identity and address open a bank account, as a part of Know Your Customer (KYC) you need to give a requirement to ensure that banks know their ‘proof of identity and customers properly.
address’, PAN/ Form 60 along with a recent photograph.
05 What do I do, if I do not have any documents to show my ‘proof of identity’?
Can I still open a bank account?
02 Of course, you can.
You can still open a bank account known as ‘Small Account’ by submitting your recent self-attested photograph and What are the documents to be given as ‘proof putting your signature/ thumb impression in of identity’ and ‘proof of address’ by me?
front of the bank official.
However, these ‘Small Accounts’ have certain limitations such Any one of the documents such as Passport, as balance at any point of time should not Driving Licence, Voter’s Identity Card, Aadhaar exceed INR 50,000/-, total credits in one year Card issued by UIDAI/ Proof of possession of should not exceed INR 1,00,000/- and total Aadhaar Number, NREGA Job Card and Letter withdrawals and transfers should not exceed issued by National Population Register can be INR 10,000/- in a month.
furnished as 'proof of identity'.
If these documents also contain your address, it can serve both as 'proof of identity and address’.
06 What are the documents to be given as ‘Proof of Possession of Aadhaar Number’ by me?
03 Any one of the following documents shall suffice as ‘Proof of Possession of Aadhaar If I am staying in Chennai but my address Number’: proof shows my address of New Delhi, can I still open an account in Chennai?
i.
Aadhaar Letter ii.
Downloaded Aadhaar (e-Aadhaar) Surely, you can.
In physical account opening iii.
Aadhaar Secure QR Code mode, you will need to give both- proof of iv.
Aadhaar Paperless Offline e-KYC permanent address (New Delhi) and communication/current address (Chennai).
However, if you do not have any proof of communication/ current address, you can open an account through e-authentication (OTP and Biometric) mode of KYC, wherein you will have to provide a self-declaration as proof of communication/ current address along with your proof of address of New Delhi.
Reserve Bank of India Central Office, Central Office Building, Shahid Bhagat Singh Road, Fort, Mumbai – 400 001 www.rbi.org.in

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

Requirements can depend on the account and applicant category; I can narrow this to yours.

- https://www.au.bank.in/notice-board-language/know-your-customer-booklet/English.pdf — section: unknown; effective: unknown; checked: 2026-12-13T14:37:33+00:00
- https://www.au.bank.in/notice-board-language/pmjdy-scheme-details/English.pdf — section: Documents required to open an account under Pradhan Mantri Jan-Dhan Yojana; effective: unknown; checked: 2026-12-13T14:40:20+00:00
- https://www.au.bank.in/notice-board-language/kyc-booklet-rbi/English.pdf — section: unknown; effective: unknown; checked: 2026-12-13T14:37:35+00:00

### comparison

Mutual Funds on

WhatsApp

Tax

benefits

Curated Basket

of Investments

Explore More

Higher Interest

Rate

Monthly Interest

Payments

100+ Offers on

Debit Card

Open Account

Higher

Interest Rate

Benefits for Senior

Citizens

Choose Interest

Payout Tenure

Book Now

Which two products would you like to compare?

- https://www.au.bank.in — section: Explore all products > Mutual Funds; effective: unknown; checked: 2026-12-13T14:26:56+00:00
- https://www.au.bank.in — section: Explore all products > Savings Account; effective: unknown; checked: 2026-12-13T14:26:56+00:00
- https://www.au.bank.in — section: Explore all products > Fixed Deposit; effective: unknown; checked: 2026-12-13T14:26:56+00:00

### latest-charges

Published schedules:

Gold Loan - Schedule of Charges – 10th Dec 2026
https://www.au.bank.in/content-fragmnets/pdf/service-fees/loan/SOC_Gold-Loan.pdf

Schedule of Charges for Personal Loan (wef 1 Dec 2026)
https://www.au.bank.in/content-fragmnets/pdf/service-fees/loan/Schedule-of-Charges-personal-loan-Schedule-of-Charges-personal-loan.pdf

Schedule of Charges for Unsecured Business Loans
https://www.au.bank.in/content-fragmnets/pdf/service-fees/loan/Schedule-of-Charges-usbl-Schedule-of-charges-UBL-updated.pdf

Schedule of Charges for MANGALAM CURRENT ACCOUNT
https://www.au.bank.in/content-fragmnets/pdf/service-fees/current-account/old/Mangalam_Current_Account_V4_01_07_2019.pdf

Schedule of Charges for MANGALAM CURRENT ACCOUNT
https://www.au.bank.in/content-fragmnets/pdf/service-fees/current-account/old/Mangalam_Current_Account_V4_01_07_2019_0.pdf

- https://www.au.bank.in/content-fragmnets/pdf/service-fees/loan/SOC_Gold-Loan.pdf — section: unknown; effective: 2026-12-10; checked: 2026-12-13T14:31:14+00:00
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/loan/Schedule-of-Charges-personal-loan-Schedule-of-Charges-personal-loan.pdf — section: unknown; effective: 2026-12-01; checked: 2026-12-13T14:31:18+00:00
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/loan/Schedule-of-Charges-usbl-Schedule-of-charges-UBL-updated.pdf — section: Schedule of Charges for Unsecured Business Loans; effective: 2026-12-01; checked: 2026-12-13T14:31:19+00:00
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/current-account/old/Mangalam_Current_Account_V4_01_07_2019.pdf — section: Schedule of Charges for MANGALAM CURRENT ACCOUNT; effective: 2019-07-01; checked: 2026-12-13T14:28:17+00:00
- https://www.au.bank.in/content-fragmnets/pdf/service-fees/current-account/old/Mangalam_Current_Account_V4_01_07_2019_0.pdf — section: Schedule of Charges for MANGALAM CURRENT ACCOUNT; effective: 2019-07-01; checked: 2026-12-13T14:28:18+00:00

### process-help

Please contact AU’s official support channel for help. Do not share account numbers, PINs or OTPs here.

Version-11

Date – 27/04/2026

9.
Credit Counselling & Customer Grievance

9.1 Bank employees/outsourced vendors keep education/updating the consequences w.r.t.
legal,

credit score, credit history, future ineligibility for any financial need etc., while interacting with the

customers over the phone and/or in-person follow-ups.
Further, Bank keep broadcasting the SMS to

delinquent customers and inform them about the consequences of non-payment of dues on time.
9.2 During the course of recovery, if any customer wants to register or raise any complaint/grievance,

he can do so by calling/writing an email at Bank’s dedicated helpline numbers/email id.
Any customer

complaint/grievance is handled by Bank as per Board approved Customer Grievance Redressal Policy.
10.
Policy Reviews

10.1 The Policy will be reviewed annually by the Policy owners in accordance with the relevant

Level 4: If still the customer is not satisfied with the resolution provided by the PNO and/or in case the customer has not

received a satisfactory response within 30 days, customer may approach the RBI Integrated Ombudsman Scheme (RB

IOS).
Reserve Bank of India to lodge a complaint at Complaint Management System Portal: https://cms.rbi.org.in.
Or, Handwritten complaints can be addressed to,

Centralised Receipt and Processing Centre,

Reserve Bank of India, 4th Floor, Sector 17, Chandigarh -160017

For complaint related queries, Call toll free number – 14448 .
Grievance Redressal: A formal process for lodging and resolving customer grievances, including acknowledgment,

tracking, and final resolution communication is available on below Link:

https://www.au.bank.in/notice-board-language/customer-grievance-redressal-policy/English.pdf

9.
Cutoff Time for request submission:

indicate the grievance resolution authority who shall be approached by the customer;

iv) Make grievance redressal mechanism easily accessible to customers;

v) Advise the customer about how to make a complaint, to whom such a complaint is to be

made, when to expect a reply and what to do if the customer is not satisfied with the

outcome;

vi) Display name, address and contact details of the Grievance Redressal Authority / Nodal

Officer.
The time limit for resolution of complaints will be clearly displayed / accessible at all

service delivery locations;

vii) Inform the complainant of the option to escalate his complaint to the Banking

Ombudsman if the complaint is not redressed within the pre-set time;

viii) Place in public domain information about Banking Ombudsman Scheme;

ix) Display at customer contact points the name and contact details of the Banking

Row: GRIEVANCE REDRESSAL
77

Row: 12.
CUSTOMER GRIEVANCES
24

comprehensive resolution of the grievance

- https://www.au.bank.in/notice-board-language/policy-on-collection-of-dues-and-repossession-of-security/English.pdf — section: Contents; effective: unknown; checked: 2026-12-13T14:40:24+00:00
- https://www.au.bank.in/pdf/AU-Policy-On-Cross-Border-Transactions.pdf — section: Process flow; effective: unknown; checked: 2026-12-13T14:42:40+00:00
- https://www.au.bank.in/notice-board-language/Bankers-Guide-for-Customers-with-Special-Needs-and-Persons-with-Disabilities/English.pdf — section: policy for compensating mistakes, lapses in conduct, as well as non-performance or; effective: unknown; checked: 2026-12-13T14:34:23+00:00
- https://www.au.bank.in/notice-board-language/Bankers-Guide-for-Customers-with-Special-Needs-and-Persons-with-Disabilities/English.pdf — section: unknown; effective: unknown; checked: 2026-12-13T14:34:23+00:00
- https://www.au.bank.in/pdfs/Export-and-Import-Policy.pdf — section: unknown; effective: 2026-10-01; checked: 2026-12-13T14:42:41+00:00
- https://www.au.bank.in/notice-board-language/customer-compensation-policy/English.pdf — section: unknown; effective: unknown; checked: 2026-12-13T14:35:54+00:00

### terminology

Row: Bank
It refers to AU Small Finance Bank

Which banking term would you like explained?

- https://www.au.bank.in/notice-board-language/customer-grievance-redressal-policy/English.pdf — section: unknown; effective: unknown; checked: 2026-12-13T14:35:58+00:00
- https://www.au.bank.in/notice-board-language/Citizen-Charter/English.pdf — section: unknown; effective: unknown; checked: 2026-12-13T14:34:35+00:00
- https://www.au.bank.in/notice-board-language/customer-compensation-policy/English.pdf — section: unknown; effective: unknown; checked: 2026-12-13T14:35:54+00:00
