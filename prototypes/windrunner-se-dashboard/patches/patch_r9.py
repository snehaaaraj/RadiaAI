"""Deployment 2 rev9 page patch. usage: python3 patch_r9.py <rev8 index.html> <out index.html>
- Navigator group headings (FN.x, FN.x.y) filter the current page to every function under them; the caret only expands
- rel() carries a group filter (grp, members); single-function views fall back where a group makes no sense
- Trace view follows the navigator; the Function set selector is removed"""
import sys
src, out = sys.argv[1:3]
s = open(src).read()
def rep(a, b, n=1):
    global s
    c = s.count(a)
    assert c == n, f'anchor found {c}x (want {n}): {a[:110]!r}'
    s = s.replace(a, b)

# --- filter model
rep("const fnf = () => st.fnf && CAT.fns[st.fnf] ? st.fnf : '';\nfunction rel() { const f = fnf(); if (!f) return null; const r = SE.frel[f] || { p: [], nb: [], how: 'none' }; return { f, p: new Set(r.p), fns: new Set([f, ...r.nb]), how: r.how }; }",
    "const fnf = () => st.fnf && (CAT.fns[st.fnf] || grpInfo(st.fnf)) ? st.fnf : '';\nfunction rel() { const f = fnf(); if (!f) return null;\n  if (!CAT.fns[f]) { const G = grpInfo(f), lf = G.fns.filter(n => !st.navSys || fnSystems(CAT.fns[n]).includes(st.navSys)), m = new Set(lf.length ? lf : G.fns), p = new Set(); [...m].forEach(n => ((SE.frel[n] || {}).p || []).forEach(k => p.add(k))); return { f, grp: true, name: G.name, lvl: G.lvl, members: m, all: G.fns.length, p, fns: m, how: 'group' }; }\n  const r = SE.frel[f] || { p: [], nb: [], how: 'none' }; return { f, p: new Set(r.p), fns: new Set([f, ...r.nb]), how: r.how }; }")
rep("function fnfBar(note) {\n  const R = rel(); if (!R) return ''; const c = CAT.fns[R.f];",
    "function fnfBar(note) {\n  const R = rel(); if (!R) return ''; if (R.grp) return grpBar(R, note); const c = CAT.fns[R.f];")
# --- navigator: group heading = filter, caret = expand
rep("""const open = filt || st.open.has(sb.num) || sb.fns.includes(curFn) || sb.fns.includes(st.fnf);
      return `<div class="g2"><button class="gh" data-g="${sb.num}" aria-expanded="${open}"><span class="car"></span><span><span class="num">${sb.num}</span> ${esc(sb.name)}</span><span class="cnt">${n}</span></button>""",
    """const open = filt || st.open.has(sb.num) || sb.fns.includes(curFn) || sb.fns.includes(st.fnf) || st.fnf === sb.num;
      return `<div class="g2"><div class="ghr${st.fnf === sb.num && !curFn ? ' fsel' : ''}"><button class="gh" data-g="${sb.num}" aria-expanded="${open}" aria-label="${open ? 'Collapse' : 'Expand'} ${sb.num}"><span class="car"></span></button><a class="gf" href="#" data-gf="${sb.num}" title="Filter this page to the functions under ${sb.num} (click again to clear)"><span class="num">${sb.num}</span> ${esc(sb.name)}</a><span class="cnt">${n}</span></div>""")
rep("""const open = filt || st.open.has(g.num) || (curFn && curFn.startsWith(g.num + '.')) || (st.fnf && st.fnf.startsWith(g.num + '.'));
    return `<div class="g1"><button class="gh" data-g="${g.num}" aria-expanded="${open}"><span class="car"></span><span><span class="num">${g.num}</span> ${esc(g.name)}</span><span class="cnt">${n}</span></button>""",
    """const open = filt || st.open.has(g.num) || (curFn && curFn.startsWith(g.num + '.')) || (st.fnf && (st.fnf === g.num || st.fnf.startsWith(g.num + '.')));
    return `<div class="g1"><div class="ghr${st.fnf === g.num && !curFn ? ' fsel' : ''}"><button class="gh" data-g="${g.num}" aria-expanded="${open}" aria-label="${open ? 'Collapse' : 'Expand'} ${g.num}"><span class="car"></span></button><a class="gf" href="#" data-gf="${g.num}" title="Filter this page to the functions under ${g.num} (click again to clear)"><span class="num">${g.num}</span> ${esc(g.name)}</a><span class="cnt">${n}</span></div>""")
