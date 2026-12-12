# Policy migrations

Numbered, append-only migrations for the **structure** of the policy document. They are
covered by `../manifest.sha256`: never edit or delete a published file.

Each migration is `pNNNN_<name>.py` and exposes:

```python
FROM_SCHEMA: int  # schema_version of the snapshot it upgrades
TO_SCHEMA: int  # schema_version of the result


def upgrade(doc: dict) -> dict: ...
```

At startup the runner applies every migration whose `FROM_SCHEMA` equals the ACTIVE
snapshot's `schema_version`, in filename order, and publishes each result as version N+1
with source `POLICY_MIGRATION`. Version N is never rewritten. v1 ships with none.
