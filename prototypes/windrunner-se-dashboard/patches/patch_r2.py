"""Deployment 2 rev2 page patch. usage: python3 patch_r2.py <rev1 index.html> <r2_module.js> <out index.html>
Every anchor is asserted to occur exactly the expected number of times."""
import sys, re
src, mod, out = sys.argv[1:4]
s = open(src).read(); M = open(mod).read()
def rep(a, b, n=1):
    global s
    c = s.count(a)
    assert c == n, f'anchor found {c}x (want {n}): {a[:90]!r}'
    s = s.replace(a, b)

# ---------------------------------------------------------------- CSS
rep('</style>', '''/* deployment 2 rev2 */
.strip .snap{display:flex;align-items:center;gap:10px;margin-inline-start:8px}.strip .snap .meta{font-size:13px;opacity:.9;white-space:nowrap}.strip .live1{color:var(--mint)}
.strip #pullBtn{background:transparent;color:#fff;border:1px solid rgba(255,255,255,.55);border-radius:6px;padding:6px 12px;min-height:36px;cursor:pointer;white-space:nowrap}.strip #pullBtn:hover{background:rgba(255,255,255,.12)}.strip #pullBtn:disabled{opacity:.6;cursor:progress}
@media(max-width:1399px){.strip .snap .meta{display:none}}@media(max-width:1299px){.strip #pullBtn{font-size:0;padding:6px 10px}.strip #pullBtn::before{content:"⟳";font-size:17px}.strip .snap{margin-inline-start:0}}
#pullBox{position:fixed;z-index:70;top:calc(var(--hh,58px) + 6px);right:max(3vw,14px);width:min(520px,92vw);background:var(--bg);border:1px solid var(--line);border-radius:8px;box-shadow:0 10px 34px rgba(0,0,0,.25);padding:12px 14px;font-size:13.5px}#pullBox h4{margin:0 0 6px}#pullBox p{margin:4px 0}#pullBox .err{color:var(--red)}
a.srcl{font-weight:600;text-decoration:underline;text-decoration-style:dotted;text-underline-offset:3px;color:inherit}a.srcl:hover{color:var(--co2)}
.hz a.srcl{color:inherit}
.msr{display:flex;flex-wrap:wrap;gap:6px}.ms{display:flex;flex-direction:column;gap:1px;border:1px solid var(--line);border-radius:6px;padding:5px 8px;text-decoration:none;color:var(--ink);font-size:12px;min-width:118px}.ms b{font-size:12.5px}.ms:hover{border-color:var(--co2)}
.ms.tgt{border:2px solid var(--co2);background:var(--zone)}.stp{font-size:11.5px;font-weight:600;color:var(--mut)}.stp.ok{color:var(--grn)}.stp.amb{color:var(--amb)}
table.ammp td{vertical-align:top}table.ammp td:first-child{min-width:240px}table.ammp td:last-child{min-width:240px;max-width:380px}
.orient .ohead p{margin:0 0 6px}.ofig svg,.porient svg{display:block;width:100%;height:auto;max-height:300px}.porient svg{max-height:200px}
.ofig .ozone{fill:none;stroke:var(--line);stroke-width:1.5}.ofig .ozone.jama{fill:color-mix(in srgb,var(--blue) 7%,transparent)}.ofig .ozone.gen{fill:color-mix(in srgb,var(--navy) 7%,transparent)}
.ofig .oz{font:600 12px Inter,system-ui,sans-serif;fill:var(--mut)}
.on rect,.pb rect{stroke-width:1.5}.on.jama rect{fill:var(--teal);stroke:var(--teal)}.on.gen rect,.pb rect{fill:var(--navy);stroke:var(--navy)}.on.jira rect{fill:#3FC8AE;stroke:#3FC8AE}.on.conf rect{fill:var(--blue);stroke:var(--blue)}
.pb.it rect,.pb.ln rect{fill:var(--yellow);stroke:var(--yellow)}.pb.it text,.pb.ln text{fill:#1d2a33}.pb.fn rect{fill:color-mix(in srgb,var(--blue) 22%,var(--bg));stroke:var(--blue)}.pb.fn text{fill:var(--ink)}
.on text,.pb text{fill:#fff;font-family:Inter,system-ui,sans-serif}.on.jira text{fill:#0b2a24}.ol{font-size:13px;font-weight:600}.oc{font-size:11.5px}
.on:hover rect,.on:focus rect{stroke:var(--yellow);stroke-width:3}.on:focus{outline:none}
.oe path{fill:none;stroke-width:1.6}.oe text{font:italic 11px Inter,system-ui,sans-serif;fill:var(--mut);paint-order:stroke;stroke:var(--bg);stroke-width:4px}
.oe.impl path{stroke:var(--rred)}.oe.plan path{stroke:var(--mut);stroke-dasharray:6 4}.oe.intra path{stroke:var(--ln);stroke-dasharray:2 3}
.om.impl{fill:var(--rred)}.om.plan{fill:var(--mut)}.om.intra{fill:var(--ln)}
.ol1{display:inline-block;width:26px;height:0;border-top:2px solid var(--rred);vertical-align:3px;margin-inline-end:4px}.ol1.plan{border-top:2px dashed var(--mut)}.ol1.intra{border-top:2px dotted var(--ln)}
.setp{display:inline-flex;gap:8px;align-items:center;font-size:13px;color:var(--mut);font-weight:600;margin-top:10px}.setp select{font-size:14px;padding:7px 9px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink);min-height:40px;max-width:min(560px,80vw)}
tr.prsel td{background:var(--zone);box-shadow:inset 0 0 0 9999px color-mix(in srgb,var(--co2) 8%,transparent)}
#sys-alloc .dfilt label{display:none}
</style>''')

