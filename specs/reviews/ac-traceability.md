# AC traceability audit

Generated 2026-12-21 by `scripts/ac_traceability_audit.py` (Claude Agent SDK, model: CLI default, tools: Read, Grep, Glob).
Tagged tests come from a deterministic tag scan; verdicts and notes are Claude's reading
of those tests and must be checked by a person before they are relied on.

| AC | Verdict | Tagged test files | Gaps |
|----|---------|-------------------|------|
| AC-01 | COVERED | backend/tests/acceptance/test\_ac01\_catalogue.py<br>e2e/tests/stories/E6-S3.spec.ts | No real gaps. Given: no test sets up policy v1 directly; the tests rely on the seed and check policy\_version == 1. Then, distinct rule sets: test\_rule\_sets\_are\_distinct\_per\_product compares only four fields (min\_monthly\_income, max\_amount, max\_tenure\_months, annual\_rate). Different val… |
| AC-02 | COVERED | backend/tests/acceptance/test\_ac02\_checklist.py<br>e2e/tests/stories/E6-S3.spec.ts | No Then clause is left unasserted. The e2e test is weaker than the backend tests: it uses toContainText, so it does not check for extra items or order, and it checks the form before submitting against the catalogue API rather than a started application against the pinned policy version. Product nam… |
| AC-03 | COVERED | backend/tests/acceptance/test\_ac03\_score\_determinism.py | Every Given/When/Then clause is asserted. Given (fixed age, income and bureau flags): the unit tests fix all three directly. The acceptance test fixes them through the PAN fixtures. When (scored repeatedly): the unit test calls the scorer 100 times, the acceptance test submits twice, and the subpro… |
| AC-04 | PARTIAL | backend/tests/acceptance/test\_ac04\_decision.py<br>e2e/tests/stories/E7-S5.spec.ts | When (the full underwriting run): only AUTO\_APPROVE is asserted end to end, in test\_ac04\_decision.py. No test that runs ApplicationService.submit or the API asserts an AUTO\_REJECT or MANUAL\_REVIEW outcome with its reason codes. Those two outcomes are checked only on the pure domain decide() fu… |
| AC-05 | COVERED | backend/tests/acceptance/test\_ac05\_policy\_violation.py<br>e2e/tests/stories/E6-S3.spec.ts | All three Then clauses are asserted, so nothing in the criterion is untested. A few points are weaker than they could be. (1) Only the API test (test\_ac2\_below\_minimum\_income\_is\_policy\_violation\_and\_persists\_nothing) covers the full path from submission to HTTP 422/POLICY\_VIOLATION, and … |
| AC-06 | COVERED | backend/tests/acceptance/test\_ac06\_document\_verification.py<br>e2e/tests/stories/E7-S5.spec.ts | Every Then clause is asserted, but the strongest checks are in untagged tests (test\_underwriting\_service.py, test\_document\_review.py), not in the two AC-06-tagged files.- backend/tests/acceptance/test\_ac06\_document\_verification.py never asserts a document's status (VERIFIED or REJECTED) or i… |
| AC-07 | COVERED | backend/tests/acceptance/test\_ac07\_schedule.py | Both Then clauses are asserted, so the verdict is COVERED, but the 'EMI follows BR-09' clause has these weaknesses: (1) The acceptance test checks loan.emi against the production emi() function rather than an expected value worked out separately. A wrong formula inside emi() would still pass AC-07.… |
| AC-08 | COVERED | backend/tests/acceptance/test\_ac08\_disbursement.py<br>e2e/tests/stories/E9-S1.spec.ts | No Then clause is left unchecked. The only weak spot is the tagged e2e test E9-S1 F188: it does not check the released amount and only shows the funding source indirectly, through the snackbar reference prefix. The backend acceptance test and the untagged API test do check the stored amount and fun… |
| AC-09 | COVERED | backend/tests/acceptance/test\_ac09\_repayment\_bucket.py<br>e2e/tests/stories/E9-S2.spec.ts<br>e2e/tests/stories/E9-S3.spec.ts | Given (an active loan): covered. The backend tests seed one with seed\_active\_loan, and both e2e tests set one up through disbursement. When (a repayment is posted): covered by RepaymentService.post in the backend tests, and through the UI/API in both e2e tests. Then (outstanding principal falls):… |
| AC-10 | COVERED | backend/tests/acceptance/test\_ac10\_admin\_override.py<br>e2e/tests/stories/E10-S4.spec.ts | No Then clause is unasserted, so the verdict is COVERED. These are weaknesses only: (1) The tagged acceptance test checks only the status filter, and only with a single application. The check that the product filter excludes non-matching rows is in the untagged backend/tests/api/test\_admin.py, whi… |

