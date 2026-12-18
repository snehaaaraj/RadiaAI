
/* ---------- rev8: system maturity (SoS top-level rows, lens, bars), check register on the Checks page, check-ID links ---------- */
let SM = null;
const smVal = (r, path) => path ? path.split('.').reduce((o, k) => o == null ? o : o[k], r) : null;
function smCell(r, m) {
  if (!m.num) return `<td class="c m" title="${esc(m.def)}">–</td>`;
  const n = smVal(r, m.num), d = m.den ? smVal(r, m.den) : null;
  if (!m.den) {
    const dup = m.id === 'SLD-M1' && r.nums && r.nums.dup.length ? `<br><span class="amb s" title="${esc('SYSF numbers used on more than one SYSF item: ' + r.nums.dup.join(', '))}">${r.nums.dup.length} dup. no.</span>` : '';
    return `<td class="c${n ? '' : ' m'}">${n}${dup}</td>`;
  }
  if (!d) return `<td class="m s" title="no denominator">–</td>`;
  const w = Math.round(100 * n / d);
  return `<td class="smb" title="${esc(m.id + ': ' + n + ' of ' + d)}"><span class="bar"><i style="width:${w}%"></i></span><br><span class="s">${n}/${d}</span></td>`;
}
function smTable(rows, opts) {
  const th = k => (JR && JR.threads.find(t => t.key === k)) || { name: k, states: [], page: '' };
  const next = t => { const s = t.states.find(x => !/done|complete/i.test(x.status)); return s ? `${esc(s.name.split('->')[0].trim())} · ${esc(msCode(s.fix))}` : ''; };
  const groups = ['SEI-2242', 'SEI-2886', 'SEI-2900'].map(k => [k, SM.metrics.filter(m => m.thread === k)]);
  const name = r => r.parent ? `<span class="m">↳</span> ${esc(r.sys)}` : `<a href="#system-${esc(r.sys.toLowerCase())}">${esc(r.sys)}</a>${r.parts && r.parts.length > 1 ? ` <span class="m s" title="${esc('Lower-level systems counted in this row: ' + r.parts.slice(1).join(', '))}">+${r.parts.length - 1}</span>` : ''}`;
  return `<div class="smwrap" style="overflow-x:auto"><table class="smt"><thead><tr><th rowspan="2">System</th>${groups.map(([k, ms]) => { const t = th(k); return `<th colspan="${ms.length}" class="c smg"><a href="${esc(CONF(t.page))}" target="_blank" rel="noopener">${esc(t.name)}</a><br><span class="m s">${link(JIRA(k), k)} · next ${next(t)}</span></th>`; }).join('')}</tr>
  <tr>${groups.map(([, ms]) => ms.map(m => `<th class="c s" title="${esc(m.label + ' · ' + m.objective + ' · ' + m.state + ': ' + m.def)}">${esc(m.short || m.label)}<br>${ckLink(m.id)}</th>`).join('')).join('')}</tr></thead>
  <tbody>${rows.map(r => `<tr${r.parent ? ' class="smsub"' : opts && opts.lens === r.sys ? ' class="lens"' : ''}><td>${name(r)}</td>${groups.map(([, ms]) => ms.map(m => smCell(r, m)).join('')).join('')}</tr>`).join('')}</tbody></table></div>`;
}
function sysMatSection() {
  if (!SM) return '';
  const lens = st.navSys || '', top = SM.systems.map(r => r.sys), rows = lens ? SM.systems.filter(r => r.sys === lens) : SM.systems;
  const lensNote = lens && !rows.length ? `<p class="note">${esc(lens)} is not a top-level system in the Jama SOS ALLOCATIONS, so it has no row here.${(SM.unplaced.find(u => u.sys === lens) || {}).genesys ? ' It is a Genesys system.' : ''}</p>` : '';
  return `<section class="panel" id="dash-sysmat"><div class="wh"><h2>System maturity by thread${lens ? ' · ' + esc(lens) : ''}</h2><span class="s m">Jama ${esc(SM.snapshot.jama)} · Jira and Confluence ${esc(SM.snapshot.jira)} · <a href="sysmat.json" target="_blank" rel="noopener">sysmat.json</a></span></div>
  <p class="s m" style="margin:0 0 6px">One row per top-level system in the Jama SOS ALLOCATIONS (${top.length}); lower-level systems are counted in their parent and broken out on the System page. Bars show the share only: the thread pages set no pass thresholds. Check IDs open their definition on the Checks page.</p>
  ${rows.length ? smTable(rows, { lens }) : ''}${lensNote}
  <details class="more"><summary>Thread plan checks and data notes</summary>${smNotes()}</details></section>`;
}
function smNotes() {
  const th = k => (JR && JR.threads.find(t => t.key === k)) || { name: k, checks: [] };
  return `<ul class="s">${['SEI-2886', 'SEI-2242', 'SEI-2900'].flatMap(k => (th(k).checks || []).map(c => `<li><b>${esc(th(k).name)}</b>: ${esc(c)}</li>`)).join('')}
  <li>Top-level systems: ${esc(SM.sosTop.source)}. Lower-level systems placed under a parent: ${Object.entries(SM.childOf.map).map(([k, v]) => esc(k + ' → ' + v)).join(', ')} (${Object.values(SM.childOf.how).map(esc).join('; ')}).</li>
  <li>Not placed under any SOS ALLOCATIONS system, so not counted on the dashboard: ${SM.unplaced.map(u => `${esc(u.sys)} (${u.sysf} SYSF, ${u.sysr} SYSR${u.genesys ? '; Genesys system' : '; Jama SYSF prefix'})`).join(', ')}.</li>
  <li>${SM.noPrefix} SYSF items carry no system prefix (legacy CSF-/TF- items) and are not counted against any system.</li>
  <li>SySFD items: ${Object.entries(SM.sdAssign).map(([k, v]) => v + ' ' + esc(k)).join(', ')}. Design folders copied under another functional group, not counted: ${esc(SM.sdCopied.join('; '))}.</li>
  <li>System Physical Architecture (03 Systems Architectures & Design) has no source in the snapshot and is not measured. High Priority systems (Supply Chain Groups 1 and 2) are not identified in the snapshot, so DRAFT scope cannot be filtered.</li></ul>`;
}
function sysMatSys(sys) {
  if (!SM) return '';
  const r = SM.systems.find(x => x.sys === sys);
  if (!r) { const u = SM.unplaced.find(x => x.sys === sys); return `<section class="panel" id="sys-mat"><h2>Maturity by thread</h2><p class="m">${esc(sys)} is not a top-level system in the Jama SOS ALLOCATIONS${u ? ` (${u.sysf} SYSF, ${u.sysr} SYSR carry its prefix)` : ''}; no row is computed.</p></section>`; }
  const subs = SM.sub.filter(x => x.parent === sys);
  return `<section class="panel" id="sys-mat"><div class="wh"><h2>Maturity by thread</h2><span class="s m"><a href="#dash">all systems on the Dashboard</a> · <a href="sysmat.json" target="_blank" rel="noopener">sysmat.json</a></span></div>
  ${subs.length ? `<p class="s m" style="margin:0 0 6px">${esc(sys)} row = ${esc(sys)} plus the lower-level systems the SOS ALLOCATIONS places under it, broken out below.</p>` : ''}${smTable([r, ...subs], { lens: sys })}</section>`;
}