# ---------------------------------------------------------------- top bar
rep('<span class="meta" id="meta">Loading snapshot…</span>',
    '<span class="snap"><span class="meta" id="meta">Loading snapshot…</span><button type="button" id="pullBtn" aria-label="Pull latest data" title="Refresh the AMMP thread statuses from Jira and the ACF statuses from Violet through your claude.ai connectors">Pull latest data</button></span>')
rep("<header class=\"strip\">", "<div id=\"pullBox\" role=\"status\" hidden></div><header class=\"strip\">")
rep("$('#meta').textContent = 'Functions ' + D.meta.snapshot + ' · interfaces ' + SE.meta.snapshot;",
    "$('#meta').innerHTML = snapMeta(); $('#pullBtn').onclick = pullLatest; document.addEventListener('click', e => { if (e.target.closest('[data-pullx]')) $('#pullBox').hidden = true; });")
rep("document.querySelector('.about summary').textContent = 'About this snapshot · functions ' + D.meta.snapshot + ', interfaces ' + SE.meta.snapshot;",
    "document.querySelector('.about summary').textContent = 'About this snapshot · Jama ' + D.meta.snapshot + ', Genesys interfaces ' + SE.meta.snapshot + ', Jira ' + (JR ? JR.pulled : 'not loaded');")
# load jira.json
rep("fetch('wtb.json').then(r => r.ok ? r.json() : null).catch(() => null)]).then(([d, c, x, o, w]) => { D = d; CAT = c; SE = x; OPS = o; WTB = w; boot(); })",
    "fetch('wtb.json').then(r => r.ok ? r.json() : null).catch(() => null), fetch('jira.json').then(r => r.ok ? r.json() : null).catch(() => null)]).then(([d, c, x, o, w, j]) => { D = d; CAT = c; SE = x; OPS = o; WTB = w; JR = j; boot(); })")
rep("let OPS = null, X12 = null;", "let OPS = null, X12 = null, JR = null;")

# ---------------------------------------------------------------- dashboard: function part (ARR 1 only, source links)
rep("const NP = new Set(['FD3', 'AR3', 'AR4']);", "const NP = new Set([]);")
rep("""    const ps = v.filter(x => x === 'pass').length, f = v.length - ps;
    if (critv === 'bar') return `<td>${bar(ps, v.length)}</td>`;
    const sh = f / v.length, q = !f ? 0 : sh <= 0.1 ? 1 : sh <= 0.25 ? 2 : sh <= 0.5 ? 3 : 4;
    return `<td class="hz hz${q}" title="${f} of ${v.length} fail; ${ps} pass">${f ? `<b>${f}</b>` : '0'}<span class="m s"> / ${v.length}</span></td>`; };""",
"""    const ps = v.filter(x => x === 'pass').length, f = v.length - ps, failing = list.filter(n => SE.fdc[n].ck[c] === 'fail');
    if (critv === 'bar') return `<td>${bar(ps, v.length)}</td>`;
    const sh = f / v.length, q = !f ? 0 : sh <= 0.1 ? 1 : sh <= 0.25 ? 2 : sh <= 0.5 ? 3 : 4;
    return `<td class="hz hz${q}" title="${f} of ${v.length} fail; ${ps} pass">${f ? `<b>${srcN(f, fixKeys(c, failing), c + ' fails: ' + (FIXWHAT[c] || 'ACFs failing this check'))}</b>` : '0'}<span class="m s"> / ${v.length}</span></td>`; };""")
rep("""  const fnTip = (k, nm, L) => k === 'met'
    ? `<h4>${esc(nm)} (${L.length})</h4><p>${[1, 2, 3, 0].map(p => { const c = L.filter(n => (SE.fdc[n].pri || 0) === p).length; return c ? pname(p) + ' ' + c : ''; }).filter(Boolean).join(' · ')}</p><p class="k">Necessary, not sufficient: FDAL, stakeholder-need trace and ACR allocation are not in the snapshot. Every function is listed with its checks on the <a href="#aircraft">Aircraft page</a>.</p>`""",
"""  const fnTip = (k, nm, L) => k === 'met'
    ? `<h4>${esc(nm)} (${L.length})</h4><p>${[1, 2, 3, 0].map(p => { const c = L.filter(n => (SE.fdc[n].pri || 0) === p).length; return c ? pname(p) + ' ' + c : ''; }).filter(Boolean).join(' · ')}</p><p class="k">Necessary, not sufficient: FDAL (FD3), stakeholder-need trace (AR3) and ACR allocation (AR4) are shown in the criteria table but are not part of the proposed Draft rule. Every function is listed with its checks on the <a href="#aircraft">Aircraft page</a>.</p>`""")
