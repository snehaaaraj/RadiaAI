"""Deployment 2 rev3 page patch. usage: python3 patch_r3.py <rev2 index.html> <r3_module.js> <out index.html>"""
import sys, re
src, mod, out = sys.argv[1:4]
s = open(src).read(); M = open(mod).read()
def rep(a, b, n=1):
    global s
    c = s.count(a)
    assert c == n, f'anchor found {c}x (want {n}): {a[:100]!r}'
    s = s.replace(a, b)

# ---------------------------------------------------------------- CSS
rep('#sys-alloc .dfilt label{display:none}\n</style>', '''#sys-alloc .dfilt label{display:none}
/* rev3 */
details.more{margin-top:8px}details.more>summary{cursor:pointer;font-size:13px;color:var(--mut);font-weight:600;list-style:none;display:inline-flex;align-items:center;gap:6px;min-height:28px}details.more>summary::-webkit-details-marker{display:none}details.more>summary::before{content:"▸";font-size:11px}details.more[open]>summary::before{content:"▾"}details.more>*:not(summary){margin-top:6px}
.wh{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 14px}.wh h2{margin:0}
.wire{width:100%;overflow:hidden;margin-top:8px}.wire svg{display:block}
.wire .wy{stroke:var(--line);stroke-width:1}.wire .wyl{font:11px Inter,system-ui,sans-serif;fill:var(--mut)}.wire .wt{stroke:var(--co2);stroke-dasharray:3 3}
.wire .wm line{stroke:var(--line);stroke-dasharray:2 3}.wire .wm text{font:600 11px Inter,system-ui,sans-serif;fill:var(--mut)}.wire .wm.on line{stroke:var(--co2);stroke-width:2;stroke-dasharray:none}.wire .wm.on text{fill:var(--co2)}
.wire .ww{stroke:var(--ink);stroke-opacity:.35;stroke-width:1.5}.wire .wl{font:600 13px Inter,system-ui,sans-serif;fill:var(--co2)}.wire .wk{font:11.5px Inter,system-ui,sans-serif;fill:var(--mut)}
.wire .wsm polygon{stroke:#33414b;stroke-width:1}.wire .wsm text{font:700 11.5px Inter,system-ui,sans-serif;fill:#1d2a33}.wire .wsm.tg polygon{stroke:var(--co2);stroke-width:3}.wire .wsm:hover polygon,.wire .wsm:focus polygon{stroke:var(--ink);stroke-width:2.5}.wire .wsm:focus{outline:none}
.wire .wsub{fill:var(--co2);stroke:var(--bg);stroke-width:1.5}.wire .wsubn{font:700 9.5px Inter,system-ui,sans-serif;fill:var(--bg)}
.wireinfo{min-height:2.9em;margin:4px 0 0;font-size:13px;line-height:1.45}
.lsw{display:inline-block;width:18px;height:12px;border:1px solid #33414b;border-radius:2px;vertical-align:-1px;margin-inline-end:5px}.lsw.tg{background:transparent;border:3px solid var(--co2)}
.tiers{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:22px;margin-bottom:12px}.tcard{position:relative;border:1px solid var(--line);border-top:4px solid var(--red);border-radius:8px;padding:10px 12px;display:flex;flex-direction:column;gap:3px}.tcard.clear{border-top-color:var(--grn)}
.tcard:not(:last-child)::after{content:"→";position:absolute;right:-18px;top:42%;color:var(--mut);font-size:16px}.tcard .tn{font-size:11.5px;font-weight:700;color:var(--mut);text-transform:none}
.tnow{font-size:26px;font-weight:700;line-height:1.1;margin-top:4px}.tnow span{font-size:13px;font-weight:600;color:var(--mut)}.tck{display:flex;flex-wrap:wrap;gap:4px 10px;font-size:12.5px;margin:4px 0}
table.fixq td{vertical-align:top}.qck{display:inline-block;margin-inline-end:6px}.chk{display:flex;gap:8px;align-items:center;font-size:13px;margin-top:6px;min-height:32px}.chk input{width:18px;height:18px}
@media(max-width:1100px){.tiers{grid-template-columns:repeat(2,minmax(0,1fr))}.tcard:nth-child(2)::after{display:none}}@media(max-width:600px){.tiers{grid-template-columns:1fr}.tcard::after{display:none}}
</style>''')

