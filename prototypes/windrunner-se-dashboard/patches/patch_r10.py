"""Deployment 2 rev10 page patch. usage: python3 patch_r10.py <rev9 index.html> <out index.html>
- Jama search links: documentKey:("K1" OR "K2" ...) — Jama's search box refuses four or more documentKey:"K" OR clauses
  ("Searches containing special characters must be used in the correct syntax"); the grouped form was tested on
  radia.jamacloud.com 2026-12-11 for 5 real keys (5 exact hits) and 200 keys (no error). More than 200 keys: one link per 200.
- Check register: "Open now" column with the failing count in the navigator scope and a link to the items to fix"""
import sys
src, out = sys.argv[1:3]
s = open(src).read()
def rep(a, b, n=1):
    global s
    c = s.count(a)
    assert c == n, f'anchor found {c}x (want {n}): {a[:110]!r}'
    s = s.replace(a, b)

rep("""const JAMA_Q = keys => 'https://radia.jamacloud.com/perspective.req?projectId=46#/search?term=' + encodeURIComponent(keys.slice(0, 200).map(k => `documentKey:"${k}"`).join(' OR ')) + '&projectId=46&scope=GLOBAL';""",
    """const JAMA_Q = keys => 'https://radia.jamacloud.com/perspective.req?projectId=46#/search?term=' + encodeURIComponent('documentKey:(' + keys.slice(0, 200).map(k => `"${k}"`).join(' OR ') + ')') + '&projectId=46&scope=GLOBAL';
const JAMA_QL = keys => { const out = []; for (let i = 0; i < keys.length; i += 200) { const part = keys.slice(i, i + 200); out.push(`<a class="s" href="${esc(JAMA_Q(part))}" target="_blank" rel="noopener" title="Jama search for ${part.length} keys. Sign in to Jama first: a sign-in redirect can break the search text.">${keys.length > 200 ? `Jama search ${i + 1}–${i + part.length}` : 'Open as Jama search'}</a>`); } return out.join(' '); };""")
rep("""${keys.length <= 200 ? `<a class="s" href="${esc(JAMA_Q(keys))}" target="_blank" rel="noopener" title="Jama search for these keys. It works only when you are already signed in to Jama; a sign-in redirect breaks the search text.">Open as Jama search</a>` : ''}""",
    """${JAMA_QL(keys)}""")
# register: Open now column
rep("""<table class="stack ckr"><thead><tr><th>ID</th><th>Definition</th><th>Thread row · gate</th><th>Data source</th></tr></thead><tbody>${R.map(r => `<tr id="ckdef-${esc(r.id)}"${r.id === openId ? ' class="prsel"' : ''}><td class="num">${esc(r.id)}</td><td class="s">${esc(r.name)}</td><td class="s">${esc(r.obj)}</td><td class="s">${esc(r.src)}${r.ext ? ' <span class="m">[external]</span>' : ''}</td></tr>`).join('')}</tbody></table>""",
    """<table class="stack ckr"><thead><tr><th>ID</th><th>Definition</th><th>Thread row · gate</th><th>Data source</th><th title="Failing now, within the navigator scope (System lens and function filter). The count opens the items to fix with links to Jama.">Open now</th></tr></thead><tbody>${R.map(r => `<tr id="ckdef-${esc(r.id)}"${r.id === openId ? ' class="prsel"' : ''}><td class="num">${esc(r.id)}</td><td class="s">${esc(r.name)}</td><td class="s">${esc(r.obj)}</td><td class="s">${esc(r.src)}${r.ext ? ' <span class="m">[external]</span>' : ''}</td><td class="s nockl">${ckOpen(r.id)}</td></tr>`).join('')}</tbody></table>""")
rep("<p class=\"s\" style=\"margin:8px 0\">How the IDs read:",
    "<p class=\"s\" style=\"margin:8px 0\">${(() => { const R0 = rel(); return st.navSys || R0 ? `Open now follows the navigator: ${[st.navSys && 'lens ' + st.navSys, R0 && 'filter ' + R0.f].filter(Boolean).join(', ')}. ` : ''; })()}How the IDs read:")
k = s.rindex('\n}\n</script>')
s = s[:k] + r"""
/* ---------- rev10: open-now counts and fix links on the check register ---------- */
function ckOpen(id) {
  if (FCK[id] || id === 'SF1' || id === 'SF2') {
    const ns = scopeFns().filter(n => SE.fdc[n] && ckOf(n, id) === 'fail');
    if (!ns.length) return '<span class="m">0</span>';
    const keys = [...new Set(fixKeys2(id, ns).filter(Boolean))], what = id + ' fails: ' + (FIXWHAT[id] || (id === 'SF2' ? 'SYSFs without a SYSR' : id === 'SF1' ? 'ACFD items with no SYSF link' : 'ACFs failing this check'));
    return `${ns.length} function${ns.length === 1 ? '' : 's'}${keys.length ? ' · ' + srcN(keys.length + ' to fix', keys, what) : ''}`;
  }
  if (CK[id]) {
    const R = rel(), P = SE.pairs.filter(p => p.ck[id] === 'fail' && (!R || R.p.has(p.k)) && (!st.navSys || p.a === st.navSys || p.b === st.navSys));
    return P.length ? `<button type="button" class="chip" data-ck="${esc('Pair check ' + id)}|*">${P.length} pair${P.length === 1 ? '' : 's'}</button> <span class="m">fix in Genesys</span>` : '<span class="m">0</span>';
  }
  return '<span class="m">–</span>';
}
""" + s[k:]
open(out, 'w').write(s)
print('ok', len(s))
