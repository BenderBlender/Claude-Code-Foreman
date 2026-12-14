#!/usr/bin/env python3
"""Мост Прораба (Foreman) для Antigravity: нативные lifecycle-хуки (hooks.json) + CLI-fallback + общие адаптеры.

Режим 1 — нативные хуки (camelCase JSON на stdin, JSON на stdout, всегда exit 0):
  python -X utf8 .foreman/antigravity.py hook SessionStart|PreInvocation|PreToolUse|PostToolUse|Stop

Режим 2 — ручной CLI-fallback (совместимость со сценариями без hooks.json):
  python -X utf8 .foreman/antigravity.py start|compact|prompt|stop [--session ID] [--file PATH] [--previous-reply TEXT]
"""

import argparse
import contextlib
import datetime as dt
import hashlib
import io
import json
import os
import re
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, '.agy_state.json')
NOTES_FILE = os.path.join(HERE, '.agy_notes.jsonl')
SUBAGENTS_FILE = os.path.join(HERE, '.agy_subagents.jsonl')

USER_REQ_OPEN = re.compile(r'^\s*<USER_REQUEST>\s*\r?\n?')
USER_REQ_CLOSE = re.compile(r'\r?\n?\s*</USER_REQUEST>\s*$')
META_BLOCKS = re.compile(
    r'\s*<(?:ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>[\s\S]*?</(?:ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>\s*',
    re.I,
)
AGY_SYSTEM_PREFIX = re.compile(
    r'^(?:\[plan review(?:\s+due)?\]|<SYSTEM_MESSAGE>|The following is a <SYSTEM_MESSAGE>|BROWSER_HOST_FACTS)',
    re.I,
)


def strip_user_text(text):
    """Убирает служебную обёртку Antigravity (<USER_REQUEST>, <ADDITIONAL_METADATA>, <USER_SETTINGS_CHANGE>)."""
    t = META_BLOCKS.sub('', str(text or '')).strip()
    if '<USER_REQUEST>' in t or '</USER_REQUEST>' in t:
        t = USER_REQ_OPEN.sub('', t)
        t = USER_REQ_CLOSE.sub('', t)
    return t.strip()


def is_system_input(text):
    """True для системных/скрытых сообщений Antigravity, которые не являются репликой владельца."""
    return bool(AGY_SYSTEM_PREFIX.match(str(text or '').strip()))


def norm_tool(name, args):
    """Нормализует имя и аргументы инструмента Antigravity в формат правил Claude Code для ядра Прораба."""
    n = str(name or '')
    a = args if isinstance(args, dict) else {}
    if n == 'run_command':
        shell = 'PowerShell' if os.name == 'nt' else 'Bash'
        return shell, {
            'command': str(a.get('CommandLine') or a.get('command') or ''),
            'description': str(a.get('toolSummary') or a.get('description') or ''),
            '_agy_tool': n,
        }
    if n == 'write_file':
        return 'Write', {
            'file_path': str(a.get('Path') or a.get('file_path') or ''),
            'content': str(a.get('Content') or ''),
            '_agy_tool': n,
        }
    if n == 'edit_file':
        edits = a.get('Edits')
        if isinstance(edits, list) and edits:
            old_s = '\n'.join(str(e.get('Target') or '') for e in edits if isinstance(e, dict))
            new_s = '\n'.join(str(e.get('Replacement') or '') for e in edits if isinstance(e, dict))
        else:
            old_s = str(a.get('Target') or '')
            new_s = str(a.get('Replacement') or '')
        return 'Edit', {
            'file_path': str(a.get('Path') or a.get('file_path') or ''),
            'old_string': old_s,
            'new_string': new_s,
            '_agy_tool': n,
        }
    if n == 'read_file':
        return 'Read', {
            'file_path': str(a.get('Path') or a.get('file_path') or ''),
            '_agy_tool': n,
        }
    if n == 'search_web':
        return 'WebSearch', {
            'query': str(a.get('query') or ''),
            'url': str(a.get('domain') or ''),
            '_agy_tool': n,
        }
    if n == 'invoke_subagent':
        return 'Agent', {
            'subagent_type': str(a.get('TypeName') or 'self'),
            'model': str(a.get('Model') or 'inherit'),
            'prompt': str(a.get('Prompt') or ''),
            'description': str(a.get('Role') or ''),
            '_agy_tool': n,
        }
    return n, dict(a)


