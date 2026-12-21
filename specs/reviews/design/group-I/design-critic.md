# Design critic: group I (D-I01..D-I04)

- Date: 2026-12-20
- Run against: backend `SEED_DEMO_DATA=true` on :8000, `ng serve` on :4200 (started and stopped by the critic; ports confirmed free afterwards)
- Viewports: 1280x800 and 360x800 for every screen (staff screens are contracted at 1280 only; 360 reported as extra)
- References: `specs/design/mockups/{E4-S3,E7-S5,E9-S2,E9-S3}.html`, `--tl-*` Ledger tokens, convention of `group-H/design-critic.md`
- Threshold: every criterion >= 7
- Data: seed plus 2 fresh manual-review applications (E7-S5), 2 provisioned ACTIVE loans (E9-S2/E9-S3), business date advanced 30 days, EOD run, 5000.00 repayment posted. Screens captured by a throwaway Playwright script (scratchpad, not in the repo).

## Scores

| Story | Design quality | Originality | Craft | Functionality | Verdict |
|---|---|---|---|---|---|
| D-I01 E4-S3 Reason codes + add product | 8 | 7 | 7 (was 6) | 7 | PASS (re-scored after 0c732d0) |
| D-I02 E7-S5 Underwriter workbench | 8 | 7 | 7 | 7 | PASS |
| D-I03 E9-S2 Operations repayments / EOD | 8 | 7 | 7 | 7 | PASS |
| D-I04 E9-S3 Applicant Repay | 8 | 8 | 7 | 8 | PASS |

All four honour the Ledger language (navy gradient hero or copper-ruled sheets, copper eyebrow on dialogs, tabular rupee figures in Indian grouping, icon+text status pills, text buckets not colour-only). Layouts match or exceed the mockups. D-I01 failed Craft (6) in the first pass and passes after commit 0c732d0 (see re-score).

## Blocking defect: D-I01 E4-S3 (Craft 6)