rep("""  return `<section class="panel zone"><p class="kick">Dashboard · function definition completeness · aircraft-level functions</p><h1>Are the aircraft-level functions ready for ARR 1?</h1>
  <p class="s" style="margin:8px 0 0">AMMP thread <a href="${CONF(M.page)}" target="_blank" rel="noopener">02 - Aircraft Level Definition</a> (version ${M.version}) is at <b>${esc(M.current)}</b>; next state <b>${esc(M.next)}</b> at <a href="${CONF(M.nextPage)}" target="_blank" rel="noopener">${esc(M.nextMilestone)}</a>. Its Draft column asks for function definitions that cover all stakeholder needs, FDALs and system allocation for every Priority 1 and 2 function, functional ACRs for every function with required fields and trace, and a primary V&V method on every ACR. Preliminary (Launch Readiness) extends FDALs and allocation to all functions.</p>
  <p class="note">[PROPOSED] Draft data checks: FD1, AR1, AR2 and VV1 for every function with at least one ACR, plus FD4 for Priority 1 and 2. Preliminary adds FD2, and FD4 for every function. FDAL (FD3), stakeholder-need trace (AR3) and ACR allocation (AR4) are not in the snapshot and are left out of both, so "met" here is necessary, not sufficient.</p></section>""",
"""  const T2 = JR && JR.threads.find(t => t.key === 'SEI-2293'), S2 = T2 && T2.states.find(s => s.fix === JR.target), td = JR && (JR.versions[JR.target] || {}).date, dd = daysTo(td);
  return `${orientFig()}<section class="panel zone"><p class="kick">Dashboard · function definition completeness · aircraft-level functions</p><h1>Are the aircraft-level functions ready for ARR 1?</h1>
  <p class="s" style="margin:8px 0 0">AMMP thread ${link(CONF(M.page), '02 - Aircraft Level Definition')} (${T2 ? link(JIRA(T2.key), T2.key) + ', ' + esc(T2.status) : 'Jira not loaded'}). ${S2 ? `ARR 1 needs maturity state ${link(JIRA(S2.key), S2.key)} <b>${esc(S2.name.split(' ->')[0])}</b> (${esc(S2.status)}), fix version ${esc(JR.target)}${td ? ', ' + esc(td) : ''}.` : ''} Its Draft column asks for function definitions that cover all stakeholder needs, FDALs and system allocation for every Priority 1 and 2 function, functional ACRs for every function with required fields and trace, and a primary V&V method on every ACR.</p>
  <p class="note">[PROPOSED] ARR 1 (Draft) data checks: FD1, AR1, AR2 and VV1 for every function with at least one ACR, plus FD4 for Priority 1 and 2. FDAL (FD3), stakeholder-need trace (AR3) and ACR allocation (AR4) are now read from Jama and shown below, but are not yet part of the rule, so "met" here is necessary, not sufficient. Every count links to the Jama items to fix.</p></section>
  ${ammpPanel()}""")
rep("""    <div class="kpi"><b>${all.length} functions</b>${pstrip}<span>aircraft-level functions: ${pri(1).length} Priority 1 · ${pri(2).length} Priority 2 · ${pri(3).length} Priority 3 · ${pri(0).length} untagged</span></div>""",
"""    <div class="kpi"><b>${srcN(all.length, acfKeys(all), 'All aircraft-level ACFs')} functions</b>${pstrip}<span>aircraft-level functions: ${srcN(pri(1).length, acfKeys(pri(1)), 'Priority 1 ACFs')} Priority 1 · ${srcN(pri(2).length, acfKeys(pri(2)), 'Priority 2 ACFs')} Priority 2 · ${srcN(pri(3).length, acfKeys(pri(3)), 'Priority 3 ACFs')} Priority 3 · ${srcN(pri(0).length, acfKeys(pri(0)), 'ACFs with no "CP Priority" tag')} untagged</span></div>""")
rep("""<span>ACF status: ${Object.entries(st8).filter(([k]) => k !== 'Approved').sort((a, b) => b[1] - a[1]).map(([k, v]) => v + ' ' + esc(k)).join(' · ')}</span></div>""",
    """<span>ACF status: ${Object.entries(st8).filter(([k]) => k !== 'Approved').sort((a, b) => b[1] - a[1]).map(([k, v]) => srcN(v, acfKeys(all.filter(n => (SE.fdc[n].st || 'none') === k)), 'ACFs in ' + k) + ' ' + esc(k)).join(' · ')}</span></div>""")
rep("""<b>${st8['Approved'] || 0} approved</b>""", """<b>${srcN(st8['Approved'] || 0, acfKeys(all.filter(n => SE.fdc[n].st === 'Approved')), 'Approved ACFs')} approved</b>""")
rep("""    <div class="kpi"><b>${p12.filter(n => SE.fdc[n].draft).length} of ${p12.length}</b>${mtr(p12.filter(n => SE.fdc[n].draft).length, p12.length, true)}<span>Priority 1 and 2 functions meeting the proposed Draft data checks (${all.filter(n => SE.fdc[n].draft).length} of ${all.length} overall)</span><span class="tl">Target mark: every Priority 1 and 2 function (AMMP 02 Draft column)</span></div>
    <div class="kpi"><b>${all.filter(n => SE.fdc[n].prelim).length} of ${all.length}</b>${mtr(all.filter(n => SE.fdc[n].prelim).length, all.length, true)}<span>functions meeting the proposed Preliminary data checks</span><span class="tl">Target mark: every function (AMMP 02 Preliminary column)</span></div>""",
"""    <div class="kpi"><b>${p12.filter(n => SE.fdc[n].draft).length} of ${p12.length}</b>${mtr(p12.filter(n => SE.fdc[n].draft).length, p12.length, true)}<span>Priority 1 and 2 functions meeting the proposed ARR 1 data checks; ${srcN(p12.filter(n => !SE.fdc[n].draft).length, acfKeys(p12.filter(n => !SE.fdc[n].draft)), 'Priority 1 and 2 ACFs not meeting the checks')} do not (${all.filter(n => SE.fdc[n].draft).length} of ${all.length} overall)</span><span class="tl">Target mark: every Priority 1 and 2 function (AMMP 02 Draft column)</span></div>
    <div class="kpi"><b>${dd !== null ? dd + ' days' : '–'}</b><span>to ${esc(JR ? MSHORT(JR.target) : 'ARR 1')}${td ? ' (' + esc(td) + ', Jira release date)' : ''}. Maturity state ${S2 ? link(JIRA(S2.key), S2.key) + ' ' + esc(S2.status) : 'not loaded'}.</span></div>""")
