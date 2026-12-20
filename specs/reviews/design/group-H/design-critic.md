# Design critic: group H (D-H01..D-H06)

- Date: 2026-12-20
- Run against: backend `SEED_DEMO_DATA=true` on :8000, `ng serve` on :4200 (started and stopped by the critic)
- Viewports: 1280x800 (all), 360x800 (all; staff screens are contracted at 1280 only, 360 noted as extra)
- References: `specs/design/mockups/{E4-S4,E6-S3,E6-S4,E9-S1,E10-S4,E10-S5}.html`, `--tl-*` Ledger tokens, convention of `group-G/design-critic.md`
- Threshold: every criterion >= 7
- Data: seed + 3 approved loans, 1 DOCS_PENDING app with a rejected document, 1 submitted application, 1 published policy v2, loans then disbursed. Applicant 2 has seeded applications, so the Track empty state could not be produced (not scored).

## Scores

| Story | Design quality | Originality | Craft | Functionality | Verdict |
|---|---|---|---|---|---|
| D-H01 E4-S4 publish dialog + history | 8 | 8 | 8 | 8 | PASS |
| D-H02 E6-S3 Apply | 8 | 8 | 7 (was 6) | 8 | PASS (re-scored after a616a4e) |
| D-H03 E6-S4 Track | 8 | 8 | 7 | 8 | PASS |
| D-H04 E9-S1 Disbursements | 8 | 7 | 7 | 8 | PASS |
| D-H05 E10-S4 Admin applications + override | 8 | 7 | 7 | 8 | PASS |
| D-H06 E10-S5 Portfolio + audit log | 8 | 8 | 7 | 8 | PASS |

Overall: all 6 pass after the D-H02 re-score below (first pass: D-H02 Craft 6). All six are well beyond their mockups (navy gradient hero with copper eyebrow, copper-ruled sheets, tabular figures, icon+text status pills, Indian grouping everywhere); none regress the Ledger language.

## Re-score of D-H02 after a616a4e (2026-12-20): PASS, Craft 7

Measured at 1280 and 360, rest and error states (`E6-S3-form-*.png`, `E6-S3-errors-*.png` overwritten):
- Row pitch at 1280 is 92 px (56 box + 20 subscript + 16 gap): rows at y 377 / 469 / 561. Every subscript wrapper is 20 px and ends at its field's bottom edge (offset 0); the scripted overlap check (any hint box intersecting another field's box) returned none at 1280 and 360, in rest and error states.
- PAN hint is one line ("10 characters, e.g. ABCDE1234F"); the Aadhaar hint "12 digits. Shown masked after submission." also fits one line. Nothing touches the footer divider (last hint ~635, divider ~661).
- Error state: PAN and Aadhaar errors ('Enter a valid PAN, e.g. ABCDE1234F', 'Enter the 12-digit Aadhaar number') sit under their boxes with 16 px before the next label. No horizontal overflow (0 px at both widths).
- P-H02 (`e2e/tests/stories/E6-S3.spec.ts`, backend restarted with SEED_DEMO_DATA=true): 10 passed.
- Remaining nit (does not drop Craft below 7): at 360 the out-of-range warning banner starts ~2 px under the hint text, so hint and banner nearly touch (`E6-S3-errors-360.png`, y~520 and ~695); add 4-8 px margin-top on the banner. The 'Aadhaar' field label in the first-pass shot is spelled "Aadhaar number" correctly.

## Defect that blocked in the first pass (now fixed; kept for the record)

### D-H02 E6-S3 Apply form: hints collide with the next field (Craft 6)
Measured on `/apply` > Personal Loan at 1280 (mat-form-field boxes via getBoundingClientRect):
- Rows of fields are separated by only 4 px (`gap: 4px 16px`, `application-form.component.scss:43`). Each hint sits flush under its box (box bottom 433, hint 433-453) and the next row's box starts at 457. The floating label of "Monthly income" / "Date of birth" (notch at the top border) therefore touches "Between 12 and 60 months" and "Between ₹50,000.00 and ₹15,00,000.00" (visible in `E6-S3-form-1280.png`, y~445-460).
- The PAN hint wraps to two lines ("10 characters, e.g. ABCDE1234F. Shown masked after submission.") and its field is 613 - 537 = 76 px tall while the hint ends at 629: it overflows its own field by 16 px, and its last line ("after submission.") lands on the footer divider at ~625 (`E6-S3-form-1280.png`, y~621). Hint height is not reserved, so a 2-line hint is not accounted for in the grid.
- At 360 the same 4 px gap sits between "Before deductions for existing EMIs" and the Date of birth label (`E6-S3-errors-360.png`), and error text sits 3-4 px above the next label (PAN error vs "Aadhaar number").
Fix hints: raise the row gap to >= 16-20 px (`application-form.component.scss:43`, e.g. `gap: 16px 16px`), shorten the PAN hint to one line ("e.g. ABCDE1234F") or move "Shown masked after submission" to the form footer, and/or use `subscriptSizing: 'dynamic'` so the field box grows with a 2-line hint.
Other Craft deductions are minor: the `₹` prefix on Loan amount sits left of a label that is not floated until focus, so the label reads "₹ Loan amount*" at rest; only Monthly income has a prefilled value that looks like data (85000.00), while the amount fields are empty.