# ---------------------------------------------------------------- dashboard: wordiness, wire chart, fix order
rep('''<div class="ohead"><h2>Where this page's data comes from</h2><p class="s m">The tools behind every view, and what joins them. Click a box to open the view built from it. Adapted from the WindRunner Digital Thread Schema in the ${link(CONF('449511439'), 'Radia Digital Engineering Plan')} (SE&I Confluence, 15 Oct 2026).</p></div>''',
    '''<div class="ohead wh"><h2>Where this page's data comes from</h2><span class="s m">Click a box to open the view built from it.</span></div>''')
rep('''<span><b class="ol1 intra"></b> inside Genesys</span></div></section>`;''', '''<span><b class="ol1 intra"></b> inside Genesys</span><span class="m">After the WindRunner Digital Thread Schema, ${link(CONF('449511439'), 'Radia Digital Engineering Plan')}</span></div></section>`;''')
rep('''<p class="s" style="margin:8px 0 0">AMMP thread ${link(CONF(M.page), '02 - Aircraft Level Definition')} (${T2 ? link(JIRA(T2.key), T2.key) + ', ' + esc(T2.status) : 'Jira not loaded'}). ${S2 ? `ARR 1 needs maturity state ${link(JIRA(S2.key), S2.key)} <b>${esc(S2.name.split(' ->')[0])}</b> (${esc(S2.status)}), fix version ${esc(JR.target)}${td ? ', ' + esc(td) : ''}.` : ''} Its Draft column asks for function definitions that cover all stakeholder needs, FDALs and system allocation for every Priority 1 and 2 function, functional ACRs for every function with required fields and trace, and a primary V&V method on every ACR.</p>
  <p class="note">[PROPOSED] ARR 1 (Draft) data checks: FD1, AR1, AR2 and VV1 for every function with at least one ACR, plus FD4 for Priority 1 and 2. FDAL (FD3), stakeholder-need trace (AR3) and ACR allocation (AR4) are now read from Jama and shown below, but are not yet part of the rule, so "met" here is necessary, not sufficient. Every count links to the Jama items to fix.</p></section>
  ${ammpPanel()}''',
'''<p class="s" style="margin:8px 0 0">${link(CONF(M.page), '02 - Aircraft Level Definition')}${S2 ? ` needs ${link(JIRA(S2.key), S2.key)} <b>${esc(S2.name.split(' ->')[0])}</b> (${esc(S2.status)}) at ARR 1${td ? ', ' + esc(td) : ''}` : ''}. Underlined counts open the items behind them in Jama or Jira.</p>
  <details class="more"><summary>What ARR 1 asks for and how it is checked</summary><p class="s">The 02 Draft column asks for function definitions that cover all stakeholder needs, FDALs and system allocation for every Priority 1 and 2 function, functional ACRs for every function with required fields and trace, and a primary V&V method on every ACR. The a1. DRAFT output summary (SEI-2567) excludes FDAL, SAL and HLCL assignments, requirements validation and RAM, safety and security effectiveness requirements from ARD Rev. B.</p>
  <p class="note">[PROPOSED] ARR 1 data checks: FD1, AR1, AR2 and VV1 for every function with at least one ACR, plus FD4 for Priority 1 and 2. FD3, AR3 and AR4 are read from Jama and shown in the criteria table but are not part of the rule, so "met" is necessary, not sufficient.</p></details></section>
  ${ammpWire()}''')
rep('''<span>Priority 1 and 2 functions meeting the proposed ARR 1 data checks; ${srcN(p12.filter(n => !SE.fdc[n].draft).length, acfKeys(p12.filter(n => !SE.fdc[n].draft)), 'Priority 1 and 2 ACFs not meeting the checks')} do not (${all.filter(n => SE.fdc[n].draft).length} of ${all.length} overall)</span><span class="tl">Target mark: every Priority 1 and 2 function (AMMP 02 Draft column)</span></div>''',
    '''<span title="Target mark: every Priority 1 and 2 function (AMMP 02 Draft column)">P1 and P2 functions meeting the ARR 1 checks · ${srcN(p12.filter(n => !SE.fdc[n].draft).length, acfKeys(p12.filter(n => !SE.fdc[n].draft)), 'Priority 1 and 2 ACFs not meeting the checks')} do not · ${all.filter(n => SE.fdc[n].draft).length} of ${all.length} overall</span></div>''')