rep("""<span>functions whose mechanism item has rows filled for at least one system (FD6). The proposed checks ask only that the item exists (FD4).</span></div>""",
    """<span>functions whose mechanism item has rows filled for at least one system (FD6); ${srcN(fd6.length - fd6p, fixKeys('FD6', all.filter(n => SE.fdc[n].ck.FD6 === 'fail')), 'Mechanism items with template rows only')} mechanism items to fill. The proposed checks ask only that the item exists (FD4).</span></div>""")
rep("""<p class="s">Proposed Draft data checks: ${sel.draft ? '<span class="lv a">met</span>' : '<span class="lv n">not met</span>'} · Preliminary: ${sel.prelim ? '<span class="lv a">met</span>' : '<span class="lv n">not met</span>'} · <a href="#${fnSlug(R.f)}">open the function page</a></p>""",
    """<p class="s">Proposed ARR 1 data checks: ${sel.draft ? '<span class="lv a">met</span>' : '<span class="lv n">not met</span>'} · <a href="#${fnSlug(R.f)}">open the function page</a></p>""")
rep("""<h2>Where the functions stop short of the proposed Draft data checks</h2>""", """<h2>Where the functions stop short of the proposed ARR 1 data checks</h2>""")
rep("""  FD3: ['Top-level FDAL captured', 'Aircraft Function Definition', 'not a Jama field; not pulled'],""", """  FD3: ['Top-level FDAL captured', 'Aircraft Function Definition', 'Jama ACF FDAL field (TBD counts as not captured)'],""")
rep("""  AR3: ['ACRs traced to stakeholder needs', 'Aircraft Requirements Definition', 'Jama relationships; not in Violet'],
  AR4: ['ACRs preliminarily allocated to system elements', 'Aircraft Requirements Definition', 'Jama relationships; not in Violet'],""",
"""  AR3: ['ACRs traced to stakeholder needs', 'Aircraft Requirements Definition', 'Jama relationships: a PLR item upstream of every function ACR [ASSUMPTION]'],
  AR4: ['ACRs preliminarily allocated to system elements', 'Aircraft Requirements Definition', 'Jama relationships: every function ACR "Allocated to" an SOS element'],""")
# function table: drop Prelim. column
rep("""const allp = n => { const x = SE.fdc[n]; return x.draft && x.prelim && !FCOLS.some(c => c === 'FD2'""", """const allp = n => { const x = SE.fdc[n]; return x.draft && !FCOLS.filter(c => c !== 'FD3').some(c => c === 'FD2'""")
rep("""<td class="c">${x.draft ? '<span class="lv a">met</span>' : '<span class="lv n">no</span>'}</td><td class="c">${x.prelim ? '<span class="lv a">met</span>' : '<span class="lv n">no</span>'}</td></tr>`;""",
    """<td class="c">${x.draft ? '<span class="lv a">met</span>' : '<span class="lv n">no</span>'}</td></tr>`;""")
rep("""<th class="c" title="Proposed Draft (ARR 1) data checks">Draft</th><th class="c" title="Proposed Preliminary data checks">Prelim.</th>""", """<th class="c" title="Proposed ARR 1 (Draft) data checks">ARR 1</th>""")
rep("""${r.detail ? ' <span class="tag">trace</span>' : ''}</td><td class="s st">""", """</td><td class="s st">""")

# ---------------------------------------------------------------- dashboard: interface part
rep("""  <p class="s" style="margin:8px 0 0">Next targets, per AMMP thread 06 (<a href="https://radiainc.atlassian.net/wiki/spaces/SEI/pages/851738625" target="_blank" rel="noopener">SEI 851738625</a>) as cited in the consolidation brief: <b>Draft (ARR 2)</b> Maturity A for Priority Group 1–2 systems; <b>Preliminary (PDR)</b> Maturity B for all systems, bidirectional. Priority Group per system is not in this snapshot (Supply Chain Performance Tracker, SharePoint).</p>""",
"""  <p class="s" style="margin:8px 0 0">AMMP thread ${link(CONF('851738625'), '06 - Aircraft Systems Interface Definition')}${JR ? ' (' + link(JIRA('SEI-2923'), 'SEI-2923') + ')' : ''}: no maturity state is due at ARR 1. Its first state, <b>a. DRAFT</b>, is due at ARR 2 and asks for Maturity A on Priority Group 1–2 systems (as cited in the consolidation brief). What is in place by ARR 1 is the starting point for that state. Priority Group per system is not in this snapshot (Supply Chain Performance Tracker, SharePoint).</p>""")
rep("""<span>pairs meeting the proposed Maturity A data checks</span><span class="tl">No target mark: the ARR 2 target needs each system's Priority Group, which is not in this snapshot.</span></div>""",
    """<span>pairs meeting the proposed Maturity A data checks</span><span class="tl">No target mark: the a. DRAFT target (ARR 2) needs each system's Priority Group, which is not in this snapshot.</span></div>""")
