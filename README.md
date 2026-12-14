<p align="center">
  <img src="assets/foreman-banner-antigravity.webp" alt="Foreman (Прораб): a project's promises don't get lost. For Antigravity and Claude Code. Council mode for the hard ones." width="100%">
</p>

<h1 align="center">Foreman · Прораб</h1>

<p align="center">
  <b>Your project's promises don't get lost.</b><br>
  Foreman (<code>antigravity</code> branch) integrates natively with <b>Antigravity</b> via a self-contained project plugin and lifecycle hooks, while staying 100% compatible with Claude Code and Codex on the shared <code>.foreman/</code> registry.<br>
  It writes down every request verbatim, attaches machine checks, and keeps asking <i>"is it really built?"</i> until the answer is yes.
</p>

<p align="center">
  <img alt="For Antigravity and Claude Code" src="https://img.shields.io/badge/for-Antigravity%20%26%20Claude%20Code-A8361F">
  <img alt="Python 3.8+" src="https://img.shields.io/badge/python-3.8%2B-2F5370">
  <img alt="Zero dependencies" src="https://img.shields.io/badge/dependencies-0-2F6B2F">
  <img alt="English and Russian" src="https://img.shields.io/badge/lang-EN%20%7C%20RU-6E5A49">
  <img alt="MIT License" src="https://img.shields.io/badge/license-MIT-5A4636">
</p>

<p align="center">
  <a href="#install-in-2-minutes"><b>Install in 2 minutes</b></a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#council-mode-for-the-hard-ones">Council mode</a> ·
  <a href="#lessons-foreman-learns-from-your-corrections-20">Lessons (2.0)</a> ·
  <a href="#foreman-vs-the-alternatives">Foreman vs. the alternatives</a> ·
  <a href="#faq">FAQ</a> ·
  <a href="README.ru.md">Русская версия</a>
</p>

---

## The problem: long projects leak promises

You ask Claude for something on Monday. On Wednesday the context gets compacted, a newer request takes the spotlight, and Monday's ask quietly falls out. Nobody decided to drop it. It just got lost.

On a project that runs for weeks this keeps happening, and you find out at the worst moment: in a demo, in a release, in front of a client. Foreman was born after an audit of one such project found **seven lost promises of the same kind**.

<p align="center">
  <img src="assets/infographic-problem.svg" alt="One request, two endings: without Foreman it is lost by Friday; with Foreman it is captured, survives compaction and is proven done." width="100%">
</p>

## Meet Foreman

Foreman keeps **one registry of everything you asked for**, in your own words, and computes what is really done from machine checks instead of anyone's memory.

| | |
|---|---|
| **Catches every ask, automatically.**<br>A Claude Code hook files each request into an inbox, word for word. You don't fill in forms or learn commands; you just talk. | **Proof, not promises.**<br>Every promise carries 1–3 *probes*: "this file exists", "this function is in the code", "this page answers". "Done" is computed, never typed. |
| **Survives context compaction.**<br>After every session start, resume and compaction, Claude gets a brief from the registry, not from a lossy recap. | **A checker that checks itself.**<br>Fake probes run on every check and must fail. If one ever passes, Foreman says the checker is broken instead of showing false greens. |
| **Parks work instead of dropping it.**<br>A new ask mid-task? The current item is parked with a written next step first, then the new one starts. | **Catches regressions.**<br>If something you already accepted stops passing its probes, it lights up **RED** in the next brief. |
| **A foreman, not a bricklayer.**<br>The `foreman` agent judges what probes can't: is it done by meaning, what was forgotten, the three next steps by your priorities. One screen, plain words. | **Tiny, local, private.**<br>One Python file, standard library only. No API keys, no servers, no telemetry. Your registry is plain JSONL in your repo. |

<p align="center">
  <img src="assets/infographic-at-a-glance.svg" alt="Foreman at a glance: 3 hooks, 6 probe types, 1 Python file, 0 dependencies, 2 minutes to install, English and Russian." width="100%">
</p>

## How it works

<p align="center">
  <img src="assets/infographic-how-it-works.svg" alt="How Foreman works: you ask, the inbox hook catches it, the stop hook reminds once to triage, the registry keeps the promise with probes, the session hook re-briefs Claude after start, resume and compaction." width="100%">
</p>

Three Claude Code hooks do the bookkeeping, so neither you nor Claude has to remember to:

| # | Hook | When it fires | What it does |
|---|---|---|---|
| 1 | `UserPromptSubmit` | you send a message | Recognises a request ("add", "fix", "please", "сделай", "нужно"…) and files it verbatim into `.foreman/inbox.jsonl`. Small talk ("ok", "thanks") is ignored. |
| 2 | `Stop` | Claude finishes its turn | Reminds Claude **once** to triage new asks: file a promise with probes, attach it to an existing one, or mark it "not a task". |
| 3 | `SessionStart` | start, resume, **compaction** | Injects a short brief computed from the registry: what is in progress, what is next, what is built and waiting for you, what turned red. |

## Proof, not promises

<p align="center">
  <img src="assets/infographic-proof.svg" alt="A promise card: the owner's quote, three probes (two pass, one fails), status partly; the lifecycle from todo to accepted; regressions flagged red; control probes must fail." width="100%">
</p>

A promise is kept when its probes turn green. Seven kinds of probes cover most of what "built" means:

| Probe | Turns green when | Example |
|---|---|---|
| `file:path` | the file exists (globs work) | `file:src/export/*.py` |
| `grep:file:regex` | the code contains the pattern | `grep:src/app.py:def login` |
| `nogrep:file:regex` | the file exists **and** the pattern is gone | `nogrep:README.md:TODO` |
| `doc:file:word` | a word appears in the docs (any case) | `doc:docs/api.md:export` |
| `get:url` | an HTTP GET answers below 400. A server that is down counts as "not checked", never as "not built" | `get:http://localhost:8000/health` |
| `cmd:command` | a shell command exits with 0. **Off by default** because it runs code; enable it with `allow_cmd` | `cmd:pytest -q tests/test_login.py` |
| `fresh:result:glob` | the result (a test report, a build, a render) is **newer than every file** of the glob — a test counts only if it ran after the last edit (2.1) | `fresh:reports/junit.xml:src/**/*.py` |

A probe that **could not run** — a server down, a timeout, no access, a broken regex, an unknown kind, `cmd:` switched off, a pattern
that finds nothing — is **unknown**, with its reason (`check P-007` shows it), never a red "not built" and never a green. One real
"no" outranks any unknown; green + unknown is not "done" (2.1).

