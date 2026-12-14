# Design critic: E4-S2 Policy Editor (D-G01, re-check after 120f328)

- Date: 2026-12-14
- Screen: `/policy`, signed in as Priya Nair (Policy manager)
- Viewports: 1280x800 and 360x800
- States: collapsed, panel expanded (Personal Loan), errors (min age 60 / max age 21, auto-reject 760 above auto-approve 750, rate 0). Publish was not clicked.
- References: `specs/design/mockups/E4-S2.html`, `frontend/src/theme/_truelend-theme.scss`
- Threshold: every criterion >= 7 (`project-manifest.json` `design_score_threshold`)

## Scores

| Criterion | Score | Pass (>= 7) |
|---|---|---|
| Design quality | 8 | yes |
| Originality | 8 | yes |
| Craft | **6** | **no** |
| Functionality | 8 | yes |

**Verdict: FAIL.** Craft is still below 7 because the field-height defect is still there. Commit 120f328 fixed a different cause.

## What 120f328 fixed

1. **Success green: fixed.** `--tl-success` now computes to `#1d6a39` at runtime (`_truelend-theme.scss:68`). The "No errors" check icons, the "All products pass validation" icon and the Approve zone and legend swatch are all the mockup green.
2. **Uniform field heights: not fixed.** `white-space: nowrap` on `.affix` (`product-panel.component.scss:157-160`) works: the suffix spans are 19 px tall and on one line. But the suffix wrapping was never the cause. Outlined-box heights measured at 1280 px (the `.mat-mdc-text-field-wrapper` box):

| Row | Field box heights (px) |
|---|---|
| Eligibility | Product name 56, Min monthly income 72, Minimum age 92, Maximum age 92 |
| Loan terms | Min amount 56, Max amount 56, Min tenure 76, Max tenure 76, Annual rate 76 |
| Score cut-offs | Auto-approve 56, Auto-reject 72 |

In the error state it moves around: Minimum age shrinks to 56 because it now shows an error line, while Maximum age stays at 92. See `E4-S2-expanded-1280.png` and `E4-S2-errors-1280.png`: the "years" and "months" boxes are clearly taller than their neighbours.

**Root cause:** `.fields` is a CSS grid with the default `align-items: stretch` (`product-panel.component.scss:145-150`). The form fields use `subscriptSizing="dynamic"` (`product-panel.component.html:31`), so the hint or error area only takes space when there is text in it. Each grid row is as tall as its tallest field plus subscript: Product name's hint "Shown on the applicant catalogue" wraps to two lines at 222 px. Fields with no hint get stretched to that row height, and Material's flex layout grows the outlined box itself, not the empty space below it. Fields with a one-line hint grow part of the way (72 or 76 px).

**Fix:** add `align-items: start;` to `.fields` (`product-panel.component.scss:145`). Every outlined box is then 56 px and the hints and errors sit below. Optionally shorten the Product name hint or let the eligibility row be wider so the hint stays on one line. A good regression guard is an e2e or unit assertion that every `.mat-mdc-text-field-wrapper` inside a `.fields` row has the same height. At 360 px the grid has one column, so this defect does not show there. All boxes are 56 px at that width.

## Criteria

### Design quality: 8
The Ledger language is applied consistently: a navy gradient hero with a copper eyebrow and a large tabular "v1" in a glass stat card, white sheets with a navy margin rule that turns red when the panel has errors, dashed section rules with copper eyebrows, and a sticky publish bar with a copper top rule. The palette is restrained and matches the tokens. The hierarchy runs clearly from page title to product name to section eyebrow to field. It is held back from 9 only by the uneven field boxes, which break the form grid's rhythm.

### Originality: 8
The screen goes well past stock Material and the plain mockup. It has a summary line in each panel header (rate, amount range, tenure) that updates live, a per-panel status pill, a red, grey and green score band with a legend that shows the cut-offs as a picture, and numbered document chips. The hero card's fine grid texture is a brand touch. Field chrome is still default Material outline.

### Craft: 6
Good work:
- Tabular figures in inputs and the header summary.
- Consistent copper eyebrows.
- Error text in the error colour, plus a red label and outline.
- No horizontal overflow at 360 px (scrollWidth 360) or 1280 px.
- The success green now matches the mockup.

Deductions:
- **(Major) Uneven outlined-box heights at 1280 px.** Boxes are 56, 72, 76 and 92 px within the same rows, as described above. This is the defect the last evaluation flagged, and it is still present (`product-panel.component.scss:145-150`).
- (Minor) The status pill butts against the expansion chevron with no gap: "No errors" and "3 errors" touch the chevron at 1280 px. `.head` (`product-panel.component.scss:39-46`) needs right padding or margin, for example `margin-right: 8px`.
- (Minor) At 360 px the header's term separators can end a line. "₹50,000.00 – ₹15,00,000.00 •" wraps with the dot left hanging (`product-panel.component.html:10-13`). Hide a separator at a wrap, or put each term and its dot in one nowrap unit.
- (Minor) At 360 px the "Bank statement (last 6 mo..." chip is cut off with an ellipsis. That is acceptable, but no tooltip or title shows the full text (`required-documents-chips.component.*`).
- (Minor) The "No errors" pill is neutral grey with a green icon. The mockup's `.st-ok` uses a pale green container `#dff1e5` with green text. This is a deliberate quieter choice, so no deduction beyond noting it.

### Functionality: 8
- Pre-filled values for all three products.
- Inline field errors appear on blur with clear wording.
- The panel border turns red and the header shows an error count ("3 errors").
- The sticky bar summarises the problem ("3 fields need attention. Publish is disabled until every error is fixed.") and Publish is disabled.
- The score band and legend hide while the cut-offs are invalid instead of drawing something misleading.
- The header summary updates live ("0% p.a.").
- At 360 px the layout drops to one column, the toolbar restacks, and the sticky bar stays usable with a full-width Publish button.
- Minor: on a short 360x800 viewport the sticky bar takes about 120 px and covers the panel header area on first render. The cross-field age error is shown only under Minimum age, while Maximum age gets no red outline, so it is less obvious that the pair is the problem.

## Screenshots (this directory)
- `E4-S2-collapsed-1280.png`, `E4-S2-collapsed-360.png`: all panels collapsed (full page)
- `E4-S2-expanded-1280.png`, `E4-S2-expanded-360.png`: Personal Loan expanded (full page)
- `E4-S2-errors-1280.png`, `E4-S2-errors-360.png`: the three error cases, Publish disabled (full page)
- `E4-S2-viewport-top-1280.png`, `E4-S2-viewport-top-360.png`: first viewport with the panel expanded
- `E4-S2-viewport-bottom-1280.png`, `E4-S2-viewport-bottom-360.png`: scrolled to the bottom in the error state

Note: in the full-page captures, the sticky publish bar is drawn at the position of the original viewport. That is an artefact of the capture, not a layout bug.