rep("""    <div class="kpi"><b>${nW} of ${W.epics}</b>${mtr(nW, W.epics)}<span>WRI epics past Not Started (asserted maturity, WRI snapshot ${esc(W.pulled)})</span></div>""",
    """    <div class="kpi"><b>${nW} of ${srcN(W.epics, Object.keys(SE.wri), 'WRI interface epics', 'jira')}</b>${mtr(nW, W.epics)}<span>WRI epics past Not Started (asserted maturity, WRI snapshot ${esc(W.pulled)}); ${srcN(W.epics - nW, Object.keys(SE.wri).filter(k => !SE.wri[k].st || SE.wri[k].st === 'Not Started'), 'WRI epics Not Started', 'jira')} not started</span></div>""")
rep("""    <div class="kpi"><b>${nJ} of ${ss.length}</b>${mtr(nJ, ss.length)}<span>system pairs with a Jama pair component</span></div>""",
    """    <div class="kpi"><b>${nJ} of ${ss.length}</b>${mtr(nJ, ss.length)}<span>system pairs with a Jama pair component (${srcN(nJ, ss.flatMap(p => p.jama.map(o => SE.jama.comps[o].key)), 'Jama pair components')} components)</span></div>""")
rep("""  <p class="note">Aircraft function counts come from the function catalog (Jama mechanism items and Genesys performers). LDS (Jama mechanism names) is listed in the catalog separately from LAND [UNVERIFIED that they are the same system]. IDEF0 consistency is computed only for the three detail functions.</p></section>""",
    """  <p class="note">Aircraft function counts come from the function catalog (Jama mechanism items and Genesys performers). LDS (Jama mechanism names) is listed in the catalog separately from LAND [UNVERIFIED that they are the same system].</p></section>""")
rep("""  $('#main').innerHTML = `${fnfBar()}${fnDash()}<section class="panel zone"><p class="kick">Dashboard · interface definition completeness</p><h2 class="h1b">How complete is interface definition, against the next milestone?</h2>""",
    """  $('#main').innerHTML = `${fnfBar()}${fnDash()}<section class="panel zone"><p class="kick">Dashboard · interface definition completeness</p><h2 class="h1b">How complete is interface definition ahead of ARR 1?</h2>""")

# ---------------------------------------------------------------- Aircraft page: allocation (aircraft functions only), pairs with the N2
rep("""  <section class="panel" id="air-alloc">${allocHead()}<div id="alb"></div></section>
  <div id="n2host"></div>
  <section class="panel"><h2>Interface pairs (${P.length})</h2>${pairsTable(P)}</section>`;
  n2Section($('#n2host'));
  wireAlloc();""",
"""  <section class="panel" id="air-alloc">${allocHead('fn')}<div id="alb"></div></section>
  <div id="n2host" data-pairs="1"></div>`;
  n2Section($('#n2host'));
  allocFn();""")
rep("""function allocHead() {
  st.alv = st.alv || store.get('alv', 'fn'); st.asys = lensIn(allocSets()) || st.asys || store.get('asys', 'EPS');
  return `<h2>Allocation</h2>""", """function allocHead(kind) {
  st.asys = lensIn(allocSets()) || st.asys || store.get('asys', 'EPS');
  return `<h2>Allocation · ${kind === 'sys' ? 'system functions → system elements' : 'aircraft functions → systems'}</h2>""")
rep(""" Element kind comes from the SOS item name: ${['SYS', 'SubSYS', 'EQUIP', 'CMP'].map(k => kindB(k) + ' ' + KINDL[k]).join(' · ')}.</p><div class="tabs" role="tablist">${[['fn', 'Aircraft functions → systems'], ['sys', 'System functions → system elements']].map(([k, l]) => `<button role="tab" aria-selected="${st.alv === k}" data-alv="${k}">${l}</button>`).join('')}</div>`;""",
    """${kind === 'sys' ? ' Element kind comes from the SOS item name: ' + ['SYS', 'SubSYS', 'EQUIP', 'CMP'].map(k => kindB(k) + ' ' + KINDL[k]).join(' · ') + '.' : ' System functions → system elements is on each System page.'}</p>`;""")
rep("""  $('#alb').innerHTML = `<h3>Aircraft functions → systems</h3><p class="s m">""", """  $('#alb').innerHTML = `<p class="s m">""")
# N2: external toggle filters the pair list too, pairs sit inside the N2 panel
rep("""  const S = SYSL(), axes = m.mode === 'phy' && m.ext ? S.concat(SE.ext.map(e => e[0]).filter(k => SE.pairs.some(p => p.a === k || p.b === k))) : S;""",
    """  const S = SYSL(), axes = m.mode === 'phy' && m.ext ? S.concat(SE.ext.map(e => e[0]).filter(k => SE.pairs.some(p => p.a === k || p.b === k))) : S;
  const withPairs = host.dataset.pairs === '1', XK = new Set(SE.ext.map(e => e[0]));
  let PP = SE.pairs.filter(p => S.includes(p.a) || S.includes(p.b)); if (R) PP = PP.filter(p => R.p.has(p.k)); if (!m.ext) PP = PP.filter(p => !XK.has(p.a) && !XK.has(p.b));""")
