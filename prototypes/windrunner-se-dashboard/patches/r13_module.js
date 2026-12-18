
/* ---------- rev13: system readiness by AMMP thread (one column per thread, pie, drill-down), all-systems view, lens notes ---------- */
const SMT_DRAFT = x => ['FD1', 'AR1', 'AR2', 'AR3', 'VV1'].concat(x.pri === 1 || x.pri === 2 ? ['FD4'] : []);
const smtThreads = () => JR ? JR.threads : [];
const smtTarget = () => { const v = JR && JR.versions[JR.target]; return v && v.date ? v.date : null; };
const smtDue = t => { const td = smtTarget(); return td ? t.states.find(s => { const d = (JR.versions[s.fix] || {}).date; return d && d <= td; }) || null : null; };
const smtNext = t => t.states.find(s => !/done|complete/i.test(s.status)) || null;
const smtStateLbl = s => s ? `${s.name.split('->')[0].trim()} · ${msCode(s.fix)}` : '';
const smtParts = r => { const p = (r.parts && r.parts.length ? r.parts : [r.sys]).slice(); if (p.includes('LAND')) p.push('LDS'); return p; };
if (!st.smMode) st.smMode = store.get('smMode', 'arr1');
function smtCell(r, t) {
  const parts = smtParts(r), due = smtDue(t), nx = smtNext(t);
  const gate = st.smMode === 'arr1' ? due : nx;
  let o;
  if (t.key === 'SEI-2293') {
    const fns = Object.keys(CAT.fns).filter(n => fnSystems(CAT.fns[n]).some(s => parts.includes(s))).sort(numSort);
    const ok = fns.filter(n => SE.fdc[n] && SE.fdc[n].draft);
    o = { kind: 'rule', n: ok.length, d: fns.length, items: fns, what: 'aircraft functions allocating to it meet the [PROPOSED] ARR 1 Draft rule' };
  } else if (t.key === 'SEI-2923') {
    const S = SYSL(), P = SE.pairs.filter(p => S.includes(p.a) && S.includes(p.b) && (parts.includes(p.a) || parts.includes(p.b)));
    const ok = P.filter(p => p.lvl !== '-');
    o = { kind: 'rule', n: ok.length, d: P.length, items: P, what: 'system pairs meet the [PROPOSED] Maturity A data checks' };
  } else {
    const ms = SM ? SM.metrics.filter(m => m.thread === t.key) : [];
    const sh = ms.filter(m => m.num && m.den).map(m => { const d = smVal(r, m.den); return d ? smVal(r, m.num) / d : null; }).filter(v => v !== null);
    const avg = sh.length ? sh.reduce((a, b) => a + b, 0) / sh.length : null;
    o = { kind: 'metric', avg, ms, nm: sh.length, what: 'measures (counts and shares; the thread page sets no pass thresholds)' };
  }
  o.gate = gate; o.due = due; o.next = nx;
  if (!gate) o.status = 'notdue';
  else if (o.kind === 'metric') o.status = 'nocrit';
  else o.status = !o.d ? 'na' : o.n === o.d ? 'met' : 'open';
  return o;
}
const SMT_ST = { met: ['met', 'Met'], open: ['open', 'Not met'], nocrit: ['nocrit', 'No criteria to assess'], notdue: ['notdue', 'Nothing due'], na: ['na', 'Not applicable'] };
function smtSys(r) {
  const cells = smtThreads().map(t => [t, smtCell(r, t)]);
  const anyOpen = cells.some(([, c]) => c.status === 'open'), anyNo = cells.some(([, c]) => c.status === 'nocrit');
  const anyMet = cells.some(([, c]) => c.status === 'met');
  return { r, cells, status: anyOpen ? 'open' : anyNo ? 'nocrit' : anyMet ? 'met' : 'na' };
}
const SMT_SYS = { met: st => st.smMode === 'arr1' ? 'Ready for ARR 1' : 'Next states met', open: () => 'Not ready', nocrit: () => 'Met where criteria exist', na: () => 'Nothing in scope' };
function smtTd(r, t, c) {
  const S = SMT_ST[c.status], gl = c.gate ? smtStateLbl(c.gate) : '';
  let body;
  if (c.kind === 'rule') body = c.d ? `<span class="bar"><i style="width:${Math.round(100 * c.n / c.d)}%"></i></span> <span class="s">${c.n}/${c.d}</span>` : '<span class="m s">none</span>';
  else body = c.avg === null ? '<span class="m s">no data</span>' : `<span class="bar"><i style="width:${Math.round(100 * c.avg)}%"></i></span> <span class="s">avg ${Math.round(100 * c.avg)}%</span>`;
  const tip = `${r.sys} · ${t.name}: ${S[1]}${gl ? ' (' + gl + ')' : ''}. ${c.kind === 'rule' ? c.n + ' of ' + c.d + ' ' + c.what : 'Average share over ' + c.nm + ' ' + c.what}. Click for the checks.`;
  return `<td class="smc ${S[0]}" tabindex="0" role="button" data-smd="${esc(r.sys)}|${esc(t.key)}" title="${esc(tip)}"><span class="smi" aria-hidden="true"></span>${body}</td>`;
}
function smtHead(t) {
  const due = smtDue(t), nx = smtNext(t), sub = st.smMode === 'arr1' ? (due ? `due at ARR 1: ${esc(smtStateLbl(due))}` : `not due · next ${esc(smtStateLbl(nx))}`) : `next ${esc(smtStateLbl(nx))}`;
  return `<th class="c smh"><a href="${esc(CONF(t.page))}" target="_blank" rel="noopener">${esc(t.name.replace(/^(\d+) - /, '$1 '))}</a><br><span class="m s">${sub}</span></th>`;
}
function smtTable(rows, lens) {
  const T = smtThreads();
  return `<div class="smwrap" style="overflow-x:auto"><table class="smt smt2"><thead><tr><th>System</th>${T.map(smtHead).join('')}<th class="c">${st.smMode === 'arr1' ? 'ARR 1' : 'Next states'}</th></tr></thead>
  <tbody>${rows.map(r => { const x = smtSys(r), s = r.parent ? `<span class="m">↳</span> ${esc(r.sys)}` : `<a href="#system-${esc(r.sys.toLowerCase())}">${esc(r.sys)}</a>${r.parts && r.parts.length > 1 ? ` <span class="m s" title="${esc('Lower-level systems counted in this row: ' + r.parts.slice(1).join(', '))}">+${r.parts.length - 1}</span>` : ''}`;
    return `<tr class="${r.parent ? 'smsub' : ''}${lens === r.sys ? ' lens' : ''}"><td>${s}</td>${x.cells.map(([t, c]) => smtTd(r, t, c)).join('')}<td class="c"><span class="smk ${x.status}">${esc(SMT_SYS[x.status](st))}</span></td></tr>`; }).join('')}</tbody></table></div>`;
}
function smtPie(all, lens) {
  const N = all.length, R0 = 118, cx = 130, cy = 130, a = i => -Math.PI / 2 + 2 * Math.PI * i / N, pt = (ang, rr) => [cx + rr * Math.cos(ang), cy + rr * Math.sin(ang)];
  const sl = all.map((x, i) => { const [x0, y0] = pt(a(i), R0), [x1, y1] = pt(a(i + 1), R0), [lx, ly] = pt((a(i) + a(i + 1)) / 2, R0 * 0.72);
    return `<g class="sps ${x.status}${lens === x.r.sys ? ' lens' : ''}" data-sps="${esc(x.r.sys)}" tabindex="0" role="button" aria-label="${esc(x.r.sys + ': ' + SMT_SYS[x.status](st))}"><path d="M${cx},${cy} L${x0.toFixed(1)},${y0.toFixed(1)} A${R0},${R0} 0 0 1 ${x1.toFixed(1)},${y1.toFixed(1)} Z"/><text x="${lx.toFixed(1)}" y="${(ly + 4).toFixed(1)}" text-anchor="middle">${esc(x.r.sys)}</text></g>`; }).join('');
  const cnt = k => all.filter(x => x.status === k).length;
  return `<svg class="smpie" viewBox="0 0 260 260" width="250" height="250" role="img" aria-label="Systems by readiness">${sl}<circle cx="${cx}" cy="${cy}" r="34" class="hole"/><text x="${cx}" y="${cy - 2}" text-anchor="middle" class="pn">${cnt('met')}/${N}</text><text x="${cx}" y="${cy + 14}" text-anchor="middle" class="pl">${st.smMode === 'arr1' ? 'ready' : 'met'}</text></svg>`;
}
function smtDetail(x) {
  if (!x) return `<p class="m s">Hover, focus or click a slice or a system in the key for its thread status.</p>`;
  return `<h4>${esc(SYSNM(x.r.sys) || x.r.sys)}: ${esc(SMT_SYS[x.status](st))}</h4><ul class="s">${x.cells.map(([t, c]) => `<li><span class="smk ${SMT_ST[c.status][0]}">${esc(SMT_ST[c.status][1])}</span> ${esc(t.name.replace(/^(\d+) - /, '$1 '))}${c.gate ? ' · ' + esc(smtStateLbl(c.gate)) : ''}${c.kind === 'rule' && c.d ? ` · ${c.n}/${c.d}` : c.kind === 'metric' && c.avg !== null ? ` · avg ${Math.round(100 * c.avg)}%` : ''}</li>`).join('')}</ul>`;
}
function smSection() {
  if (!SM || !JR) return '';
  const lens = st.navSys ? (SM.systems.some(r => r.sys === st.navSys) ? st.navSys : (SM.childOf.map[st.navSys] || '')) : '';
  const all = SM.systems.map(smtSys), rows = lens ? SM.systems.filter(r => r.sys === lens) : SM.systems;
  const due = smtThreads().filter(smtDue), td = smtTarget();
  const lensNote = st.navSys && !lens ? `<p class="note">${esc(st.navSys)} is not a top-level system in the Jama SOS ALLOCATIONS, so it has no row here.</p>` : st.navSys && lens !== st.navSys ? `<p class="note">${esc(st.navSys)} is counted in ${esc(lens)}.</p>` : '';
  const key = all.map(x => `<button type="button" class="spk ${x.status}${lens === x.r.sys ? ' lens' : ''}" data-sps="${esc(x.r.sys)}"><b class="lsw"></b>${esc(x.r.sys)}</button>`).join('');
  return `<section class="panel" id="dash-sysmat"><div class="wh"><h2>System readiness by AMMP thread${lens ? ' · ' + esc(lens) : ''}</h2><span class="s m">Jama ${esc(SM.snapshot.jama)} · Jira and Confluence ${esc(SM.snapshot.jira)}</span></div>
  <div class="sub smmode" role="group" aria-label="Readiness against"><button type="button" aria-pressed="${st.smMode === 'arr1'}" data-smm="arr1">Against ARR 1 (${esc(td || '')})</button><button type="button" aria-pressed="${st.smMode === 'next'}" data-smm="next">Against each thread's next state</button></div>
  <p class="s m" style="margin:6px 0 8px">${st.smMode === 'arr1' ? `Only ${due.map(t => esc(t.name)).join(', ') || 'no thread'} has a maturity state fixed at or before ARR 1; the other threads have nothing due, so a system is ready for ARR 1 when that thread is met.` : 'Each thread is judged against its next maturity state. Threads whose pages set no pass thresholds show their measures as context and cannot make a system ready or not.'} Rules marked [PROPOSED] are not yet agreed. Click a cell for the checks behind it.</p>
  <div class="smgrid"><div class="smpiebox">${smtPie(all, lens)}<div class="spkey" aria-label="Systems">${key}</div><div class="spd" id="spd" aria-live="polite">${smtDetail(lens ? all.find(x => x.r.sys === lens) : null)}</div></div>
  <div>${smtTable(rows, lens)}${lensNote}
  <div class="legend"><span><span class="smk met">Met</span></span><span><span class="smk open">Not met</span></span><span><span class="smk nocrit">No criteria to assess</span></span><span><span class="smk notdue">Nothing due</span> bar shows current evidence</span></div></div></div>
  <details class="more"><summary>How each column is measured, thread plan checks and data notes</summary><ul class="s">
  <li><b>02 Aircraft Level Definition</b>: aircraft functions allocated to the system (mechanism item or Genesys performer) that meet the [PROPOSED] ARR 1 Draft rule (FD1, AR1, AR2, AR3, VV1; FD4 for Priority 1 and 2).</li>
  <li><b>06 Aircraft Systems Interface Definition</b>: system-to-system pairs with the system that meet the [PROPOSED] Maturity A data checks.</li>
  <li><b>02 System Level Definition, 03 Aircraft Architecture &amp; Design, 03 Systems Architectures &amp; Design</b>: average share over the thread's measures (${SM.metrics.map(m => m.id).join(', ')}). The thread pages give no pass thresholds, so these columns are never Met or Not met.</li>
  <li>A row covers the top-level system and the lower-level systems placed under it; LAND includes functions whose mechanism names use LDS [UNVERIFIED that LDS and LAND are the same system].</li></ul>${smNotes()}</details></section>`;
}
function sysMatSys2(sys) {
  if (!SM || !JR) return '';
  const r = SM.systems.find(x => x.sys === sys);
  if (!r) { const p = SM.childOf.map[sys], u = SM.unplaced.find(x => x.sys === sys); return `<section class="panel" id="sys-mat"><h2>Readiness by AMMP thread</h2><p class="m">${esc(sys)} is ${p ? `counted in <a href="#system-${esc(p.toLowerCase())}">${esc(p)}</a>` : `not a top-level system in the Jama SOS ALLOCATIONS${u ? ` (${u.sysf} SYSF, ${u.sysr} SYSR carry its prefix)` : ''}; no row is computed`}.</p></section>`; }
  const subs = SM.sub.filter(x => x.parent === sys);
  return `<section class="panel" id="sys-mat"><div class="wh"><h2>Readiness by AMMP thread</h2><span class="s m"><a href="#system">all systems</a></span></div>
  <div class="sub smmode" role="group" aria-label="Readiness against"><button type="button" aria-pressed="${st.smMode === 'arr1'}" data-smm="arr1">Against ARR 1</button><button type="button" aria-pressed="${st.smMode === 'next'}" data-smm="next">Against each thread's next state</button></div>
  ${subs.length ? `<p class="s m" style="margin:6px 0">${esc(sys)} row = ${esc(sys)} plus the lower-level systems the SOS ALLOCATIONS places under it, broken out below.</p>` : ''}${smtTable([r, ...subs], sys)}</section>`;
}
function smDrill(sys, tk) {
  const r = SM.systems.find(x => x.sys === sys) || SM.sub.find(x => x.sys === sys), t = smtThreads().find(x => x.key === tk); if (!r || !t) return;
  const c = smtCell(r, t), S = SMT_ST[c.status];
  let body = '';
  if (tk === 'SEI-2293') body = `<table class="stack"><thead><tr><th>Function</th><th class="c">Draft rule</th><th>Failing checks</th></tr></thead><tbody>${c.items.map(n => { const x = SE.fdc[n], f = x ? SMT_DRAFT(x).filter(k => x.ck[k] === 'fail') : [];
    return `<tr><td><a href="#${fnSlug(n)}">${n}</a> <span class="s">${esc(short(CAT.fns[n].name, 46))}</span></td><td class="c">${x && x.draft ? CKV.pass : CKV.fail}</td><td>${f.map(ckLink).join(' ') || '<span class="m s">none</span>'}</td></tr>`; }).join('')}</tbody></table>`;
  else if (tk === 'SEI-2923') body = `<table class="stack"><thead><tr><th>Pair</th><th class="c">Level</th><th>First failing check</th></tr></thead><tbody>${c.items.slice().sort((p, q) => p.k.localeCompare(q.k)).map(p => { const g = prGap(p);
    return `<tr><td><a href="#if-${esc(p.a.toLowerCase())}-${esc(p.b.toLowerCase())}">${esc(p.a)} – ${esc(p.b)}</a></td><td class="c">${LVL(p.lvl)}</td><td>${g === 'met' ? '<span class="m s">none</span>' : g === 'other' ? '<span class="m s">other check</span>' : ckLink(g)}</td></tr>`; }).join('')}</tbody></table>`;
  else body = `<table class="stack"><thead><tr><th>Measure</th><th class="c">Value</th><th>Definition</th></tr></thead><tbody>${c.ms.map(m => { const n = m.num ? smVal(r, m.num) : null, d = m.den ? smVal(r, m.den) : null;
    const dup = m.id === 'SLD-M1' && r.nums && r.nums.dup.length ? `<br><span class="amb s" title="${esc('SYSF numbers used on more than one SYSF item: ' + r.nums.dup.join(', '))}">${r.nums.dup.length} dup. no.</span>` : '';
    return `<tr><td>${ckLink(m.id)} ${esc(m.short || m.label)}</td><td class="c">${n === null ? '–' : d ? bar(n, d) : esc(String(n))}${dup}</td><td class="s">${esc(m.def)}</td></tr>`; }).join('')}</tbody></table>`;
  let dl = document.getElementById('smdlg');
  if (!dl) { dl = document.createElement('dialog'); dl.id = 'smdlg'; dl.setAttribute('aria-labelledby', 'smdlgh'); document.body.appendChild(dl);
    dl.addEventListener('click', e => { if (e.target === dl || e.target.closest('[data-close]') || e.target.closest('a[href^="#"]')) dl.close(); }); }
  dl.innerHTML = `<div class="dlgb"><div class="wh"><h2 id="smdlgh">${esc(sys)} · ${esc(t.name)}</h2><button type="button" class="chip" data-close aria-label="Close">Close</button></div>
  <p class="s"><span class="smk ${S[0]}">${esc(S[1])}</span> ${c.gate ? esc(smtStateLbl(c.gate)) + ' · ' : ''}${c.kind === 'rule' ? `${c.n} of ${c.d} ${esc(c.what)}` : `average share ${c.avg === null ? '–' : Math.round(100 * c.avg) + '%'} over ${c.nm} ${esc(c.what)}`}. ${link(JIRA(t.key), t.key)} · <a href="#checks">Checks page</a></p>
  <div class="dlgs">${body}</div></div>`;
  dl.showModal();
}
function wireSm(root) {
  if (!root) return;
  const all = () => SM.systems.map(smtSys), det = root.querySelector('#spd');
  let pin = null;
  const show = s => { if (!det) return; det.innerHTML = smtDetail(s ? all().find(x => x.r.sys === s) : null); root.querySelectorAll('[data-sps]').forEach(e => e.classList.toggle('hl', e.dataset.sps === s)); };
  root.addEventListener('mouseover', e => { const g = e.target.closest('[data-sps]'); if (g) show(g.dataset.sps); });
  root.addEventListener('mouseleave', () => show(pin));
  root.addEventListener('focusin', e => { const g = e.target.closest('[data-sps]'); if (g) show(g.dataset.sps); });
  root.addEventListener('click', e => {
    const m = e.target.closest('[data-smm]'); if (m) { st.smMode = m.dataset.smm; store.set('smMode', st.smMode); const y = scrollY; route(); scrollTo(0, y); return; }
    const d = e.target.closest('[data-smd]'); if (d) { const [s, k] = d.dataset.smd.split('|'); smDrill(s, k); return; }
    const g = e.target.closest('[data-sps]'); if (g) { if (g.tagName === 'BUTTON' && pin !== g.dataset.sps) { pin = g.dataset.sps; show(pin); return; } location.hash = 'system-' + g.dataset.sps.toLowerCase(); }
  });
  root.addEventListener('keydown', e => { if (e.key !== 'Enter' && e.key !== ' ') return; const d = e.target.closest('[data-smd]'), g = e.target.closest('g[data-sps]'); if (d) { e.preventDefault(); const [s, k] = d.dataset.smd.split('|'); smDrill(s, k); } else if (g) { e.preventDefault(); location.hash = 'system-' + g.dataset.sps.toLowerCase(); } });
}
function renderSystems() {
  const S = SYSL();
  $('#main').innerHTML = `${fnfBar()}<section class="panel zone"><p class="kick">System</p><h1>All systems</h1><p class="s" style="margin:6px 0 10px">Pick a system, or set the System lens on the left, for its workspace.</p>
  <div class="sub">${S.map(s => `<button aria-pressed="false" data-s="${s}">${esc(s)}</button>`).join('')}</div></section>${smSection()}`;
  document.querySelectorAll('#main .zone .sub button[data-s]').forEach(b => b.onclick = () => { setLens(b.dataset.s, false); location.hash = 'system-' + b.dataset.s.toLowerCase(); });
  wireSm(document.getElementById('dash-sysmat'));
}
function lensBar(kind, arg) {
  const L = st.navSys; if (!L) return;
  let msg = '';
  if (kind === 'fn') { const r = CAT.fns[arg]; if (!r) return; const sy = fnSystems(r), inL = sy.includes(L) || (L === 'LAND' && sy.includes('LDS'));
    msg = inL ? `Lens <b>${esc(L)}</b>: ${esc(arg)} allocates to ${esc(L)} (with ${esc(sy.filter(s => s !== L).join(', ') || 'no other system')}).` : `Lens <b>${esc(L)}</b>: ${esc(arg)} does not allocate to ${esc(L)}; it allocates to ${esc(sy.join(', ') || 'no system')}.`; }
  else if (kind === 'pair') { const [a, b] = arg; msg = a === L || b === L ? `Lens <b>${esc(L)}</b>: this pair includes ${esc(L)}.` : `Lens <b>${esc(L)}</b>: this pair does not include ${esc(L)}.`; }
  const ws = SYSL().includes(L) ? `<a href="#system-${esc(L.toLowerCase())}">Open the ${esc(L)} workspace</a>` : '';
  $('#main').insertAdjacentHTML('afterbegin', `<div class="fbar lensbar"><span>${msg}</span><span class="s">${ws}${ws ? ' · ' : ''}<button type="button" class="chip" data-lensclr>Clear lens</button></span></div>`);
  const c = $('#main').querySelector('[data-lensclr]'); if (c) c.onclick = () => setLens('', true);
}
function phLensOk(n) { const L = st.navSys; if (!L) return true; const sy = fnSystems(CAT.fns[n]); return sy.includes(L) || (L === 'LAND' && sy.includes('LDS')); }
function pairRelNote(a, b) { const R = rel(), p = SE.pairs.find(x => (x.a === a && x.b === b) || (x.a === b && x.b === a)); return R && p ? (R.p.has(p.k) ? 'This pair is one of them' : 'This pair is not one of them') : ''; }
