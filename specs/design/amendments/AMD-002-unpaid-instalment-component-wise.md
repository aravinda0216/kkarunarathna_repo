# AMD-002 — E7-S2 AC3: "unpaid" is component-wise, matching data-models 3.16

| Field | Value |
|---|---|
| Status | Ratified by planner, 2026-12-12 (group D; follows evaluator ruling 3 in `sprint-contracts/group-D.json`) |
| Affects | E7-S2 AC3, E8-S1 AC1, F151 (text only) |
| Files changed | `data-models.md` (3.16 note, derived-figures table), `system-design.md` (`loan_figures` row, DPD rule), stories E7-S2 / E8-S1, `features.json` and its copy `specs/features.json` (F151 description and steps) |

## 1. Problem

E7-S2 AC3 said `unpaid_instalments(loan_id)` returns instalments "whose paid interest + principal < emi". `data-models.md` section 3.16 (authoritative) and `loan_figures.is_settled` define an instalment as **settled** when `sum(interest_paid) >= interest` AND `sum(principal_paid) >= principal`. The two rules give different answers in one case: the interest component is wholly or partly unpaid while the principal component is overpaid by at least the shortfall. The story wording calls that instalment paid; the data model calls it unpaid.

## 2. Change (text only, no behaviour or schema change)

**Rule.** An instalment is **settled** when its summed `interest_paid` is at least its `interest` and its summed `principal_paid` is at least its `principal`. Otherwise it is **unpaid**. An overpaid component never covers a shortfall in the other. Every use of "unpaid instalment" in the specs means "not settled" under this rule, including `unpaid_instalments`, DPD/bucket (BR-13, E8-S1), `next_due_date` and `total_overdue`.

E7-S2 AC3 now reads:

> Payment progress is tracked in InstalmentPayment rows (instalments are never edited), and `unpaid_instalments(loan_id)` returns the instalments that are not settled, ordered by due_date. An instalment is settled when its summed `interest_paid` is at least its `interest` and its summed `principal_paid` is at least its `principal` (data-models 3.16); an overpaid component does not cover a shortfall in the other. _(features: F151)_ _(amendment AMD-002)_

- E8-S1 AC1 and the data-models / system-design references to "oldest unpaid instalment" now point to the 3.16 rule.
- F151 description and steps state the rule, and the steps include the divergent case that evaluator check T-D31 already asserts.

## 3. Rationale

The implementation follows data-models 3.16 and the shipped `loan_figures.is_settled`. When the evaluator finalised the group D contract it ruled the design authoritative (ruling 3) and T-D31 asserts the divergent case. This amendment removes the contradiction from the story text so that the acceptance criterion, the data model and the contract all say the same thing.