## AC-01

> Given policy v1 with Personal, Vehicle and Education, when the catalogue is requested, then all three are returned with distinct rule sets and the policy version

Specs: product-catalog\_spec.md

- backend/tests/acceptance/test\_ac01\_catalogue.py::test\_catalogue\_lists\_three\_products\_with\_the\_active\_version: GET /api/v1/catalogue returns policy\_version == 1 and exactly PERSONAL, VEHICLE, EDUCATION in that order
- backend/tests/acceptance/test\_ac01\_catalogue.py::test\_each\_product\_matches\_the\_seed\_policy\_rule\_set: Each product's name, required documents and 8 rule values (income, age, amount, tenure, rate) equal the seed policy's values for that product
- backend/tests/acceptance/test\_ac01\_catalogue.py::test\_rule\_sets\_are\_distinct\_per\_product: min\_monthly\_income, max\_amount, max\_tenure\_months and annual\_rate each have a different value for all three products
- backend/tests/acceptance/test\_ac01\_catalogue.py::test\_response\_matches\_the\_brd\_seed\_table: Each product's income, age, amount, tenure and rate values match the BRD section 11.2 seed table
- backend/tests/api/test\_catalogue.py::test\_every\_seeded\_role\_gets\_the\_three\_seed\_products: (untagged) Every seeded role gets policy\_version == 1 and the three product codes in order
- backend/tests/api/test\_catalogue.py::test\_publishing\_a\_new\_version\_is\_visible\_on\_the\_next\_request: (untagged) The policy\_version in the response is the active version: 1 at first, 2 after a new version is published
- e2e/tests/stories/E6-S3.spec.ts::F134: one card per catalogue product with Indian-grouped money \@AC-01: The UI shows one card per catalogue product, with its rate, amount range, tenure range and minimum income. It only checks the UI against what the API returns, so it does not check the policy version or that there are three products

Audit cost: $0.7159

## AC-02

> Given a selected product, when an application is started, then the document checklist matches that product's entry in the policy version

Specs: application-intake\_spec.md

- backend/tests/acceptance/test\_ac02\_checklist.py::test\_checklist\_matches\_the\_pinned\_products\_required\_documents\_all\_pending: Submitted application's documents exactly equal (ordered type+label) the PERSONAL product's required\_documents in the seeded policy, positions 1..N, all PENDING, counts match
- backend/tests/acceptance/test\_ac02\_checklist.py::test\_each\_product\_gets\_its\_own\_required\_documents: For every product in the policy, starting an application yields exactly that product's required document types in order
- backend/tests/acceptance/test\_ac02\_checklist.py::test\_published\_version\_does\_not\_change\_an\_existing\_checklist\_or\_pin: After publishing policy v2 with a different checklist, a new application gets v2's documents; an earlier application stays pinned to v1 with v1's checklist
- e2e/tests/stories/E6-S3.spec.ts::F135: the form and checklist appear; out-of-range values warn without blocking Submit \@AC-02: Apply screen's 'Documents you will need' area contains every required\_documents label from the catalogue API for the chosen product (contains-only, pre-submit)

Audit cost: $0.6768

## AC-03

> Given fixed age, income and bureau flags, when scored repeatedly, then the same score is returned every time

Specs: underwriting\_spec.md

