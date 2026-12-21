---
description: Run the BC-AINE-003 presubmit check and explain how to fix every FAIL and REVIEW line
---

# Presubmit check

1. Run `bash scripts/presubmit-check.sh` from the repo root. It checks **committed** files
   only, so uncommitted work does not count.
2. Show the `Result:` line.
3. For every `[FAIL]` line, give one row: the rubric item, why it failed (the file or count it
   looked for), and the concrete fix (the file to add or the command to run). Group the rows by
   section (7.1 … 8.1).
4. For every `[REVIEW]` line, check it by hand now (e.g. for red-green-refactor, find a
   `test: … (red)` commit followed by its `feat: … (green)` commit with `git log --oneline`)
   and report what you found, with evidence.
5. Do not edit anything. Fixes go through a branch and PR (see
   `.claude/commands/close-capstone-gaps.md`).
