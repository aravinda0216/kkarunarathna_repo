# Learned Rules
<!-- Monotonic — rules are NEVER deleted. Only add new rules. -->
<!-- Format: Each rule includes Impact, Pattern, Mistake description, Anti-Pattern code, Better Approach code, Rule, and Applied-in fields. See .claude/skills/auto/SKILL.md SECTION 12 for full format. -->

## Rule 1: Redaction and sanitisation must be default-deny and scan what the serializer actually emits

- **Source:** Group B, Story E1-S2, Iterations 2-4 plus follow-up hardening
- **Impact:** 2 failed evaluator runs, 2 self-heal attempts and 1 follow-up fix; PAN/Aadhaar reached logs in clear (compliance-critical), and log calls crashed or dropped records
- **Pattern:** Masking code that allowlists "safe" types or scans a different text form than the one written out (str() vs repr()/json rendering, values but not keys, one separator format only)

### Mistake
mask_pii returned unhandled types unchanged, then explicitly passed floats through as "safe". The JSON formatter stringified those values (default=str) after redaction ran, so set/bytes/object/int/float values and dict keys leaked. Later, an int subclass with a misleading __str__ leaked because json emits int.__repr__, not __str__. Cyclic containers and keys whose str() raised made the log call itself raise.

### Anti-Pattern (Avoid This)
```python
def mask_pii(value):
    if isinstance(value, str):
        return redact_text(value)
    if value is None or isinstance(value, bool | float):  # "safe" allowlist
        return value
    return value  # unknown types pass through, formatter str()s them later

json.dumps(payload, default=str)  # renders text that was never scanned
```

### Better Approach
```python
def mask_pii(value, _seen=frozenset()):
    if value is None or isinstance(value, bool):
        return value                                   # only truly PII-free types
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict | list | tuple | set | frozenset):
        if id(value) in _seen:
            return "<recursive>"                       # never raise from a log filter
        ...  # recurse into items AND keys (keys coerced to masked strings)
    text = int.__repr__(value) if isinstance(value, int) else stringify(value)  # what json emits
    redacted = redact_text(text)
    return value if redacted == text else redacted

json.dumps(mask_pii(payload), default=safe_default, allow_nan=False)
```

- **Rule:** Any redaction/sanitisation step (PII masking, secret scrubbing, output escaping) must (1) be default-deny: only None/bool bypass; (2) scan the exact text the serializer will emit, including dict keys and repr() for numbers; (3) accept all separator/case variants of the pattern (e.g. Aadhaar with spaces or hyphens, lowercase PAN); (4) never raise or drop the record (cycle guard, str() fallback "<unprintable>", allow_nan=False with NaN/Infinity as strings). Verify with an adversarial probe that parses every emitted line with a strict JSON parser and greps for raw PII.
- **Applied in:** generator, generator teammates, evaluator, security-reviewer (any code that logs, serialises API responses or error payloads, or masks PAN/Aadhaar — especially E2-S2 audit log, E1-S4 error mapping, E6 documents, E11-S3 PII tests)

## Rule 2: A low-level shortcut must not silently bypass a framework or database guarantee — prove the guarantee holds through every path

- **Source:** Group C (E1-S3, iteration 1) and Group E (E2-S4, iteration 1)
- **Impact:** 2 failed evaluator runs and 2 self-heal cycles; both defects passed every contract check and were caught only by independent probes. Group C: INSERT OR REPLACE rewrote/deleted rows in all 6 append-only tables (forged audit entry, silently deleted ACTIVE policy). Group E: app.dependency_overrides ignored on every route, so tests and port fakes would silently hit real dependencies.
- **Pattern:** Reaching under a framework's normal API (raw route lists, raw SQL conflict clauses, connection-level settings) to satisfy a check, without verifying that the framework's invariants still hold on that path

### Mistake
Group C relied on DELETE/UPDATE triggers, but SQLite's REPLACE conflict resolution deletes implicitly and fires DELETE triggers only with PRAGMA recursive_triggers=ON. Group E bypassed include_router (to keep routes visible to an inventory check) by extending app.router.routes directly; FastAPI binds the dependency-override provider when it builds the route handler, so the copied routes never consulted app.dependency_overrides.

### Anti-Pattern (Avoid This)
```python
# FastAPI: routes copied in raw — overrides silently ignored
app.router.routes.extend(router.routes)

# SQLite: append-only enforced only by UPDATE/DELETE triggers, recursive_triggers left off
cursor.execute("PRAGMA foreign_keys=ON")
```

### Better Approach
```python
# Use the framework's binding path (or replicate it exactly) and pin the invariant with a test
for route in router.routes:
    app.router.routes.append(_bind_to_app(route, app))   # provider=app, handler rebuilt

@pytest.mark.parametrize("route,dep", every_route_dependency_pair(app))
def test_override_applies(route, dep): ...               # fails if any route ignores overrides

cursor.execute("PRAGMA foreign_keys=ON")
cursor.execute("PRAGMA recursive_triggers=ON")           # REPLACE now fires DELETE triggers
# + test: INSERT OR REPLACE / REPLACE INTO abort on every append-only table
```

- **Rule:** When code relies on a guarantee (append-only, dependency injection/overrides, auth, transactions, validation), (1) prefer the framework's supported API; (2) if you must go lower-level, replicate exactly what the supported path does; (3) add a test that enumerates every path to the guarantee (all routes, all tables, all conflict clauses) and fails if any path bypasses it — and confirm it is red without the fix. Passing the contract is not evidence the guarantee holds.
- **Applied in:** generator, generator teammates, evaluator (probe each guarantee through alternative paths), security-reviewer

## Rule 3: Sprint-contract probes must be dry-run against the real spec text and must derive counts, not hand-type them

- **Source:** Group A (T-A04), Group D (T-D31), Group E (T-E19..T-E22)
- **Impact:** 3 contracts shipped with checks that could not pass as written (25 vs 23 transition pairs; COUNT 10 vs 9 rows actually inserted; split on "**Bureau flag penalties**" vs spec "**Bureau flag penalties:**" -> IndexError in 4 probes). Each needed an orchestrator ruling and a re-run; one led a generator to propose an unnecessary spec amendment.
- **Pattern:** Hand-typed expected totals and hand-copied spec anchors in immutable contracts

### Anti-Pattern (Avoid This)
```python
assert s.execute(text("SELECT COUNT(*) FROM instalment_payments")).scalar() == 10   # typed by hand
section = spec.split("**Bureau flag penalties**")[1]                                  # anchor never tested
```

### Better Approach
```python
expected = len(payments_inserted)                     # derive from what the probe itself created
assert s.execute(text("SELECT COUNT(*) FROM instalment_payments")).scalar() == expected
m = re.search(r"\*\*Bureau flag penalties:?\*\*", spec); assert m, "spec anchor missing"
```

- **Rule:** Contract authors (generator proposing, evaluator finalizing) must (1) derive expected counts from the probe's own data or compute them in code; (2) locate spec sections with tolerant, asserted anchors and run every spec-parsing step against the current spec before finalizing; (3) dry-run every probe's spec-parsing prelude and fail loudly ("anchor missing") rather than with IndexError. Implementers must never edit specs to satisfy a broken probe — report it to the orchestrator.
- **Applied in:** generator (contract proposal), evaluator (contract finalization)
