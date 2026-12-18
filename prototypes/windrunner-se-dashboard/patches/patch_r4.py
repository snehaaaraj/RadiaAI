"""Deployment 2 rev4 page patch. usage: python3 patch_r4.py <rev3 index.html> <out index.html>
- Jama counts open an in-page list of the items, each linked to its Jama item (item links survive Jama's sign-in redirect; search links do not)
- AR3 (PLR upstream = stakeholder-need trace, confirmed) always counts in tier 2
- jkeys.json (key -> [Jama id, name]) loaded for the lists"""
import sys
src, out = sys.argv[1:3]
s = open(src).read()
def rep(a, b, n=1):
    global s
    c = s.count(a)
    assert c == n, f'anchor found {c}x (want {n}): {a[:100]!r}'
    s = s.replace(a, b)

rep('''  const tool = kind === 'jira' ? 'Jira' : 'Jama', url = kind === 'jira' ? JIRA_KEYS(keys) : JAMA_Q(keys);
  return `<a class="srcl" href="${esc(url)}" target="_blank" rel="noopener" title="${esc(`${what}: open ${keys.length > 200 ? 'the first 200 of ' : ''}${keys.length} ${keys.length === 1 ? 'item' : 'items'} in ${tool}`)}">${n}</a>`;
};''', '''  if (kind === 'jira') return `<a class="srcl" href="${esc(JIRA_KEYS(keys))}" target="_blank" rel="noopener" title="${esc(`${what}: open ${keys.length} ${keys.length === 1 ? 'issue' : 'issues'} in Jira`)}">${n}</a>`;
  const id = SRCL.push([what, keys]) - 1;
  return `<a class="srcl" href="#" role="button" data-src="${id}" title="${esc(`${what}: list ${keys.length} ${keys.length === 1 ? 'item' : 'items'} with links to Jama`)}">${n}</a>`;
};
const SRCL = [];
function openSrc(i) {
  const [what, keys] = SRCL[i] || ['', []], box = $('#srcBox');
  const rows = keys.map(k => { const j = (JK || {})[k]; return `<tr><td class="num">${j ? link(JAMA_ITEM(j[0]), k) : esc(k)}</td><td class="s">${esc(j ? j[1] : '')}</td></tr>`; }).join('');
  box.innerHTML = `<div class="sbh"><h4>${esc(what)} <span class="m">(${keys.length})</span></h4><button class="btn" data-srcx aria-label="Close list">✕</button></div>
  <div class="sbb"><table class="stack"><tbody>${rows}</tbody></table></div>
  <div class="sbf"><button class="btn" data-srccopy>Copy keys</button>${keys.length <= 200 ? `<a class="s" href="${esc(JAMA_Q(keys))}" target="_blank" rel="noopener" title="Jama search for these keys. It works only when you are already signed in to Jama; a sign-in redirect breaks the search text.">Open as Jama search</a>` : ''}<span class="s m" id="srcmsg"></span></div>`;
  box.hidden = false; box.dataset.i = i; box.querySelector('[data-srcx]').focus();
}
document.addEventListener('click', e => {
  const a = e.target.closest('a[data-src]'); if (a) { e.preventDefault(); openSrc(+a.dataset.src); return; }
  if (e.target.closest('[data-srcx]')) { $('#srcBox').hidden = true; return; }
  if (e.target.closest('[data-srccopy]')) { const k = (SRCL[+$('#srcBox').dataset.i] || [, []])[1].join('\\n'); navigator.clipboard.writeText(k).then(() => { $('#srcmsg').textContent = 'Copied'; }, () => { $('#srcmsg').textContent = 'Copy refused by the browser'; }); }
});
document.addEventListener('keydown', e => { if (e.key === 'Escape' && !$('#srcBox').hidden) $('#srcBox').hidden = true; });''')
rep('<div id="pullBox" role="status" hidden></div>', '<div id="pullBox" role="status" hidden></div><div id="srcBox" role="dialog" aria-label="Items behind a count" hidden></div>')
rep('details.more{margin-top:8px}', '''#srcBox{position:fixed;z-index:72;top:calc(var(--hh,58px) + 6px);right:max(3vw,14px);width:min(560px,94vw);max-height:min(76vh,720px);display:flex;flex-direction:column;background:var(--bg);border:1px solid var(--line);border-radius:8px;box-shadow:0 10px 34px rgba(0,0,0,.25);font-size:13.5px}#srcBox[hidden]{display:none}
#srcBox .sbh{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 12px;border-bottom:1px solid var(--line)}#srcBox h4{margin:0;font-size:14.5px}#srcBox .sbb{overflow:auto;padding:4px 12px}#srcBox .sbb td{padding:5px 8px 5px 0;border-bottom:1px solid var(--line);vertical-align:top}#srcBox .sbb td.num{white-space:nowrap}
#srcBox .sbf{display:flex;gap:14px;align-items:center;flex-wrap:wrap;padding:10px 12px;border-top:1px solid var(--line)}
details.more{margin-top:8px}''')
# key map
rep("fetch('jira.json').then(r => r.ok ? r.json() : null).catch(() => null)]).then(([d, c, x, o, w, j]) => { D = d; CAT = c; SE = x; OPS = o; WTB = w; JR = j; boot(); })",
    "fetch('jira.json').then(r => r.ok ? r.json() : null).catch(() => null), fetch('jkeys.json').then(r => r.ok ? r.json() : null).catch(() => null)]).then(([d, c, x, o, w, j, k]) => { D = d; CAT = c; SE = x; OPS = o; WTB = w; JR = j; JK = k; boot(); })")