rep("""<button data-n2="ext:${!m.ext}" aria-pressed="${m.ext}">Crew, ground, environment</button>`}</div>""",
    """<button data-n2="ext:${!m.ext}" aria-pressed="${m.ext}" title="Show or hide the crew, ground, environment and other external pairs in the matrix and the pair list">Crew, ground, environment</button>`}</div>""")
rep("""<span><b class="sw e"><i class="jo"></i></b> Jama pair component only</span>'}</div></section>`;""",
    """<span><b class="sw e"><i class="jo"></i></b> Jama pair component only</span>'}</div>
  <details class="howg"><summary class="s">How Genesys models an interface</summary>${pairOrient({ a: 'System A', b: 'System B', it: [], x1s: [], top: [], links: [] }).replace(/0 functions|0 on Links · 0 not on a Link|0 top-level · 0 in all/g, '…')}</details>
  ${withPairs ? `<h3 id="air-pairs" style="margin-top:18px">Interface pairs (${PP.length})${m.ext ? '' : ' <span class="m s">system-to-system only; crew, ground and environment hidden</span>'}</h3>${pairsTable(PP)}` : ''}</section>`;""")
# pairs table: row anchors on the System page
rep("""  ${P.map(p => { const o = sys ? other(p, sys) : ''; return `<tr><td>""", """  ${P.map(p => { const o = sys ? other(p, sys) : ''; return `<tr${sys ? ` id="sys-pr-${o.toLowerCase()}"` : ''}><td>""")

# ---------------------------------------------------------------- System page: N2 strip rows, allocation pane, notes
rep("""  const cell = (p, v, cls) => `<td class="${cls}${R && !R.p.has(p.k) ? ' dim' : ''}"><a href="#${ifSlug(p.a, p.b)}" title="${esc(sys + ' ↔ ' + other(p, sys))}">${v}</a></td>`;""",
    """  const cell = (p, v, cls, t) => `<td class="${cls}${R && !R.p.has(p.k) ? ' dim' : ''}"><a href="#system-${sys.toLowerCase()}-pr-${other(p, sys).toLowerCase()}" title="${esc(t + ' · show the ' + sys + ' ↔ ' + other(p, sys) + ' row in the pair list below')}">${v}</a></td>`;""")
rep("""  return `<section class="panel"><h2>N2 · ${esc(sys)} interface definition scope</h2><p class="note">${esc(sys)}'s row and column of the aircraft N2; the first column is its internal Links (the N2 diagonal). Links are shaded by share of checks passed (darkest = proposed Maturity A met). Item counts include system-function and aircraft-function Items. Each cell opens the interface page.${R ? ' Pairs outside the function filter are faded.' : ''}</p>
  <div class="scroll"><table class="n2 n2strip"><thead><tr><th></th><th><a href="${intAnchor(sys)}" title="${esc(sys)} internal interfaces (the N2 diagonal)">Internal</a></th>${P.map(p => `<th><a href="#system-${other(p, sys).toLowerCase()}" title="${esc(SYSNM(other(p, sys)))}">${esc(other(p, sys))}</a></th>`).join('')}</tr></thead><tbody>
  <tr><th>Links</th>${(n => `<td class="${n ? 'f2' : 'e'}"><a href="${intAnchor(sys)}" title="${esc(sys)} internal Links">${n || ''}</a></td>`)(intLinks(sys).rows.length)}${P.map(p => cell(p, p.top.length || '', q(p))).join('')}</tr>
  <tr><th>Items ${esc(sys)} →</th><td class="e"></td>${P.map(p => { const n = fl[sys + '>' + other(p, sys)] || 0; return cell(p, n || '', n ? 'f2' : 'e'); }).join('')}</tr>
  <tr><th>Items → ${esc(sys)}</th><td class="e"></td>${P.map(p => { const n = fl[other(p, sys) + '>' + sys] || 0; return cell(p, n || '', n ? 'f2' : 'e'); }).join('')}</tr>
  <tr><th>Not on a Link</th><td class="e"></td>${P.map(p => cell(p, p.x1s.length || '', p.x1s.length ? 'gapc' : 'e')).join('')}</tr>
  <tr><th>Jama</th><td class="e"></td>${P.map(p => cell(p, p.jama.length || '', p.jama.length ? 'q2' : 'e')).join('')}</tr>
  </tbody></table></div></section>`;""",
"""  return `<section class="panel"><h2>N2 · ${esc(sys)} interface definition scope</h2><p class="note">${esc(sys)}'s row and column of the aircraft N2, one column per system ${esc(sys)} exchanges Items with or has a Link to. ${esc(sys)} inputs counts Genesys Items the other system's functions produce and ${esc(sys)}'s functions consume; ${esc(sys)} outputs the reverse; Not on a Link counts system-level Items exchanged with no Link that transfers them (X1). Column heads are shaded by share of checks passed (darkest = proposed Maturity A met). A cell picks out that pair in the pair list below; ${esc(sys)}'s internal Links are further down.${R ? ' Pairs outside the function filter are faded.' : ''}</p>
  <div class="scroll"><table class="n2 n2strip"><thead><tr><th></th>${P.map(p => `<th class="${q(p)}"><a href="#system-${sys.toLowerCase()}-pr-${other(p, sys).toLowerCase()}" title="${esc(SYSNM(other(p, sys)) + ' · ' + p.top.length + ' Genesys Links')}">${esc(other(p, sys))}</a></th>`).join('')}</tr></thead><tbody>
  <tr><th>${esc(sys)} inputs</th>${P.map(p => { const n = fl[other(p, sys) + '>' + sys] || 0; return cell(p, n || '', n ? 'f2' : 'e', n + ' Items ' + other(p, sys) + ' → ' + sys); }).join('')}</tr>
  <tr><th>${esc(sys)} outputs</th>${P.map(p => { const n = fl[sys + '>' + other(p, sys)] || 0; return cell(p, n || '', n ? 'f2' : 'e', n + ' Items ' + sys + ' → ' + other(p, sys)); }).join('')}</tr>
  <tr><th>Not on a Link</th>${P.map(p => cell(p, p.x1s.length || '', p.x1s.length ? 'gapc' : 'e', p.x1s.length + ' Items not on a Link')).join('')}</tr>
  </tbody></table></div></section>`;""")