1. Floating label collides with suffix in the empty "New product" form. Measured at 1280 (`E4-S3-newproduct-1280.png`, y~1750): in "Annual interest rate" the label's right edge is x=1171 and the `% p.a.` suffix starts at x=1167 (overlap 4 px), so it reads "Annual interest rate% p.a.". "Minimum tenure" / "Maximum tenure" leave only 9 px / 5 px before `months`; "Minimum monthly income" label touches the right border of its box at 515 after the `₹` prefix. Labels sit unfloated (inside the box) while the suffix is always shown. Fix: float labels always (`floatLabel="always"`) for fields with prefix/suffix, or shorten labels ("Interest rate"), in the product form component (look under `frontend/src/app/features/policy/`, product form SCSS/template for `matSuffix` / `matTextPrefix`).
2. Carried group H nit not fixed: table `<caption>` still computes to 12px / weight 400 (measured on every page with a ledger table; "Reason codes in the draft policy" in `E4-S3-reasoncodes-1280.png`). Mockup shows a 14px bold card title. `frontend/src/app/shared/styles/_ledger-table.scss` (caption rule, ~lines 24-29): set `font: var(--mat-sys-title-small)` or 14px/600, colour `--tl-ink`.
3. Stray 1px grey rule at the bottom-left of every ledger table card is still present (about 130-190 px wide at the card's lower-left, e.g. `E7-S5-queue-1280.png` y~713, `E9-S2-ops-1280.png` y~1141, `E7-S5-detail-1280.png` y~898). Same file, the `.table-scroll` / `tbody tr:last-child` edge.
4. Same-file hover/tint bug still present: the row tint (and the Verified row tint in E7-S5, selected row in E9-S2) skips the first column (`E7-S5-verified-1280.png` ID proof row, `E9-S2-ops-1280.png` LN-000007 row: first cell white, rest grey). Likely the first-column sticky cell background in `_ledger-table.scss`.
5. 360: the reason-code table scrolls inside its card (scrollWidth 760 vs clientWidth 334); Internal description is clipped mid-word and the Customer message and Delete columns are off screen, with no scroll affordance (`E4-S3-reasoncodes-360.png`). Page-level overflow is 0.
6. The sticky Publish bar is 78 px tall and, in full-page captures, floats over rows; on 360 the bar wraps to two lines and takes ~100 px of the viewport. Acceptable but heavy.
Functionality 7: empty message shows "Required" inline under a red outline and disables Publish with "1 field needs attention"; delete is disabled and labelled "Required by engine" on the 7 engine codes; Add reason code and Add product present. Customer-message textareas show only 2 lines and clip longer text (A-OK-01 "...so we can" cut off) with no autosize.

## Re-score of D-I01 after 0c732d0 (2026-12-20): PASS, Craft 7 (all four stories now pass)

Measured at 1280 and 360 (`E4-S3-newproduct-v2-{1280,360}.png`, `E4-S3-reasoncodes-v2-{1280,360}.png`):
- Label/suffix collision fixed: labels always float; label-vs-suffix overlap check returns none at both widths (Annual interest rate label now sits on the top border, `% p.a.` inside the box). Empty product fields now show a floated label with the `₹` prefix and `years`/`months` suffix cleanly.
- Caption is now 14px / 700, `--tl-ink` colour on E4-S3, E7-S5, E9-S2 and E9-S3, left-aligned with its table (offset 0-1 px); the Operations "ACTIVE loans" caption (`caption-operations-1280.png`) reads as a card title. No regression in the other group I tables.
- E4-S2 spot-check (`E4-S3-newproduct-v2-1280.png`, Personal Loan panel): form-field boxes remain 56 px high (the only other heights are the 96/216 px chips and textarea regions), labels float cleanly, hints and "Shown as" text unchanged, no overlap with suffixes. Page overflow 0 at 1280 and 360.
- Playwright `E4-S2.spec.ts` and `E4-S3.spec.ts` against a freshly restarted SEED_DEMO_DATA=true backend: 9 passed, 9 skipped by design (staff-only specs skip the 360 project).
- Still open from the first pass (not blocking, Craft stays 7): stray 1px rule at table bottom-left, first-column row-tint gap, 360 inner-table clipping, inconsistent staff H1 sizes. The caption nit is now fixed.

## Carried group H nits (status)
| Nit | Status |
|---|---|
| Table caption 12px on `_ledger-table.scss` | Fixed in 0c732d0 (14px/700 measured on all four stories) |
| Stray 1px rule at table bottom-left | NOT fixed |
| First-column row tint gap | NOT fixed |
| Two nav items underlined (Operations) | Fixed: only "Repayments & EOD" carries the copper underline in `E9-S2-ops-1280.png` |
| Staff screens overflow horizontally at 360 | Fixed for page level: documentElement overflow is 0 px on all 4 stories at 360 (policy, workbench queue/detail, operations, repay). Tables scroll inside their own cards instead (see per-story notes). |
| Staff H1 scale | Still inconsistent: 32px policy, 24px workbench/operations, 28px applicant at 1280 |

## Per-story detail

### D-I02 E7-S5 Underwriter workbench: 8/7/7/7
Queue (`E7-S5-queue-1280.png`): 7 columns exactly as the mockup (application link, applicant, product, amount, state pill, score, documents verified "0 / 4"), "10 waiting", oldest first. Detail (`E7-S5-detail-1280.png`): Loan request and Assessment sheets side by side, Yes/No bureau flags as text, reason code with internal description, "Decided under Policy v1", masked PAN XXXXX0000X / Aadhaar XXXX XXXX 0000 in mono, per-document Verify/Reject, Decision card with Approve / Request re-upload disabled and hints explaining why, Reject application in red outline. Reject document dialog (`E7-S5-rejectdialog-error-1280.png`) has copper eyebrow "DOCUMENT REVIEW", required reason with "Required" error and disabled confirm; Reject application dialog has "FINAL DECISION" eyebrow, reason code select with the "From policy v1" hint and comment. Verified row shows green Verified pill and disables both buttons.
- Craft 7: queue Score and Documents verified columns are right-aligned with a ~250 px dead gap between Score and the last column; caption 12px; first-column tint; stray rule (see above). At 360 the detail stacks cleanly (`E7-S5-detail-360.png`) but the Documents table clips FILE, UPLOADED and the Verify/Reject buttons off screen inside a scroller with no affordance, so the main actions are unreachable without discovering the horizontal scroll. Out of contract (1280 only), but worth a stacked-row layout for the actions.

### D-I03 E9-S2 Operations: 8/7/7/7
Business date card (current date as 24px stat, last EOD date, run time), Advance by days with helper "Whole number from 1 to 366", inline validation, success line "Business date advanced to 19 Jan 2027" and the header business date follows. End of day card shows processed 8, changes 6, per-bucket count table and a bucket-changes table. Post a repayment: search, ACTIVE loans table with text-plus-icon bucket pills, Select, amount field, allocation result (interest, principal, new outstanding principal, new bucket, next due date) (`E9-S2-posted-1280.png`). Matches the mockup, adds the stat treatment.
- Craft 7: the bucket-count table's header cells are centred while values are right-aligned (CURRENT header vs "1"), so counts sit off-axis from their headers; Business date card ends at y~430 leaving ~400 px of empty column next to the tall EOD card at 1280; result block is plain label/value without the green "success" rule used on the applicant side (E9-S3 has a green left bar); caption 12px.
- 360: no page overflow; ACTIVE loans table is cut after PRODUCT so the Select button is off screen (`E9-S2-posted-360.png` y~1700) and the bucket-count table cuts DPD-90 and NPA. Out of contract.

### D-I04 E9-S3 Applicant Repay: 8/8/7/8
Hero "My loans" with copper eyebrow, loan chooser cards (selected card copper tint), summary card with EMI, outstanding principal, next due date, total overdue, bucket pill text, approved amount; "Make a payment" with EMI hint, `₹` prefix, Pay now; green-ruled "Payment received" panel (amount, to interest, to principal, extra, outstanding principal now, bucket now) and the schedule marks instalment 1 "Partly paid" (`E9-S3-paid-1280.png`). Error state at 360 shows "Amount must be greater than 0" under a red field (`E9-S3-error-360.png`). Zero page overflow at 360, schedule scrolls in its own region as the mockup requires.
- Craft 7: the 5th loan chooser card orphans on a second row at 1280 (4-column grid, `E9-S3-loan-1280.png` y~330); at 360 the schedule scroller cuts mid-column ("PRINCI", "₹7,830") with no fade or hint that there is more; caption-less schedule heading is fine but table cells in the status column are left-aligned while neighbours are right-aligned.
- Small touch targets: 0 interactive elements under 32 px on this page at either width.

## Screenshots (this directory)
E4-S3: `E4-S3-reasoncodes-{1280,360}`, `E4-S3-required-{1280,360}`, `E4-S3-products-{1280,360}`, `E4-S3-newproduct-{1280,360}` (the Add reason code form is at the foot of the reason-codes shots; no separate shot).
E7-S5: `E7-S5-queue-{1280,360}`, `E7-S5-detail-{1280,360}`, `E7-S5-verified-{1280,360}`, `E7-S5-rejectdialog-1280`, `E7-S5-rejectdialog-error-1280`, `E7-S5-rejectapp-1280`.
E9-S2: `E9-S2-ops-{1280,360}`, `E9-S2-bderror-1280`, `E9-S2-eod-{1280,360}`, `E9-S2-amounterror-1280`, `E9-S2-posted-{1280,360}`.
E9-S3: `E9-S3-list-{1280,360}`, `E9-S3-loan-{1280,360}`, `E9-S3-error-{1280,360}`, `E9-S3-paid-{1280,360}`, `E9-S3-other-{1280,360}`.
