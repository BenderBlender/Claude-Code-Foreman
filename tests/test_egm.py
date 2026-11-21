"""test_egm.py — Foreman 2.7 module egm (the Elephant-Goldfish Model bridge): the installer against a fake Claude CLI
(tests/fixtures/fake_claude_cli.py), the read rules, config, CLAUDE.md rule, uninstall, the subagent contract.
Standard library only; throw-away projects.   python tests/test_egm.py   exit 0 = all passed"""
import io
import json
import os
import re
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
FAKE = os.path.join(KIT, 'tests', 'fixtures', 'fake_claude_cli.py')
EGM_RULE = 'EGM artifact directory: docs/designs'
OWN = 'Read(//m/own/**)'
fails = 0


def check(name, ok, info=''):
    global fails
    fails += not ok
    print(('ok   ' if ok else 'FAIL ') + name + (f' — {str(info)[:400]}' if info and not ok else ''))


def jread(p, default=None):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except (OSError, ValueError):
        return default


def install(proj, state, cli, *more, uninstall=False):
    env = dict(os.environ, FOREMAN_CLAUDE_CLI=cli, FAKE_CLAUDE_STATE=state)
    args = [PY, '-X', 'utf8', os.path.join(KIT, 'install.py'), proj, '--yes'] + (['--uninstall'] if uninstall else []) + list(more)
    r = subprocess.run(args, capture_output=True, encoding='utf-8', env=env)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def write_state(path, **st):
    json.dump({'plugins': [], 'marketplaces': [], 'calls': [], 'fail': '', **st}, io.open(path, 'w', encoding='utf-8'))


def calls(state):
    return (jread(state, {}) or {}).get('calls', [])


def allow(proj):
    return ((jread(os.path.join(proj, '.claude', 'settings.local.json'), {}) or {}).get('permissions') or {}).get('allow', [])


def cfg(proj):
    return jread(os.path.join(proj, '.foreman', 'config.json'), {}) or {}


def claude_md(proj):
    p = os.path.join(proj, 'CLAUDE.md')
    return io.open(p, encoding='utf-8').read() if os.path.exists(p) else ''


def read_rules(a):
    return [r for r in a if re.match(r'^Read\(.*/(agents|docs|resources|skills)/\*\*\)$', r) and r != OWN]


def newproj(base, name):
    p = os.path.join(tempfile.mkdtemp(prefix=name + '_', dir=base), 'proj')
    os.makedirs(p)
    return p


def rp(p):
    p = os.path.abspath(p).replace('\\', '/').rstrip('/')
    return '//' + p[0].lower() + p[2:] if re.match(r'^[A-Za-z]:/', p) else p