rep("let OPS = null, X12 = null, JR = null;", "let OPS = null, X12 = null, JR = null, JK = null;")
# AR3 confirmed
rep("""  AR3: ['ACRs traced to stakeholder needs', 'Aircraft Requirements Definition', 'Jama relationships: a PLR item upstream of every function ACR [ASSUMPTION]'],""",
    """  AR3: ['ACRs traced to stakeholder needs', 'Aircraft Requirements Definition', 'Jama relationships: a PLR (stakeholder need) item upstream of every function ACR'],""")
rep("""  ['Aircraft requirements', 'ACR per behavior, rationale, V&V method' + (st.ar3 ? ', stakeholder trace' : ''), ['AR1', 'AR2', 'VV1'].concat(st.ar3 ? ['AR3'] : [])],""",
    """  ['Aircraft requirements', 'ACR per behavior, stakeholder trace (PLR), rationale, V&V method', ['AR1', 'AR3', 'AR2', 'VV1']],""")
rep("""  if (st.ar3 === undefined) st.ar3 = store.get('ar3', '0') === '1';\n""", "")
rep("""
  <label class="chk"><input type="checkbox" id="ar3t"${st.ar3 ? ' checked' : ''}> Count AR3 in tier 2 (stakeholder trace read as a PLR upstream of each ACR, [ASSUMPTION])</label></details></section>`;""", """ Items under WR-CMP-251 RECYCLE in Jama are left out of every count and list.</p></details></section>`;""")
rep("""Tier 4 is not in the AMMP 02 Draft column; it shows where flowdown would carry a gap into system work.</p>""", """Tier 4 is not in the AMMP 02 Draft column; it shows where flowdown would carry a gap into system work. AR3 counts an ACR as traced when a PLR (stakeholder need) item is upstream of it.""")
rep("""function wireFixOrder() { const c = $('#ar3t'); if (c) c.onchange = () => { st.ar3 = c.checked; store.set('ar3', c.checked ? '1' : '0'); const y = scrollY; route(); scrollTo(0, y); }; }""", """function wireFixOrder() {}""")
rep("""FD3, AR3 and AR4 are read from Jama and shown in the criteria table but are not part of the rule, so "met" is necessary, not sufficient.""",
    """FD3, AR3 and AR4 are read from Jama and shown in the criteria table but are not part of this rule, so "met" is necessary, not sufficient. Items in the Jama RECYCLE component are excluded throughout.""")
open(out, 'w').write(s)
print('ok', len(s))