rep('''<span>to ${esc(JR ? MSHORT(JR.target) : 'ARR 1')}${td ? ' (' + esc(td) + ', Jira release date)' : ''}. Maturity state ${S2 ? link(JIRA(S2.key), S2.key) + ' ' + esc(S2.status) : 'not loaded'}.</span></div>''',
    '''<span>to ${esc(JR ? MSHORT(JR.target) : 'ARR 1')}${td ? ', ' + esc(td) : ''}</span></div>''')
rep('''<span>functions whose mechanism item has rows filled for at least one system (FD6); ${srcN(fd6.length - fd6p, fixKeys('FD6', all.filter(n => SE.fdc[n].ck.FD6 === 'fail')), 'Mechanism items with template rows only')} mechanism items to fill. The proposed checks ask only that the item exists (FD4).</span></div>''',
    '''<span title="The proposed checks ask only that the mechanism item exists (FD4).">mechanism items with rows filled for a system (FD6) · ${srcN(fd6.length - fd6p, fixKeys('FD6', all.filter(n => SE.fdc[n].ck.FD6 === 'fail')), 'Mechanism items with template rows only')} to fill</span></div>''')
rep('''  ${sel ? `<section class="panel"><h2>${R.f} ${esc(CAT.fns[R.f].name)}</h2>''', '''  ${fixOrder()}
  ${sel ? `<section class="panel"><h2>${R.f} ${esc(CAT.fns[R.f].name)}</h2>''')
rep('''    : `<section class="panel"><h2>Where the functions stop short of the proposed ARR 1 data checks</h2><p class="note" style="margin-top:0">Each function counts once, under its first gap in this order: no ACR, behaviors, ACR coverage, rationale, V&V method, mechanism item. Hover, tab or click a segment for its functions; click to pin.</p>
    ${dropFig('fdrop', 'Aircraft-level functions', DBK.fn, gp, fnTip, '<h4>Functions by first gap</h4><p>Hover, tab or click a segment for its functions. Click to pin.</p>', 168)}</section>
    <section class="panel"><h2>Criteria by priority</h2>''', '''    : `<section class="panel"><h2>Criteria by priority</h2>''')
rep('''</tbody></table></div>${critv === 'gap' ? '<div class="legend"><span><b class="sw hz1"></b><b class="sw hz2"></b><b class="sw hz3"></b><b class="sw hz4"></b> share failing: up to 10% · up to 25% · up to 50% · more than 50%</span><span>Cell: functions failing / functions the check applies to. 0 means every function passes.</span></div>' : ''}<p class="note">Counts leave out functions where a check does not apply (for example V&V on a function with no ACR).</p></section>`}`;''',
    '''</tbody></table></div>${critv === 'gap' ? '<div class="legend"><span><b class="sw hz1"></b><b class="sw hz2"></b><b class="sw hz3"></b><b class="sw hz4"></b> share failing: ≤10% · ≤25% · ≤50% · more</span><span>Cell: failing / applicable</span></div>' : ''}</section>`}`;''')
# interface half
rep('''  <p class="s" style="margin:8px 0 0">AMMP thread ${link(CONF('851738625'), '06 - Aircraft Systems Interface Definition')}${JR ? ' (' + link(JIRA('SEI-2923'), 'SEI-2923') + ')' : ''}: no maturity state is due at ARR 1. Its first state, <b>a. DRAFT</b>, is due at ARR 2 and asks for Maturity A on Priority Group 1–2 systems (as cited in the consolidation brief). What is in place by ARR 1 is the starting point for that state. Priority Group per system is not in this snapshot (Supply Chain Performance Tracker, SharePoint).</p>
  <p class="note">Measured levels apply the [PROPOSED] completeness rules (brief section 6), which need ICWG concurrence. Asserted maturity is shown beside them and never replaced by them. ${lens ? 'Lens: <b>' + esc(lens) + '</b> (set in the left panel).' : 'Pick a system in the left panel to set the lens.'}</p></section>''',
'''  <p class="s" style="margin:8px 0 0">${link(CONF('851738625'), '06 - Aircraft Systems Interface Definition')} has no state due at ARR 1; a. DRAFT follows at ARR 2.${lens ? ' Lens: <b>' + esc(lens) + '</b>.' : ''}</p>
  <details class="more"><summary>What the next state asks for and how pairs are measured</summary><p class="s">a. DRAFT asks for Maturity A on Priority Group 1–2 systems (as cited in the consolidation brief). Priority Group per system is not in this snapshot (Supply Chain Performance Tracker, SharePoint), so no target mark is drawn.</p><p class="note">Measured levels apply the [PROPOSED] completeness rules (brief section 6), which need ICWG concurrence. Asserted maturity (WRI) is shown beside them and never replaced by them.</p></details></section>''')