def find_transcript(sid, explicit=''):
    """Ищет transcript.jsonl Antigravity по явному пути или conversationId."""
    if explicit and os.path.isfile(explicit):
        return explicit
    sid = str(sid or '').strip()
    if not sid:
        return ''
    roots = []
    env_root = os.environ.get('FOREMAN_AGY_BRAIN', '').strip()
    if env_root:
        roots.append(env_root)
    home = os.path.expanduser('~')
    for app in ('antigravity', 'antigravity-cli', 'antigravity-ide'):
        roots.append(os.path.join(home, '.gemini', app, 'brain'))
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for rel in (os.path.join(sid, '.system_generated', 'logs', 'transcript.jsonl'),
                    os.path.join(sid, 'transcript.jsonl')):
            cand = os.path.join(root, rel)
            if os.path.isfile(cand):
                return cand
    return ''


def _fm():
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import foreman
    return foreman


def _read_stdin_json():
    try:
        raw = sys.stdin.buffer.read() if hasattr(sys.stdin, 'buffer') else sys.stdin.read().encode('utf-8')
        data = json.loads(raw.decode('utf-8-sig', 'replace') or '{}')
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _emit_json(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False))


def _call_foreman_handler(handler, payload):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        handler(payload)
    txt = buf.getvalue().strip()
    if not txt:
        return {}
    try:
        res = json.loads(txt)
        return res if isinstance(res, dict) else {}
    except ValueError:
        return {}


def _load_state():
    try:
        with io.open(STATE_FILE, encoding='utf-8') as f:
            d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get('sessions'), dict):
                return d
    except (OSError, ValueError):
        pass
    return {'sessions': {}}


def _save_state(state):
    sessions = state.get('sessions') or {}
    if len(sessions) > 50:
        ordered = sorted(sessions.items(), key=lambda kv: str((kv[1] or {}).get('ts') or ''), reverse=True)[:50]
        state['sessions'] = dict(ordered)
    tmp = f'{STATE_FILE}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp'
    with io.open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE_FILE)


def _session_entry(state, sid):
    entry = state['sessions'].setdefault(sid, {})
    entry['ts'] = dt.datetime.now().isoformat(timespec='seconds')
    return entry


