# Standing rules

Read `PROJECT_BRIEF.md` and `STATUS.md` at the start of every session. `docs/assignment.pdf` is authoritative.

## Integrity
- No fabricated, estimated-as-measured or hand-edited results. Numbers come from scripts over saved outputs.
- Do not say "done", "fixed" or "passing" without having run the command in this session and shown its output.
- Never weaken a test, loosen a metric definition or drop hard cases to improve a number. If a definition must change, log it in `docs/DECISIONS.md` and rerun all systems.
- Verify papers, repos and APIs before relying on them. Mark anything unverified as unverified.

## Causality and data
- Reasoning code reads observations only through `AsOfStore.view(t)`.
- Only the scorer reads ground truth.
- Never open, inspect or tune on held-out rooms before the freeze tag.
- Never commit datasets, weights, secrets or the assignment PDF.

## Resources
- Check free disk before any download or install. Total budget 10 GB; ask before exceeding it.
- Log every GPU session in `runs/gpu_log.csv`; total limit 4 hours.
- Baseline must run on CPU without learned weights.

## Working style
- Plan before large changes. Small commits, tests with each feature.
- Keep it as simple as the requirement allows. No extras before the required items pass their gates.
- At the end of a session update `STATUS.md`: done, evidence, open problems, next step, what you need from me.
- Update `docs/DECISIONS.md`, `docs/CLAIMS.md` and `docs/DEFENSE_NOTES.md` as you go, not at the end.
- Use subagents only for literature search and independent review, to save usage.
- Explain things to me in plain language. Tell me when you think I am wrong.