rep('''<span>pairs meeting the proposed Maturity A data checks</span><span class="tl">No target mark: the a. DRAFT target (ARR 2) needs each system's Priority Group, which is not in this snapshot.</span></div>''', '''<span>pairs meeting the proposed Maturity A checks</span></div>''')
rep('''<span>WRI epics past Not Started (asserted maturity, WRI snapshot ${esc(W.pulled)}); ${srcN(W.epics - nW, Object.keys(SE.wri).filter(k => !SE.wri[k].st || SE.wri[k].st === 'Not Started'), 'WRI epics Not Started', 'jira')} not started</span></div>''',
    '''<span title="Asserted maturity, WRI snapshot ${esc(W.pulled)}">WRI epics past Not Started · ${srcN(W.epics - nW, Object.keys(SE.wri).filter(k => !SE.wri[k].st || SE.wri[k].st === 'Not Started'), 'WRI epics Not Started', 'jira')} not started</span></div>''')
rep('''<span>pairs with a Jama pair component that have any -501 ICD item authored (X7b)</span></div>''', '''<span>pairs with any -501 ICD item authored (X7b)</span></div>''')
rep('''<p class="note" style="margin-top:0">Each pair counts once, under the first failing check in this order: crosswalk, -401 content, Items on Links, Link type. Hover, tab or click a segment for its pairs; click to pin.</p>''',
    '''<p class="s m" style="margin-top:0">Each pair counts under its first failing check, model first: pair defined in both tools, Items on Links, Link type, then Jama -401 content.</p>''')
rep("""const prGap = p => p.lvl !== '-' ? 'met' : (['X6', 'X7a', 'X1', 'X5'].find(c => p.ck[c] === 'fail') || 'other');""",
    """const prGap = p => p.lvl !== '-' ? 'met' : (['X6', 'X1', 'X5', 'X7a'].find(c => p.ck[c] === 'fail') || 'other');""")
rep("""  pr: [['met', 'Proposed Maturity A data checks met'], ['X7a', 'Jama -401 set holds template rows only (X7a)'], ['X5', 'Link type maps to no single Jama category (X5)'], ['X1', 'Items exchanged between functions are not on a Link (X1)'], ['X6', 'No Jama pair component, or no Genesys Link, for the pair (X6)'], ['other', 'Other']],""",
    """  pr: [['met', 'Proposed Maturity A data checks met'], ['X6', 'No Jama pair component, or no Genesys Link, for the pair (X6)'], ['X1', 'Items exchanged between functions are not on a Link (X1)'], ['X5', 'Link type maps to no single Jama category (X5)'], ['X7a', 'Jama -401 set holds template rows only (X7a)'], ['other', 'Other']],""")
rep("""<h2>By system</h2><p class="note">System-to-system pairs only; pairs with the crew, ground operations and the environment are on each system's workspace. Click a system for its workspace.</p>""",
    """<h2>By system</h2><p class="s m">System-to-system pairs; click a system for its workspace.</p>""")
rep("""Sorted by pairs below the proposed Maturity A data checks. Each pair counts under both of its systems, so rows do not add up to the ${ss.length} pairs above. Bar length is the system's pair count.</p>""",
    """Sorted by pairs below Maturity A. A pair counts under both its systems.</p>""")
# wiring
rep("""  document.querySelectorAll('#main [data-critv]').forEach(b => b.onclick = () => { store.set('critv', b.dataset.critv); const y = scrollY; renderDash(); scrollTo(0, y); });
}""", """  document.querySelectorAll('#main [data-critv]').forEach(b => b.onclick = () => { store.set('critv', b.dataset.critv); const y = scrollY; renderDash(); scrollTo(0, y); });
  drawWire(); wireFixOrder();
  const wh = $('#wire'); if (wh) { if (!drawWire.ro) drawWire.ro = new ResizeObserver(() => { const h = $('#wire'); if (h && Math.abs((h.firstChild?.getAttribute('width') || 0) - Math.max(h.clientWidth, 640)) > 4) drawWire(); }); drawWire.ro.observe(wh); }
}""")
# drop the rev2 ammpPanel (replaced by the wire chart)
i = s.index('function ammpPanel(which) {'); j = s.index('/* ---------- orientation: the digital thread schema')
s = s[:i] + s[j:]

