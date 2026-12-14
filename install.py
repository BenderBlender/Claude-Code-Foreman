#!/usr/bin/env python3
"""Foreman (Прораб) installer — puts Foreman into Antigravity and/or Claude Code projects.

  python install.py [PROJECT_DIR] [--harness antigravity|claude|both] [--lang ru|en] [--modules promises,lessons] [--yes]
                                                                  --harness: antigravity (default on this branch), claude, or both
                                                                  (env override: FOREMAN_HARNESS); both harnesses share .foreman/
                                                                  --modules: promises (the asks), lessons (the rules, 2.0); both by default
                                                                  2.4: contract (a subagent's output file is checked), rules_paths
                                                                  (rules with paths: .claude/rules + the edit hook) — both on by default;
                                                                  2.5: materials, attempts, engines — knowledge at the moment of action
                                                                  (act.py, one PreToolUse hook «tool») — on; act_recall, heartbeat —
                                                                  switches, off (the council of 11.11) until the owner names them;
                                                                  2.7: egm — the Elephant-Goldfish Model (EGM, «рыбослоник») is
                                                                  installed WITH Foreman (when Claude CLI is present or --harness claude|both)
  python install.py [PROJECT_DIR] --uninstall [--harness ...] [--purge] [--yes]
Windows: double-click install.bat (or drag the project folder onto it). macOS / Linux: ./install.sh
What it does (nothing outside PROJECT_DIR is touched):
  PROJECT/.foreman/            foreman.py (the engine), config.json, promises.jsonl, inbox.jsonl — your data, kept on update
  PROJECT/.claude/agents/foreman.md            the thin «foreman» agent (judges, writes the one-screen status)
  PROJECT/.claude/agents/foreman-judge.md      the blind judge of the council (ranks anonymous candidates by a frozen rubric)
  PROJECT/.claude/skills/foreman-council/      the council procedure for hard items (a search that keeps the best verified version)
  PROJECT/.claude/settings.local.json          three hooks (UserPromptSubmit «inbox», Stop «stop», SessionStart «session») —
                                               the LOCAL settings file (personal, not committed); the old file is backed up first
  PROJECT/CLAUDE.md                            a section between <!-- foreman:start --> and <!-- foreman:end --> (the rules)
  module egm (2.7) — the ONE thing outside PROJECT_DIR: the EGM plugin goes into Claude Code's own plugin store (scope «user», as
  EGM's authors install it); inside the project it adds read rules for the plugin's agents/docs/resources/skills to
  settings.local.json and one rule to the CLAUDE.md section
Standard library only, Python 3.8+."""
import datetime as dt
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys

KIT = os.path.dirname(os.path.abspath(__file__))
MARK = '.foreman/foreman.py'
START, END = '<!-- foreman:start -->', '<!-- foreman:end -->'

