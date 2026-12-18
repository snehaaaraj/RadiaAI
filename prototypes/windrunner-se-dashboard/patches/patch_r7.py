"""Deployment 2 rev7 page patch. usage: python3 patch_r7.py <rev6 index.html> <out index.html>
- AMMP wire: adds 02 System Level Definition, 03 Aircraft Architecture & Design, 03 Systems Architectures & Design (jira.json)
- Dashboard: "System maturity by thread" table from sysmat.json
- Machine-readable pointers for agents (link rel=alternate to sysmat.json and agents.md)"""
import sys
src, out = sys.argv[1:3]
s = open(src).read()
def rep(a, b, n=1):
    global s
    c = s.count(a)
    assert c == n, f'anchor found {c}x (want {n}): {a[:110]!r}'
    s = s.replace(a, b)

rep("fetch('jkeys.json').then(r => r.ok ? r.json() : null).catch(() => null)]).then(([d, c, x, o, w, j, k]) => { D = d; CAT = c; SE = x; OPS = o; WTB = w; JR = j; JK = k; boot(); })",
    "fetch('jkeys.json').then(r => r.ok ? r.json() : null).catch(() => null), fetch('sysmat.json').then(r => r.ok ? r.json() : null).catch(() => null)]).then(([d, c, x, o, w, j, k, sm]) => { D = d; CAT = c; SE = x; OPS = o; WTB = w; JR = j; JK = k; SM = sm; boot(); })")
rep("  ${ammpWire()}\n", "  ${ammpWire()}\n  ${sysMatSection()}\n")
# wire labels: two threads start with "02", so show the full name in the summary line
rep("""return s ? `<b>${esc(t.name.split(' - ')[0])}</b>: ${link(JIRA(s.key), s.key)} ${esc(s.name.split(' ->')[0])} due at ARR 1, ${esc(s.status)}` : `<b>${esc(t.name.split(' - ')[0])}</b>: no state due at ARR 1`; });""",
    """const nx = t.states.find(x => (JR.versions[x.fix] || {}).date && x.fix !== tgt); return s ? `<b>${esc(t.name)}</b>: ${link(JIRA(s.key), s.key)} ${esc(s.name.split(' ->')[0])} due at ARR 1, ${esc(s.status)}` : `<b>${esc(t.name)}</b>: none at ARR 1${nx ? ', first ' + esc(nx.name.split('->')[0].trim()) + ' at ' + esc(msCode(nx.fix)) : ''}`; });""")
rep("info.innerHTML = `<b>${esc(t.name.split(' - ')[0])}</b> · ", "info.innerHTML = `<b>${esc(t.name)}</b> · ")
# css
rep('.wireinfo{min-height:2.9em;', '.wireinfo{height:5.9em;overflow-y:auto;')
rep('#pop{position:fixed;', '.smt th.smg{border-bottom:2px solid var(--line)}.smt td.num{white-space:nowrap;text-align:center;line-height:1.25}.smt th{font-size:12px}#dash-sysmat .smt thead th{position:static !important;top:auto !important}.smt td,.smt th{padding:4px 6px}.smt tr.smsub td:first-child{padding-left:18px}\n#pop{position:fixed;')
# head: machine-readable pointers
rep('</head>', '<link rel="alternate" type="application/json" href="sysmat.json" title="System maturity metrics (schema radia.windrunner.sysmaturity/1)">\n<link rel="help" type="text/markdown" href="agents.md" title="How agents read this page\'s data">\n</head>')
k = s.rindex('\n}\n</script>')
s = s[:k] + open(sys.argv[0].replace('patch_r7.py', 'r7_module.js')).read() + s[k:]
open(out, 'w').write(s)
print('ok', len(s))
