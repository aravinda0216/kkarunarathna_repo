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