# ---------------------------------------------------------------- Topics follow the left panel
rep("""  Object.values(D.sysr).forEach(r => out.push({ fn: '', kind: 'System requirement', key: r.key, url: r.url, text: r.name + '. ' + (r.text || ''), regs: r.regs }));
  return out;""", """  Object.values(D.sysr).forEach(r => out.push({ fn: '', kind: 'System requirement', key: r.key, url: r.url, text: r.name + '. ' + (r.text || ''), regs: r.regs }));
  return out.filter(topicKeep);""")
rep("""<p class="scope">${esc(scope[st.topic])}</p></section><div id="tbody"></div>`;""", """<p class="scope">${esc(scope[st.topic] + topicNote())}</p></section><div id="tbody"></div>`;""")
i = s.index('function tBeh() {'); j = s.index('const CFR_RE')
tb = s[i:j]
assert tb.count('D.functions') == 3, tb.count('D.functions')
tb = tb.replace('D.functions', 'DT').replace("function tBeh() {\n  const all = Object.entries(CAT.fns).sort((a, b) => numSort(a[0], b[0])),",
                                               "function tBeh() {\n  const DT = D.functions.filter(f => inTopic(f.fn)), all = Object.entries(CAT.fns).filter(([n]) => inTopic(n)).sort((a, b) => numSort(a[0], b[0])),")
assert 'const DT' in tb
tb = tb.replace("'<p class=\"m s\">The functions with a built trace have no behavior in this category.</p>'", "'<p class=\"m s\">No function in scope has a behavior in this category.</p>'")
s = s[:i] + tb + s[j:]
rep("""  D.functions.forEach(f => f.acfd.statements.forEach(s => (s.topic.match(""", """  D.functions.filter(f => inTopic(f.fn)).forEach(f => f.acfd.statements.forEach(s => (s.topic.match(""")
rep("""  D.functions.forEach(f => (f.acfd.refLines || []).forEach(r =>""", """  D.functions.filter(f => inTopic(f.fn)).forEach(f => (f.acfd.refLines || []).forEach(r =>""")
rep("""  const cur = curSet('aset'), src = cur[2], edges = assocEdges().filter(e => src.includes(e.s));""",
    """  const cur = curSet('aset'), src = cur[2].filter(inTopic), edges = assocEdges().filter(e => src.includes(e.s));
  if (!src.length) { $('#tbody').innerHTML = `<section class="panel"><h2>Which functions each function leans on</h2>${setPicker('aset', cur, 'asetp')}<p class="m">No function in ${esc(cur[1])} is in the left-panel scope.</p></section>`; $('#asetp').onchange = e => { st.aset = e.target.value; tAssoc(); }; return; }""")
rep("""  const root = $('#afig'), host = root.querySelector('.scroll'), draw = () => {""", """  $('#asetp').onchange = e => { st.aset = e.target.value; tAssoc(); };
  const root = $('#afig'), host = root.querySelector('.scroll'), draw = () => {""")
rep("""renderTopics(); fbar('The function filter does not apply to the Topics page'); }""", """renderTopics(); fbar(); }""")
rep("""  if (/^(dash|aircraft|n2|checks|alloc)/.test(h)) { const y = scrollY; route(); scrollTo(0, y); }""", """  if (/^(dash|aircraft|n2|checks|alloc|topics|trace)/.test(h)) { const y = scrollY; route(); scrollTo(0, y); }""")

rep("""  const dl = D.functions.map(f => f.fn).join(', '), nc = Object.keys(CAT.fns).length;""", """  const TS = topicSet(), nc = TS ? TS.size : Object.keys(CAT.fns).length, nl = TS ? nc + ' functions in scope' : 'All ' + nc + ' functions';""")
s = s.replace('All ${nc} functions', '${nl}').replace('of all ${nc} functions', 'of ${nl.toLowerCase()}')
i = s.rfind('\n}\n</script>'); assert i > 0
s = s[:i] + '\n' + M + s[i:]
open(out, 'w').write(s)
print('ok', len(s))
