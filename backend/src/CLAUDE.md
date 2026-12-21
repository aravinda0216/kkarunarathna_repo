# backend/src/ (layered application code)

Layers, lowest to highest: `types` → `domain` → `config` → `repository` → `service` → `api`
(→ `main`). A module may import only from its own layer or lower. Enforced by
`tests/architecture/test_layering.py`, import-linter (`uv run lint-imports`, contracts in
`pyproject.toml`) and the `check-architecture` hook.

| Folder | Holds | May import |
|--------|-------|------------|
| `types/` | Pydantic models, enums, `Money`, errors, policy schema, validation vocabulary | stdlib, pydantic |
| `domain/` | pure business rules: eligibility, underwriting, policy validation, repayment, delinquency (see `domain/CLAUDE.md`) | stdlib, pydantic, `types` |
| `config/` | settings, constants, scoring bands, masking, logging | `types` |
| `repository/` | SQLAlchemy models, repositories, stub adapters, policy migration runner | `types`, `config` |
| `service/` | business logic and orchestration (see `service/CLAUDE.md`) | `types`, `config`, `repository` |
| `api/` | routers (controllers), request/response schemas, middleware | all lower layers |

- Money: `Money`/`Decimal` only, quantised to `0.01` with `ROUND_HALF_UP`; strings in JSON.
- Time: the simulated business clock (`ClockService`), never `datetime.now()` / `date.today()`
  (`test_no_wall_clock.py`).
- Never log PAN, Aadhaar or free text unmasked; use `config/masking.py`.
- Product, eligibility and pricing values come from the policy document, never literals.