- backend/tests/acceptance/test\_ac03\_score\_determinism.py::test\_identical\_inputs\_give\_identical\_score\_outcome\_and\_reason\_codes: For 4 PANs (with different bureau flags), submitting twice with identical inputs gives equal credit\_scores rows (score and inputs), plus the same state, outcome, policy version and reason codes
- backend/tests/unit/service/test\_scoring\_service.py::test\_score\_is\_deterministic\_over\_100\_calls: Age 30, income 60000.00, no flags: 100 calls return only {740}; with flags set, 100 calls give one identical inputs snapshot
- backend/tests/unit/service/test\_scoring\_service.py::test\_score\_is\_identical\_in\_other\_processes: Fixed age, income and flags give score 480 in separate processes with PYTHONHASHSEED set to 0 and to random

Audit cost: $0.6856

## AC-04

> Given a scored application, when underwriting runs, then the outcome is AUTO\_APPROVE, AUTO\_REJECT or MANUAL\_REVIEW with reason codes from the pinned policy version

Specs: underwriting\_spec.md

- backend/tests/acceptance/test\_ac04\_decision.py::test\_exactly\_one\_system\_decision\_with\_outcome\_reasons\_and\_version: A real submission produces exactly one SYSTEM decision with outcome AUTO\_APPROVE, reason\_codes \['A-OK-01'\], and the application's policy\_version
- backend/tests/acceptance/test\_ac04\_decision.py::test\_valid\_submission\_is\_pinned\_to\_the\_active\_version\_and\_walks\_the\_states: After v2 is published, the submission is pinned to v2, goes SUBMITTED-&gt;SCORED-&gt;AUTO\_APPROVED, and uses v2's rate
- backend/tests/unit/domain/test\_eligibility\_and\_underwriting\_rules.py::test\_score\_bands: Pure decide() returns MANUAL\_REVIEW/R-SCR-02 and AUTO\_REJECT/R-SCR-01 at the score-band boundaries
- backend/tests/unit/domain/test\_eligibility\_and\_underwriting\_rules.py::test\_hard\_rule\_failure\_rejects\_regardless\_of\_score: A hard-rule failure gives AUTO\_REJECT with reason code R-AGE-01
- backend/tests/unit/domain/test\_eligibility\_and\_underwriting\_rules.py::test\_hard\_rule\_with\_low\_score\_adds\_score\_code: AUTO\_REJECT reason codes list both R-TEN-01 and R-SCR-01
- backend/tests/unit/domain/test\_eligibility\_and\_underwriting\_rules.py::test\_decision\_bands\_follow\_each\_products\_cutoffs: Each product's approve/reject cutoffs map to MANUAL\_REVIEW or AUTO\_REJECT
- backend/tests/unit/domain/test\_eligibility\_and\_underwriting\_rules.py::test\_decision\_result\_requires\_a\_reason\_code: A DecisionResult with an empty reason\_codes list is refused
- backend/tests/integration/test\_seed\_outcomes.py::test\_ac2\_automatic\_decisions\_are\_at\_least\_sixty\_percent: Seeded SYSTEM decisions exist and at least 60% are AUTO\_APPROVE or AUTO\_REJECT (no reason-code check)
- e2e/tests/stories/E7-S5.spec.ts::F163: the detail shows score, Yes/No bureau flags, reason codes, policy version and masked PAN \@AC-04: The workbench shows the policy version and each decision reason code of a MANUAL\_REVIEW application (a UI display check, not the decision logic)

Audit cost: $0.8000

## AC-05

