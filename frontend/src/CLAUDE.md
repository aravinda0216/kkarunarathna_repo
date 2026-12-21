# frontend/src/app/

Layers: `core/models` (types) → `core/api` (HTTP services) → `core/state` (signal stores) →
`features/*` and `layout/*` (UI). `shared/` holds pipes, components and utils usable by any
UI layer. A feature never imports another feature.

- Money arrives as string-encoded decimals. Keep it a string; display with the `inrMoney`
  pipe and validate or compare with `shared/util/decimal-string.ts`. No float arithmetic on
  money.
- PAN and Aadhaar are shown only through the `maskPan` / `maskAadhaar` pipes.
- Dates shown to users use `shared/util/date-format.ts` and the business date from
  `core/state/business-date.store.ts`, never `new Date()` for business logic.
- Standalone components, `inject()`, and signals for state. HTTP goes through `core/api`
  services only.
- Applicant screens must work at 360px wide; staff screens at 1280px.