/* ---------- check register ---------- */
const CKFAM = [
  ['FD', 'Aircraft function definition', 'Function', '02 - Aircraft Level Definition (SEI-2293), row "Aircraft Function Definition"', 'ARR 1 data checks [PROPOSED]'],
  ['FX', 'Aircraft function design', 'Function', 'ACFD and IDEF0 existence; 03 - Aircraft Architecture & Design supplies the content', 'ARR 1 data checks [PROPOSED]'],
  ['AR', 'Aircraft requirements definition', 'Function', '02 - Aircraft Level Definition, row "Aircraft Requirements Definition"', 'ARR 1 data checks [PROPOSED]'],
  ['VV', 'Validation & verification', 'Function', '02 - Aircraft Level Definition, row "Validation & Verification"', 'ARR 1 data checks [PROPOSED]'],
  ['SF', 'System flowdown', 'Function', 'ACFD → SYSF → SYSR; beyond the 02 thread criteria', 'Fix order tier 4'],
  ['X', 'Interface pair', 'System pair', '06 - Aircraft Systems Interface Definition (SEI-2923); Critical Analysis of the AMMP 06 thread', 'Maturity A / B [PROPOSED]'],
  ['AAD-M', 'System metric', 'System', '03 - Aircraft Architecture & Design (SEI-2242)', 'Count or share; no threshold'],
  ['SLD-M', 'System metric', 'System', '02 - System Level Definition (SEI-2886)', 'Count or share; no threshold'],
  ['SAD-M', 'System metric', 'System', '03 - Systems Architectures & Design (SEI-2900)', 'Count or share; no threshold'],
  ['RULE-', 'Control Model rule', 'Structures interface', 'Structures Control Model workbook, Model Rules sheet (not defined by this page)', 'Shown on the IF-001 drill-down'],
];
function ckReg() {
  const R = [];
  Object.entries(FCK).forEach(([id, v]) => R.push({ id, name: v[0], obj: v[1], src: v[2] }));
  R.push({ id: 'SF1', name: CKN('SF1'), obj: 'System flowdown', src: 'Jama ACFD → SYSF relationships' }, { id: 'SF2', name: CKN('SF2'), obj: 'System flowdown', src: 'Jama SYSF → SYSR relationships' });
  Object.entries(CK).forEach(([id, v]) => R.push({ id, name: v[0], obj: 'Interface pair · ' + v[2], src: v[1] }));
  if (SM) SM.metrics.forEach(m => R.push({ id: m.id, name: m.label + ': ' + m.def, obj: m.objective + ' · ' + m.state, src: 'Jama snapshot ' + SM.snapshot.jama }));
  if (typeof WTB !== 'undefined' && WTB && WTB.cm) WTB.cm.rules.forEach(r => R.push({ id: r[0], name: r[1], obj: 'Structures Control Model', src: 'Control Model workbook (external)', ext: true }));
  return R;
}
const famOf = id => (CKFAM.find(f => id.startsWith(f[0]) && (f[0].length > 1 || /^[A-Z]\d/.test(id))) || CKFAM.find(f => id.startsWith(f[0])) || [''])[0];
const CKIDS = () => ckRegIds || (ckRegIds = new Set(ckReg().map(r => r.id)));
let ckRegIds = null;
const ckLink = id => `<a class="ckid" href="#checks-def-${esc(id)}" title="Open ${esc(id)} in the check register">${esc(id)}</a>`;
function ckRegister(openId) {
  const R = ckReg();
  return `<section class="panel" id="ckreg"><details${openId ? ' open' : ''}><summary><b>Check and metric register</b> <span class="m s">(${R.length} IDs: what each one tests, its thread row and its data source)</span></summary>
  <p class="s" style="margin:8px 0">How the IDs read: the letters name the thread row a check comes from, the number orders checks within that row. Function checks (FD, FX, AR, VV, SF) are evaluated per aircraft function; X checks per system pair; the -M metrics per system and are counts, not pass/fail. RULE- IDs belong to the Structures Control Model workbook and are repeated here only for reference.</p>
  <div class="smwrap" style="overflow-x:auto"><table class="stack ckr"><thead><tr><th>Prefix</th><th>Family</th><th>Evaluated per</th><th>Source thread or document</th><th>Used for</th></tr></thead><tbody>${CKFAM.map(f => `<tr><td class="num">${esc(f[0])}</td><td>${esc(f[1])}</td><td class="s">${esc(f[2])}</td><td class="s">${esc(f[3])}</td><td class="s">${esc(f[4])}</td></tr>`).join('')}</tbody></table></div>
  <div class="smwrap" style="overflow-x:auto;margin-top:10px"><table class="stack ckr"><thead><tr><th>ID</th><th>Definition</th><th>Thread row · gate</th><th>Data source</th></tr></thead><tbody>${R.map(r => `<tr id="ckdef-${esc(r.id)}"${r.id === openId ? ' class="prsel"' : ''}><td class="num">${esc(r.id)}</td><td class="s">${esc(r.name)}</td><td class="s">${esc(r.obj)}</td><td class="s">${esc(r.src)}${r.ext ? ' <span class="m">[external]</span>' : ''}</td></tr>`).join('')}</tbody></table></div></details></section>`;
}
/* turn bare check IDs in page text into register links (skips links, buttons, form controls, SVG and the register itself) */
let ckLinkRun = false;
function linkCheckIds(root) {
  if (!root || ckLinkRun) return; ckLinkRun = true;
  try {
    const ids = [...CKIDS()].sort((a, b) => b.length - a.length).map(x => x.replace(/[-]/g, '\\-'));
    const rx = new RegExp('\\b(' + ids.join('|') + ')\\b(?![-\\w])', 'g');
    const rxt = new RegExp(rx.source);
    const skip = n => { for (let e = n.parentElement; e && e !== root.parentElement; e = e.parentElement) { if (/^(A|BUTTON|OPTION|SELECT|TEXTAREA|INPUT|SCRIPT|STYLE|SUMMARY|LABEL|TITLE)$/.test(e.tagName) || e.namespaceURI === 'http://www.w3.org/2000/svg' || e.id === 'ckreg' || e.classList.contains('nockl')) return true; } return false; };
    const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: n => rxt.test(n.nodeValue) && !skip(n) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT });
    const hits = []; let n; while ((n = tw.nextNode())) hits.push(n);
    hits.forEach(t => { rx.lastIndex = 0; const html = esc(t.nodeValue).replace(rx, id => ckLink(id)); const sp = document.createElement('span'); sp.innerHTML = html; t.replaceWith(...sp.childNodes); });
  } finally { ckLinkRun = false; }
}
let ckObs = null;
function watchCheckIds() {
  const m = $('#main'); if (!m || ckObs) return;
  let q = false; ckObs = new MutationObserver(() => { if (q || ckLinkRun) return; q = true; requestAnimationFrame(() => { q = false; linkCheckIds(m); }); });
  ckObs.observe(m, { childList: true, subtree: true }); linkCheckIds(m);
}