Statuses you (or Claude, on your word) set by hand: `todo` · `doing` · `waiting` (for you) · `parked` · `accepted` (after **you** accept it) · `dropped` (only on your word). "Done" is never one of them: the probes decide.
An acceptance covers *that* quote with *those* probes: change either afterwards and the item goes back to `doing` (`accept_void`), until you
accept it again (2.1). Claude Code's own task list is guarded too (wherever Claude uses its task tools): a task that names `P-…` cannot be marked
completed while that item has a red probe (the `TaskCompleted` hook).

## Council mode: for the hard ones

Some promises are hard: the first attempt fails its probes twice, or a wrong decision is expensive (architecture, data model, public API). For those, Foreman runs a **council**: a short, bounded search that keeps the best *verified* solution instead of endlessly rewriting the latest one.

More rewriting is not more quality. A model that keeps polishing its own answer often makes it worse, and with a weak judge every extra round only adds confidence in a mistake. So the council is built around the parts that keep a search honest:

1. **Criteria first.** The item's probes and a short rubric of soft criteria are fixed *before* the search. After the first round they're frozen: `foreman.py` refuses to change them without `--force`.
2. **A kept leader.** The current version always competes. A new candidate replaces it only if it is verifiably better.
3. **2–3 really different candidates** per round, each in its own git worktree — or, in a folder that is not a git repository, in a copy of the part it changes (or as a diff / plan). Irreversible actions (deploys, migrations, deletions) get candidate *plans*, never repeated executions.
4. **The objective check:** `foreman.py compare` runs the same probes on every candidate side by side.
5. **A blind judge:** the `foreman-judge` agent ranks anonymous candidates X/Y/Z by the frozen rubric, with evidence, without knowing which one is the leader. "Tie" is an allowed answer.
6. **A journal and a stop rule:** `foreman.py round` logs every round and calls STOP after 2 rounds without a gain or 3 rounds in total. You get the **best** version found, not the last one, plus a short account of what was tried and rejected. If the choice is a matter of taste, the finalists come to you.

```text
$ python .foreman/foreman.py compare P-007 L=. A=../app-p007-a B=../app-p007-b
P-007: comparison by probes (the objective part; meaning and taste go to the blind judge foreman-judge):
  L (.): not 0/3 · ✗ file:src/csv.py; grep:src/csv.py:def export_csv; grep:web/index.html:Export CSV
  A (../app-p007-a): partly 2/3 · ✗ grep:web/index.html:Export CSV
  B (../app-p007-b): done 3/3
Most green probes: B
```

Start one by saying **"council on P-007"** (or «консилиум», «подумай как следует»). Simple tasks don't need it: a council costs a few extra passes, and Foreman suggests it only where it pays off.

## Lessons: Foreman learns from your corrections (2.0)