> Given income below the product minimum, when submitted, then \`PolicyViolationError\` is raised (HTTP 422, \`POLICY\_VIOLATION\`) and nothing is persisted

Specs: application-intake\_spec.md

- backend/tests/acceptance/test\_ac05\_policy\_violation.py::test\_income\_one\_paisa\_below\_minimum\_is\_rejected\_with\_nothing\_stored: For every seeded product, income 0.01 below the minimum raises PolicyViolationError with reason\_codes \['R-INC-01'\]. All table counts, audit\_log and application\_state\_history are unchanged afterwards.
- backend/tests/unit/service/test\_application\_service.py::test\_income\_below\_minimum\_raises\_before\_any\_write: Income of 24999.99 raises PolicyViolationError \['R-INC-01'\]. Table counts and the audit\_log count are unchanged, and the application repository is empty.
- backend/tests/unit/service/test\_application\_service.py::test\_income\_at\_exactly\_the\_minimum\_is\_accepted: Boundary check: income exactly at the minimum (25000.00) is accepted and gets a decision state, so the rule rejects only strictly-below values.
- backend/tests/api/test\_applications.py::test\_ac2\_below\_minimum\_income\_is\_policy\_violation\_and\_persists\_nothing: POST with income 0.01 below the minimum returns HTTP 422 with exactly {code: POLICY\_VIOLATION, reason\_codes \[R-INC-01\], customer message}. Application totals seen by the applicant and an underwriter are unchanged.
- backend/tests/api/test\_error\_envelope.py::test\_domain\_errors\_map\_to\_the\_envelope: A PolicyViolationError raised by a probe route maps to HTTP 422 with code POLICY\_VIOLATION and details {reason\_codes: \['R-INC-01'\]} in the standard error envelope.
- e2e/tests/stories/E6-S3.spec.ts::F136: a 422 POLICY\_VIOLATION shows the customer message in an alert and keeps the values \@AC-05: In the UI, submitting an income of 1.00 shows the customer-facing income message in an alert without the raw reason code, and the form keeps the entered values. It does not assert the HTTP status or that nothing was persisted.

Audit cost: $0.7282

## AC-06

> Given an application in the verification queue, when an underwriter marks a document, then it is VERIFIED or REJECTED (with reason) and the action is audited

Specs: underwriting\_spec.md

- backend/tests/unit/service/test\_underwriting\_service.py::test\_verify\_marks\_verified\_and\_audits\_actor\_and\_policy\_version: An uploaded document on a MANUAL\_REVIEW application becomes VERIFIED with reviewed\_by and reviewed\_at set, and exactly one DOCUMENT\_VERIFIED audit entry records the actor, role, document id, policy version and changes
- backend/tests/unit/service/test\_underwriting\_service.py::test\_reject\_records\_the\_trimmed\_reason\_and\_audits: Reject sets the status to REJECTED and stores the trimmed rejection\_reason; the DOCUMENT\_REJECTED audit entry records the actor, policy version and the reason in changes
- backend/tests/unit/service/test\_underwriting\_service.py::test\_reject\_requires\_a\_reason\_of\_1\_to\_500\_characters: An empty, whitespace-only or 501-character reason raises ValidationError; the document stays UPLOADED and no audit row is written
- backend/tests/unit/service/test\_underwriting\_service.py::test\_reject\_accepts\_the\_maximum\_length\_reason: A 500-character rejection reason is accepted and stored
- backend/tests/api/test\_document\_review.py::test\_ac3\_verify\_returns\_the\_verified\_document: The verify endpoint returns status VERIFIED with reviewed\_by set to the underwriter, and a DOCUMENT\_VERIFIED audit row exists for that document
- backend/tests/api/test\_document\_review.py::test\_ac3\_reject\_returns\_the\_rejected\_document\_with\_trimmed\_reason: The reject endpoint returns status REJECTED with the trimmed rejection\_reason and reviewed\_by
- backend/tests/api/test\_document\_review.py::test\_ac3\_reject\_without\_a\_valid\_reason\_is\_422: Reject with a missing, blank, whitespace-only, too-long or non-string reason returns 422 and changes no tables
- backend/tests/api/test\_document\_review.py::test\_ac3\_unknown\_document\_or\_one\_of\_another\_application\_is\_404: Verify or reject of an unknown document, or one belonging to another application, returns 404 and writes no DOCUMENT\_VERIFIED or DOCUMENT\_REJECTED audit rows
- backend/tests/acceptance/test\_ac06\_document\_verification.py::test\_rejected\_document\_is\_reuploaded\_then\_every\_document\_verified: Verify, reject, re-upload and verify again moves the application state as expected, and the run produces exactly 5 underwriter audit entries, all with the underwriter's id and the application's policy version
- backend/tests/acceptance/test\_ac06\_document\_verification.py::test\_application\_is\_rejected\_after\_a\_failed\_document: After a document is rejected and then the application is rejected, the audit actions are exactly DOCUMENT\_REJECTED and APPLICATION\_REJECTED, and a REJECT decision is recorded
- e2e/tests/stories/E7-S5.spec.ts::F164: Verify marks a document Verified; the Reject dialog needs a reason \@AC-06: In the UI, Verify shows the row as Verified and disables its buttons; the Reject confirm button stays disabled until a non-blank reason is entered, and the row then shows Rejected with that reason

Audit cost: $0.7987

## AC-07

> Given an approved loan, when the schedule is generated, then EMI follows BR-09 and Σ principal + Σ interest = total payable

Specs: repayment\_spec.md

- backend/tests/acceptance/test\_ac07\_schedule.py::test\_ac07\_schedule\_sums\_to\_the\_approved\_amount: Given/When: approves a docs-verified loan via LoanService.approve (min/max/mid amount and tenure of each seeded product) and reads the stored schedule. Then: loan.emi == emi(amount, rate, tenure), rate comes from the product, the schedule has \`tenure\` rows, Σ principal == approved amount, Σ(princ…
- backend/tests/unit/domain/test\_repayment\_rules\_schedule.py::test\_emi\_reference\_value: Ties emi() to the BR-09 formula: emi(100000.00, 12.00, 12) == '8884.88' (rounded to 2 dp)
- backend/tests/unit/domain/test\_repayment\_rules\_schedule.py::test\_reference\_schedule: The reference schedule uses EMI 8884.88, and its final instalment absorbs rounding (last emi 8884.85, closing balance 0.00)
- backend/tests/unit/domain/test\_repayment\_rules\_invariant.py::test\_schedule\_reconciles\_exactly: Property test over 1000 random principal/rate/tenure cases at the domain level: Σ principal == P, Σ(principal+interest) == Σ emi, no negative balances, final closing balance 0.00

Audit cost: $0.7326

## AC-08

> Given an approved loan, when disbursed, then the released amount and stub funding source are recorded

Specs: disbursement\_spec.md

- backend/tests/acceptance/test\_ac08\_disbursement.py::test\_ac08\_disbursing\_an\_approved\_loan\_records\_amount\_source\_and\_operator: Given: create\_loan defaults to state APPROVED. When: POST /loans/{id}/disburse returns 201. Then: the stored Disbursement row has released\_amount == 250000.00 == loan.approved\_amount and funding\_source == 'NEFT-STUB', plus the operator, business date, disbursed\_at, state history DISBURSED-&gt;…
- backend/tests/api/test\_disbursements.py::test\_ac1\_disburse\_returns\_201\_with\_the\_disbursement\_record: Untagged: the API response for an APPROVED loan carries released\_amount '100000.00', funding\_source 'RTGS-STUB', the operator, a reference with the stub prefix and the business date; the loan becomes ACTIVE and an audit row is written
- backend/tests/api/test\_disbursements.py::test\_ac1\_every\_stub\_funding\_source\_disburses: Untagged: each stub source (NEFT/RTGS/IMPS-STUB) disburses with 201 and comes back as the recorded funding\_source
- e2e/tests/stories/E9-S1.spec.ts::F188: confirming shows the synthetic reference in a snackbar and removes the loan \@AC-08: Picking NEFT-STUB in the UI and confirming shows a NEFT-STUB-&lt;n&gt; reference in a snackbar and removes the loan from the pending list. It does not check the released amount

Audit cost: $0.7266

## AC-09

> Given an active loan, when a repayment is posted, then outstanding principal falls and the bucket is recalculated per BR-13

Specs: repayment\_spec.md

- backend/tests/acceptance/test\_ac09\_repayment\_bucket.py::test\_ac09\_emi\_payment\_lowers\_principal\_and\_clears\_the\_bucket: On a seeded ACTIVE loan, posting one EMI drops outstanding principal from 100000.00 to 92115.12 and moves the bucket from DPD\_60 to (0, CURRENT). It also checks the interest-first split and the REPAYMENT\_POSTED audit entry.
- backend/tests/acceptance/test\_ac09\_repayment\_bucket.py::test\_ac09\_partial\_payment\_leaves\_the\_loan\_in\_its\_recalculated\_bucket: A partial payment re-buckets a stale DPD\_60/39-day loan to (8, DPD\_30) under BR-13. Principal stays at 100000.00 because the payment only covers interest.
- backend/tests/unit/service/test\_repayment\_service.py::test\_full\_emi\_pays\_interest\_then\_principal: (Untagged; only its assertion lines were seen.) After a full EMI, outstanding principal is 92115.12 and the loan is (0, CURRENT).
- backend/tests/unit/service/test\_repayment\_service.py::test\_bucket\_is\_recalculated\_after\_each\_posting: (Untagged; only its assertion lines were seen.) A stale DPD\_60/39-day loan is recalculated to (8, DPD\_30) after each posting.
- backend/tests/unit/service/test\_repayment\_service.py::test\_clearing\_every\_overdue\_instalment\_returns\_the\_loan\_to\_current: (Untagged; only its assertion lines were seen.) Paying off every overdue instalment takes a DPD\_60 loan back to (0, CURRENT).
- e2e/tests/stories/E9-S2.spec.ts::F192: posting the EMI shows interest, principal, new outstanding principal and bucket \@AC-09: The Operations UI posts an EMI and gets a 201. The screen shows the same new outstanding principal and bucket as the loan API. It does not check that principal went down or which bucket is correct.
- e2e/tests/stories/E9-S3.spec.ts::F196: paying one EMI shows the allocation and refreshes outstanding principal and bucket \@AC-09: An applicant pays one EMI. The API's outstanding principal is no longer the pre-payment value, and the summary card shows the new principal and bucket from the API. It checks that principal changed, not that it fell.

Audit cost: $0.7930

## AC-10

> Given applications exist, when an Admin filters by status or product and overrides an AUTO\_REJECT with comment and reason code, then the list filters correctly and the override is audited

Specs: admin\_spec.md

- backend/tests/acceptance/test\_ac10\_admin\_override.py::test\_ac10\_admin\_override\_sends\_an\_auto\_rejected\_application\_to\_underwriting: status=AUTO\_REJECTED lists exactly the rejected app; override with reason+comment returns OVERRIDDEN, stores an OVERRIDE decision, writes one DECISION\_OVERRIDDEN audit entry (actor, entity, original decision, reason code, policy version)
- backend/tests/api/test\_admin.py::test\_ac1\_status\_and\_product\_filter\_returns\_only\_matching\_items: status+product filter returns only the PERSONAL AUTO\_REJECTED app and leaves out VEHICLE and approved apps, with a separate negative check for each filter
- backend/tests/api/test\_admin.py::test\_ac1\_status\_is\_repeatable: repeated status params return the union of the matching states
- backend/tests/api/test\_admin.py::test\_ac2\_override\_returns\_200\_with\_state\_overridden: override response holds admin\_id, original\_outcome, reason\_code, trimmed comment and policy\_version; status=OVERRIDDEN filter then lists the app
- backend/tests/unit/service/test\_admin\_service.py::test\_override\_moves\_to\_overridden\_and\_stores\_override\_and\_decision: Override record stores reason\_code, comment, original decision and policy version; adds exactly one audit entry and one state-history row
- backend/tests/unit/service/test\_admin\_service.py::test\_override\_audits\_admin\_original\_decision\_reason\_and\_policy\_version: audit entry action DECISION\_OVERRIDDEN with actor/role, entity, original decision and id, reason code, policy version, before/after state
- backend/tests/unit/service/test\_admin\_service.py::test\_audit\_entry\_does\_not\_carry\_the\_free\_text\_comment: the free-text comment is kept out of the audit entry (by design); the comment is stored on the Override and Decision records
- e2e/tests/stories/E10-S4.spec.ts::F211: status and product filters update the rows and the URL query parameters \@AC-10: UI status and product filters update the URL and the row count; filtered rows show 'Auto rejected'; Clear filters restores all rows
- e2e/tests/stories/E10-S4.spec.ts::F214: confirming marks the row Overridden and shows a snackbar \@AC-10: confirming an override with a reason code and comment marks the row Overridden, removes the Override button, shows a snackbar, and the API reports OVERRIDDEN

Audit cost: $0.8166