TXT = {
    'ru': {'ask_dir': 'Перетащите сюда папку проекта (или впишите путь) и нажмите Enter: ', 'no_dir': 'Нет такой папки: {p}',
           'confirm': 'Установить Прораба в «{p}»? [д/н] ', 'confirm_un': 'Убрать Прораба из «{p}»? [д/н] ', 'cancel': 'Отменено.',
           'py': 'Нужен Python 3.8 или новее (сейчас {v}).', 'done': 'Готово. Прораб установлен.',
           'next': ['Перезапустите Claude Code в этом проекте (или откройте /hooks и примите изменения) — хуки подхватятся.',
                    'Пишите просьбы как обычно: каждая попадёт во «входящие», а Claude заведёт по ней пункт с проверками.',
                    'Спросите «что у нас по проекту?» — Claude покажет сводку и позовёт агента foreman для подробного отчёта.',
                    'Сложный пункт? Скажите «консилиум по P-…» — Claude сравнит 2–3 варианта и оставит лучший проверенный, а не последний.',
                    'Реестр: .foreman/promises.jsonl · сводка вручную: python .foreman/foreman.py brief'],
           'next_agy': ['Перезапустите сессию Antigravity в этом проекте — плагин .agents/plugins/foreman/ и хуки (hooks.json) подхватятся автоматически.',
                        'Пишите просьбы как обычно: PreInvocation и Stop сами фиксируют входящие, уроки и сводку после CHECKPOINT.',
                        'Спросите «что у нас по проекту?» — ассистент покажет сводку и проверит её по протоколу навыка foreman-audit.',
                        'Сложный пункт? Скажите «консилиум по P-…» — навык foreman-council сравнит варианты и оставит лучший проверенный.',
                        'Реестр: .foreman/promises.jsonl · ручной fallback: python -X utf8 .foreman/antigravity.py start'],
           'next_lessons': ['Перезапустите Claude Code в этом проекте (или откройте /hooks и примите изменения) — хуки подхватятся.',
                            'Поправляйте и учите как обычно: ход не закончится, пока урок не записан (правило, журнал, память, навык).',
                            'Правила: python .foreman/foreman.py rule list · поиск: python .foreman/foreman.py recall <слова>'],
           'next_agy_lessons': ['Перезапустите сессию Antigravity в этом проекте — плагин .agents/plugins/foreman/ подхватит хуки уроков автоматически.',
                                'Поправляйте и учите как обычно: ход не закончится, пока урок не записан (правило, журнал, память, навык).',
                                'Правила: python -X utf8 .foreman/foreman.py rule list · поиск: python -X utf8 .foreman/foreman.py recall <слова>'],
           'kept_own': 'Оставлен ваш файл (он отличается от копии набора): {p}',
           'panel_found': 'Консилиум моделей (2.2): на важные решения Claude может собирать мнения нескольких нейросетей — тех, что у вас есть. Найдено:',
           'panel_none': '  внешних нейросетей не найдено (Codex / Gemini / Qwen CLI, ключи OPENAI_API_KEY / GEMINI_API_KEY / OPENROUTER_API_KEY…, Ollama, LM Studio); субагенты Claude других моделей есть всегда',
           'panel_ask': 'Включить консилиум моделей? Бриф уходит выбранным нейросетям; перед каждой отправкой Claude спросит вас. [д/н] ',
           'contract_rule': ('{n}. **Задание субагенту — с файлом результата.** Бриф агенту, который должен что-то записать, кончается строкой '
                             '«Файл результата: `путь`». Прораб проверит файл, когда агент остановится: нет файла → агент продолжит и запишет; '
                             'если так и не записал — вам скажут «этап НЕ сделан»: продолжите ТОГО ЖЕ агента (SendMessage), не запускайте нового.'),
           'agy_contract_rule': ('{n}. **Задание субагенту — с файлом результата.** Бриф агенту (`invoke_subagent`), который должен что-то записать, '
                                 'кончается строкой «Файл результата: `путь`». Прораб проверит файл к завершению хода (`fullyIdle`): если файла '
                                 'нет — вам скажут «этап НЕ сделан»: продолжите ТОГО ЖЕ субагента (`send_message`), не запускайте нового.'),
           'act_rule': ('{n}. **Знание в момент действия (2.5).** Перед действием Прораб может показать раздел разбора '
                        'движка, «попытка N» или (если владелец включил) горячее правило к нему — это знание, сверься с ним. Материалы владельца («сначала изучи …» + ссылки) — СНАЧАЛА '
                        'источники, разбор в файл (что взято, что не прочитано) → `foreman.py material read M-… --study <файл>`; откладывание '
                        '— `material skip M-… --why "…"`. Третий вариант того же скрипта — остановиться: 2–3 разных подхода в OPTIONS.md, '
                        'выбрать один. Отказ Прораба всегда один и с выходом: прочитать причину, а не повторять вслепую. «Советник (повод N)» — '
                        'повод позвать сильного советника (если владелец включил): решение за тобой, бриф ≤ 700 слов, потолок вызовов в день.'),
           'egm_rule': ('{n}. **Рыбослоник (EGM) — дизайн до кода** (модуль egm). Дорогое решение (архитектура, формат данных, публичный API, '
                        'выбор стека) → у пункта проба на дизайн-документ и на отчёт ревью; код — после ревью. Мелочи — без EGM (ревью дорогое). '
                        'Команды `/egm:egm-brainstorm`, `/egm:egm-draft`, `/egm:egm-review`, `/egm:egm-drift-report`, `/egm:egm-lite` запускает '
                        'владелец: Skill-инструмент их не вызывает; попросил без команды — прочитать `SKILL.md` навыка и идти по нему. Рецензенты '
                        'EGM только читают — строку «Файл результата» им не писать, отчёт пишет главный контекст или `egm:egm-synthesizer`. Отчёт '
                        'ревью → `evidence` пункта; находки, которые решено чинить, — свои пункты с цитатой из отчёта; расхождение документа с '
                        'кодом (`/egm:egm-drift-report`) — пункт. Консилиум выбирает из 2–3 кандидатов, EGM проверяет один документ — не путать.\n'
                        'EGM artifact directory: {dir}'),
           'egm_found': 'Рыбослоник (EGM {v}) найден и подключён: рецензенты читают свои инструкции без запросов, файл результата с них не требуется.',
           'egm_installed': 'Рыбослоник (EGM {v}) установлен из {src} (область {scope}) и подключён. Перезапустите Claude Code — появятся команды /egm:…',
           'egm_enabled': 'Рыбослоник (EGM {v}) был выключен — включён и подключён.',
           'egm_no_cli': ('Рыбослоник НЕ установлен: не найдена программа claude (Claude Code CLI). Поставьте вручную: '
                          '`claude plugin marketplace add {src}` и `claude plugin install egm@egm`, затем запустите установку Прораба снова. '
                          'Прораб работает и без него.'),
           'egm_failed': ('Рыбослоник НЕ установлен ({why}). Вручную: `claude plugin marketplace add {src}` и `claude plugin install egm@egm`, '
                          'затем установка Прораба снова. Прораб работает и без него.'),
           'egm_kept': 'Рыбослоник оставлен: это плагин Claude Code, а не проекта. Убрать: `claude plugin uninstall egm@egm`.',
           'panel_rule': ('10. **Важное, дорогое решение → консилиум моделей** (модуль panel, его включил владелец). Навык `foreman-panel`: один бриф '
                          'без секретов → независимые ответы (`python .foreman/foreman.py panel run …` + свои субагенты других моделей) → проверка '
                          'утверждений → `DECISION.md` → владельцу до сборки. Перед отправкой брифа наружу — спросить владельца.'),
           'own_note': 'Прораб здесь ведёт только УРОКИ (модуль lessons) по книге правил самого проекта.',
           'own_8': ('8. **Поправка владельца → урок.** Сообщение похоже на поправку («опять», «забыл», «я же просил»…) → протокол урока: '
                     'правило уже есть? (`python .foreman/foreman.py recall …`); корень причины; где ещё повторится; запись: {hint}. В конце '
                     'ответа — «записано: <где>» (после записи) или «не поправка: <почему>»: ход не закончится, пока запись не сделана.'),
           'own_9': ('9. **Перед незнакомым действием** — `python .foreman/foreman.py recall <что собираюсь сделать>` (книга правил проекта, '
                     'память, навыки). Решения владельца живут там же: {hint}; Прораб их только читает.'),
           'selftest_ok': 'Самопроверка: контроль сработал (подставные пробы провалились), хук сводки отвечает.',
           'selftest_bad': 'ВНИМАНИЕ: самопроверка не прошла — пришлите вывод выше разработчику.',
           'backup': 'Копия прежних настроек: {p}', 'un_done': 'Прораб убран (хуки, агенты, навык консилиума, раздел CLAUDE.md).',
           'un_done_agy': 'Прораб для Antigravity убран (плагин .agents/plugins/foreman/).',
           'un_done_both': 'Прораб убран (Antigravity-плагин и файлы Claude Code).',
           'bad_harness': 'Неизвестный --harness «{h}» (допустимо: antigravity, claude, both).',
           'un_kept': 'Ваши данные остались в .foreman/ (удалить: --purge — папка будет отложена в сторону, не стёрта).',
           'purged': 'Папка .foreman отложена: {p}', 'yes': ('д', 'да', 'y', 'yes'),
           'bad_settings': 'Не читается {p} ({err}). Поправьте файл (или переименуйте его) и запустите установку снова — ничего не изменено.',
           'bad_marks': 'В CLAUDE.md есть только одна из меток раздела Прораба — раздел не тронут, поправьте метки вручную.'},
    'en': {'ask_dir': 'Drag the project folder here (or type its path) and press Enter: ', 'no_dir': 'No such folder: {p}',
           'confirm': 'Install Foreman into "{p}"? [y/n] ', 'confirm_un': 'Remove Foreman from "{p}"? [y/n] ', 'cancel': 'Cancelled.',
           'py': 'Python 3.8 or newer is needed (this is {v}).', 'done': 'Done. Foreman is installed.',
           'next': ['Restart Claude Code in this project (or open /hooks and accept the changes) — the hooks will load.',
                    'Ask for things as usual: every ask goes into the inbox and Claude files a promise with checks for it.',
                    'Ask "what is the project status?" — Claude shows the brief and calls the foreman agent for a full report.',
                    'A hard item? Say "council on P-…" — Claude compares 2–3 versions and keeps the best verified one, not the latest.',
                    'Registry: .foreman/promises.jsonl · brief by hand: python .foreman/foreman.py brief'],
           'next_agy': ['Restart the Antigravity session in this project — the .agents/plugins/foreman/ plugin and hooks.json will load automatically.',
                        'Ask for things as usual: PreInvocation and Stop automatically capture inbox asks, lessons, and CHECKPOINT briefs.',
                        'Ask "what is the project status?" — follow the foreman-audit skill protocol for a reality-checked summary.',
                        'A hard item? Say "council on P-…" — the foreman-council skill compares options and keeps the best verified one.',
                        'Registry: .foreman/promises.jsonl · manual fallback: python -X utf8 .foreman/antigravity.py start'],
           'next_lessons': ['Restart Claude Code in this project (or open /hooks and accept the changes) — the hooks will load.',
                            'Correct and teach as usual: the turn does not end until the lesson is recorded (a rule, the ledger, memory, a skill).',
                            'Rules: python .foreman/foreman.py rule list · search: python .foreman/foreman.py recall <words>'],
           'next_agy_lessons': ['Restart the Antigravity session in this project — the .agents/plugins/foreman/ plugin will load the lesson hooks automatically.',
                                'Correct and teach as usual: the turn does not end until the lesson is recorded (a rule, the ledger, memory, a skill).',
                                'Rules: python -X utf8 .foreman/foreman.py rule list · search: python -X utf8 .foreman/foreman.py recall <words>'],
           'kept_own': 'Your own file is kept (it differs from the kit copy): {p}',
           'panel_found': 'Model panel (2.2): for important decisions Claude can gather the opinions of several AI models — the ones you have. Found:',
           'panel_none': '  no outside models found (Codex / Gemini / Qwen CLI, keys OPENAI_API_KEY / GEMINI_API_KEY / OPENROUTER_API_KEY…, Ollama, LM Studio); Claude\'s own subagents of other models are always there',
           'panel_ask': 'Switch the model panel on? The brief goes to the chosen models; Claude asks you before each sending. [y/n] ',
           'contract_rule': ('{n}. **A brief to a subagent names its output file.** A brief for an agent that must write something ends with '
                             '«Output file: `path`». Foreman checks the file when the agent stops: missing → the agent goes on and writes it; '
                             'still missing → you are told «the phase is NOT done»: resume THE SAME agent (SendMessage), do not spawn a new one.'),
           'agy_contract_rule': ('{n}. **A brief to a subagent names its output file.** A brief for `invoke_subagent` that must write something ends with '
                                 '«Output file: `path`». Foreman checks the file before turn end (`fullyIdle`): if missing, you are told '
                                 '«the phase is NOT done»: resume THE SAME subagent (`send_message`), do not spawn a new one.'),
           'act_rule': ('{n}. **Knowledge at the moment of action (2.5).** Before an action Foreman may show an engine\'s notes, '
                        '«attempt N» or (if the owner switched it on) a hot rule for it — that is knowledge, check against it. The owner\'s materials («study … first» + links) — the sources '
                        'FIRST, notes in a file (what was taken, what was not read) → `foreman.py material read M-… --study <file>`; a delay '
                        '— `material skip M-… --why "…"`. The third variant of the same script — stop: 2–3 different approaches in '
                        'OPTIONS.md, pick one. A refusal of Foreman is always one and has an exit: read the reason, do not just repeat. «Advisor (event N)» '
                        '— a reason to call a strong advisor (if the owner switched it on): your call, a brief ≤ 700 words, a ceiling of calls a day.'),
           'egm_rule': ('{n}. **The Elephant-Goldfish Model (EGM) — design before code** (module egm). A costly decision (architecture, data '
                        'format, public API, the stack) → the item gets a probe on the design doc and on the review report; code comes after the '
                        'review. Small things — without EGM (a review is expensive). The commands `/egm:egm-brainstorm`, `/egm:egm-draft`, '
                        '`/egm:egm-review`, `/egm:egm-drift-report`, `/egm:egm-lite` are the owner\'s to start: the Skill tool does not run them; '
                        'asked without a command — read the skill\'s `SKILL.md` and follow it. EGM reviewers only read — no «Output file» line for '
                        'them, the main context or `egm:egm-synthesizer` writes the report. The review report → the item\'s `evidence`; findings '
                        'chosen to fix — their own items quoting the report; a doc that drifted from the code (`/egm:egm-drift-report`) — an item. '
                        'The council picks among 2–3 candidates, EGM reviews one document — do not confuse them.\n'
                        'EGM artifact directory: {dir}'),
           'egm_found': 'The Elephant-Goldfish Model (EGM {v}) found and bridged: reviewers read their instructions without prompts, no output file is asked of them.',
           'egm_installed': 'The Elephant-Goldfish Model (EGM {v}) installed from {src} (scope {scope}) and bridged. Restart Claude Code — the /egm:… commands appear.',
           'egm_enabled': 'The Elephant-Goldfish Model (EGM {v}) was disabled — enabled and bridged.',
           'egm_no_cli': ('The Elephant-Goldfish Model is NOT installed: the claude program (Claude Code CLI) was not found. Install it by hand: '
                          '`claude plugin marketplace add {src}` and `claude plugin install egm@egm`, then run the Foreman installer again. '
                          'Foreman works without it.'),
           'egm_failed': ('The Elephant-Goldfish Model is NOT installed ({why}). By hand: `claude plugin marketplace add {src}` and '
                          '`claude plugin install egm@egm`, then the Foreman installer again. Foreman works without it.'),
           'egm_kept': 'The Elephant-Goldfish Model stays: it is a Claude Code plugin, not the project\'s. To remove: `claude plugin uninstall egm@egm`.',
           'panel_rule': ('10. **An important, costly decision → the model panel** (module panel, switched on by the owner). Skill `foreman-panel`: one '
                          'brief without secrets → independent answers (`python .foreman/foreman.py panel run …` + own subagents of other models) → '
                          'check the claims → `DECISION.md` → to the owner before building. Ask the owner before the brief leaves the machine.'),
           'own_note': "Foreman runs only LESSONS here (module lessons), over the project's own rule book.",
           'own_8': ("8. **The owner's correction → a lesson.** A message that looks like a correction (\"again\", \"you forgot\", \"I told you\"…) "
                     '→ the lesson protocol: already a rule? (`python .foreman/foreman.py recall …`); the root cause; where else it repeats; '
                     'record: {hint}. End the reply with «recorded: <where>» (after writing it) or «not a correction: <why>»: the turn does '
                     'not end until the record is made.'),
           'own_9': ('9. **Before an unfamiliar action** — `python .foreman/foreman.py recall <what I am about to do>` (the project\'s rule '
                     "book, memory, skills). The owner's decisions live there too: {hint}; Foreman only reads them."),
           'selftest_ok': 'Self-test: the control worked (the fake probes failed), the session hook answers.',
           'selftest_bad': 'WARNING: the self-test failed — send the output above to the developer.',
           'backup': 'Previous settings backed up: {p}', 'un_done': 'Foreman removed (hooks, agents, the council skill, CLAUDE.md section).',
           'un_done_agy': 'Foreman for Antigravity removed (.agents/plugins/foreman/ plugin).',
           'un_done_both': 'Foreman removed (Antigravity plugin and Claude Code files).',
           'bad_harness': 'Unknown --harness "{h}" (allowed: antigravity, claude, both).',
           'un_kept': 'Your data stays in .foreman/ (to remove: --purge — the folder is moved aside, not erased).',
           'purged': 'The .foreman folder moved aside: {p}', 'yes': ('y', 'yes', 'д', 'да'),
           'bad_settings': 'Cannot read {p} ({err}). Fix (or rename) the file and run the installer again — nothing was changed.',
           'bad_marks': 'CLAUDE.md has only one of the Foreman section marks — the section was left alone; fix the marks by hand.'},
}