rep("""$('#tree').onclick = e => { const go = e.target.closest('.go');""",
    """$('#tree').onclick = e => { const gf = e.target.closest('a.gf'); if (gf) { e.preventDefault(); const k = gf.dataset.gf; st.fnf = st.fnf === k ? '' : k; store.set('fnf', st.fnf); if (st.fnf) st.open.add(k); store.set('open', [...st.open]); if ((location.hash.slice(1) || '').startsWith('fn-')) location.hash = 'dash'; else route(); return; } const go = e.target.closest('.go');""")
rep("document.addEventListener('click', e => { if (e.target.closest('[data-clrf]')) { st.fnf = ''; store.set('fnf', ''); route(); } });",
    "document.addEventListener('click', e => { if (e.target.closest('[data-clrf]')) { st.fnf = ''; store.set('fnf', ''); route(); } const sf = e.target.closest('[data-setf]'); if (sf) { st.fnf = sf.dataset.setf; store.set('fnf', st.fnf); st.open.add(st.fnf.split('.').slice(0, 2).join('.')); st.open.add(st.fnf); route(); } });")
rep(".tree .gh{display:flex;align-items:baseline;gap:6px;width:100%;text-align:start;border:0;background:transparent;color:var(--ink);padding:6px 4px;border-radius:6px;cursor:pointer;min-height:34px}",
    ".tree .ghr{display:flex;align-items:baseline;gap:4px;border-radius:6px;min-height:34px}.tree .ghr:hover{background:var(--zone)}.tree .ghr.fsel{background:var(--zone);box-shadow:inset 3px 0 0 var(--navy),inset 0 0 0 1px var(--co2)}\n.tree .gh{flex:none;display:flex;align-items:center;justify-content:center;width:22px;align-self:stretch;border:0;background:transparent;color:inherit;padding:0;border-radius:6px;cursor:pointer}\n.tree .gf{flex:1;text-decoration:none;color:inherit;padding:6px 0;line-height:1.35}.tree .gf:hover{text-decoration:underline}.tree .ghr .cnt{padding-inline-end:4px}")
rep(".tree .gh:hover{background:var(--zone)}", ".tree .gh:hover{background:var(--bg)}")
rep(".tree .g1>.gh{font:600 13.5px var(--hf);color:var(--navy)}", ".tree .g1>.ghr{font:600 13.5px var(--hf);color:var(--navy)}")
rep(".tree .g2>.gh{font-size:13px;color:var(--mut);padding-inline-start:18px}", ".tree .g2>.ghr{font-size:13px;color:var(--mut);padding-inline-start:18px}")
rep(":root[data-theme=dark] .tree .g1>.gh{color:var(--mint)}", ":root[data-theme=dark] .tree .g1>.ghr{color:var(--mint)}")
rep("@media(prefers-color-scheme:dark){:root:not([data-theme=light]) .tree .g1>.gh{color:var(--mint)}", "@media(prefers-color-scheme:dark){:root:not([data-theme=light]) .tree .g1>.ghr{color:var(--mint)}")
# --- single-function views
rep("const show = R ? (nums.includes(R.f) ? [R.f] : []).concat(nums.filter(n => n !== R.f && R.fns.has(n))) : nums;\n  const relHead = R && show.length",
    "const show = R ? (R.grp ? nums.filter(n => R.fns.has(n)) : (nums.includes(R.f) ? [R.f] : []).concat(nums.filter(n => n !== R.f && R.fns.has(n)))) : nums;\n  const relHead = R && !R.grp && show.length")
