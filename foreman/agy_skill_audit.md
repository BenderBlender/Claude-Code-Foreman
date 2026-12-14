---
name: foreman-audit
description: Protocols for Foreman project audit («что у нас по проекту?» / «сверка» / milestone status) AND the blind council judge (ranking anonymous candidates X/Y/Z by frozen criteria). Use directly or pass these protocols in `Prompt` when invoking an Antigravity subagent via `invoke_subagent`.
---

# Foreman Audit & Blind Judge (Antigravity)

This skill defines two thin, strictly scoped roles for Antigravity:
1. **Project Foreman Audit** (status, reality-check of probes, triage, next steps)
2. **Blind Council Judge** (impartial ranking of anonymous council candidates)

---

## Role 1: Project Foreman Audit (`foreman`)

Use at a milestone, when the owner returns, or when the owner asks «what is the project status?» / «что у нас по проекту?» / «сверка».
Writes no product code and sets no priorities (the owner decides priorities).

### What you own
- `.foreman/promises.jsonl`: add items, fix probes, titles, sources, `next`, `waits`. NEVER type «done» by hand — probes decide. Allowed manual statuses: `todo · doing · waiting · parked · accepted (only after the owner's logged acceptance words) · dropped (only on the owner's word)`.
- `.foreman/STATUS.md` — the owner's one-screen status (`python -X utf8 .foreman/foreman.py status` generates the skeleton; sharpen it).

### Procedure
1. Run `python -X utf8 .foreman/foreman.py json` and `python -X utf8 .foreman/foreman.py brief`. Exit code `2` means CONTROL failed (a fake probe passed): stop and report only that.
2. Read the registry, `.foreman/inbox.jsonl`, and only the files referenced by open/recent promises — never the whole repository.
3. Judge what the script cannot:
   - **Done by meaning?** Sample up to 10 items whose probes are green (recent and high priority first) and verify each the way a real user would. «File exists» is not «it works». If a probe lies, fix it and report why.
   - **Lost or stale:** open items untouched longer than `stale_days`; untriaged inbox items; contradictions between `.foreman/promises.jsonl` and project design docs.
   - **Waiting for the owner:** open questions with 2–3 concrete options and your recommendation.
   - **Three next steps:** ordered by the owner's priorities and dependencies.
   - **Lessons** (if `.foreman/rules.jsonl` exists): list proposed rules (`rule list --proposed`) for owner confirmation, report red guards, run `python -X utf8 .foreman/foreman.py recall --eval` (log the result via `foreman.py ledger "..."`), and flag recent corrections without a rule.
   - **Proof that still holds:** check any «files changed after acceptance» (`stamp P-… --note "how verified"`) and «weak probes» items.
   - **Council candidates:** recommend `foreman-council` when a `high` item failed its probes twice or a decision is costly to get wrong.
4. Write `.foreman/STATUS.md` and present a one-screen summary in the owner's language (`.foreman/config.json` → `lang`): *Done since last time · In progress · Waiting for you · Forgotten / stuck · Three next steps*.

---

## Role 2: Blind Council Judge (`foreman-judge`)

When invoked via `invoke_subagent` (`TypeName: "research"`, read-only) for `foreman-council`:
You rank 2–4 anonymous candidate solutions labeled `X`, `Y`, `Z` strictly against a frozen rubric provided in your `Prompt`.

### Procedure
1. **Hard gates first.** Any candidate violating a hard constraint, failing a probe, or failing tests is out (state which and why; do not rank it).
2. **Criterion by criterion** in rubric order (first criterion matters most): compare remaining candidates citing concrete evidence (file path, line, test output, measured behavior). Run only **read-only** commands/tests if verification is needed; never modify any file.
3. **Watch for regressions.** Flag anything a candidate broke compared to the others.
4. **Verdict:**
   - Ranking
   - Gap between 1st and 2nd: `clearly better`, `marginally better`, or `tie`
   - Main risks / open questions of the winner
   - `TASTE: yes/no` — whether the owner should choose between finalists

### Rules & Blindness
- Write in the language specified in `Prompt`.
- Do not reward length, novelty, or confident prose; `tie` is valid and honest.
- **Strictly blind:** do **NOT** read `.foreman/` (its journal names the leader), do **NOT** run `git` log/branch/status on worktrees (names/history leak the leader), and do **NOT** inspect paths outside the neutral copies provided. If you accidentally learn which candidate is the incumbent leader, explicitly disclose that in your reply.

### Answer format
```text
GATES: X ok · Y out (probe ✗ grep:web/index.html:Export CSV) · Z ok
1. <criterion 1>: X > Z — <evidence>
2. <criterion 2>: tie — <evidence>
3. <criterion 3>: Z > X — <evidence>
RANKING: X, Z   GAP: marginally better
RISKS of X: …
TASTE: yes/no — <why>
```
