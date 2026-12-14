# Design critic: E4-S2 Policy Editor (D-G01, re-check after 4118216)

- Date: 2026-12-14
- Screen: `/policy`, signed in as Priya Nair (Policy manager)
- Viewports: 1280x800 and 360x800
- States: collapsed, panel expanded (Personal Loan), errors (min age 60 / max age 21, auto-reject 760 above auto-approve 750, rate 0), input focus. Publish was not clicked.
- References: `specs/design/mockups/E4-S2.html`, `frontend/src/theme/_truelend-theme.scss`
- Threshold: every criterion >= 7 (`project-manifest.json` `design_score_threshold`)

## Scores

| Criterion | Score | Pass (>= 7) |
|---|---|---|
| Design quality | 8 | yes |
| Originality | 8 | yes |
| Craft | 8 | yes |
| Functionality | 8 | yes |

**Verdict: PASS.** The field-height defect that kept craft at 6 is gone. Two of the three minor notes are fully fixed. The third (separator at a wrap) is partly fixed, as described below.

## Verification of 4118216

### 1. Outlined-field heights: fixed
`align-items: start` on `.fields` (`product-panel.component.scss:160`). Measured `.mat-mdc-text-field-wrapper` heights for the Personal Loan panel:

| State | Eligibility row | Loan terms row | Score cut-offs row |
|---|---|---|---|
| 1280 expanded | 56 / 56 / 56 / 56 | 56 / 56 / 56 / 56 / 56 | 56 / 56 |
| 1280 min age 60, max age 21 | 56 / 56 / 56 / 56 | 56 / 56 / 56 / 56 / 56 | 56 / 56 |
| 1280 + auto-reject 760, rate 0 (3 errors) | 56 / 56 / 56 / 56 | 56 / 56 / 56 / 56 / 56 | 56 / 56 |
| 360 (one column), all states | 56 each (276 px wide) | 56 each | 56 each |

Every box is 222 px wide at 1280. The Vehicle and Education panels also measure 56 px everywhere. Hints and errors now sit below their box, and a two-line hint ("Shown on the applicant catalogue") or two-line error no longer stretches the boxes next to it.

### 2. Status pill vs chevron: fixed
The pill's right edge is at 1216 px and the chevron's left edge is at 1228 px, so there is a 12 px gap in every panel and state at 1280 (`product-panel.component.scss:46`).

### 3. Header separator at 360 px: partly fixed
No line ends on a dot any more. But the separator now travels with the term after it (`product-panel.component.html:15-16`, `.term` at `product-panel.component.scss:82-87`), so the wrapped second line *starts* with one: "• 12–60 months" (the term is at left 30 px, the same left edge as "13.50% p.a."). A leading bullet reads better than a trailing one, but it is still a separator with nothing before it on its line. (Minor.)

### 4. Truncated chip tooltip: fixed
Every `mat-chip-row` has `title` set to the full label (`required-documents-chips.component.html:5`). At 360 px "Bank statement (last 6 mo…" still shows an ellipsis, and the full text is now available on hover and to assistive tech through the remove button's aria-label.

## Criteria

### Design quality: 8
The Ledger language is applied consistently:
- A navy gradient hero with a copper eyebrow, a large tabular "v1" in a glass stat card, and a fine grid texture.
- White sheets with a navy margin rule that turns red on error.
- Dashed section rules with copper eyebrows.
- A sticky publish bar with a copper top rule.

Now that the form grid is regular, each section reads as a clean row of equal boxes. That was the one thing holding this back. The score is not 9 because field chrome is stock Material outline and the 1280 eligibility row leaves a visible empty fifth column.

### Originality: 8
The screen goes well past stock Material and the mockup:
- A live summary line in each header (rate, amount range, tenure).
- A status pill for each panel.
- A red, grey and green score band with a legend.
- Numbered document chips.
- The hero stat card.

Inputs and chips use default Material shapes.

### Craft: 8
Good work:
- Every outlined box is 56 px in every row and state (see the table above).
- Tabular figures in the inputs and the header summary.
- Consistent copper eyebrows and dashed rules.
- Errors show in the error colour with a red label and outline, and a thicker red outline on focus.
- A 12 px pill-to-chevron gap.
- No horizontal overflow at either width (`scrollWidth` 360 and 1280).
- The success green (`--tl-success` #1d6a39) is used consistently, including in the shared status chips, by decision.

Remaining deductions:
- (Minor) At 360 px the header terms wrap with a leading "•" on the second line (`product-panel.component.html:15-16`, `product-panel.component.scss:82-87`). Suggested fix: clip the line-start separators. Give `.terms` `overflow: hidden`, and give each `.term` a negative left margin equal to the separator width plus the gap, with the separator drawn inside that margin. Then a separator at the start of a line falls outside the clip box. Alternatively, put the amount range and tenure on their own line below 600 px.
- (Minor) When a panel header is hovered, the grey hover background matches the pill container, so the "No errors" pill loses its outline (`product-panel.component.scss:113`, `.status-ok`). The mockup's pale-green `.st-ok` container (#dff1e5) would avoid this and also match the mockup.
- (Minor) The chip `title` tooltip does not help on touch devices at 360 px, where the truncation happens. Consider letting `.doc-label` wrap to two lines when it is in a chip grid narrower than about 320 px.

### Functionality: 8
- Pre-filled values for all three products, and the first panel opens on load.
- Inline errors appear on blur with clear wording.
- The panel border turns red, and the header shows an error count ("1 error", then "3 errors").
- The sticky bar summarises the problem ("3 fields need attention. Publish is disabled until every error is fixed."), and Publish is disabled.
- The header summary updates live ("0% p.a.").
- The score band hides while the cut-offs are invalid.
- At 360 px the layout is one column and the publish bar has a full-width button.

Minor issues:
- The cross-field age error marks only Minimum age; Maximum age gets no red outline.
- On a 360x800 viewport the sticky bar takes about 120 px.

## Screenshots (this directory, overwritten for this pass)
- `E4-S2-collapsed-1280.png`, `E4-S2-collapsed-360.png`: all panels collapsed (full page)
- `E4-S2-expanded-1280.png`, `E4-S2-expanded-360.png`: Personal Loan expanded (full page)
- `E4-S2-errors-1280.png`, `E4-S2-errors-360.png`: the three error cases, Publish disabled (full page)
- `E4-S2-viewport-top-1280.png`, `E4-S2-viewport-top-360.png`: first viewport with the panel expanded
- `E4-S2-viewport-bottom-1280.png`, `E4-S2-viewport-bottom-360.png`: scrolled to the bottom in the error state

Note: in the full-page captures, the sticky publish bar is drawn at the position of the original viewport. That is an artefact of the capture, not a layout bug. The grey header in `E4-S2-collapsed-1280.png` (Personal) and `E4-S2-viewport-bottom-360.png` (Education) is the hover state left by the pointer.