Everything else in this story is strong: the 3-step hero stepper, receipt sheet with masked PAN/Aadhaar (XXXXX0000X, XXXX XXXX 0000), status pill, upload list with "0 of 4 documents uploaded", warning banners for out-of-range amount/tenure with a clear "you can still submit" message, no horizontal overflow at 360 (scrollWidth 360), tap targets 36 px (nav) / 44+ (buttons).

## Per-story detail

### D-H01 E4-S4 Publish dialog + history (1280): 8/8/8/8
- Publish dialog (`E4-S4-dialog-1280.png`, `-dialog-error-1280.png`, `-dialog-filled-1280.png`): states the new version number, required multiline note, error "A change note is required" with red outline, Publish disabled until valid. Success snackbar "Published version 2".
- History (`E4-S4-history-1280.png`): hero with a large v2 stat card, copper-tinted active row, "Current" vs "View v1" actions, Active/Superseded pills. Read-only version (`E4-S4-version-readonly-1280.png`): lock banner "Version 1 (Superseded): read-only", disabled fields, tab stays on History with a Back link. Richer than the mockup (adds the stat card, score band, numbered doc chips).
- Minor (not blocking): this dialog has no copper eyebrow while the other two Group H dialogs do ("STUB RELEASE", "AUDITED ACTION"); the history page's "Reason codes" tab from the mockup is absent. At 360 the History table overflows the viewport by 427 px (`E4-S4-history-360.png`; out of contract, staff screen).

### D-H02 E6-S3 Apply: 8/8/6/8 (see blocking defect)
Catalogue (`E6-S3-catalogue-1280.png`): three equal cards with a navy top arc, copper eyebrow, large copper rate, dl rows with Indian grouping, full-width Apply. Stronger than the mockup (compact right-aligned pill buttons). Errors (`E6-S3-errors-360.png`): per-field red labels and messages, warning banners that explain the consequence.

### D-H03 E6-S4 Track: 8/8/7/8
List + detail (`E6-S4-detail-reupload-1280.png`): applications as left-ruled cards with status pills, selected card tinted copper; vertical timeline with green done steps, copper current step and grey future steps ("Not yet reached"), "Action needed" banner, Decision and Documents sheets, "Why it was rejected" block and a Re-upload button on the one rejected document. At 360 (`E6-S4-detail-reupload-360.png`) the list stacks above the detail; selecting a card scrolls to the detail (scrollY 0 to 2068, `E6-S4-after-select-viewport-360.png`), so the stacked layout is workable. No horizontal overflow.
- Craft 7 (minor): at 360 the document row is dense (name, size, pill and a full-width-ish Re-upload wrap onto 4 lines); every timeline timestamp reads "20 Dec 2026, 20:44 UTC" with no relative cue (seed artefact); the page needs 17 cards before the detail on mobile (`track.page.scss` list, consider showing the 5 most recent plus "Show all").
- The Track empty state was not reachable with seeded users (all have applications), so it is unscored.

### D-H04 E9-S1 Disbursements (1280): 8/7/7/8
List (`E9-S1-list-1280.png`), dialog (`E9-S1-dialog-error-1280.png`: read-only release amount, required funding source with error, Cancel/Confirm), post-confirm snackbar with synthetic reference, empty state with archive icon (`E9-S1-empty-1280.png`). Matches the mockup columns and adds mono loan/application ids.
- (Craft) The table `<caption>` "Loans in state Approved, oldest approval first" renders at 12 px (`_ledger-table.scss:24-29`, body-small) in grey, above the header row; the mockup shows it as a 14 px bold card title. It reads as an afterthought.
- (Craft) Two nav items are both underlined in copper in the header (Repayments & EOD and Disbursements); the active one is distinguished only by a fill, so the nav has two "active-looking" tabs.
- (Craft) A thin 1 px grey rule, about 120 px wide, appears at the bottom-left edge of the table card (under the Loan column; `E9-S1-list-1280.png` y~426, also in `E10-S4-list-1280.png` y~1680). It is likely the `.table-scroll` / `tbody tr:last-child td` edge in `_ledger-table.scss:13-50`.
- Page title is 24 px here versus 28 px on applicant screens, 32 px on policy (inconsistent staff H1 scale, not a mockup requirement).