rep("""  ${n2Strip(sys)}
  <section class="panel"><h2>Interface pairs (${R ? P.length + ' of ' + nP : nP})</h2>${pairsTable(P, sys)}</section>""",
    """  ${n2Strip(sys)}
  <section class="panel" id="sys-pairs"><h2>Interface pairs (${R ? P.length + ' of ' + nP : nP})</h2>${pairsTable(P, sys)}</section>
  <section class="panel" id="sys-alloc">${allocHead('sys')}<div id="alb"></div></section>""")
rep("""  <section class="panel"><details id="sysold"><summary><b>System functions and SYSRs</b> <span class="m s">(three detail functions only; earlier System view)</span></summary><div id="sysoldbody"></div></details></section>`;
  document.querySelectorAll('.sub button[data-s]').forEach(b => b.onclick = () => { location.hash = 'system-' + b.dataset.s.toLowerCase(); });""",
    """  <section class="panel"><details id="sysold"><summary><b>${esc(sys)} system functions and SYSRs</b> <span class="m s">(Jama SYSF items linked from the ACFDs, with their system requirements)</span></summary><div id="sysoldbody"></div></details></section>`;
  document.querySelectorAll('.sub button[data-s]').forEach(b => b.onclick = () => { location.hash = 'system-' + b.dataset.s.toLowerCase(); });
  if (allocSets().includes(sys)) { st.asys = sys; allocSys(); } else $('#alb').innerHTML = `<p class="m">No SOS ALLOCATIONS element for ${esc(sys)}.</p>`;""")
rep("""<p class="note">Parents come from the three functions in this snapshot. A system function with no parent here may still trace to an aircraft function outside the snapsh""",
    """<p class="note">Parents come from the Jama ACFD → SYSF links of every aircraft function. A system function with no parent here has no ACFD link to it; it may still trace to an aircraft function outside the snapsh""")
rep("""if (!all.includes(sys)) { if (tgt) { tgt.innerHTML = '<p class="m s">No ' + esc(sys) + ' system functions in the three-function snapshot.</p>'; return; } sys = 'EPS'; }""",
    """if (!all.includes(sys)) { if (tgt) { tgt.innerHTML = '<p class="m s">No ' + esc(sys) + ' system functions are linked from an ACFD in this snapshot.</p>'; return; } sys = 'EPS'; }""")
# route: system section ids can have hyphens (pr-eps)
rep("""const [, sy, sec] = h.split('-'); renderWorkspace((sy || 'eps').toUpperCase()); const el = sec && document.getElementById('sys-' + sec); if (el) { el.scrollIntoView(); return; } }""",
    """const [, sy, ...sp] = h.split('-'), sec = sp.join('-'); renderWorkspace((sy || 'eps').toUpperCase()); const el = sec && document.getElementById('sys-' + sec); if (el) { if (el.tagName === 'TR') { el.classList.add('prsel'); el.scrollIntoView({ block: 'center' }); } else el.scrollIntoView(); return; } }""")

# ---------------------------------------------------------------- interface pair page: relationship pattern
rep("""  <p style="margin:10px 0 0">Measured: ${LVL(p.lvl)} <span class="note">[PROPOSED rules] · asserted: ${p.wri.length ? esc(SE.wri[p.wri[0]].st) + ' (WRI snapshot)' : 'no WRI epic'}</span></p></section>""",
    """  <p style="margin:10px 0 0">Measured: ${LVL(p.lvl)} <span class="note">[PROPOSED rules] · asserted: ${p.wri.length ? esc(SE.wri[p.wri[0]].st) + ' (WRI snapshot)' : 'no WRI epic'}</span></p></section>
  <section class="panel"><h2>${esc(a)} ↔ ${esc(b)} in the Genesys pattern</h2>${pairOrient(p)}</section>""")