def agent_stop(proj, agent_type, aid):
    tp = os.path.join(proj, aid + '.jsonl')
    rows = [{'type': 'user', 'timestamp': '2026-11-21T10:00:00Z',
             'message': {'role': 'user', 'content': 'Проверь документ. Файл результата: `out/x.md`'}}]
    io.open(tp, 'w', encoding='utf-8').write(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
    pl = {'agent_type': agent_type, 'agent_id': aid, 'agent_transcript_path': tp, 'stop_hook_active': False, 'cwd': proj}
    r = subprocess.run([PY, '-X', 'utf8', os.path.join(proj, '.foreman', 'foreman.py'), 'hook', 'subagent'], cwd=proj,
                       input=json.dumps(pl, ensure_ascii=False), capture_output=True, encoding='utf-8')
    return (r.stdout or '').strip(), r


def is_block(out):
    try:
        return json.loads(out).get('decision') == 'block'
    except ValueError:
        return False


base = tempfile.mkdtemp(prefix='foreman_egm_')
SRC = 'google/elephant-goldfish-model'
MADD = ['plugin', 'marketplace', 'add']
cache = os.path.join(base, 'cache', 'egm', 'egm', '0.1.1').replace('\\', '/')

# ---------------------------------------------------------------- E1 absent -> installed
p1, s1 = newproj(base, 'e1'), os.path.join(base, 'e1_state.json')
write_state(s1)
code, out1 = install(p1, s1, FAKE)
c = calls(s1)
check('E1 exit 0', code == 0, out1[-400:])
check('E1 marketplace add with the default source', any(x[:3] == MADD and SRC in x for x in c), c)
check('E1 plugin install egm@egm --scope user',
      any(x[:2] == ['plugin', 'install'] and 'egm@egm' in x and x[x.index('--scope') + 1] == 'user' for x in c), c)
a1 = allow(p1)
rr = read_rules(a1)
check('E1 exactly 4 read rules, root ending /cache/egm/egm/*',
      len(a1) == 4 and len(rr) == 4 and all('/cache/egm/egm/*/' in r for r in rr)
      and {re.search(r'\*/(\w+)/\*\*', r).group(1) for r in rr} == {'agents', 'docs', 'resources', 'skills'}, a1)
check('E1 config egm.status installed', cfg(p1).get('egm', {}).get('status') == 'installed', cfg(p1).get('egm'))
check('E1 CLAUDE.md has the egm rule', EGM_RULE in claude_md(p1))
check('E1 output says the self-test passed', 'Самопроверка: контроль сработал' in out1, out1[-600:])

# ---------------------------------------------------------------- E2 found, from a folder
p2, s2 = newproj(base, 'e2'), os.path.join(base, 'e2_state.json')
folder = tempfile.mkdtemp(prefix='egm_src_', dir=base)
write_state(s2, plugins=[{'id': 'egm@egm', 'version': '0.1.1', 'enabled': True, 'scope': 'user',
                          'installPath': cache, 'readFromFolder': folder}])
code, out2 = install(p2, s2, FAKE)
c = calls(s2)
check('E2 exit 0', code == 0, out2[-400:])
check('E2 no marketplace add / install', not any(x[:3] == MADD or x[:2] == ['plugin', 'install'] for x in c), c)
want = {f'Read({rp(folder)}/{d}/**)' for d in ('agents', 'docs', 'resources', 'skills')}
check('E2 rules use the readFromFolder path (//x/... form)', set(allow(p2)) == want and rp(folder).startswith('//'), allow(p2))
check('E2 status found', cfg(p2).get('egm', {}).get('status') == 'found', cfg(p2).get('egm'))

# ---------------------------------------------------------------- E3 disabled -> enabled
p3, s3 = newproj(base, 'e3'), os.path.join(base, 'e3_state.json')
write_state(s3, plugins=[{'id': 'egm@egm', 'version': '0.1.1', 'enabled': False, 'scope': 'user', 'installPath': cache}])
code, out3 = install(p3, s3, FAKE)
c = calls(s3)
check('E3 plugin enable called', any(x[:3] == ['plugin', 'enable', 'egm@egm'] for x in c), c)
check('E3 status enabled', cfg(p3).get('egm', {}).get('status') == 'enabled', cfg(p3).get('egm'))

# ---------------------------------------------------------------- E4 marketplace known, plugin missing
p4, s4 = newproj(base, 'e4'), os.path.join(base, 'e4_state.json')
write_state(s4, marketplaces=[{'name': 'egm', 'source': SRC}])
code, out4 = install(p4, s4, FAKE)
c = calls(s4)
check('E4 no marketplace add', not any(x[:3] == MADD for x in c), c)
check('E4 install called', any(x[:2] == ['plugin', 'install'] for x in c), c)

# ---------------------------------------------------------------- E5 no CLI
p5, s5 = newproj(base, 'e5'), os.path.join(base, 'e5_state.json')
write_state(s5)
code, out5 = install(p5, s5, 'none')
st5 = jread(os.path.join(p5, '.claude', 'settings.local.json'), {}) or {}
check('E5 exit 0 and hooks in settings.local.json', code == 0 and bool(st5.get('hooks')), out5[-400:])
check('E5 status no_cli', cfg(p5).get('egm', {}).get('status') == 'no_cli', cfg(p5).get('egm'))
check('E5 no egm rule in CLAUDE.md', EGM_RULE not in claude_md(p5))
check('E5 no read rules', not read_rules(allow(p5)), allow(p5))
check('E5 output mentions claude plugin install egm@egm', 'claude plugin install egm@egm' in out5, out5[-600:])

# ---------------------------------------------------------------- E6 install fails
p6, s6 = newproj(base, 'e6'), os.path.join(base, 'e6_state.json')
write_state(s6, fail='install')
code, out6 = install(p6, s6, FAKE)
check('E6 exit 0', code == 0, out6[-400:])
check('E6 status failed', cfg(p6).get('egm', {}).get('status') == 'failed', cfg(p6).get('egm'))
check('E6 output contains boom', 'boom' in out6, out6[-600:])
check('E6 no read rules, no egm rule', not read_rules(allow(p6)) and EGM_RULE not in claude_md(p6))

# ---------------------------------------------------------------- E7 --modules without egm
p7, s7 = newproj(base, 'e7'), os.path.join(base, 'e7_state.json')
write_state(s7)
code, out7 = install(p7, s7, FAKE, '--modules', 'promises,lessons')
check('E7 no CLI calls at all', calls(s7) == [], calls(s7))
check('E7 status off', cfg(p7).get('egm', {}).get('status') == 'off', cfg(p7).get('egm'))

# ---------------------------------------------------------------- E8 update on E1's project
sp1 = os.path.join(p1, '.claude', 'settings.local.json')
d = jread(sp1, {})
d['permissions']['allow'].append(OWN)
json.dump(d, io.open(sp1, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
code, out8 = install(p1, s1, FAKE)
a8 = allow(p1)
check('E8 update exit 0', code == 0, out8[-400:])
check('E8 the 4 rules not duplicated', len(read_rules(a8)) == 4 and len(set(a8)) == len(a8), a8)
check('E8 owner rule survives', OWN in a8, a8)

# ---------------------------------------------------------------- E9 --egm-source dir
p9, s9 = newproj(base, 'e9'), os.path.join(base, 'e9_state.json')
srcdir = tempfile.mkdtemp(prefix='egm_clone_', dir=base)
write_state(s9)
code, out9 = install(p9, s9, FAKE, '--egm-source', srcdir)
c = calls(s9)
check('E9 marketplace add with the dir as an absolute path', any(x[:3] == MADD and os.path.abspath(srcdir) in x for x in c), c)

# ---------------------------------------------------------------- E10 uninstall on E8's project
n_before = len(calls(s1))
code, out10 = install(p1, s1, FAKE, uninstall=True)
a10 = allow(p1)
check('E10 uninstall exit 0', code == 0, out10[-400:])
check('E10 the 4 rules gone', not read_rules(a10) and not any('/cache/egm/' in r for r in a10), a10)
check('E10 owner rule stays', OWN in a10, a10)
check('E10 CLAUDE.md has no EGM rule', EGM_RULE not in claude_md(p1))
check('E10 no plugin uninstall call', not any(x[:2] == ['plugin', 'uninstall'] for x in calls(s1)), calls(s1)[n_before:])
check('E10 output mentions claude plugin uninstall egm@egm', 'claude plugin uninstall egm@egm' in out10, out10[-600:])

# ---------------------------------------------------------------- E11 contract (E1's project was uninstalled - a fresh one)
p11, s11 = newproj(base, 'e11'), os.path.join(base, 'e11_state.json')
write_state(s11)
install(p11, s11, FAKE)
o, r = agent_stop(p11, 'egm:egm-design', 'ag-d')
check('E11 egm:egm-design -> no block', not is_block(o), (o, r.stderr))
o, r = agent_stop(p11, 'egm:egm-synthesizer', 'ag-s')
check('E11 egm:egm-synthesizer -> block', is_block(o), (o, r.stderr))

# ---------------------------------------------------------------- E12 egm off -> not readonly
p12, s12 = newproj(base, 'e12'), os.path.join(base, 'e12_state.json')
write_state(s12)
install(p12, s12, FAKE, '--modules', 'promises,lessons,contract')   # (--modules replaces ALL: contract must be named or the hook is off)
o, r = agent_stop(p12, 'egm:egm-design', 'ag-d')
check('E12 egm off: egm:egm-design -> block', is_block(o), (o, r.stderr))

# ---------------------------------------------------------------- E13 the contract line is the LAST one opening a line (2.7)
# (21.11: this very suite's brief quoted «Файл результата: `out/x.md`» inside a case description and ended with its real line; the
#  first mention won and the parent was told «этап НЕ сделан» for what was only test data)
import importlib.util as _iu   # noqa: E402
_spec = _iu.spec_from_file_location('fm13', os.path.join(p11, '.foreman', 'foreman.py'))
_fm = _iu.module_from_spec(_spec)
_argv, sys.argv = sys.argv, ['foreman.py']
_spec.loader.exec_module(_fm)
sys.argv = _argv
for name, text, want in (
        ('a quoted example inside the text, the real line at the end',
         'E11 … a brief ending «Файл результата: `out/x.md`» (file missing)\n\nФайл результата: `M:/w/report.md`', 'M:/w/report.md'),
        ('one inline mention', 'Сделай отчёт. Файл результата: `out/a.md`', 'out/a.md'),
        ('one line of its own', 'Изучи код.\n\nФайл результата: `out/b.md`', 'out/b.md'),
        ('two inline mentions → the last', 'Write x. Output file: `a.md` then Output file: `b.md`', 'b.md'),
        ('a placeholder is no contract', 'Файл результата: `<path>`', None)):
    got = _fm.contract_path(text)
    check(f'E13 contract_path: {name}', got == want, got)

print(f'\n{"ALL PASSED" if not fails else str(fails) + " FAILED"}')
sys.exit(1 if fails else 0)
