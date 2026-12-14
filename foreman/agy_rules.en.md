## Foreman (Antigravity) — the project's promises don't get lost

This project runs Foreman: ONE registry of the owner's asks, `.foreman/promises.jsonl`. Each item holds the owner's words VERBATIM and machine probes. `.foreman/foreman.py` computes what is built from the probes, never from anyone's word.
The native hooks in `.agents/plugins/foreman/hooks.json` run automatically (manual `.foreman/antigravity.py` is only a fallback):
- `SessionStart` and a recap after `CHECKPOINT` (compaction) inject a brief from the registry;
- `PreInvocation` files new owner requests into `.foreman/inbox.jsonl` and `.foreman/owner.jsonl`, and surfaces matching rules;
- `PreToolUse` / `PostToolUse` run knowledge-at-action checks, subagent output contracts, and path-scoped rules;
- `Stop` reminds to triage open inbox asks, checks that corrections left a lesson record, and runs red guards.

Rules for Antigravity:
1. **A new ask about the work** → `python -X utf8 .foreman/foreman.py add '{"title": "…", "quote": "verbatim", "priority": "high|normal|later", "next": "…", "probes": ["file:…", "grep:file:regex"]}'`, then `take I-… --as P-…`. Not a task → `skip I-… --why "…"`. In Windows PowerShell 5.1 quotes inside JSON arguments are stripped — write JSON into a UTF-8 file (no BOM) in a project scratch directory and pass `'@file.json'`.
2. **Probes** — 1–3 per item, that turn green ONLY when the promise is really kept. Kinds:
   - `file:path` (globs work);
   - `grep:file:regex` / `nogrep:file:regex`;
   - `doc:file:word`;
   - `get:http://…`;
   - `cmd:…` — only if the owner set `allow_cmd` in `.foreman/config.json`.
3. **Never type «done»** — the probes compute it. Statuses by hand: `todo · doing · waiting · parked · accepted` (only after the owner accepted it: `set P-… status=accepted --quote "<his words verbatim>"`) `· dropped` (only on the owner's word). On acceptance Foreman STAMPS the probes' files and `evidence` (`set P-… evidence=["…"]` beforehand). If stamped files change later — re-check as the owner would, then `stamp P-… --note "how it was checked"`.
4. **Parking.** A new ask mid-work → first `set P-… status=parked next="the next step"` on the current item, then the new one.
5. **«What is the project status?» / «check-up»** → `python -X utf8 .foreman/foreman.py status` and the `foreman-audit` skill protocol: judge what is done by meaning, what is forgotten, and the three next steps. Report on one screen, in plain words.
6. **The brief at a session start and after a compaction (CHECKPOINT)** is the source of truth about unfinished work. Start from it, not from a summary.
7. **A council for hard cases.** A `high` item failed its probes twice, a decision is costly to get wrong (architecture, data, public API), or the owner asks for a «council» / to «think it through» → the `foreman-council` skill: freeze probes and rubric first, 2–3 different candidates in git worktrees, `foreman.py compare`, blind judge (`invoke_subagent` following the judge protocol in `foreman-audit`), log via `foreman.py round`. Keep the BEST verified version, not the latest.
8. **The owner's correction → a lesson.** A message that looks like a correction ("again", "you forgot", "I told you"…) → the lesson protocol: already a rule? (`python -X utf8 .foreman/foreman.py recall …`); root cause; where else it repeats; ONE rule `rule add '{"when", "do", "quote": verbatim, "keys"}' --situation "<the message>"`. End the reply with «recorded: R-…» (after writing it) or «not a correction: <why>». A rule is born «proposed»; only the owner's word makes it «active» (`rule accept`). Only an active rule may be hot or a guard.
9. **Before an unfamiliar action and subagent models.** Check rules with `python -X utf8 .foreman/foreman.py recall <what I am about to do>`. For `invoke_subagent`: run routine tasks, searches, and bulk reading with `Model="flash"` or `"flash_lite"`; use `Model="pro"` for complex architecture, councils, and deep reviews.
