# frontend/ (Angular 21, Vitest)

- Commands (run here): `npx vitest run` (`npm test`) · `npm run test:coverage` · `npm run lint` ·
  `npx tsc --noEmit -p tsconfig.app.json` · `npx ng build --configuration production`.
- TypeScript `strict: true`; no `any`. Dev server on :4200 proxies `/api` to :8000
  (`proxy.conf.json`).
- Tests are co-located `*.spec.ts`; shared fixtures use the `.fixtures.ts` suffix and stay out
  of `tsconfig.app.json`.
- Coverage floor 80% (CI `quality-gate`).