rep("if (R && ((i === 0 && n !== R.f) || (i === 1 && show[0] === R.f))) gh = relHead;", "if (R && !R.grp && ((i === 0 && n !== R.f) || (i === 1 && show[0] === R.f))) gh = relHead;")
rep("(r.rk.includes('|') ? R.p.has(r.rk) : r.rk === R.f)", "(r.rk.includes('|') ? R.p.has(r.rk) : R.grp ? R.members.has(r.rk) : r.rk === R.f)")
rep("const sel = R ? SE.fdc[R.f] : null;", "const sel = R && !R.grp ? SE.fdc[R.f] : null;")
rep("const f0 = rel() ? rel().f : 'FN.3.1.1';", "const f0 = rel1() ? rel1().f : 'FN.3.1.1';")
rep("${R ? `Filtered to ${R.f} and its related functions. ` : ''}${nJ} of", "${R ? `Filtered to ${R.f}${R.grp ? '' : ' and its related functions'}. ` : ''}${nJ} of")
rep("R && 'filter ' + R.f].filter(Boolean)", "R && 'filter ' + R.f + (R.grp ? ' (group)' : '')].filter(Boolean)")
rep("R && R.f + ' and its related functions'].filter(Boolean)", "R && R.f + (R.grp ? ' (' + R.members.size + ' functions)' : ' and its related functions')].filter(Boolean)")
# phases: function-specific parts ignore a group; the matrix narrows to the group's functions
a = s.index('function phaseStrip'); b = s.index('function phPop')
seg = s[a:b]
for old in ["function renderPhases() {\n  const R = rel();", "function phDetail(c) {\n  const R = rel();"]:
    assert seg.count(old) == 1, old
    seg = seg.replace(old, old.replace('rel()', 'rel1()'))
old = "function phMxSec() {\n  const R = rel(), n = Object.keys(CAT.fns).length, narrow = R && !st.phall;\n  const head = narrow ?"
assert seg.count(old) == 1
seg = seg.replace(old, "function phMxSec() {\n  const G = rel(), R = rel1(), n = Object.keys(CAT.fns).length, narrow = R && !st.phall;\n  if (G && G.grp) return `<h2>Function × flight phase</h2><p class=\"s m\">${st.phall ? 'Every catalog ACF.' : `The ${G.members.size} functions under ${esc(G.f)}.`} <button type=\"button\" class=\"chip\" data-phall>${st.phall ? 'Show only ' + esc(G.f) : 'Show all ' + n}</button></p>${phMatrix()}`;\n  const head = narrow ?")
old = "function phMatrix() {\n  const R = rel(), all = Object.keys(CAT.fns).sort(numSort);\n  const rows = R && !st.phall ?"
assert seg.count(old) == 1
seg = seg.replace(old, "function phMatrix() {\n  const G = rel(), R = rel1(), all = Object.keys(CAT.fns).sort(numSort);\n  const rows = G && G.grp && !st.phall ? [...G.members].sort(numSort) : R && !st.phall ?")
s = s[:a] + seg + s[b:]
# --- trace follows the navigator
rep("""function renderTrace() {
  const cur = curSet('tset'), fns = cur[2].map(fn => D.functions.find(f => f.fn === fn)).filter(Boolean);""",
    """function renderTrace() {
  const R = rel(); if (!R) { $('#main').innerHTML = traceEmpty(); return; }
  const cur = R.grp ? [R.f, R.f + ' ' + R.name, [...R.members].sort(numSort)] : [R.f, R.f + ' ' + CAT.fns[R.f].name, [R.f]], fns = cur[2].map(fn => D.functions.find(f => f.fn === fn)).filter(Boolean);
  const miss = cur[2].filter(n => !fns.some(f => f.fn === n));""")
rep("""<h1>${esc(cur[1])}</h1>${setPicker('tset', cur, 'tsetp')}
  <p class="s m">""", """<h1>${esc(cur[1])}</h1><p class="s m">Set by the left navigator: click a group heading for all of its functions or a function for that one alone. <button type="button" class="chip" data-clrf>Clear</button></p>${miss.length ? `<p class="note">Not in the detailed snapshot, so not drawn: ${miss.join(', ')}.</p>` : ''}
  <p class="s m">""")
rep("  $('#tsetp').onchange = e => { st.tset = e.target.value; renderTrace(); };\n", "")
k = s.rindex('\n}\n</script>')
s = s[:k] + open(sys.argv[0].replace('patch_r9.py', 'r9_module.js')).read() + s[k:]
open(out, 'w').write(s)
print('ok', len(s))
