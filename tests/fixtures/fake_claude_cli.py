"""fake_claude_cli.py — a stand-in for the Claude Code CLI (plugin commands only), driven by a JSON state file named in
env FAKE_CLAUDE_STATE: {"plugins": [...], "marketplaces": [...], "calls": [...], "fail": ""}"""
import json
import os
import sys

SP = os.environ['FAKE_CLAUDE_STATE']
try:
    st = json.load(open(SP, encoding='utf-8'))
except (OSError, ValueError):
    st = {}
st.setdefault('plugins', [])
st.setdefault('marketplaces', [])
st.setdefault('calls', [])
st.setdefault('fail', '')
a = sys.argv[1:]
st['calls'].append(a)


def save():
    json.dump(st, open(SP, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def opt(name):
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else ''


code = 2
if a[:2] == ['plugin', 'list'] and '--json' in a:
    print(json.dumps(st['plugins']))
    code = 0
elif a[:3] == ['plugin', 'marketplace', 'list'] and '--json' in a:
    print(json.dumps(st['marketplaces']))
    code = 0
elif a[:3] == ['plugin', 'marketplace', 'add'] and len(a) > 3:
    if st['fail'] == 'marketplace':
        print('error: marketplace add failed', file=sys.stderr)
        code = 1
    else:
        st['marketplaces'].append({'name': 'egm', 'source': a[3]})
        code = 0
elif a[:2] == ['plugin', 'install'] and len(a) > 2:
    if st['fail'] == 'install':
        print('boom: install failed', file=sys.stderr)
        code = 1
    else:
        st['plugins'].append({'id': 'egm@egm', 'version': '0.1.1', 'scope': opt('--scope'), 'enabled': True,
                              'installPath': os.path.dirname(os.path.abspath(SP)).replace('\\', '/') + '/cache/egm/egm/0.1.1'})
        code = 0
elif a[:2] == ['plugin', 'enable'] and len(a) > 2:
    for p in st['plugins']:
        if p.get('id') == a[2]:
            p['enabled'] = True
    code = 0
save()
sys.exit(code)