def _append_jsonl_row(path, row):
    try:
        with io.open(path, 'a', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    except OSError:
        pass


def _append_note(sid, text):
    if not text:
        return
    _append_jsonl_row(NOTES_FILE, {
        'ts': dt.datetime.now().isoformat(timespec='seconds'),
        'session': sid,
        'text': text,
    })


def _consume_notes(sid, entry, state):
    if not os.path.isfile(NOTES_FILE):
        return ''
    try:
        lines = io.open(NOTES_FILE, encoding='utf-8', errors='replace').read().splitlines()
    except OSError:
        return ''
    start = min(max(0, int(entry.get('notes_line') or 0)), len(lines))
    texts = []
    for raw in lines[start:]:
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        if str(row.get('session') or '') == sid and row.get('text'):
            texts.append(str(row['text']))
    entry['notes_line'] = len(lines)
    if len(lines) > 500:
        keep = 200
        cut = len(lines) - keep
        try:
            tmp = f'{NOTES_FILE}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp'
            with io.open(tmp, 'w', encoding='utf-8', newline='\n') as f:
                for l in lines[cut:]:
                    f.write(l + '\n')
            os.replace(tmp, NOTES_FILE)
            for s in state.get('sessions', {}).values():
                if isinstance(s, dict):
                    s['notes_line'] = max(0, int(s.get('notes_line') or 0) - cut)
        except OSError:
            pass
    return '\n'.join(texts)


def _scan_transcript(path, tail=512 * 1024):
    """Возвращает (last_user_step, last_checkpoint_step) из хвоста transcript.jsonl Antigravity."""
    last_user = None
    last_cp = None
    if not path or not os.path.isfile(path):
        return last_user, last_cp
    try:
        size = os.path.getsize(path)
        with open(path, 'rb') as f:
            f.seek(max(0, size - tail))
            data = f.read().decode('utf-8', 'replace')
        if size > tail:
            nl = data.find('\n')
            data = data[nl + 1:] if nl >= 0 else ''
    except OSError:
        return last_user, last_cp
    for line in data.splitlines():
        if '"USER_INPUT"' not in line and '"CHECKPOINT"' not in line:
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        t = e.get('type')
        idx = e.get('step_index')
        if t == 'USER_INPUT':
            src = e.get('source')
            if not src or src == 'USER_EXPLICIT':
                if isinstance(idx, int):
                    last_user = idx
        elif t == 'CHECKPOINT':
            if isinstance(idx, int):
                last_cp = idx
    return last_user, last_cp


def _check_subagent_artifacts(fm, sid, cwd, entry):
    if not fm.CFG['modules'].get('contract') or not os.path.isfile(SUBAGENTS_FILE):
        return
    try:
        lines = io.open(SUBAGENTS_FILE, encoding='utf-8', errors='replace').read().splitlines()
    except OSError:
        return
    checked = set(entry.get('subagents_checked_ids') or [])
    new_checked = False
    for raw in lines:
        if not raw.strip():
            continue
        try:
            rec = json.loads(raw)
        except ValueError:
            continue
        if str(rec.get('session') or '') != sid:
            continue
        aid = str(rec.get('id') or '')
        if not aid or aid in checked:
            continue
        checked.add(aid)
        new_checked = True
        raw_path = str(rec.get('path') or '')
        if not raw_path:
            continue
        target = raw_path if os.path.isabs(raw_path) else os.path.join(cwd or fm.PROJECT, raw_path)
        at = str(rec.get('agent_type') or 'self')
        if not os.path.exists(target):
            fm.append_event({
                'kind': 'agent_artifact_missing',
                'agent_type': at,
                'agent_id': aid,
                'session': sid,
                'path': raw_path,
            })
        else:
            t0 = float(rec.get('ts_epoch') or 0)
            try:
                if t0 and os.path.getmtime(target) < t0 - 2:
                    fm.append_event({
                        'kind': 'agent_artifact_old',
                        'agent_type': at,
                        'agent_id': aid,
                        'session': sid,
                        'path': raw_path,
                    })
            except OSError:
                pass
    if new_checked:
        entry['subagents_checked_ids'] = list(checked)[-200:]
    if len(lines) > 500:
        try:
            tmp = f'{SUBAGENTS_FILE}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp'
            with io.open(tmp, 'w', encoding='utf-8', newline='\n') as f:
                for l in lines[-200:]:
                    f.write(l + '\n')
            os.replace(tmp, SUBAGENTS_FILE)
        except OSError:
            pass


def _inject(text):
    return {'injectSteps': [{'systemMessage': {'systemMessage': text}}]} if text else {}


def _hook_session_start(fm, payload, sid, cwd, tp):
    with fm.locked():
        res = _call_foreman_handler(fm.hook_session, {
            'session_id': sid,
            'cwd': cwd,
            'source': 'startup',
            'transcript_path': tp,
        })
    ctx = ((res.get('hookSpecificOutput') or {}).get('additionalContext') or '').strip()
    return _inject(ctx)


def _hook_pre_invocation(fm, payload, sid, cwd, tp):
    raw_user = str(payload.get('lastUserInput') or '')
    cleaned = strip_user_text(raw_user)
    last_user_step, last_cp_step = _scan_transcript(tp)
    parts = []
    with fm.locked():
        state = _load_state()
        entry = _session_entry(state, sid)
        prev_cp = entry.get('last_checkpoint_step')
        if isinstance(last_cp_step, int) and (prev_cp is None or last_cp_step > prev_cp):
            entry['last_checkpoint_step'] = last_cp_step
            res_c = _call_foreman_handler(fm.hook_session, {
                'session_id': sid,
                'cwd': cwd,
                'source': 'compact',
                'transcript_path': tp,
            })
            c_ctx = ((res_c.get('hookSpecificOutput') or {}).get('additionalContext') or '').strip()
            if c_ctx:
                parts.append(c_ctx)
        if cleaned and not is_system_input(cleaned):
            digest = hashlib.sha256(cleaned.encode('utf-8', 'replace')).hexdigest()[:16]
            sig = f'{last_user_step}:{digest}' if last_user_step is not None else f'hash:{digest}'
            if sig != entry.get('last_prompt_sig'):
                entry['last_prompt_sig'] = sig
                res_p = _call_foreman_handler(fm.hook_prompt, {
                    'session_id': sid,
                    'cwd': cwd,
                    'prompt': cleaned,
                    'transcript_path': tp,
                })
                p_ctx = ((res_p.get('hookSpecificOutput') or {}).get('additionalContext') or '').strip()
                if p_ctx:
                    parts.append(p_ctx)
        notes = _consume_notes(sid, entry, state).strip()
        if notes:
            parts.append(notes)
        _save_state(state)
    budget = max(int((fm.CFG.get('budget') or {}).get('session_chars', 2000)),
                 int((fm.CFG.get('budget') or {}).get('prompt_chars', 1200)))
    combined = fm.fit(parts, budget) if parts else ''
    return _inject(combined)


def _hook_pre_tool_use(fm, payload, sid, cwd, tp):
    tc = payload.get('toolCall') or {}
    raw_name = str(tc.get('name') or '')
    raw_args = tc.get('args') if isinstance(tc.get('args'), dict) else {}
    tc_id = str(tc.get('id') or '')
    norm_name, norm_input = norm_tool(raw_name, raw_args)
    if raw_name == 'invoke_subagent' and fm.CFG['modules'].get('contract'):
        at = str(norm_input.get('subagent_type') or 'self')
        fm.hook_subagent_start({'agent_type': at, 'agent_id': tc_id, 'session_id': sid})
        raw_path = fm.contract_path(str(norm_input.get('prompt') or ''))
        readonly = set((fm.CFG.get('contract') or {}).get('readonly_types') or [])
        if raw_path and at not in readonly:
            _append_jsonl_row(SUBAGENTS_FILE, {
                'ts': dt.datetime.now().isoformat(timespec='seconds'),
                'ts_epoch': time.time(),
                'session': sid,
                'id': tc_id or uuid.uuid4().hex[:12],
                'agent_type': at,
                'path': raw_path,
            })
    res = _call_foreman_handler(fm.hook_tool, {
        'session_id': sid,
        'cwd': cwd,
        'transcript_path': tp,
        'tool_name': norm_name,
        'tool_input': norm_input,
        '_harness': 'antigravity',
    })
    hs = res.get('hookSpecificOutput') or {}
    if hs.get('permissionDecision') == 'deny':
        return {'decision': 'deny', 'reason': str(hs.get('permissionDecisionReason') or '')}
    note = str(hs.get('additionalContext') or '').strip()
    if note:
        _append_note(sid, note)
    return {'decision': 'allow'}


def _hook_post_tool_use(fm, payload, sid, cwd, tp):
    tc = payload.get('toolCall') or {}
    raw_name = str(tc.get('name') or '')
    if raw_name == 'invoke_subagent' and fm.CFG['modules'].get('contract'):
        news = fm.contract_news(sid)
        if news:
            fm.log_hook('agent-done', news)
            _append_note(sid, news)
    return {}


def _hook_stop(fm, payload, sid, cwd, tp):
    term = payload.get('terminationReason')
    if term and term != 'NO_TOOL_CALL':
        return {}
    if payload.get('continuationActive'):
        return {}
    with fm.locked():
        state = _load_state()
        entry = _session_entry(state, sid)
        if payload.get('fullyIdle') is True:
            _check_subagent_artifacts(fm, sid, cwd, entry)
        _save_state(state)
        last_msg = fm._prev_reply(tp) if tp else ''
        res = _call_foreman_handler(fm.hook_stop, {
            'session_id': sid,
            'cwd': cwd,
            'transcript_path': tp,
            'stop_hook_active': bool(payload.get('continuationActive')),
            'last_assistant_message': last_msg,
        })
    if res.get('decision') == 'block':
        return {'decision': 'continue', 'reason': str(res.get('reason') or '')}
    return {}


def _hook_main(argv):
    event = argv[0] if argv else ''
    payload = _read_stdin_json()
    default_out = {'decision': 'allow'} if event == 'PreToolUse' else {}
    try:
        fm = _fm()
        sid = str(
            payload.get('conversationId')
            or payload.get('session_id')
            or os.environ.get('ANTIGRAVITY_CONVERSATION_ID')
            or os.environ.get('ANTIGRAVITY_TRAJECTORY_ID')
            or ''
        )
        cwd = str(payload.get('cwd') or fm.PROJECT)
        tp = find_transcript(sid, str(payload.get('transcriptPath') or payload.get('transcript_path') or ''))
        handlers = {
            'SessionStart': _hook_session_start,
            'PreInvocation': _hook_pre_invocation,
            'PreToolUse': _hook_pre_tool_use,
            'PostToolUse': _hook_post_tool_use,
            'Stop': _hook_stop,
        }
        fn = handlers.get(event)
        out = fn(fm, payload, sid, cwd, tp) if fn else default_out
        _emit_json(out if isinstance(out, dict) else default_out)
    except Exception:
        _emit_json(default_out)
    return 0


def _read_text(args):
    """Читает текст сообщения из --file (UTF-8), аргумента или stdin."""
    if args.file is not None:
        with io.open(args.file, encoding='utf-8-sig') as f:
            return f.read()
    if args.message is not None:
        return args.message
    if sys.stdin.isatty():
        return None
    sys.stdin.reconfigure(encoding='utf-8-sig', errors='replace')
    return sys.stdin.read()


def _cli_main(argv):
    fm = _fm()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('event', choices=['start', 'compact', 'prompt', 'stop'])
    parser.add_argument('message', nargs='?', help='Дословное сообщение для prompt или текст ответа для stop')
    parser.add_argument(
        '--session',
        default=os.environ.get('ANTIGRAVITY_CONVERSATION_ID')
        or os.environ.get('ANTIGRAVITY_TRAJECTORY_ID'),
        help='Идентификатор беседы Antigravity (по умолчанию из ANTIGRAVITY_CONVERSATION_ID)',
    )
    parser.add_argument('--file', '-f', help='Путь к UTF-8 файлу с текстом для prompt или stop')
    parser.add_argument('--previous-reply', help='Предыдущая реплика ассистента, на которую ответил владелец')
    parser.add_argument('--transcript', help='Необязательный путь к совместимому transcript.jsonl')
    args = parser.parse_args(argv)
    if not args.session:
        parser.error('Укажите --session или запускайте из сессии Antigravity с ANTIGRAVITY_CONVERSATION_ID.')

    payload = {'session_id': args.session, 'cwd': fm.PROJECT}
    tp = find_transcript(args.session, args.transcript or '')
    if tp:
        payload['transcript_path'] = tp
    if args.previous_reply is not None and args.event != 'prompt':
        parser.error('--previous-reply относится к событию prompt.')
    if args.file is not None and args.event not in ('prompt', 'stop'):
        parser.error('--file принимают только prompt и stop.')

    if args.event == 'prompt':
        message = _read_text(args)
        if message is None:
            parser.error('Передайте сообщение через --file, аргумент или UTF-8 stdin.')
        if not message.strip():
            parser.error('Для prompt нужен непустой текст сообщения.')
        payload['prompt'] = message
        payload['last_assistant_message'] = args.previous_reply
        handler = fm.hook_prompt
    elif args.event == 'stop':
        message = _read_text(args) if (args.file is not None or args.message is not None) else ''
        payload['last_assistant_message'] = message or ''
        handler = fm.hook_stop
    else:
        if args.message is not None:
            parser.error('Текст сообщения принимают только prompt и stop.')
        payload['source'] = 'compact' if args.event == 'compact' else 'startup'
        handler = fm.hook_session

    with fm.locked() as held:
        if not held:
            print('Реестр Прораба занят. Повторите команду.', file=sys.stderr)
            return 1
        response = _call_foreman_handler(handler, payload)
    if response.get('decision') == 'block':
        print(response['reason'])
        return 2
    context = (response.get('hookSpecificOutput') or {}).get('additionalContext')
    if context:
        print(context)
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ['hook']:
        return _hook_main(argv[1:])
    return _cli_main(argv)


if __name__ == '__main__':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    sys.exit(main())
