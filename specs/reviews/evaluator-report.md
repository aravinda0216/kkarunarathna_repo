# Evaluator Report: Group B (Gate 4 + Gate 5), iteration 4 (after self-heal attempt 2)

- Evaluated: 2026-12-12T18:45:00Z
- Contract: sprint-contracts/group-B.json
- Verification mode: no app needed. Group B has no api, playwright or design checks.
- **Overall verdict: PASS.** All contract checks pass. EVAL-PII-02 and EVAL-ROBUST-01 from eval-failures-003.json are resolved. The remaining advisories do not block.

## Gate 4: architecture

| Check | Result |
|---|---|
| files_must_exist + files_must_exist_command | PASS, none missing, exit 0 |
| A-B01..A-B05 | PASS, all exit 0 |
| S-B01..S-B06 | PASS, all exit 0 (S-B01/02/05/06 print their OK lines) |

## Gate 5: test_checks (each command run exactly as written, from the repo root)

| Check | Result | Evidence |
|---|---|---|
| T-B01 | PASS | 41 passed |
| T-B02 | PASS | PROBE OK settings |
| T-B03 | PASS | PROBE OK logging 11 records (the full child-process probe, as written) |
| T-B04 | PASS | PROBE OK masking |
| T-B05 | PASS | src/config TOTAL 116 stmts / 32 branches, 100% |
| T-B06 | PASS | 40 passed |
| T-B07 | PASS | PROBE OK policy_document |
| T-B08 | PASS | PROBE OK policy_validation |
| T-B09 | PASS | 100% |
| T-B10 | PASS | 10 passed |
| T-B11 | PASS | PROBE OK emi |
| T-B12 | PASS | 1000 passing, max_examples=1000 grep satisfied |
| T-B13 | PASS | PROBE OK invariant 1000 examples |
| T-B14 | PASS | 2 passed |
| T-B15 | PASS | the float-literal mutant is caught (1 failed, as expected); the check exits 0 |
| T-B16 | PASS | the float() mutant is caught (1 failed, as expected); the check exits 0 |
| T-B17 | PASS | PROBE OK no-float |
| T-B18 | PASS | PROBE OK loan_figures api |
| T-B19 | PASS | 100% on all three files |
| T-B20 | PASS | 210 passed |
| T-B21 | PASS | 309 passed, nothing skipped or xfailed, coverage >= 80% |
| T-B22 | PASS | uv sync --frozen, ruff check/format and mypy --strict are clean |

## Independent PII / robustness probe

Two probes were run from backend/ with PYTHONPATH=. : the original pii_probe.py (32 cases) and a new pii_probe2.py (28 cases). Every output line was parsed and scanned for the raw PAN (case-insensitive) and for 12-digit runs (with space, hyphen or no separator).

- **EVAL-PII-02 resolved.** A float Aadhaar is redacted everywhere it was tried:
  - in extras, including nested dict/list values, negatives and float dict keys
  - inside a tuple inside a set
  - as a %s, %.0f or %d argument
- Decimal('123456789012') and Decimal('123456789012.50') inside a tuple inside a set are redacted.
- Fraction, complex, range, an int subclass with a custom __str__, and str subclasses are redacted.
- Numpy-like objects whose custom __str__ contains PII are redacted. An object with a clean __str__ but a PII __repr__ logs its clean str in extras and has its repr redacted under %r.
- An object whose __str__ raises becomes "<unprintable>", including when nested.
- **EVAL-ROBUST-01 resolved.** A self-referencing dict, a self-referencing list and mutually-referencing dicts inside a tuple all log once, with "<recursive>" placeholders. Nothing is raised to the caller.
- Legitimate values stay as they were: int 2500000, -3, 12 and 120 stay ints; 150000.5 and 13.5 stay floats; booleans and null are preserved; Decimal renders as "8884.88", same as before.
- Except for the advisory cases below, every line is valid JSON.

### Advisories (non-blocking, same standard as iteration 3)
1. A dict key whose __str__ raises (extra={"m": {BadKey(): 1}}) makes log.info() raise RuntimeError into the caller. The cause is the unguarded `str(key).lower()` in the dict-comprehension filter in backend/src/config/masking.py `_mask`. This contradicts the "Never raises" docstring. The case is contrived and leaks no PII.
2. A dict key that is clean but not JSON-serialisable (extra={"m": {Decimal("1.5"): 1}}) raises TypeError at json.dumps (logging_config.py:54). The stdlib catches it: the record is dropped and a "--- Logging error ---" traceback goes to stderr. No PII is leaked.
3. float NaN/Infinity in extras are emitted as bare NaN/Infinity. Python accepts these, but they are not valid JSON under RFC 8259.
4. Carried over from earlier: hyphenated Aadhaar (1234-5678-9012) and lowercase PAN are not redacted. Both are outside the literal AC patterns.

## Per-feature verdict
F006, F007, F008, F009, F010, F054, F055, F056, F057, F058, F144, F145, F146, F147, F148: PASS. features.json was updated for these IDs only.
