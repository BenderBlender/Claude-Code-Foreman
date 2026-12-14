---
name: foreman-panel
description: Foreman's MODEL PANEL (консилиум моделей) — one self-contained brief to several AI models the owner has (Antigravity subagents with Model="pro", Codex / Gemini / Qwen CLIs, OpenAI-compatible APIs, local Ollama / LM Studio, a web chat by hand), independent answers, then a checked DECISION. Use for decisions that are costly to get wrong (architecture, a data model, a public API, a process the team will live with), when stuck twice on the same problem, or when the owner says «консилиум моделей», «спроси другие нейросети», «собери мнения», "ask other models", "get a second opinion". Not for routine or cheap decisions. Only when the owner switched the module on.
---

# Model panel (консилиум моделей) — Antigravity

Several models answer ONE question independently; the coordinator checks every claim against the code and measurements and decides with the owner. In practice all members agree on the core and the value is in the differences (each brings 1–3 ideas the others missed); about one claim in twenty turns out wrong — so every claim is verified before use.

## 0. Is it on, and who is there?
`python -X utf8 .foreman/foreman.py panel detect` — lists the available members, their kind (`subagent` / `cli` / `api` / `manual`) and whether each is enabled.
If the `panel` module is off → do not run external members; you may OFFER it once, in one line, when a decision is truly costly («Могу собрать консилиум моделей — включить?»). The owner decides; never switch it on yourself.

## Who sits on it (the size of the panel)
- An important topic → at least TWO–THREE independent passes (e.g. clean-context `invoke_subagent` Architect + Critic with `Model="pro"`, plus enabled external `cli`/`api`/`manual` members); a costly structural decision → three to four; stuck twice on a technical problem → two; a quick second look → one.
- Each member at its strongest setting (`params` in `config.json` for an API, its own flags for a CLI, `Model="pro"` for Antigravity subagents); record the settings in `DECISION.md`.
- Not for what a measurement answers, and not for the owner's taste — that is the owner's decision; show options instead.
- If a member hits a limit or fails (`answer_<name>.err.md`), replace it (another member, or `manual`) and note it in `DECISION.md`.

## 1. The brief (`panel new "<topic>"` → `.foreman/panel/<date>_<topic>/BRIEF.md`)
- Self-contained: external members run in an isolated sandbox and do not see the project. Include context, VERIFIED facts with numbers, the owner's question VERBATIM, 6–8 numbered questions, «cost and risk for each proposal», and a word limit.
- Nothing private or secret: no keys, passwords, e-mails, personal data, or private code the owner did not allow to share. `panel.py` refuses a brief that looks like it carries secrets.
- Pictures do not travel to text models: describe what matters in words and numbers.
- `panel.ask_each_time: true` (the default) → before sending `BRIEF.md` OUTSIDE (`cli` / `api` members) ask the owner who gets it and why. The engine sends only with the owner's logged words: `--owner-ok "<his words verbatim>"` (≥ 12 characters, matched against `.foreman/owner.jsonl`; a bare «да» is not enough).

## 2. Answers — independent
- **Antigravity subagents (`Model="pro"`):** launch 2+ clean-context subagents via `invoke_subagent` (`TypeName: "research"` or `"self"`, `Model: "pro"`, distinct `Role`s such as `Panel Architect` and `Panel Critic`). Give each the self-contained `BRIEF.md` path or content, explicitly instruct it **not** to read other `answer_*.md` files, and end its prompt with `Файл результата: \`<folder>/answer_pro_<role>.md\`` (or `Output file: \`...\``). Wait for notifications (never poll); if a subagent stops without writing its file, continue the **same** subagent with `send_message`.
- **External CLI/API members:**
  `python -X utf8 .foreman/foreman.py panel run <folder> --owner-ok "<owner's words verbatim>"`
  (`--members a,b` to select; `--stance codex=против` to assign a critic stance). Only enabled members take part; CLI members run in an empty sandbox outside the project.
- **Manual member (web chat):** pass `BRIEF.md` to the owner after approval and save the reply to `answer_<name>.md`.
- **Optional second round** for the most expensive decisions: `python -X utf8 .foreman/foreman.py panel review <folder> --owner-ok "..."` — anonymizes answers as A, B, C… and collects error-checks and rankings (`review_key.json` holds the mapping).

## 3. Check, then decide (`DECISION.md` in the same folder)
1. **Verified by us** — every claim you are going to use, checked against the code / files / measurements (and list the claims that failed verification).
2. **What all agree on.**
3. **Where they differ — what we chose and why** (table: `question | member → opinion | choice | verification`).
4. **Order, cost, risks.**
5. **What each member gave and where it erred** (so the owner learns whom to ask for what).

Show `DECISION.md` to the owner BEFORE building, unless the owner already delegated autonomous execution. Add one line to `.foreman/ledger.md` (`python -X utf8 .foreman/foreman.py ledger "..."`) with topic, members, and verified ideas count.

## 4. Stop every process you started
Stop any temporary helper servers, watchers, or background tasks you started for verification before finishing.
