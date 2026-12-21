# e2e/ (Playwright)

- Projects: `applicant-360px` and `staff-1280px` run every spec; `journeys` runs
  `tests/stories/E11-S4.spec.ts` alone (it changes global state).
- Commands: `npm test` · `npm run test:journeys` · `npx playwright test --grep @AC-NN`.
- Specs: `tests/stories/<story-id>.spec.ts`; visual snapshots in `tests/visual/`.
- Tag acceptance tests with the AC ID at the end of the title: `test('F192: … @AC-09', …)`.
- Sign in with `fixtures/auth.fixture.ts`; run `expectNoSeriousA11yViolations` (`fixtures/axe.ts`)
  on each new screen. Prefer role and label locators over CSS.
- Run against a freshly started backend with `SEED_DEMO_DATA=true`; data is synthetic.