Promises say **what** you asked for. Lessons say **how** you want things done. When you correct Claude ("again you sent a giant table,
nothing is readable"), the correction should not vanish with the session either.

- **A correction becomes a rule** in `.foreman/rules.jsonl`: *when* (the situation) → *do* (the operation) + your words **verbatim** + a few
  RU/EN keywords. A rule Claude writes is born **proposed**; it becomes **active** only on your word (`rule accept R-003`). An agent's guess
  is never a law.
- **Found again before the next action.** The prompt hook searches your rules (stemmed Russian and English, BM25 with a trigger
  field; synonyms from the lexicon re-rank) and shows the 1–3 that fit the message — a rule shows only when the message hits its
  *when* or keys. An ordinary message costs **zero** characters; a hard cap of 1,200 characters per
  message keeps the context small.
- **A correction must leave a record.** If your last message looks like a correction (cues in Russian and English, such as «опять»,
  "you forgot", "I told you"), the end of the turn is blocked until a rule was really written (a write to the rules or the ledger since
  your message) or Claude explains «not a correction: …». The words "recorded" alone don't count, and neither does a command that only
  reads the rules. The app's own rows (the compaction summary, a background agent's notice, the hook's feedback) are never taken for
  your message.
- **A ladder for repeats:** level 0 note → 1 rule (recalled by words) → 2 hot (always in the session brief) → 3 **guard**: a probe
  checked at the end of every turn (`nogrep:README.md:TODO`). A guard that turns red blocks once; one red from the start never locks you out.
- **Rules age honestly (2.1).** Accepting a rule stamps the date; the session brief lists active rules nobody confirmed for
  `lessons.confirm_days` (60) — `rule confirm R-003` or `rule replace R-003 --by R-007` (a replaced rule is kept, marked, and no longer
  recalled). A lesson may also be put off with a reason — «отложено: …» / "deferred: …" passes the Stop gate, is logged once and counted
  in the brief (`cues --deferred`).
- **Measured, not hoped.** Each rule keeps the message it came from (and optionally one it must NOT fire on); `recall --eval` reports
  recall@3 and false positives on your own project.
- **Works with Claude Code's own memory.** Foreman reads it (and `CLAUDE.md`, your skills) as a source and never writes there: your rulings go
  to `rules.jsonl`, Claude's working notes stay in its memory.
- **Empty start.** A new project has no rules and pays nothing until your first correction. Don't want lessons? Install with
  `--modules promises`.

```text
FOREMAN·lesson: looks like a CORRECTION («again»). Before the turn ends: (1) already a rule? (recall) … (5) ONE rule: python
.foreman/foreman.py rule add '{"when", "do", "quote": verbatim, "keys"}' --situation "<this message>". End the reply with
«recorded: R-…» (after writing it) or «not a correction: <why>».
FOREMAN·recall (by the message):
  R-003 before sending a comparison sheet → one big picture per variant («the table is unreadable»)
```

Where it comes from: the memory system of the project Foreman was born in (itself grown from
[google-research/harness2](https://github.com/google-research/harness2)), cut down to what any project can use, and decided by a council
of three models (Claude Fable, Gemini, GPT) on 4 November 2026.

## The board: every item on one page (2.1)

`python .foreman/foreman.py board` (on Windows: double-click `.foreman/board.bat`) opens a local page with **every** item of the
registry — not only those that wait for you:

- **Columns are statuses**: to do · doing · waiting for you · parked · inbox, plus the folded rails «accepted» and «dropped».
  Drag a card to another column — its status changes; drag it within a column — that is its priority (`rank`), and the brief follows
  your order. "Done" is never a column: the probes decide.
- **«Waiting for you»** on top — one honest list (its length is the number in its title): items waiting for your decision, green items
  not yet accepted, accepted items gone red, unsorted asks, rules waiting for your «yes» — each with buttons right on the line.
  **«What is broken»** shows only when something is.
- **The item panel**: the quote verbatim, the next step, the probes (✓ ✗ ?, with the reason for «unknown»), comments with an input
  field, the item's history. **Accept** asks once more — and it is your word: the click writes a line to the owner's log.
- **Claude sees your moves** at your next message: «FOREMAN·board (owner): P-017 → waiting, comment «…»; order changed».
- **Several registries on one board.** Besides its own, Foreman shows any registry whose command speaks `--json --light / --set /
  --rank / --comment / --accept / --skip` (`board.registries`, kind `cli`, with its own status words) — each written only through its
  own command, so its own guards apply.
- **Safety:** 127.0.0.1 only; the start key is printed to YOUR terminal (without a terminal the board starts only with
  `--token-file`); if Claude changed an item meanwhile you get a red bar with «Retry» instead of an overwrite.

<p align="center"><img src="assets/board-2560.png" alt="The Foreman board on a 2560×1440 screen: the strips «Waiting for you» and «What is broken» on top, five columns of cards below" width="100%"></p>

## Model panel: several AIs on one hard question (2.2, optional)

For decisions that are costly to get wrong, Claude can gather independent opinions from the AI models **you already have** and decide
with you on checked facts. It is offered at install — **you decide** whether you want it; a silent install leaves it off.

- **Who can sit on the panel:** Claude's own subagents of other models (always there, nothing leaves your machine); command-line tools
  found on your computer — Codex CLI (also inside the Codex app's folder), Gemini CLI, Qwen Code, `llm`; any OpenAI-compatible API whose
  key is in your environment (OpenAI, Gemini, OpenRouter, DeepSeek, xAI, Mistral — the key is read by its variable's NAME and never
  written anywhere); local Ollama / LM Studio; a web chat of yours by hand. `python .foreman/foreman.py panel detect` shows them.
- **How it works:** one self-contained brief (`panel new "<topic>"`) → every member answers independently, in parallel, each into its
  own file (`panel run <folder>`; one member can be given the critic's role, `--stance codex=против`) → optionally a second round where
  each sees the others' answers without names and names their errors (`panel review`) → Claude checks every claim against your code and
  writes `DECISION.md`: verified facts, what all agree on, where they differ and what was chosen, what each member gave.
- **Safeguards:** a brief that looks like it carries a key, a token, a password, an e-mail or a path with your user name is never sent;
  it leaves your machine only after **you** said so — Claude asks, and the engine checks your words verbatim against your logged messages
  (`panel.ask_each_time`, `--owner-ok`); only the members you switched on take part (a model found later joins switched off); a
  command-line member works in an empty temporary folder (it sees the brief, nothing of your project) without the API keys it must not
  use (Codex keeps your ChatGPT sign-in instead of a paid key); a member you wrote yourself into `config.json` runs only with
  `allow_cmd`; a member that fails or hangs is stopped with its child processes and never stops the others.
- Switch on later: `install.py <project> --modules promises,lessons,panel` (or `"panel": true` in `config.json → modules`).

## Who checks the checker (2.1)

- **«Accepted» only with your words.** Foreman logs your messages verbatim (`.foreman/owner.jsonl`); `set P-007 status=accepted` and
  `rule accept R-003` need `--quote "<your words>"`, checked against that log (a paraphrase is refused; a short «yes» counts only as the
  answer to a reply that named the item). Changing an accepted item's quote or probes takes the acceptance back.
- **The edit gate.** A turn that wrote Foreman's own files, the hook settings or your guarded paths directly (not through Foreman's
  commands), or drove the board, is stopped once until Claude says why: «checks edited: <why>».
- **Earlier acceptances** are marked `legacy` on the update; anything accepted around the check shows in the brief.

## Proof that still holds (2.4)

Three ideas from [Claude-Code-Game-Studios](https://github.com/Donchitos/Claude-Code-Game-Studios), read from its repository and
reviewed by a second model before any code was written:

- **Evidence stamps.** An acceptance now hashes what the proof stands on: a `grep:` probe's matched lines (± 2), a `doc:` probe's
  heading section, a `file:` probe's file and the item's `evidence` (a screenshot, a report, a render — `set P-007 evidence=["shots/export.png"]`).
  The text is normalised (line endings, BOM, trailing spaces), so a re-save or an edit elsewhere in a big shared file stays quiet.
  When what an acceptance stood on changes later, the brief shows a yellow line — «accepted, but files changed after the acceptance:
  P-007 (app.py: region)», «FILE GONE» for a deleted one. It is a question, not a verdict: re-check the item the way you would, then
  `foreman.py stamp P-007 --note "how it was checked"` (only on green probes). Why: the probes say a line EXISTS; they cannot tell that
  a finished, accepted feature was quietly re-done somewhere else. Mtime is not used — it lies under restores and sync.
- **The subagent contract.** A brief that names its output file — ``Output file: `out/report.md` ``, «``Файл результата: `…` ``», or
  CCGS's ``Write your full output to `…` `` — is checked when the subagent stops (`SubagentStop`). If the file is missing, the subagent
  is stopped from stopping once, with the reason — it goes on and writes the file, its context intact. If it still is not there, the
  main session hears «agent X stopped without its output file — the phase is NOT done; resume the same agent» (`PostToolUse` on the
  Agent tool, or the Stop hook for a background agent). A fluent reply is not evidence that a phase ran; the file is. Agents that cannot
  write (Explore, Plan…) are only reported, never held; Claude Code's internal agents are left alone. Module `contract`.
  2.5.1: only the session that started the agent hears about it (2.4–2.5.0 told whichever session stopped first, and the real parent
  never did); a brief with an output file given to an agent that only reads is said before the run (`hook tool`). 2.6.2: a READING
  brief to a generic agent (`contract.reader_types`) that will run on an expensive model (no `model` = the main session's) gets one
  note — take Sonnet / Haiku for bulk reading (`contract.reader_models`, `builtin_models`; `reader_note: false` turns it off).
- **Rules with paths.** A rule may carry `"paths": ["src/ui/**"]`. Paths inside the project become Claude Code's own path-scoped
  rules — `.claude/rules/foreman-R-012.md`, generated and marked, following the rule's life (accept / change / drop). Paths outside
  the project (another drive, a sibling repository — not covered by Claude Code's rules) are shown by Foreman's edit hook
  (`PreToolUse`), once per session. Module `rules_paths`.

Also: a brief line for accepted items whose probes only check that a file or a word EXISTS — or that have no probes at all («weak
probes»); a warning when a rule states that something is ABSENT («not installed», «doesn't exist») without an `as_of` date — such a
rule turns false with time, and recall marks it «re-check» after `lessons.absence_days` (30).

One more lesson from the same repository, as a measurement: four games were built from one brief, one of them with 30 documents
written before the first line of code; two blind reviewers and a human playtest ranked that build last. The documents bought
traceability, not a better game. Foreman is not about paperwork: one quote, a few probes, a stamp.

## The Elephant-Goldfish Model (EGM) installs with Foreman (2.7)

The [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model) (by Google, Apache-2.0; the owner calls it
«рыбослоник», the fish-elephant) is a Claude Code plugin: a design document and isolated reviewers that read it «with fresh eyes».
Foreman installs it together with itself (module `egm`). The two barely overlap:
- **Foreman** answers WHAT was asked and is it PROVEN done.
- **EGM** answers HOW it is designed and does the design survive fresh eyes.

EGM is for costly decisions (architecture, data format, public API, the stack), not small fixes: a review is expensive
(measured: ≈ 7k tokens for one empty reviewer run; a full review — tens of thousands, an estimate).

- **A bridge, not a copy.** EGM is a plugin with its own releases; Foreman does not vendor it. The installer finds the Claude Code CLI
  (`FOREMAN_CLAUDE_CLI`, `claude` on PATH, the desktop app's own copy on Windows, `~/.local/bin/claude`). Already installed → bridged;
  missing → `claude plugin marketplace add google/elephant-goldfish-model` and `claude plugin install egm@egm` (scope user, as EGM's
  authors install it); disabled → enabled. Another source: `--egm-source <owner/repo | URL | local folder>`.
- **What is written into the project.** Four read rules for the plugin's agents, docs, resources and skills in
  `.claude/settings.local.json` (the reviewers read their personas from the plugin folder, outside the project). EGM's eight reviewer
  agent types are exempt from the subagent contract: they only read (Read/Grep/Glob), and the «Output file» rule would have blocked
  them; the synthesizer and the bootstrap orchestrator stay under the contract. One rule in the `CLAUDE.md` section: design before
  code; the `/egm:…` commands are the owner's to start; a review report is an item's evidence; findings become items; a drift report
  becomes items; a council is not a review. Plus the line `EGM artifact directory: docs/designs`.
- **Never breaks Foreman.** No CLI or a failure → Foreman still installs, and the message gives the two manual commands. With
  `--modules …` the module is on only if named.
- **The one thing outside the project folder** is the plugin itself, which lives in Claude Code's plugin store. Uninstalling Foreman
  removes the read rules it wrote and the rule in `CLAUDE.md`, and keeps the plugin (remove it with `claude plugin uninstall egm@egm`).

Checked on the author's machine on 21.11: an EGM reviewer ran under Foreman's hooks; its context had no Foreman text (EGM's
`omitClaudeMd` isolation intact); Foreman logged `agent_start` / `agent_stop`; no blocks.

## Measured and not adopted (2.4.1)

Foreman's recall is lexical: stems, a trigger field, Keys, a concept lexicon, a law layer. A council of three models proposed a
«semantic layer» on top: a multilingual embedder on the CPU fused with BM25, and a learned detector of the owner's corrections. The
author's project measured it **before** building it, on its 65 real situations and 358 hand-labelled messages.

The result: no gain worth its cost.
- The fusions were worse.
- The best embedder (bge-m3, 2.3 GB) helped 2 of 29 held-out cases only at a threshold where the hints stopped being quiet.
- The learned detector lost to the word lists: 39 examples teach the topic, not the tone.

The numbers are in `CHANGELOG.md`. If your rule book has no tuned Keys or lexicon, an embedder may help you more — measure it on
your own situations before trusting it. 2.4.1 itself fixes the panel after a Codex update: the program is found by name when its
saved path is gone.

## Knowledge at the moment of action (2.5)

Foreman 2.0–2.4 bring the rules and the owner's materials up when the OWNER WRITES. The case that made 2.5: one long autonomous turn
in the author's project — three hours, hundreds of tool calls, no new message, so no reminder. In it:
- links the owner had given with «study these first» were read after the work, not before;
- a rule hot for weeks («never judge by one view») was broken a third time;
- a tool's documented click mode was forgotten;
- the same script ran seven times in a quarter of an hour.

The knowledge was there; nothing brought it up at the moment of the action. 2.5 answers on the action itself — one `PreToolUse`
hook, `hook tool`, on Bash / PowerShell / Edit / Write / Agent. Each piece comes once, with a visible exit: others' limits are
advice, not walls. The plan was reviewed by a second model (Fable) before any code; its defaults are the ones below.

- **The owner's materials** (module `materials`). A sentence of the owner's with «study / read / look at» and a link, a path, an
  image or a web topic becomes `M-0001` in `.foreman/materials.jsonl`, with a note in front of Claude. «First / before» in that
  sentence arms a gate: the first WORKING action before the study (a program run, a code edit, an agent sent to work) is refused once.
  Reading, fetching, writing notes and an agent whose brief names the source pass. Studied means two things:
  - the transcript shows each source opened (a Read, a fetch, the browser, a `git clone`);
  - the notes name every source and say what was taken and what was not read: `foreman.py material read M-0001 --study notes.md`.
  Or `material skip M-0001 --why "…"` (a ledger line). The Stop hook and the brief list what is not studied.
- **Recall by the action** (module `act_recall`, **off by default** — a switch since the council of 11.11). A program run (its
  description and the names of the scripts it runs), an agent's brief, or the edit of a tool that LOOKS for you (a file named view /
  render / sheet / preview …) is searched against the HOT rules only: `rules.jsonl` level ≥ 2 and the rows of the books in
  `act.hot_books`. A rule's trigger is its situation WITHOUT its history (a dash before «failed …», «CORRECTION …», a date) plus its
  Keys — its own Keys cell, or the Keys of the same row in a card of `act.keys_books` (by default the lessons' rule books). A rule
  shows when the trigger shares ≥ 2 words with the action (generic verbs removed) and its score reaches `act.recall_min_score`. It is
  silent when the rule has a guard of its own (a hook, a script that refuses — `act.guard_marks`) or the action already runs the tool
  the rule names. It shows what to DO, not the heading; each rule at most once per 30 minutes, ≤ 2 rules. Reading, listing and the
  bookkeeping are never searched.
- **The heartbeat** (module `heartbeat`, **off by default**). A rule fades in a long turn by itself, and no word calls it back. So
  right after a compaction, or when the owner has been silent ≥ 30 minutes (and ≥ 45 since the last beat), a WORKING call brings
  back the ≤ 3 hot rules nearest to the last ~40 actions, ≤ 650 characters — the least shown today first, ≤ 10 beats a day. Never on
  reading, a search or the plan.
- **Attempts** (module `attempts`). Variants of the same script ON THE SAME INPUT — other arguments, or a newer script — within 20
  minutes: the 3rd gets «stop: what exactly is wrong? 2–3 different approaches». The input is the first argument that is a path and
  not an output (`--out`, `-o`, `--save` … are skipped): the same tool on another result is another job, not a variant. A dry run
  (`-DryRun`, `--dry-run`, `-WhatIf`) and the same run for real are one variant. The project's LOOKING tools (`act.look_tools`:
  measuring, drawing sheets, building pages, screen shots — run on every new result by design) never count. A heredoc or a
  here-string is text handed to a program, so a script it writes runs nothing. The script is the one the command RUNS: after the interpreter
  (`Get-Content a.py | python b.py` → `b.py`), inside `bash -lc '…'` / `powershell -Command …` / `cmd /c …`, through a wrapper
  (`gpu_guard.ps1 -Run "python x.py"` → `x.py`: a script whose quoted argument is itself a command, or one named in `act.wrappers`).
  The bookkeeping — Foreman and what `act.bookkeeping` names (the project's registry, its rule lookups) — is neither work nor an
  attempt nor an engine's use. The exact same command again is the same attempt. The exit code is no criterion — the case's seven
  runs all exited 0. Test runners never count. With `act.attempts_deny` the 5th variant is refused once, until the options are
  written: an `OPTIONS*.md` next to the work, `# options: …` in the command, or `foreman.py attempts think <script> --options "…"`.
- **Engines** (module `engines`). The project's map `"engines": [{"name", "match", "doc", "section", "deny_first"}]`. The first RUN of
  an engine's script in a session (the path of the script run, with the folder of a preceding `cd`), when its doc was not read since
  the last compaction, brings the doc's section in front of Claude (e.g. «## Modes»; `doc` may be a list, `section` may be a card's
  table row). With `deny_first` it is refused once instead. A path in an argument, a reading of the engine's files, the description,
  a text that only mentions the engine — none is a use. `foreman.py engine ack <name> --modes "…"` names the modes and passes for 12
  hours.

**The quietness check.** `foreman.py replay --tools <transcript.jsonl> [--since …] [--until …] [--show]` runs all of it over a real
session in its own time and writes nothing. The author's project, 425 calls of an ordinary day (no corrections):
- rules by the action: 0.9 per 100 calls (5.7 before the history words were made generic);
- the heartbeat: 9 times;
- attempt warnings: 5, every one a real loop of three variants;
- refusals: 0.

On the modelled case all four rows were caught. The time per call: median ≈ 0.15 s for an ordinary one, ≈ 0.3 s when the hot rules
are searched.

**After the model council (11.11)** — the replay of the case's REAL transcript (09.11 in two windows and the ordinary day 10.11;
797 · 298 · 1 142 calls; recall by the action and the heartbeat off):
- all notes 0.5 · 0 · 0.1 per 100 calls; false refusals 0 (the one refusal was real: a runner written before the study);
- attempts 2 · 0 · 0, both real loops (09.11's loop marked on its third real run); engines 1 · 0 · 1, both real runs.
The first revision (rc1) gave 13 attempt warnings on 09.11, 5 of them real; recall by the action switched on gave 1.3–2.5 per 100,
~20–57 % to the point — so it is off by default.

## The advisor's events (2.6)

A model council (11.11) settled how a strong, expensive second opinion is used: the main session orchestrates, the advisor is called
on a few EVENTS, with a short brief, a few times a day. Foreman is the detector, the counter and the journal of those events — never
the one who launches (module `advisor`, off by default; the owner chooses the events and the ceiling):
- **event 2 — a sub-goal failed twice:** the attempt warning (the 3rd variant) gets one more line — a costly or unclear choice → the
  advisor, with the brief's frame (≤ 700 words: the goal, what failed and why, 3–5 ways, what is ruled out, an output file);
- **event 3 — a costly decision:** an item of a registry in `advisor.registries` (JSONL; Foreman's own or the project's) marked with
  `advisor.mark` (`"costly": "<why>"`) and in work → one note per item and session, before building;
- **event 5 — the third repeat of one correction:** the owner's correction matches a rule whose own history says it failed twice
  already («failed AGAIN … AGAIN», «TWICE», `level ≥ 2`) → besides the lesson, the advisor on why the guard did not hold; once per
  rule a day. On the author's 414 real messages (34 corrections) it would have fired 5 times in five days, 4 to the point.
- **the calls:** an Agent call whose `model` is the advisor's (`advisor.models`, default `fable`) is counted; past `advisor.day_max`
  (3) or with a brief over `advisor.brief_words` (700) a note says so. Never a refusal; never inside a subagent.
- `foreman.py advisor [days]` — the journal (events by kind, calls per day) for the weekly review.
Events 1 (a big task's start) and 4 (a verdict changing a default) stay with the session's judgment: no reliable signal for them.

Also fixed: a rule book on another drive than the project (`lessons.rules_extra` with an absolute path) took the whole recall down
(`relpath` across drives).

## Foreman vs. the alternatives

**Foreman is not another task manager.** Task managers track the work an agent plans. Foreman guards the promises *you* made, in your own words, and proves they were kept. It's the part that's missing when the plan is fine but Monday's request still disappears.

| | **Foreman** | Claude Code's built-in task list | [Task Master](https://github.com/eyaltoledano/claude-task-master) | [Backlog.md](https://github.com/MrLesk/Backlog.md) |
|---|---|---|---|---|
| Captures your requests automatically | ✅ every message, via a hook | ➖ Claude builds its own list from a plan | ➖ tasks generated from a PRD | ➖ tasks created via CLI or MCP |
| Keeps your exact words | ✅ verbatim quote in every item | ❌ Claude's own wording | ❌ generated wording | ➖ whatever was typed in |
| "Done" is proven by machine checks | ✅ seven probe types | ❌ set by the agent | ❌ set by the agent or you | ❌ set by the agent or you |
| The checker verifies itself | ✅ control probes must fail | ❌ | ❌ | ❌ |
| Restores open work after compaction | ✅ automatic, `SessionStart` hook | ➖ within its own session | ➖ when the agent queries it | ➖ when the agent reads it |
| Flags regressions in accepted work | ✅ RED in the next brief | ❌ | ❌ | ❌ |
| Hard cases: compares candidates, keeps the best verified one | ✅ council with a blind judge | ❌ | ❌ | ❌ |
| Learns from your corrections: your words become a rule, found again and enforced | ✅ lessons, Stop gate, guards | ➖ Claude's own notes (memory), not enforced | ❌ | ❌ |
| Planning, task breakdown, kanban | ❌ not its job | ➖ a simple checklist | ✅ PRD → tasks with dependencies | ✅ kanban board and web UI |
| What you install | one Python file, standard library | nothing, it's built in | Node.js package + a model provider or the Claude Code CLI | npm/bun/Homebrew/Nix package |

<sub>✅ yes · ➖ partly or indirectly · ❌ no. Based on each project's public documentation as of November 2026; if something here is out of date, please <a href="https://github.com/BenderBlender/Claude-Code-Foreman/issues">open an issue</a>.</sub>

**Closer neighbours, each strong at one part** (checked against their own docs, November 2026):
[claude-reflect](https://github.com/BayramAnnakov/claude-reflect) turns your corrections into permanent instructions (mature, many tests),
but it does not block a turn and does not keep a registry of your asks;
[claim-check](https://github.com/Arnav66692/claim-check) blocks a run when the agent's "created / ran / tests pass" claim is false —
a Stop gate on claims, not on your requests; [claude-task-tracker](https://github.com/ProblemFactory/claude-task-tracker) logs requests
passively in the AI's own words. Foreman's combination — your asks verbatim + probes that compute "done" + a control that checks the
checker + lessons that must leave a record + a council — we have not found elsewhere; if you know a tool that does it, tell us.

**Why people pick Foreman:**

- **Zero effort.** You don't change how you talk to Claude. The hooks do the bookkeeping.
- **Honest by construction.** Nobody can mark a promise "done" to look good. Probes decide, and the control keeps the probes honest.
- **Built for long projects.** Weeks of sessions, dozens of compactions, requests made in passing: that's exactly where things get lost, and where Foreman helps most.
- **Plays well with others.** Keep Task Master or Backlog.md for planning. Foreman sits next to them and makes sure nothing you asked for falls through the cracks.
- **Safe to try.** It touches only your project folder, backs up your settings first and uninstalls cleanly while keeping your data.

## Install in 2 minutes

**You need:** **Python 3.8+** ([python.org](https://www.python.org/downloads/), tick *"Add python.exe to PATH"* on Windows) and **Antigravity** (or **Claude Code** with `--harness claude` / `both`).

**1. Get the `antigravity` branch**

```bash
git clone -b antigravity https://github.com/BenderBlender/Claude-Code-Foreman.git
```

or pick branch `antigravity`, click **Code → Download ZIP**, and unpack it.

**2. Install it into your project**

By default on this branch, the installer sets up the native Antigravity plugin (`.agents/plugins/foreman/`) without touching `.claude/`, `CLAUDE.md`, or your project's root `AGENTS.md`:

<table>
<tr><th>macOS / Linux</th><th>Windows</th></tr>
<tr>
<td>

```bash
cd Claude-Code-Foreman
./install.sh /path/to/your/project --lang en
```

</td>
<td>

Double-click `install.bat`, drag your project folder into the window and press **Enter**. Or from a terminal:

```bat
install.bat "C:\path\to\project" --lang en
```

</td>
</tr>
</table>

Installer options:
- `--harness antigravity|claude|both`: target harness (defaults to `antigravity` on this branch; override with `FOREMAN_HARNESS`; `--harness both` installs both plugins side-by-side sharing `.foreman/`).
- `--uninstall [--harness antigravity|claude|both] [--purge]`: removes only Foreman files for the selected harness while preserving `.foreman/` data (unless `--purge`).

**3. Restart Antigravity** (or Claude Code if using `--harness claude|both`) — `.agents/plugins/foreman/hooks.json` loads automatically (`SessionStart`, `PreInvocation`, `PreToolUse`, `PostToolUse`, `Stop`).

<details>
<summary><b>What changes in Antigravity mode (`.agents/plugins/foreman/`)</b></summary>

- `.foreman/`: engine (`foreman.py`, `recall.py`, `act.py`, `panel.py`, `board.py`, `antigravity.py`) and shared registry data (`promises.jsonl`, `inbox.jsonl`, `rules.jsonl`, `owner.jsonl`, `config.json`).
- `.agents/plugins/foreman/plugin.json` & `hooks.json`: native camelCase lifecycle hooks (`SessionStart`, `PreInvocation` with step/hash deduplication and `CHECKPOINT` compaction detection, lock-free `PreToolUse` note buffering + immediate `deny`, async `invoke_subagent` contract verification on `PostToolUse`/`Stop`).
- `.agents/plugins/foreman/rules/AGENTS.md`: compact Antigravity rules kept separate from your root `AGENTS.md` (avoiding the 24 KB cap).
- `.agents/plugins/foreman/skills/`: `foreman-council`, `foreman-panel`, and `foreman-audit` (project status + blind council judge protocol for `invoke_subagent`).
- Manual CLI fallback: `python -X utf8 .foreman/antigravity.py start|compact|prompt|stop ...`.
- Offline replay of Antigravity transcripts: `python -X utf8 .foreman/foreman.py replay --tools <path/to/transcript.jsonl> --show`.

</details>

The installer runs a self-test before it finishes:

```text
Done. Foreman is installed.
Self-test: the control worked (the fake probes failed), the session hook answers.
```

<details>
<summary><b>What exactly changes in your project</b></summary>

Nothing outside the project folder is touched, except the EGM plugin itself (see the 2.7 section), which lives in Claude Code's plugin store.

| What | Where | Notes |
|---|---|---|
| The engine and your data | `.foreman/` (`foreman.py`, `promises.jsonl`, `inbox.jsonl`, `config.json`) | your registry is kept on every update |
| Lessons (2.0) | `.foreman/` (`recall.py`, `lexicon.json`, `rules.jsonl`, `ledger.md`, `eval.jsonl`, `events.jsonl`, `RULES.md`) | `lexicon.json` is yours to extend and is never overwritten |
| Three hooks | `.claude/settings.local.json` | your personal settings file, usually not committed; the previous version is backed up to `.foreman/backup/` and your own hooks are kept |
| The `foreman` agent | `.claude/agents/foreman.md` | |
| The blind judge | `.claude/agents/foreman-judge.md` | used by the council |
| The council procedure | `.claude/skills/foreman-council/SKILL.md` | loaded only when a council runs |
| EGM bridge (2.7) | four read rules in `.claude/settings.local.json` and one rule in the `CLAUDE.md` section; the plugin itself is in Claude Code's plugin store | a bridge to the `egm@egm` plugin; uninstalling Foreman keeps the plugin |
| A rules section | `CLAUDE.md`, between `<!-- foreman:start -->` and `<!-- foreman:end -->` | the rest of the file is left alone |

</details>

## Using it

**Just talk.** Ask for things the way you always do. Claude files each request as a promise with your quote and probes.

**Ask "What's the project status?"** You get the brief, plus a one-screen report from the `foreman` agent: done since last time, in progress, waiting for you, forgotten or stuck, and the three next steps.

A brief looks like this:

```text
FOREMAN (01.11 19:50; registry .foreman/promises.jsonl): 12 items · by probes done 7 · partly 2 · not 3 · waiting for you 1
In progress: P-009 «CSV export for reports» → add the Export button to web/reports.html
Next by priority: P-011 «Rate limits per plan»; P-012 «Dark theme»
Probes green but status «todo/doing» — verify and mark «accepted»: P-010
RED — «accepted» but the probes disagree: P-004 «Health endpoint»
Control: ok (the fake probes failed)
Parking: a new ask mid-work → set P-… status=parked next="…" on the current item first, then the new one.
```

**Accept the work** by telling Claude "P-007 accepted". Its status becomes `accepted`, and from then on the probes guard it against regressions.

**By hand**, if you like:

```bash
python .foreman/foreman.py brief            # the short brief
python .foreman/foreman.py status           # full report into .foreman/STATUS.md
python .foreman/foreman.py add '{"title": "…", "quote": "…", "probes": ["file:…"]}'
python .foreman/foreman.py set P-003 status=parked next="…"
python .foreman/foreman.py take I-0002 --as P-007     # or: skip I-0002 --why "a question, not a task"
python .foreman/foreman.py selftest

# council
python .foreman/foreman.py check P-007 --root ../app-p007-a     # one item's probes on another folder
python .foreman/foreman.py compare P-007 L=. A=../app-p007-a B=../app-p007-b
python .foreman/foreman.py round P-007 '{"tried": ["L","A","B"], "winner": "B", "accepted": true, "why": "…"}'

# lessons (2.0)
python .foreman/foreman.py recall send a comparison of variants       # the rules that fit what you are about to do
python .foreman/foreman.py rule add '{"when": "…", "do": "…", "quote": "…", "keys": "…"}' --situation "the owner's message"
python .foreman/foreman.py rule accept R-003      # the owner's word: proposed → active
python .foreman/foreman.py rule confirm R-003     # still true (the brief lists rules unconfirmed for 60 days)
python .foreman/foreman.py rule replace R-003 --by R-007                 # stopped being true: kept, marked, not recalled
python .foreman/foreman.py cues --deferred        # lessons put off with «отложено: …»
python .foreman/foreman.py rule set R-003 hot=true                     # level 2: always in the brief (active rules only)
python .foreman/foreman.py rule set R-003 guard=nogrep:README.md:TODO level=3
python .foreman/foreman.py recall --eval          # recall@3 and false positives on your own cases

# what Claude was shown, and a regression check of the detectors (2.3)
python .foreman/foreman.py hooklog --n 20         # every line a hook put in front of Claude, and the message it answered
python .foreman/foreman.py hooklog --hook stop    # only the Stop blocks; --grep WORD to search
python .foreman/foreman.py replay --save          # snapshot: how the detectors read your recorded messages (owner.jsonl)
python .foreman/foreman.py replay                 # after a cue / lexicon edit: which PAST messages now read differently (exit 1)
```
In Windows PowerShell 5.1 the quotes inside a JSON argument get stripped: put the JSON in a file and pass `@rule.json`.

## Configuration

`.foreman/config.json`:

| Key | Default | Meaning |
|---|---|---|
| `lang` | `"ru"` | language of messages: `"ru"` or `"en"` (set by `--lang` at install) |
| `stale_days` | `3` | after how many days without movement an item in progress counts as stuck |
| `allow_cmd` | `false` | allow `cmd:` probes (they run shell commands) |
| `orphans` | empty | find abandoned files nothing references, e.g. `{"candidates": ["src/**/*.py"], "corpus": ["**/*.py", "**/*.md"]}` |
| `extra_ask_cues` | `[]` | your own regex cues that mark a message as a request |
| `council` | `{"candidates": 2, "max_rounds": 3, "stop_after": 2}` | candidates per round, the round limit, and how many rounds without a gain stop the council |
| `modules` | `{"promises": true, "lessons": true, "board": false}` | a module that is off adds nothing to any hook (`install.py --modules promises`) |
| `budget` | `{"prompt_chars": 1200, "session_chars": 2000, "recall_hits": 3, "recall_chars": 700, "hot_rows": 5}` | hard caps on what the hooks add to the context |
| `lessons.stop_gate` | `"correction"` | `"off"`: never block; `"correction"`: block a correction without a record; `"all"`: teachings too |
| `lessons.extra_correction_cues` / `extra_teaching_cues` | `[]` | your own regex cues |
| `lessons.rules_extra` | `[]` | globs of an existing rule book (markdown tables / `###` sections) to search read-only; a book with laws (`### P1 · …` sections, rows tagged `[P1]`) gets the law layer: the rows of the law the situation falls under rank higher |
| `lessons.record_paths` | `[]` | regexes of your own files whose edit also counts as a lesson record at the Stop gate (e.g. your rule book) |
| `lessons.record_hint` | `""` | where a lesson is written in this project (e.g. "a row in docs/rules/<area>.md"); the lesson note and the Stop gate then point there instead of `rule add` |
| `lessons.confirm_days` | `60` | an active rule unconfirmed for longer is listed in the brief (`0` = never) |
| `board` | `{"port": 8765, "poll_s": 3, "registries": []}` | the board's port, its refresh period, external registries (kind `cli`: `cmd`, `statuses`, `write_status`, `priorities`, `states`, `tags_from_status`) |
| `lessons.edit_gate` / `lessons.guard_paths` | `"on"` / `[]` | the edit gate; regexes of your own files it guards too |
| `panel` | `{"ask_each_time": true, "timeout_s": 600, "members": [...]}` | the model panel (module `panel`, off by default): ask before a brief leaves the machine, one time limit for the whole round, the members found at install. A member: `enabled`, `model`, `params` (merged into an API request: effort, temperature…), `args` (a CLI's own flags, e.g. a model or an effort), `strip_env`, `num_ctx` (Ollama's context, default 32768 — sent through Ollama's own `/api/chat`, since its OpenAI-compatible address cannot set it). Placeholders in a CLI's `cmd`: `{out}` (the answer file), `{dir}` (its empty working folder). The installer asks about the panel once; `install.py … --ask-panel` asks again. Windows: a `.cmd` shim runs through `cmd.exe`, so a project path with `%` in it may be expanded — keep such paths out. |
| `accept_days` | `14` | how old the owner's words may be for an acceptance |
| `lessons.memory_dir` | `"auto"` | Claude Code's memory folder (read-only); `auto` finds `~/.claude/projects/<project>/memory` |
| `modules.materials` / `attempts` / `engines` | `true` | three parts of 2.5 (one `PreToolUse` hook «tool»; all five off → the 2.4 edit hook) |
| `modules.act_recall` / `heartbeat` | `false` | recall by the action and the heartbeat — switches, off until the owner turns them on (the council of 11.11) |
| `act.hot_books` | `[]` | globs of rule books whose table rows are HOT (recall by the action, the heartbeat); `rules.jsonl` level ≥ 2 is always hot |
| `act.keys_books` | `null` | globs of books whose rows carry Keys cells — a hot row without Keys borrows them (`null` = `lessons.rules_extra`) |
| `act.recall_every_min` / `recall_rules` / `recall_min_trigger` / `recall_min_score` | `30` / `2` / `2` / `10` | one rule at most once per N minutes; rules per action; trigger words in common; the BM25 bar (its scale grows with the book — tune it from `replay --tools … --show`) |
| `act.guard_marks` | hooks, guards, «refuses» / «denies» | a regex: a rule whose text matches has a guard of its own — recall by the action stays silent |
| `act.check_files` | `"view\|render\|sheet\|…"` | which edited files are tools that LOOK (their edit is searched too) |
| `act.beat_min` / `beat_silence_min` / `beat_day_max` / `beat_rules` / `beat_chars` | `45` / `30` / `10` / `3` / `650` | the heartbeat: minutes between beats; the owner's silence; beats a day; rules; characters |
| `act.attempt_window_min` / `attempt_warn` / `attempt_block` / `attempts_deny` | `20` / `3` / `5` / `false` | attempts: the window, the warning, the refusal (off by default) |
| `act.attempt_ignore` | test runners, npm, pip, `foreman.py` | regexes of commands never counted |
| `act.bookkeeping` | `["foreman\\.py"]` | regexes of simple commands that are bookkeeping — never work (materials), an attempt or an engine's use (add the project's registry) |
| `act.wrappers` | `[]` | regexes of wrapper scripts whose arguments are the real job (`gpu_guard\\.ps1`); a script whose QUOTED argument starts with a command is unwrapped anyway |
| `act.look_tools` | `[]` | regexes of script names that LOOK at results (`^measure_`, `^compare_page\\.py$` …) — never an attempt |
| `modules.advisor` | `false` | the advisor's events (2.6) — the owner's decision |
| `advisor` | `{"name": "advisor", "models": ["fable"], "day_max": 3, "brief_words": 700, "registries": [], "mark": "costly", "doing": ["doing", "в работе"]}` | the advisor's name in the notes, the model of its calls, the day's ceiling, the brief's size, the registries (JSONL) whose marked items in work are costly decisions, the in-work statuses |
| `act.gate_hours` / `remind_min` / `ack_hours` | `8` / `20` / `12` | a «first» material gates for N hours; the Stop reminder period; how long an `engine ack` holds |
| `engines` | `[]` | `[{"name": "P3-SAM", "match": "p3.?sam", "doc": "docs/P3SAM.md", "section": "Modes", "deny_first": false}]` |

## Uninstall

```bash
./install.sh /path/to/project --uninstall --lang en    # Windows: install.bat "C:\path\to\project" --uninstall --lang en
```

This removes the hooks, the agent and the `CLAUDE.md` section (and the EGM read rules it wrote; the EGM plugin itself stays: `claude plugin uninstall egm@egm`). **Your data in `.foreman/` stays.** Add `--purge` to move `.foreman/` aside as `.foreman_removed_<time>`. It is never erased.

## FAQ

<details>
<summary><b>Does Foreman send my code or prompts anywhere?</b></summary>

No. Everything runs locally as a small Python script. The only network calls are the `get:` probes you write yourself, against URLs you choose.
</details>

<details>
<summary><b>Will it slow Claude down or break my session?</b></summary>

The hooks are short local Python runs with hard timeouts (10 seconds for the inbox and reminder hooks, 30 for the brief, which runs your probes). A hook that fails is silently ignored, because a hook must never break the session.
</details>

<details>
<summary><b>I already have hooks in my project.</b></summary>

The installer merges with them. Your hooks stay, only Foreman's own entries are added or replaced, and the old settings file is backed up first.
</details>

<details>
<summary><b>Can my team share the registry?</b></summary>

Yes. `.foreman/promises.jsonl` is plain text in your repo; commit it to keep history and share it. The hooks live in each person's `.claude/settings.local.json`, so everyone who wants the automation runs the installer once.
</details>

<details>
<summary><b>My messages are in English. Does request detection work?</b></summary>

Yes. Request cues are built in for both English and Russian, whatever the message language setting is, and you can add your own with `extra_ask_cues`.
</details>

<details>
<summary><b>The server was down and my <code>get:</code> probe failed. Is the item now "not built"?</b></summary>

No. A server that doesn't answer makes the probe "not checked", never "not built". Foreman won't call your work missing just because a server is offline.
</details>

<details>
<summary><b>Does it fight with Claude Code's own memory?</b></summary>

No. Foreman only reads Claude Code's memory folder (and `CLAUDE.md`, your skills) to find what fits a message. It never writes there. Your
rulings live in `.foreman/rules.jsonl` with your exact words; Claude's own notes stay where Claude keeps them.
</details>

<details>
<summary><b>I don't want the lessons, only the promises.</b></summary>

Install with `--modules promises` (EGM is then not installed either: module `egm` is on only if named; or set `"modules": {"lessons": false}` in `.foreman/config.json`). An off module adds nothing to any hook.
</details>

<details>
<summary><b>How much context do the hooks cost?</b></summary>

An ordinary message: nothing. A request: one short inbox line. A correction: the lesson protocol plus at most three fitting rules, never
more than 1,200 characters in all. The session start: the brief plus hot rules, at most 2,000 characters. All caps are in `budget`.
</details>

<details>
<summary><b>The board does not open (or shows a list of files).</b></summary>

Start it from a terminal or by double-clicking `.foreman/board.bat`: the link with the start key is printed in that window, and the
browser opens it. If the configured port (8765) is taken by another program, the board takes the next free one and says so in the
window — use the link printed there. A leftover helper server (for instance `python -m http.server 8765` that an agent started for a
test and forgot) is the usual culprit: since 2.1.1 the board takes its port exclusively, so it can no longer «share» a busy port and
send your browser to the wrong server.
</details>

## The story

Foreman was built by Claude together with a film producer who was building a 3D previsualisation studio with Claude Code, in November 2026. An audit of that project found seven lost promises of the same kind. The design was chosen by a panel of four models (Fable, a Claude critic, ChatGPT and Gemini), and all four said the same thing: a separate "boss" that reads the same notes would lose things the same way. What you need is a registry where *readiness is computed by a check, not by memory*.

Other tools manage tasks. Foreman keeps **a person's promises, verbatim**, and checks for itself whether they were kept.

## License

[MIT](LICENSE) © 2026 BenderBlender. Bug reports and ideas are welcome in [Issues](https://github.com/BenderBlender/Claude-Code-Foreman/issues).