SPLASH = r"""
        _______
     __/  ___  \__        ╔═══════════════════════════════════════╗
    |__  |___|  __|       ║   ПРОРАБ  ·  FOREMAN                  ║
       \_______/          ║   обещания проекта не теряются        ║
     .-'  ___  '-.        ║   a project's promises don't get lost ║
    /    [ ✓ ]    \       ╚═══════════════════════════════════════╝
   |   [ ✓ ][   ]  |
    \____[   ]____/      для Antigravity и Claude Code · for Antigravity & Claude Code
"""


def out(s=''):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode('ascii', 'replace').decode('ascii'))


def ask(q, yes_all):
    if yes_all:
        return True
    try:
        return input(q).strip().lower() in L['yes']
    except EOFError:
        return False


def read_json(p, default):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except (OSError, ValueError):
        return default


def write_json(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + '.tmp'
    io.open(tmp, 'w', encoding='utf-8', newline='\n').write(json.dumps(d, ensure_ascii=False, indent=2) + '\n')
    os.replace(tmp, p)


def stamp():
    return dt.datetime.now().strftime('%Y%m%d_%H%M%S')


ACT_MODULES = ('materials', 'act_recall', 'heartbeat', 'attempts', 'engines', 'advisor')
# (the council of 11.11: recall by the action and the heartbeat were the noise of a real day — switches, off by default; the advisor
#  (2.6) is the owner's decision — its events and ceiling are his)
ACT_DEFAULT = {'materials': True, 'act_recall': False, 'heartbeat': False, 'attempts': True, 'engines': True, 'advisor': False}
ALL_MODULES = ('promises', 'lessons', 'board', 'panel', 'contract', 'rules_paths', 'egm') + ACT_MODULES
TOOL_MATCH = 'Bash|PowerShell|Edit|Write|MultiEdit|NotebookEdit|Agent|Task'

# ---------------------------------------------------------------- module egm (2.7): the Elephant-Goldfish Model
# (the owner, 21.11: «сделай интеграцию прораба и рыбослоника, так что бы при установке прораба ставился и он», then «Ставить
#  всегда». A BRIDGE, not a copy: EGM is Google's plugin with its own releases — a copy inside Foreman would fall behind. Measured on
#  the author's machine 21.11: an EGM reviewer runs under Foreman's hooks with no Foreman text in its context (omitClaudeMd); its
#  persona files live OUTSIDE the project (the plugin's folder), so read rules are needed; and the reviewers cannot write — rule 10's
#  «Файл результата» would have blocked them once (fixed in foreman.py: contract.readonly_types gets them while the module is on).)
EGM_DEFAULT = {'source': 'google/elephant-goldfish-model', 'scope': 'user', 'artifact_dir': 'docs/designs'}
EGM_DIRS = ('agents', 'docs', 'resources', 'skills')
EGM_OK = ('found', 'installed', 'enabled')


def _cli_version(p):
    """(2, 1, 321) from …\\claude-code\\2.1.321\\…\\claude.exe — the newest copy of the desktop app's CLI wins"""
    m = re.search(r'claude-code[\\/](\d+(?:\.\d+)*)', p)
    return tuple(int(x) for x in m.group(1).split('.')) if m else ()


def claude_cli():
    """the Claude Code CLI as an argv prefix, or None. FOREMAN_CLAUDE_CLI first (a path — a .py runs with this Python; «none» = no CLI,
    the tests); then `claude` on PATH; then the copy the desktop app ships (21.11: on the author's Windows machine the only CLI was
    %LOCALAPPDATA%\\Claude-Data\\<app>\\claude-code\\<version>\\<hash>\\claude.exe — not on PATH); then the native installer's place"""
    env = os.environ.get('FOREMAN_CLAUDE_CLI', '').strip()
    if env:
        return None if env.lower() == 'none' else [sys.executable, env] if env.endswith('.py') else [env]
    w = shutil.which('claude')
    if w:
        return [w]
    lad = os.environ.get('LOCALAPPDATA', '')
    found = glob.glob(os.path.join(lad, 'Claude-Data', '*', 'claude-code', '*', '*', 'claude.exe')) if lad else []
    if found:
        return [max(found, key=lambda p: (_cli_version(p), os.path.getmtime(p)))]
    for p in (os.path.join(os.path.expanduser('~'), '.local', 'bin', 'claude'), os.path.join(os.path.expanduser('~'), '.claude', 'local', 'claude')):
        for q in (p, p + '.exe'):
            if os.path.isfile(q):
                return [q]
    return None


def run_cli(cli, *args, timeout=300):
    """(exit code or None, output); never raises — the EGM step must not break Foreman's install"""
    try:
        r = subprocess.run(list(cli) + list(args), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, str(e)


def cli_json(cli, *args):
    code, text = run_cli(cli, *args, '--json')
    try:
        return json.loads(text[text.index('['):]) if code == 0 else None
    except ValueError:
        return None


def egm_plugin(cli):
    """the installed EGM plugin's row of `claude plugin list --json` (id egm@…), or None"""
    return next((p for p in (cli_json(cli, 'plugin', 'list') or []) if isinstance(p, dict) and str(p.get('id', '')).startswith('egm@')), None)


def rule_path(p):
    """a path in Claude Code's permission-rule form: //c/Users/… on Windows (a lower-case drive, no colon — «//C:/…» does not match,
    EGM's docs/claude.md), //home/… elsewhere"""
    p = os.path.abspath(p).replace('\\', '/').rstrip('/')
    return '//' + p[0].lower() + p[2:] if re.match(r'^[A-Za-z]:/', p) else '/' + p if p.startswith('/') else p


def egm_root(plug):
    """where the plugin's files are READ from: the source folder of a folder marketplace (21.11: ${CLAUDE_PLUGIN_ROOT} was the clone,
    not the cache), else the cache folder with its version segment as «*» (a rule naming one version stops matching after an update)"""
    if plug.get('readFromFolder'):
        return rule_path(plug['readFromFolder'])
    ip = rule_path(plug.get('installPath') or '')
    v = str(plug.get('version') or '')
    return ip[:-len(v)] + '*' if v and ip.endswith('/' + v) else ip


def egm_setup(cfg):
    """find EGM → bridge it; missing → add the marketplace (if not known) and install; disabled → enable. Fills cfg['egm'] and returns
    the read rules for settings.local.json ([] when EGM is not there). Every failure is said once, with the commands to run by hand"""
    e = cfg['egm']
    cli = claude_cli()
    if not cli:
        e.update(status='no_cli'); out(L['egm_no_cli'].format(src=e['source'])); return []
    plug, status = egm_plugin(cli), 'found'
    if plug is None:
        if 'egm' not in {m.get('name') for m in (cli_json(cli, 'plugin', 'marketplace', 'list') or []) if isinstance(m, dict)}:
            code, text = run_cli(cli, 'plugin', 'marketplace', 'add', e['source'], '--scope', e['scope'])
            if code != 0:
                e.update(status='failed'); out(L['egm_failed'].format(why=(text.strip().splitlines() or ['?'])[-1][:200], src=e['source'])); return []
        code, text = run_cli(cli, 'plugin', 'install', 'egm@egm', '--scope', e['scope'])
        plug, status = egm_plugin(cli), 'installed'
        if code != 0 or plug is None:
            e.update(status='failed'); out(L['egm_failed'].format(why=(text.strip().splitlines() or ['?'])[-1][:200], src=e['source'])); return []
    elif plug.get('enabled') is False:
        run_cli(cli, 'plugin', 'enable', plug['id'])
        plug, status = egm_plugin(cli), 'enabled'
        if plug is None or plug.get('enabled') is False:
            e.update(status='failed'); out(L['egm_failed'].format(why='plugin enable', src=e['source'])); return []
    root = egm_root(plug)
    e.update(status=status, version=str(plug.get('version') or ''), id=plug.get('id'), root=root)
    out(L['egm_' + status].format(v=e['version'], src=e['source'], scope=e['scope']))
    return [f'Read({root}/{d}/**)' for d in EGM_DIRS] if root else []


def set_read_rules(settings, old, new):
    """settings.local.json permissions.allow: our previous EGM rules out, the new ones in (the owner's own rules are never touched)"""
    perm = settings.get('permissions') if isinstance(settings.get('permissions'), dict) else {}
    allow = [r for r in (perm.get('allow') or []) if r not in old]
    allow += [r for r in new if r not in allow]
    if allow:
        settings['permissions'] = {**perm, 'allow': allow}
    elif perm:
        rest = {k: v for k, v in perm.items() if k != 'allow'}
        if rest:
            settings['permissions'] = rest
        else:
            settings.pop('permissions', None)
    return settings


def hooks_block(proj, promises=True, contract=True, rules_paths=True, act=True):
    py = sys.executable.replace('\\', '/')
    fm = os.path.join(proj, '.foreman', 'foreman.py').replace('\\', '/')
    cmd = lambda mode: f'"{py}" "{fm}" hook {mode}'           # noqa: E731
    return {'UserPromptSubmit': [{'hooks': [{'type': 'command', 'command': cmd('prompt'), 'timeout': 10}]}],
            'Stop': [{'hooks': [{'type': 'command', 'command': cmd('stop'), 'timeout': 10}]}],
            'SessionStart': [{'matcher': 'startup|resume|compact', 'hooks': [{'type': 'command', 'command': cmd('session'), 'timeout': 30}]}],
            # (the CLI's own task list: a task naming P-… closes only without red probes — 2.1)
            **({'TaskCompleted': [{'hooks': [{'type': 'command', 'command': cmd('task'), 'timeout': 30}]}]} if promises else {}),
            # (2.4: the subagent contract — a brief's «Файл результата: `…`» must exist when the subagent stops; the parent hears it)
            **({'SubagentStop': [{'hooks': [{'type': 'command', 'command': cmd('subagent'), 'timeout': 10}]}],
                'SubagentStart': [{'hooks': [{'type': 'command', 'command': cmd('subagent-start'), 'timeout': 10}]}],
                'PostToolUse': [{'matcher': 'Agent|Task', 'hooks': [{'type': 'command', 'command': cmd('agent-done'), 'timeout': 10}]}]}
               if contract else {}),
            # (2.4: a rule whose paths lie OUTSIDE the project — shown before an edit of a matching file; inside → .claude/rules.
            #  2.5: ONE PreToolUse process per working tool call does both that and act.py — the knowledge at the moment of action)
            **({'PreToolUse': [{'matcher': TOOL_MATCH, 'hooks': [{'type': 'command', 'command': cmd('tool'), 'timeout': 10}]}]} if act else
               {'PreToolUse': [{'matcher': 'Edit|Write|MultiEdit|NotebookEdit',
                                'hooks': [{'type': 'command', 'command': cmd('edit'), 'timeout': 10}]}]} if rules_paths else {})}


def strip_ours(settings):
    """the settings without any hook entry whose command runs .foreman/foreman.py"""
    hooks = settings.get('hooks') or {}
    for ev in list(hooks):
        kept = []
        for group in hooks[ev]:
            hs = [h for h in group.get('hooks', []) if MARK not in str(h.get('command', '')).replace('\\', '/')]
            if hs:
                kept.append({**group, 'hooks': hs})
        if kept:
            hooks[ev] = kept
        else:
            del hooks[ev]
    if hooks:
        settings['hooks'] = hooks
    else:
        settings.pop('hooks', None)
    return settings


def claude_section(proj, lang, remove=False, promises=True, hint='', panel=False, contract=False, act=False, egm_dir=''):
    p = os.path.join(proj, 'CLAUDE.md')
    s = io.open(p, encoding='utf-8').read() if os.path.exists(p) else ''
    if (START in s) != (END in s):                          # (one mark without the other: never guess where the section ends)
        out(L['bad_marks']); return
    if START in s and END in s:
        a, b = s.index(START), s.index(END) + len(END)
        s = (s[:a].rstrip('\n') + ('\n\n' if s[:a].strip() else '') + s[b:].lstrip('\n')).rstrip('\n') + ('\n' if s.strip() else '')
    if not remove:
        sec = io.open(os.path.join(KIT, 'foreman', f'claude_section.{lang}.md'), encoding='utf-8').read().strip()
        if not promises:                                    # (lessons only — a project with its own registry: no promise rules here)
            head, _, rest = sec.partition('\n')
            keep = [l for l in rest.splitlines() if l[:3] in ('8. ', '9. ')]
            note = ('Прораб здесь ведёт только УРОКИ (модуль lessons): правила владельца в `.foreman/rules.jsonl`.' if lang == 'ru' else
                    "Foreman runs only LESSONS here (module lessons): the owner's rules in `.foreman/rules.jsonl`.")
            sec = head + '\n\n' + (TXT[lang]['own_note'] if hint else note) + '\n\n' + '\n'.join(keep)
        if hint:                                            # (the project's own rule book: one book, not two — 04.11)
            sec = '\n'.join(TXT[lang]['own_8'].format(hint=hint) if l[:3] == '8. ' else TXT[lang]['own_9'].format(hint=hint)
                             if l[:3] == '9. ' else l for l in sec.splitlines())
        if panel:
            sec += '\n' + TXT[lang]['panel_rule']
        if contract:                                        # (2.4: the subagent contract — the marker the hook looks for)
            sec += '\n' + TXT[lang]['contract_rule'].format(n=11 if panel else 10)
        if act:                                             # (2.5: knowledge at the moment of action — what its notes and refusals mean)
            sec += '\n' + TXT[lang]['act_rule'].format(n=10 + bool(panel) + bool(contract))
        if egm_dir:                                         # (2.7: only when EGM is really there — a rule about a missing plugin misleads)
            sec += '\n' + TXT[lang]['egm_rule'].format(n=10 + bool(panel) + bool(contract) + bool(act), dir=egm_dir)
        s =(s.rstrip('\n') + '\n\n' if s.strip() else '') + START + '\n' + sec + '\n' + END + '\n'
    if s.strip() or os.path.exists(p):
        io.open(p, 'w', encoding='utf-8', newline='\n').write(s)


def mark_legacy(fdir):
    """2.1 accepts only with the owner's logged words; what was accepted BEFORE is marked {"legacy": true} once, so the brief tells it
    apart from an acceptance that went around the check (Fable's review 1.3)"""
    for n, done in (('promises.jsonl', 'accepted'), ('rules.jsonl', 'active')):
        p = os.path.join(fdir, n)
        rows = []
        for line in io.open(p, encoding='utf-8'):
            try:
                rows.append(json.loads(line))
            except ValueError:
                rows.append(line.rstrip('\n'))           # (an unreadable line is kept as it is)
        hit = 0
        for r in rows:
            if isinstance(r, dict) and r.get('status') == done and not r.get('accepted'):
                r['accepted'] = {'legacy': True}
                hit += 1
        if hit:
            io.open(p, 'w', encoding='utf-8', newline='\n').write(''.join((json.dumps(r, ensure_ascii=False) if isinstance(r, dict) else r)
                                                                         + '\n' for r in rows))


KIT_FILES = [('agent_foreman.md', 'agents/foreman.md', 'promises'), ('agent_judge.md', 'agents/foreman-judge.md', 'promises'),
             ('skill_council.md', 'skills/foreman-council/SKILL.md', 'promises'),
             ('skill_panel.md', 'skills/foreman-panel/SKILL.md', 'panel')]   # (kit file → its place under .claude/ → the module it needs)
AGY_KIT_FILES = [
    ('agy_skill_council.md', 'skills/foreman-council/SKILL.md', 'promises'),
    ('agy_skill_panel.md', 'skills/foreman-panel/SKILL.md', 'panel'),
    ('agy_skill_audit.md', 'skills/foreman-audit/SKILL.md', 'promises'),
]
AGY_RULE_MARK = '<!-- generated by Foreman -->'
AGY_TOOL_MATCH = 'run_command|edit_file|write_file|invoke_subagent'


def _agy_hook_cmd(proj, ev):
    if os.name == 'nt':
        py = sys.executable
        agy = os.path.join(proj, '.foreman', 'antigravity.py')
        return f'call "{py}" -X utf8 "{agy}" hook {ev}'
    py = sys.executable.replace('\\', '/')
    agy = os.path.join(proj, '.foreman', 'antigravity.py').replace('\\', '/')
    return f'"{py}" -X utf8 "{agy}" hook {ev}'


def agy_hooks_block(proj, promises=True, contract=True, rules_paths=True, act=True):
    """Native Antigravity hooks.json structure (flat for SessionStart/PreInvocation/Stop; grouped for PreToolUse/PostToolUse)."""
    spec = {
        'SessionStart': [{'type': 'command', 'command': _agy_hook_cmd(proj, 'SessionStart'), 'timeout': 30}],
        'PreInvocation': [{'type': 'command', 'command': _agy_hook_cmd(proj, 'PreInvocation'), 'timeout': 10}],
        'Stop': [{'type': 'command', 'command': _agy_hook_cmd(proj, 'Stop'), 'timeout': 10}],
    }
    if act or rules_paths or contract:
        spec['PreToolUse'] = [{
            'matcher': AGY_TOOL_MATCH,
            'hooks': [{'type': 'command', 'command': _agy_hook_cmd(proj, 'PreToolUse'), 'timeout': 10}],
        }]
    if contract:
        spec['PostToolUse'] = [{
            'matcher': 'invoke_subagent',
            'hooks': [{'type': 'command', 'command': _agy_hook_cmd(proj, 'PostToolUse'), 'timeout': 10}],
        }]
    return spec


def _agy_rules_text(lang, promises=True, hint='', panel=False, contract=False, act=False, egm_dir=''):
    sec = io.open(os.path.join(KIT, 'foreman', f'agy_rules.{lang}.md'), encoding='utf-8').read().strip()
    if not promises:
        head, _, rest = sec.partition('\n')
        keep = [l for l in rest.splitlines() if l[:3] in ('8. ', '9. ')]
        note = ('Прораб здесь ведёт только УРОКИ (модуль lessons): правила владельца в `.foreman/rules.jsonl`.' if lang == 'ru' else
                "Foreman runs only LESSONS here (module lessons): the owner's rules in `.foreman/rules.jsonl`.")
        sec = head + '\n\n' + (TXT[lang]['own_note'] if hint else note) + '\n\n' + '\n'.join(keep)
    if hint:
        sec = '\n'.join(TXT[lang]['own_8'].format(hint=hint) if l[:3] == '8. ' else TXT[lang]['own_9'].format(hint=hint)
                        if l[:3] == '9. ' else l for l in sec.splitlines())
    if panel:
        sec += '\n' + TXT[lang]['panel_rule']
    if contract:
        sec += '\n' + TXT[lang]['agy_contract_rule'].format(n=11 if panel else 10)
    if act:
        sec += '\n' + TXT[lang]['act_rule'].format(n=10 + bool(panel) + bool(contract))
    if egm_dir:
        sec += '\n' + TXT[lang]['egm_rule'].format(n=10 + bool(panel) + bool(contract) + bool(act), dir=egm_dir)
    return AGY_RULE_MARK + '\n' + sec + '\n'


def _backup_if_diff(dst, new_bytes, bdir):
    if os.path.exists(dst) and io.open(dst, 'rb').read() != new_bytes:
        os.makedirs(bdir, exist_ok=True)
        shutil.copy2(dst, os.path.join(bdir, 'agy_' + os.path.basename(os.path.dirname(dst)) + '__' + os.path.basename(dst)))


def agy_plugin_install(proj, lang, cfg, bdir, promises=True, panel=False, contract=False, act=False, rules_paths=True, egm_dir=''):
    pdir = os.path.join(proj, '.agents', 'plugins', 'foreman')
    os.makedirs(pdir, exist_ok=True)
    pj = os.path.join(pdir, 'plugin.json')
    write_json(pj, {'name': 'foreman', 'repository': 'https://github.com/BenderBlender/Claude-Code-Foreman'})
    hp = os.path.join(pdir, 'hooks.json')
    hooks_doc = read_json(hp, {}) if os.path.exists(hp) else {}
    if not isinstance(hooks_doc, dict):
        hooks_doc = {}
    hooks_doc['foreman'] = agy_hooks_block(proj, promises=promises, contract=contract, rules_paths=rules_paths, act=act)
    _backup_if_diff(hp, (json.dumps(hooks_doc, ensure_ascii=False, indent=2) + '\n').encode('utf-8'), bdir)
    write_json(hp, hooks_doc)
    rules_dst = os.path.join(pdir, 'rules', 'AGENTS.md')
    os.makedirs(os.path.dirname(rules_dst), exist_ok=True)
    rules_body = _agy_rules_text(lang, promises=promises, hint=str((cfg.get('lessons') or {}).get('record_hint') or '')[:160],
                                 panel=panel, contract=contract, act=act, egm_dir=egm_dir)
    _backup_if_diff(rules_dst, rules_body.encode('utf-8'), bdir)
    io.open(rules_dst, 'w', encoding='utf-8', newline='\n').write(rules_body)
    for src, dst, mod in AGY_KIT_FILES:
        if cfg['modules'].get(mod):
            full = os.path.join(pdir, dst)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            put(os.path.join(KIT, 'foreman', src), full, bdir)


def panel_offer(proj, fdir, cfg, yes_all, modules):
    """2.2 — the model panel is OFFERED, the owner decides: the members found here are shown and stored (so he can edit them), the
    question asked interactively; a silent install (--yes) leaves it off unless --modules names it"""
    r = subprocess.run([sys.executable, os.path.join(fdir, 'foreman.py'), 'panel', 'detect', '--json'], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=60)
    try:
        found = json.loads(r.stdout)
    except ValueError:
        found = []
    keep = ('name', 'kind', 'label', 'enabled', 'cmd', 'stdin', 'strip_env', 'args', 'base_url', 'key_env', 'model', 'models', 'params',
            'num_ctx', 'note')
    outside = [m for m in found if m.get('kind') != 'subagent']
    said_yes = modules is not None and 'panel' in modules  # (the owner named it — or answers «yes» below; otherwise nothing is switched on)
    if modules is None and not cfg['modules'].get('panel') and not yes_all and (not cfg['panel'].get('offered') or '--ask-panel' in sys.argv):
        out(L['panel_found'])
        for m in found:
            out(f"  • {m.get('label', m['name'])} — {m.get('how', '')}" + (f" ({m['note']})" if m.get('note') else ''))
        if not outside:
            out(L['panel_none'])
        said_yes = cfg['modules']['panel'] = ask(L['panel_ask'], False)
        cfg['panel']['offered'] = dt.date.today().isoformat()   # (asked once; an update does not ask again — `--ask-panel` does)
    known = {m.get('name') for m in (cfg['panel'].get('members') or []) if isinstance(m, dict)}
    for m in outside:                                     # (a member found NOW is on only if the owner said yes now — review M2)
        if m['name'] not in known:
            m['enabled'] = bool(said_yes and m.get('ready'))
    cfg['panel']['members'] = [{k: m[k] for k in keep if k in m} for m in outside]
    write_json(os.path.join(fdir, 'config.json'), cfg)


def put(src, dst, bdir):
    """copy a kit file over a project file; the old one, if different, goes to .foreman/backup/<stamp>/ first (2.0)"""
    if os.path.exists(dst) and io.open(dst, 'rb').read() != io.open(src, 'rb').read():
        os.makedirs(bdir, exist_ok=True)
        shutil.copy2(dst, os.path.join(bdir, os.path.basename(os.path.dirname(dst)) + '__' + os.path.basename(dst)))
    shutil.copy2(src, dst)


def install(proj, lang, yes_all, modules=None, egm_source='', harness='antigravity'):
    if not ask(L['confirm'].format(p=proj), yes_all):
        out(L['cancel']); return 1
    fdir = os.path.join(proj, '.foreman')
    os.makedirs(fdir, exist_ok=True)
    bdir = os.path.join(fdir, 'backup', stamp())
    core_files = ['foreman.py', 'recall.py', 'act.py', 'board.py', 'board.html', 'panel.py', 'lexicon.json']
    if harness in ('antigravity', 'both'):
        core_files.append('antigravity.py')
    for n in core_files:
        if n != 'lexicon.json' or not os.path.exists(os.path.join(fdir, n)):     # (the owner's own words stay in his lexicon)
            put(os.path.join(KIT, 'foreman', n), os.path.join(fdir, n), bdir)
    cfg = read_json(os.path.join(fdir, 'config.json'), {})
    cfg = {'lang': lang, 'stale_days': 3, 'allow_cmd': False, 'orphans': {'candidates': [], 'corpus': []}, 'extra_ask_cues': [], **cfg, 'lang': lang}
    cfg['council'] = {'candidates': 2, 'max_rounds': 3, 'stop_after': 2, **(cfg.get('council') or {})}
    cfg['modules'] = {'promises': True, 'lessons': True, 'board': False, 'panel': False, 'contract': True, 'rules_paths': True,
                      **ACT_DEFAULT, **(cfg.get('modules') or {})}
    cfg['modules'].setdefault('egm', True)                  # (2.7: the owner «Ставить всегда» — on for a new install AND an update)
    if modules is not None:
        cfg['modules'] = {m: m in modules for m in ALL_MODULES}
    egm_old = list((cfg.get('egm') or {}).get('rules') or [])   # (the read rules the previous install wrote — replaced, not doubled)
    cfg['egm'] = {**EGM_DEFAULT, **(cfg.get('egm') or {})}
    if egm_source:
        cfg['egm']['source'] = egm_source
    # (2.5, act.py: the hot rule books for recall by the action and the heartbeat; the engine map — both the project's to fill)
    cfg['act'] = {'hot_books': [], **(cfg.get('act') or {})}
    cfg.setdefault('engines', [])
    # (2.6: the advisor — who it is, the model of its calls, the day's ceiling, the brief's size, registries with «costly» items)
    cfg['advisor'] = {'name': 'советник' if lang == 'ru' else 'advisor', 'models': ['fable'], 'day_max': 3, 'brief_words': 700,
                      'registries': [], 'mark': 'costly', **(cfg.get('advisor') or {})}
    cfg['panel'] = {'ask_each_time': True, 'timeout_s': 600, 'members': [], **(cfg.get('panel') or {})}
    cfg['board'] = {'port': 8765, 'poll_s': 3, 'token_file': '', 'registries': [], **(cfg.get('board') or {})}
    cfg['budget'] = {'prompt_chars': 1200, 'session_chars': 2000, 'recall_hits': 3, 'recall_chars': 700, 'hot_rows': 5, **(cfg.get('budget') or {})}
    cfg['lessons'] = {'stop_gate': 'correction', 'extra_correction_cues': [], 'extra_teaching_cues': [], 'rules_extra': [],
                      'record_paths': [], 'record_hint': '', 'confirm_days': 60, 'memory_dir': 'auto', 'index_skills': True, **(cfg.get('lessons') or {})}
    write_json(os.path.join(fdir, 'config.json'), cfg)
    panel_offer(proj, fdir, cfg, yes_all, modules)
    if not cfg['modules'].get('egm'):
        cfg['egm']['status'] = 'off'
        egm_new = []
    elif harness == 'antigravity' and not claude_cli():
        if cfg['egm'].get('status') not in EGM_OK:
            cfg['egm']['status'] = 'skipped'
        egm_new = list(cfg['egm'].get('rules') or [])
    else:
        egm_new = egm_setup(cfg)
    cfg['egm']['rules'] = egm_new
    write_json(os.path.join(fdir, 'config.json'), cfg)
    for n in ('promises.jsonl', 'inbox.jsonl', 'rules.jsonl', 'eval.jsonl', 'events.jsonl', 'owner.jsonl'):
        io.open(os.path.join(fdir, n), 'a', encoding='utf-8').close()
    mark_legacy(fdir)
    if cfg['modules'].get('board'):                       # (a double-click opens the board: a console window is the owner's terminal)
        io.open(os.path.join(fdir, 'board.bat'), 'w', encoding='utf-8', newline='\r\n').write(   # (newline= makes each \n a \r\n)
            f'@echo off\nchcp 65001 >nul\ncd /d "%~dp0.."\n"{sys.executable}" "%~dp0foreman.py" board\npause\n')
        io.open(os.path.join(fdir, 'board.sh'), 'w', encoding='utf-8', newline='\n').write(
            f'#!/bin/sh\ncd "$(dirname "$0")/.." && exec "{sys.executable}" .foreman/foreman.py board\n')
    if not os.path.exists(os.path.join(fdir, 'ledger.md')):
        io.open(os.path.join(fdir, 'ledger.md'), 'w', encoding='utf-8').write('# Ledger — kept | revised | dropped -> what -> evidence\n\n')
    act = any(cfg['modules'].get(m, True) for m in ACT_MODULES)
    egm_dir = cfg['egm']['artifact_dir'] if cfg['egm'].get('status') in EGM_OK else ''
    if harness in ('claude', 'both'):
        for src, dst, mod in KIT_FILES:                    # (lessons only: the promise-side agents and skill are not ours to write)
            if cfg['modules'].get(mod):
                dst = os.path.join(proj, '.claude', dst)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                put(os.path.join(KIT, 'foreman', src), dst, bdir)
        sp = os.path.join(proj, '.claude', 'settings.local.json')
        if os.path.exists(sp):
            try:                                            # (review 04.11: an unreadable file was silently replaced)
                json.load(io.open(sp, encoding='utf-8'))
            except ValueError as e:
                out(L['bad_settings'].format(p=sp, err=e)); return 1
            os.makedirs(os.path.join(fdir, 'backup'), exist_ok=True)
            bk = os.path.join(fdir, 'backup', f'settings.local.json.{stamp()}')
            shutil.copy2(sp, bk)
            out(L['backup'].format(p=bk))
        settings = strip_ours(read_json(sp, {}))
        hooks = settings.setdefault('hooks', {})
        for ev, groups in hooks_block(proj, cfg['modules'].get('promises', True), cfg['modules'].get('contract', True),
                                      cfg['modules'].get('rules_paths', True), act).items():
            hooks.setdefault(ev, []).extend(groups)
        set_read_rules(settings, egm_old, egm_new)
        write_json(sp, settings)
        if cfg['modules'].get('rules_paths', True) and cfg['modules'].get('lessons', True):   # (the active rules with paths → .claude/rules)
            subprocess.run([sys.executable, os.path.join(fdir, 'foreman.py'), 'rules', 'export'], capture_output=True)
        claude_section(proj, lang, promises=cfg['modules'].get('promises', True), hint=str(cfg['lessons'].get('record_hint') or '')[:160],
                       panel=cfg['modules'].get('panel', False), contract=cfg['modules'].get('contract', True), act=act,
                       egm_dir=egm_dir)
    if harness in ('antigravity', 'both'):
        agy_plugin_install(proj, lang, cfg, bdir, promises=cfg['modules'].get('promises', True),
                           panel=cfg['modules'].get('panel', False), contract=cfg['modules'].get('contract', True),
                           act=act, rules_paths=cfg['modules'].get('rules_paths', True), egm_dir=egm_dir)
    if os.path.isdir(bdir):
        out(L['backup'].format(p=bdir))
    out(L['done'])
    promises = cfg['modules'].get('promises', True)
    ok = selftest(proj, promises, harness=harness)
    out(L['selftest_ok'] if ok else L['selftest_bad'])
    if harness in ('antigravity', 'both'):
        for line in L['next_agy'] if promises else L['next_agy_lessons']:
            out('  • ' + line)
    if harness in ('claude', 'both'):
        for line in L['next'] if promises else L['next_lessons']:
            out('  • ' + line)
    return 0 if ok else 2


def selftest(proj, promises=True, harness='antigravity'):
    fm = os.path.join(proj, '.foreman', 'foreman.py')
    run = lambda *a, inp=None: subprocess.run([sys.executable, fm, *a], input=inp, capture_output=True, text=True, encoding='utf-8',
                                              errors='replace')
    a = run('selftest')
    good = a.returncode == 0
    bad_out = []
    if not good:
        bad_out.append(a.stdout + a.stderr)
    if harness in ('claude', 'both'):
        b = run('hook', 'session', inp='{"source": "startup"}')
        try:
            ctx = json.loads(b.stdout)['hookSpecificOutput']['additionalContext']
        except (ValueError, KeyError, TypeError):
            ctx = ''
        if promises:
            ok_c = b.returncode == 0 and bool(ctx)
        else:                                                   # (lessons only: a quiet session is right; the recall must answer)
            c = run('recall', 'test')
            ok_c = b.returncode == 0 and c.returncode == 0
            if not ok_c:
                bad_out.append(c.stdout + c.stderr)
        if not ok_c:
            good = False
            bad_out.append(b.stdout + b.stderr)
    if harness in ('antigravity', 'both'):
        pdir = os.path.join(proj, '.agents', 'plugins', 'foreman')
        pj = read_json(os.path.join(pdir, 'plugin.json'), None)
        hj = read_json(os.path.join(pdir, 'hooks.json'), None)
        ok_files = isinstance(pj, dict) and pj.get('name') == 'foreman' and isinstance(hj, dict) and 'foreman' in hj
        agy = os.path.join(proj, '.foreman', 'antigravity.py')
        ag = subprocess.run([sys.executable, '-X', 'utf8', agy, 'hook', 'SessionStart'],
                            input=json.dumps({'conversationId': 'selftest', 'cwd': proj}),
                            capture_output=True, text=True, encoding='utf-8', errors='replace')
        try:
            ag_res = json.loads(ag.stdout)
        except ValueError:
            ag_res = None
        ok_ag = ok_files and ag.returncode == 0 and isinstance(ag_res, dict)
        if promises:
            ok_ag = ok_ag and bool((ag_res or {}).get('injectSteps'))
        else:
            c = run('recall', 'test')
            ok_ag = ok_ag and c.returncode == 0
            if c.returncode != 0:
                bad_out.append(c.stdout + c.stderr)
        if not ok_ag:
            good = False
            bad_out.append(ag.stdout + ag.stderr)
    if not good:
        out('\n'.join(bad_out))
    return good


def uninstall(proj, purge, yes_all, harness='antigravity'):
    if not ask(L['confirm_un'].format(p=proj), yes_all):
        out(L['cancel']); return 1
    egm = read_json(os.path.join(proj, '.foreman', 'config.json'), {}).get('egm') or {}
    if harness in ('claude', 'both'):
        sp = os.path.join(proj, '.claude', 'settings.local.json')
        if os.path.exists(sp):                                  # (2.7: the EGM read rules WE wrote go too; the plugin itself stays)
            write_json(sp, set_read_rules(strip_ours(read_json(sp, {})), list(egm.get('rules') or []), []))
        skill = os.path.join(proj, '.claude', 'skills', 'foreman-council')
        for src, dst, _ in KIT_FILES:
            dst = os.path.join(proj, '.claude', dst)
            if os.path.exists(dst):                           # (only the kit's own unchanged copy goes; an adapted one is the owner's)
                if io.open(dst, 'rb').read() == io.open(os.path.join(KIT, 'foreman', src), 'rb').read():
                    os.remove(dst)
                else:
                    out(L['kept_own'].format(p=dst))
        for d in (skill, os.path.join(proj, '.claude', 'skills', 'foreman-panel'), os.path.dirname(skill), os.path.join(proj, '.claude', 'agents')):
            if os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)
        rd = os.path.join(proj, '.claude', 'rules')               # (2.4: only the rules Foreman generated — marked in the file)
        for name in (os.listdir(rd) if os.path.isdir(rd) else []):
            p = os.path.join(rd, name)
            if name.startswith('foreman-') and name.endswith('.md') and '<!-- generated by Foreman' in io.open(p, encoding='utf-8', errors='replace').read():
                os.remove(p)
        if os.path.isdir(rd) and not os.listdir(rd):
            os.rmdir(rd)
        claude_section(proj, 'ru', remove=True)
    if harness in ('antigravity', 'both'):
        pdir = os.path.join(proj, '.agents', 'plugins', 'foreman')
        hp = os.path.join(pdir, 'hooks.json')
        if os.path.exists(hp):
            hd = read_json(hp, {})
            if isinstance(hd, dict) and 'foreman' in hd:
                hd.pop('foreman', None)
                if hd:
                    write_json(hp, hd)
                else:
                    os.remove(hp)
            elif not hd:
                os.remove(hp)
        pj = os.path.join(pdir, 'plugin.json')
        if os.path.exists(pj) and (read_json(pj, {}) or {}).get('name') == 'foreman':
            os.remove(pj)
        rp = os.path.join(pdir, 'rules', 'AGENTS.md')
        if os.path.exists(rp) and AGY_RULE_MARK in io.open(rp, encoding='utf-8', errors='replace').read():
            os.remove(rp)
        for src, dst, _ in AGY_KIT_FILES:
            full = os.path.join(pdir, dst)
            if os.path.exists(full):
                if io.open(full, 'rb').read() == io.open(os.path.join(KIT, 'foreman', src), 'rb').read():
                    os.remove(full)
                else:
                    out(L['kept_own'].format(p=full))
        for d in (
            os.path.join(pdir, 'skills', 'foreman-council'),
            os.path.join(pdir, 'skills', 'foreman-panel'),
            os.path.join(pdir, 'skills', 'foreman-audit'),
            os.path.join(pdir, 'skills'),
            os.path.join(pdir, 'rules'),
            pdir,
            os.path.join(proj, '.agents', 'plugins'),
        ):
            if os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)
    out(L['un_done_both'] if harness == 'both' else L['un_done_agy'] if harness == 'antigravity' else L['un_done'])
    if harness in ('claude', 'both') and egm.get('status') in EGM_OK:
        out(L['egm_kept'])
    fdir = os.path.join(proj, '.foreman')
    if purge and os.path.isdir(fdir):
        aside = os.path.join(proj, f'.foreman_removed_{stamp()}')
        shutil.move(fdir, aside)
        out(L['purged'].format(p=aside))
    elif os.path.isdir(fdir):
        out(L['un_kept'])
    return 0