# ---------------------------------------------------------------- Trace page: function sets
rep("""  const sets = [['g31', 'FN.3.1 Manage Aircraft Electrical Power', ['FN.3.1.1', 'FN.3.1.2']], ['all', 'All snapshot functions', D.functions.map(f => f.fn)], ...D.functions.map(f => [f.fn, f.fn + ' only', [f.fn]])];
  st.tset = st.tset || 'g31'; const cur = sets.find(x => x[0] === st.tset) || sets[0], fns = cur[2].map(fn => D.functions.find(f => f.fn === fn));""",
    """  const cur = curSet('tset'), fns = cur[2].map(fn => D.functions.find(f => f.fn === fn)).filter(Boolean);""")
rep("""<h1>${esc(cur[1])}</h1><div class="sub" style="margin-top:12px">${sets.map(([k, l]) => `<button aria-pressed="${k === cur[0]}" data-k="${k}">${esc(l)}</button>`).join('')}</div>""",
    """<h1>${esc(cur[1])}</h1>${setPicker('tset', cur, 'tsetp')}""")
rep("""  document.querySelectorAll('.sub button[data-k]').forEach(b => b.onclick = () => { st.tset = b.dataset.k; renderTrace(); });""",
    """  $('#tsetp').onchange = e => { st.tset = e.target.value; renderTrace(); };""")
rep("""renderTrace(); fbar('The function filter does not apply to the Trace page'); }""", """renderTrace(); }""")

# ---------------------------------------------------------------- Topics: scope texts and associated-function sets
rep("""  const scope = { beh: `Behavior rows: all ${nc} functions, from their ACF behavior tables. ACRs, ACFD statements and mechanism rows: only the functions with a built trace (${dl}).`, reg: `Covers only the functions with a built trace (${dl}): their ACFD statements, ACRs and system requirements.`, ata: `Covers only the ATA references in the ACFDs of the functions with a built trace (${dl}).`, assoc: `Left: the functions with a built trace (${dl}). Right: every function their ACF rows and ACFD statements name.`, kw: `Searches the behavior rows of all ${nc} functions, and the ACFD statements, ACRs, mechanism rows, system functions and system requirements of ${dl}.` };""",
    """  const scope = { beh: `All ${nc} functions: ACF behavior rows, ACRs, ACFD statements and mechanism rows.`, reg: `All ${nc} functions: ACFD statements, ACRs and system requirements.`, ata: `ATA references in the ACFDs of all ${nc} functions.`, assoc: `Left: the functions in the chosen set. Right: every function their ACF rows and ACFD statements name.`, kw: `Searches the behavior rows, ACFD statements, ACRs, mechanism rows, system functions and system requirements of all ${nc} functions.` };""")
rep("""<p class="s m">Built for ${esc(D.functions.map(f => f.fn).join(', '))} only.</p>""", """""")
rep("""  const edges = assocEdges(), src = D.functions.map(f => f.fn);""", """  const cur = curSet('aset'), src = cur[2], edges = assocEdges().filter(e => src.includes(e.s));""")
rep("""  $('#tbody').innerHTML = `<section class="panel"><h2>Which functions each function leans on</h2>""", """  $('#tbody').innerHTML = `<section class="panel"><h2>Which functions each function leans on</h2>${setPicker('aset', cur, 'asetp')}""")
rep("""<p>Left: the snapshot functions. Right: the functions their ACF associated-function rows and ACFD statements name.</p>""", """<p>Left: the functions in the chosen set. Right: the functions their ACF associated-function rows and ACFD statements name.</p>""")

# ---------------------------------------------------------------- function page kick text
rep("""    <p class="kick">Aircraft function · ${f.pilot ? 'EPS pilot' : 'reference: mechanisms filled during REV-630'}</p>""",
    """    <p class="kick">${(g => g ? esc(g.num + ' ' + g.name) : 'Aircraft function')(CAT.groups.find(x => f.fn.startsWith(x.num + '.')))}${(sb => sb ? ' › ' + esc(sb.num + ' ' + sb.name) : '')(CAT.groups.flatMap(x => x.subs).find(x => f.fn.startsWith(x.num + '.')))}</p>""")

# ---------------------------------------------------------------- search meta
rep("""<meta name="claude:search" content="Systems engineering navigator and dashboard for the WindRunner aircraft program.""",
    """<meta name="claude:search" content="Systems engineering navigator and ARR 1 readiness dashboard for the WindRunner aircraft program.""")


rep("""${esc(r.name)}${r.detail ? ' <span class="tag">trace</span>' : ''}</td></tr>` + bs.map(b =>""", """${esc(r.name)}</td></tr>` + bs.map(b =>""")

rep("""${r.detail ? '<span class="tag" title="Trace, requirement and ACFD IDEF0 views built for this function">trace</span>' : ''}""", "")

rep("""Draft and Prelim. apply the [PROPOSED] data-check rules.</p>`; }""", """ARR 1 applies the [PROPOSED] data-check rules. FDAL (FD3) is TBD on every ACF in this snapshot, so Gaps only leaves it out.</p>`; }""")

# ---------------------------------------------------------------- module
assert s.rstrip().endswith('}\n</script>\n</body>\n</html>'.strip()) or True
i = s.rfind('\n}\n</script>')
assert i > 0
s = s[:i] + '\n' + M + s[i:]
open(out, 'w').write(s)
print('ok', len(s))