### D-H05 E10-S4 Admin applications + override (1280): 8/7/7/8
List (`E10-S4-list-1280.png`) with status/product selects, Clear filters, "27 applications" count, Override only on Auto rejected rows; filtered view (`E10-S4-filtered-1280.png`); override dialog (`E10-S4-dialog-error-1280.png`): copper-ruled summary of application, applicant, original decision pill and pinned policy, reason code select and 10-char comment both with errors, audit explanation, Confirm disabled. Clearer and more informative than the mockup, which shows raw enum values (MANUAL_REVIEW etc.); this build uses readable labels.
- Craft: Override rows are 61 px while others are 47 px, so row rhythm jumps (button height vs row padding, `applications-list.page.scss`). The row hover tint skips the first (Application) column on the hovered row (`E10-S4-list-1280.png`, APP-000019), so a row highlight is broken.
- Same stray 1 px rule at the table bottom-left.
- Extra (out of contract): at 360 the page overflows horizontally by 506 px (`E10-S4-360.png`); the table scroller does not contain it.

### D-H06 E10-S5 Portfolio + audit log (1280): 8/8/7/8
Portfolio (`E10-S5-portfolio-1280.png`): three stat cards with navy/copper top rules and 28 px tabular rupee totals, two chart cards with semantic bar colours (green current, copper DPD-60, red DPD-90, navy NPA) each paired with a data table with Total row. The mockup's DPD-30 yellow is replaced by slate; contrast is better. Audit log (`E10-S5-audit-1280.png`): 8 columns, masked identifiers, action filter, "1-50 of 179" pager, 2-line summaries wrap cleanly. Portfolio at 360 stacks to a single column with no page overflow.
- Craft 7: chart labels are 12 px (bucket and product names and rupee values) against 14-16 px elsewhere. The chart caption in the portfolio card is inset 16 px from the table edge (`_ledger-table.scss:24` padding 14px 16px 6px vs the table at x=45), so caption text and table do not share a left edge (`E10-S5-portfolio-1280.png`, caption x~61 vs table x~45). At 360 the data tables clip their last column ("OUTSTANDING PRINCIPAL" values show as "₹" or are cut off) inside a card whose scroller has no affordance (`E10-S5-portfolio-360.png`).
- Functionality: DPD-30 and NPA series colours alone are not distinguishable by hue for colour-blind users, but the adjacent labelled tables carry the data, so no deduction.

## Cross-cutting notes (for follow-up, not blocking except D-H02)
1. Page-title scale: 24/28/32 px for staff screens; settle one staff H1 token.
2. Table card first-column hover and bottom-left rule: one fix in `frontend/src/app/shared/styles/_ledger-table.scss`.
3. Staff screens overflow at 360 (policy history 427 px, admin applications 506 px) and are not in the contract.

## Screenshots (this directory)
E6-S3: `E6-S3-catalogue-{1280,360}`, `E6-S3-form-{1280,360}`, `E6-S3-errors-{1280,360}`, `E6-S3-after-submit-{1280,360}`.
E6-S4: `E6-S4-list-{1280,360}`, `E6-S4-detail-reupload-{1280,360}`, `E6-S4-detail-approved-{1280,360}`, `E6-S4-empty-{1280,360}` (seeded applicant 2 is not empty), `E6-S4-after-select-viewport-360`.
E4-S4: `E4-S4-editor-error-1280`, `E4-S4-dialog-1280`, `E4-S4-dialog-error-1280`, `E4-S4-dialog-filled-1280`, `E4-S4-published-1280`, `E4-S4-history-{1280,360}`, `E4-S4-version-readonly-1280`, `E4-S4-360`.
E9-S1: `E9-S1-list-1280`, `E9-S1-dialog-1280`, `E9-S1-dialog-error-1280`, `E9-S1-after-1280`, `E9-S1-empty-1280`, `E9-S1-360`.
E10-S4: `E10-S4-list-1280`, `E10-S4-filtered-1280`, `E10-S4-dialog-1280`, `E10-S4-dialog-error-1280`, `E10-S4-empty-or-other-1280`, `E10-S4-360`.
E10-S5: `E10-S5-portfolio-{1280,360}`, `E10-S5-audit-{1280,360}`, `E10-S5-audit-filtered-1280`.