def main(argv):
    global L
    lang = argv[argv.index('--lang') + 1] if '--lang' in argv and argv.index('--lang') + 1 < len(argv) else 'ru'
    L = TXT.get(lang, TXT['ru'])
    out(SPLASH)
    if sys.version_info < (3, 8):
        out(L['py'].format(v=sys.version.split()[0])); return 1
    harness = (argv[argv.index('--harness') + 1] if '--harness' in argv and argv.index('--harness') + 1 < len(argv)
               else os.environ.get('FOREMAN_HARNESS', '') or 'antigravity').strip().lower()
    if harness not in ('antigravity', 'claude', 'both'):
        out(L['bad_harness'].format(h=harness)); return 1
    pos = [a for i, a in enumerate(argv) if not a.startswith('--') and (i == 0 or argv[i - 1] not in ('--lang', '--modules', '--egm-source', '--harness'))]
    proj = pos[0] if pos else ''
    if not proj:
        try:
            proj = input(L['ask_dir'])
        except EOFError:
            proj = ''
    proj = os.path.abspath(proj.strip().strip('"').strip("'"))
    if not os.path.isdir(proj):
        out(L['no_dir'].format(p=proj)); return 1
    if '--lang' not in argv:                                # (an update keeps the project's language — review 04.11)
        lang = read_json(os.path.join(proj, '.foreman', 'config.json'), {}).get('lang') or lang
        L = TXT.get(lang, TXT['ru'])
    if '--uninstall' in argv:
        return uninstall(proj, '--purge' in argv, '--yes' in argv, harness=harness)
    mods = None
    if '--modules' in argv and argv.index('--modules') + 1 < len(argv):
        mods = {m.strip() for m in argv[argv.index('--modules') + 1].split(',') if m.strip()}
    src = argv[argv.index('--egm-source') + 1] if '--egm-source' in argv and argv.index('--egm-source') + 1 < len(argv) else ''
    src = os.path.abspath(src) if src and os.path.isdir(src) else src     # (a local clone: the CLI runs elsewhere — give it the full path)
    return install(proj, lang, '--yes' in argv, mods, src, harness=harness)


L = TXT['ru']
if __name__ == '__main__':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
