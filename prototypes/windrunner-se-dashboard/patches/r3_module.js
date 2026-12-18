
/* ================= deployment 2 rev3: AMMP wire chart, top-down fix order, Topics follow the left panel ================= */
/* maturity colours: header cells of the Maturity State table on the AMMP thread pages (02 - Aircraft Level Definition, Confluence 448823376 v97) */
const LVLC = { DRAFT: '#ffbdad', PRELIMINARY: '#fffae6', ADVANCE: '#abf5d1', 'RADIA FINAL': '#b3f5ff', 'REGULATORY FINAL': '#4c9aff' };
const LVLN = { DRAFT: 'Draft', PRELIMINARY: 'Preliminary', ADVANCE: 'Advance', 'RADIA FINAL': 'Radia Final', 'REGULATORY FINAL': 'Regulatory Final' };
const lvlOf = nm => (/(REGULATORY FINAL|RADIA FINAL|ADVANCE|PRELIMINARY|DRAFT)/.exec(String(nm).toUpperCase()) || [])[1] || 'DRAFT';
const stCode = nm => String(nm).split('.')[0].trim();
const msCode = v => (/^\[AMMP-([A-Z]\d?)\]/.exec(v || '') || [])[1] || '?';
function ammpWire() {
  if (!JR) return '';
  const tgt = JR.target, td = (JR.versions[tgt] || {}).date, dd = daysTo(td);
  const leg = Object.keys(LVLC).map(k => `<span><b class="lsw" style="background:${LVLC[k]}"></b>${LVLN[k]}</span>`).join('');
  return `<section class="panel" id="dash-ammp"><div class="wh"><h2>AMMP threads against ARR 1</h2><span class="s m">${esc(tgt)} · ${esc(td || '')}${dd !== null ? ' · ' + dd + ' days' : ''} · Jira ${esc(JR.pulledAt || JR.pulled)}</span></div>
  <div class="wire" id="wire"></div><p class="wireinfo" id="wireinfo" aria-live="polite"></p>
  <div class="legend">${leg}<span><b class="lsw tg"></b>due at ARR 1</span><span class="m">Colours: AMMP Maturity State table. Hover or focus a state for detail; click opens it in Jira.</span></div></section>`;
}
function drawWire() {
  const host = $('#wire'); if (!host || !JR) return;
  const tgt = JR.target;
  const W = Math.max(host.clientWidth, 640), LW = Math.min(250, W * 0.27), UZ = 150, RH = 46, top = 34, H = top + JR.threads.length * RH + 22;
  const t0 = new Date(new Date().getFullYear(), new Date().getMonth(), 1).getTime(), dated = Object.values(JR.versions).map(v => v.date).filter(Boolean).sort();
  const t1 = new Date(dated[dated.length - 1] + 'T00:00:00').getTime() + 60 * 864e5, x0 = LW + 24, x1 = W - UZ - 20;
  const X = d => x0 + (new Date(d + 'T00:00:00').getTime() - t0) / (t1 - t0) * (x1 - x0);
  const undated = [...new Set(JR.threads.flatMap(t => t.states.map(s => s.fix)).filter(f => !(JR.versions[f] || {}).date))].sort();
  const XU = f => W - UZ + 12 + (undated.indexOf(f) + 0.5) * ((UZ - 24) / Math.max(1, undated.length));
  const ms = Object.entries(JR.versions).filter(([, v]) => v.date).sort((a, b) => a[1].date < b[1].date ? -1 : 1);
  const yrs = []; for (let y = new Date(t0).getFullYear() + 1; new Date(y + '-01-01').getTime() < t1; y++) yrs.push(y);
  let svg = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="AMMP maturity states on a milestone timeline">`;
  svg += yrs.map(y => { const x = X(y + '-01-01'); return `<line class="wy" x1="${x}" x2="${x}" y1="${top - 6}" y2="${H - 16}"/><text class="wyl" x="${x + 3}" y="${H - 4}">${y}</text>`; }).join('');
  svg += ms.map(([nm, v]) => { const x = X(v.date), on = nm === tgt; return `<g class="wm${on ? ' on' : ''}"><line x1="${x}" x2="${x}" y1="${top - 10}" y2="${H - 16}"/><text x="${x}" y="${top - 14}" text-anchor="middle"><title>${esc(nm + ' · ' + v.date)}</title>${esc(msCode(nm))}</text></g>`; }).join('');
  svg += `<text class="wyl" x="${W - UZ + 12}" y="${H - 4}">no release date</text><line class="wy" x1="${W - UZ}" x2="${W - UZ}" y1="${top - 6}" y2="${H - 16}"/>`;
  const today = x0; svg += `<line class="wt" x1="${today}" x2="${today}" y1="${top - 6}" y2="${H - 16}"/><text class="wyl" x="${today - 3}" y="${H - 4}" text-anchor="end">today</text>`;
  JR.threads.forEach((t, i) => {
    const y = top + i * RH + RH / 2;
    svg += `<a href="${esc(CONF(t.page))}" target="_blank" rel="noopener"><text class="wl" x="8" y="${y - 3}">${esc(short(t.name, Math.floor(LW / 7.4)))}</text></a><a href="${esc(JIRA(t.key))}" target="_blank" rel="noopener"><text class="wk" x="8" y="${y + 13}">${esc(t.key)} · ${esc(t.status)}</text></a>`;
    svg += `<line class="ww" x1="${x0 - 10}" x2="${W - 10}" y1="${y}" y2="${y}"/>`;
    t.states.forEach((s, j) => {
      const v = JR.versions[s.fix] || {}, x = v.date ? X(v.date) : XU(s.fix), lv = lvlOf(s.name), w = 40, h = 22, on = s.fix === tgt;
      const pts = `${x - w / 2},${y - h / 2} ${x + w / 2 - 7},${y - h / 2} ${x + w / 2},${y} ${x + w / 2 - 7},${y + h / 2} ${x - w / 2},${y + h / 2} ${x - w / 2 + 7},${y}`;
      const info = `${t.key.replace('SEI-', '')}|${j}`;
      svg += `<a class="wsm${on ? ' tg' : ''}" href="${esc(JIRA(s.key))}" target="_blank" rel="noopener" data-w="${info}" aria-label="${esc(s.key + ' ' + s.name + ', ' + s.status + ', ' + s.fix)}"><polygon points="${pts}" style="fill:${LVLC[lv]}"/><text x="${x + 1}" y="${y + 4}" text-anchor="middle">${esc(stCode(s.name))}</text>${s.subs.length ? `<circle cx="${x + w / 2 - 4}" cy="${y - h / 2}" r="7" class="wsub"/><text class="wsubn" x="${x + w / 2 - 4}" y="${y - h / 2 + 3.5}" text-anchor="middle">${s.subs.length}</text>` : ''}</a>`;
    });
  });
  host.innerHTML = svg + '</svg>';
  const info = $('#wireinfo'), find = d => { const [tk, j] = d.split('|'), t = JR.threads.find(x => x.key === 'SEI-' + tk); return [t, t.states[+j]]; };
  const show = (t, s) => { const v = JR.versions[s.fix] || {}; info.innerHTML = `<b>${esc(t.name.split(' - ')[0])}</b> · ${link(JIRA(s.key), s.key)} <b>${esc(s.name.split(' ->')[0].split('->')[0])}</b> · <span class="stp ${stCls(s.status)}">${esc(s.status)}</span> · ${esc(s.fix)}${v.date ? ' · ' + esc(v.date) : ' · no release date'}${s.subs.length ? ' · ' + srcN(s.subs.length, s.subs.map(x => x.key), 'Sub-tasks of ' + s.key, 'jira') + ' sub-task' + (s.subs.length > 1 ? 's' : '') + ', ' + s.subs.filter(x => !/not started/i.test(x.status)).length + ' started' : ' · no sub-tasks'}`; };
  const def = () => { const parts = JR.threads.map(t => { const s = t.states.find(x => x.fix === tgt); return s ? `<b>${esc(t.name.split(' - ')[0])}</b>: ${link(JIRA(s.key), s.key)} ${esc(s.name.split(' ->')[0])} due at ARR 1, ${esc(s.status)}` : `<b>${esc(t.name.split(' - ')[0])}</b>: no state due at ARR 1`; }); info.innerHTML = parts.join(' · '); };
  host.querySelectorAll('[data-w]').forEach(a => { const go = () => show(...find(a.dataset.w)); a.addEventListener('mouseenter', go); a.addEventListener('focus', go); });
  host.addEventListener('mouseleave', def); def();
}

/* ---------- top-down fix order ---------- */
const DFN = () => (DFN.m = DFN.m || Object.fromEntries(D.functions.map(f => [f.fn, f])));
const sfLack = n => { const f = DFN()[n]; return f ? f.sysfLinks.filter(k => !((D.sysf[k] || {}).sysr || []).length) : []; };
const ckOf = (n, c) => { if (c === 'SF1') { const f = DFN()[n]; return f && f.sysfLinks.length ? 'pass' : 'fail'; }
  if (c === 'SF2') { const f = DFN()[n]; return !f || !f.sysfLinks.length ? 'na' : sfLack(n).length ? 'fail' : 'pass'; }
  return SE.fdc[n].ck[c]; };
const fixKeys2 = (c, ns) => c === 'SF1' ? acfdKeys(ns) : c === 'SF2' ? ns.flatMap(sfLack) : fixKeys(c, ns);
const CKN = c => c === 'SF1' ? 'ACFD links to at least one SYSF' : c === 'SF2' ? 'every linked SYSF has a SYSR' : (FCK[c] || [c])[0];
const TIERS = () => [
  ['ACF definition', 'behaviors, priority, ACFD and IDEF0 items', ['FD1', 'FD2', 'FX1', 'FX2']],
  ['Aircraft requirements', 'ACR per behavior, rationale, V&V method' + (st.ar3 ? ', stakeholder trace' : ''), ['AR1', 'AR2', 'VV1'].concat(st.ar3 ? ['AR3'] : [])],
  ['Allocation to systems', 'mechanism items and rows, allocation diagram, SOS allocation, Genesys performer', ['FD4', 'FD6', 'FD5', 'AR4', 'FD7']],
  ['System flowdown', 'ACFD → SYSF links, SYSRs under each SYSF (beyond AMMP 02)', ['SF1', 'SF2']]];
const scopeFns = () => { const R = rel(); return Object.keys(CAT.fns).filter(n => (!st.navSys || fnSystems(CAT.fns[n]).includes(st.navSys)) && (!R || R.fns.has(n))).sort(numSort); };
const priRank = n => ({ 1: 1, 2: 2, 3: 3 })[SE.fdc[n].pri] || 4;
function fixOrder() {
  if (st.ar3 === undefined) st.ar3 = store.get('ar3', '0') === '1';
  const T = TIERS(), L = scopeFns().filter(n => SE.fdc[n]);
  const fails = n => T.map(t => t[2].filter(c => ckOf(n, c) === 'fail'));
  const topT = n => { const f = fails(n); const i = f.findIndex(x => x.length); return i < 0 ? T.length : i; };
  const rows = L.map(n => ({ n, f: fails(n), t: topT(n) }));
  const R = rel(), scope = st.navSys || R ? `${L.length} functions in scope (${[st.navSys && 'lens ' + st.navSys, R && 'filter ' + R.f].filter(Boolean).join(', ')})` : `all ${L.length} functions`;
  const cards = T.map((t, i) => { const now = rows.filter(r => r.t === i), held = rows.filter(r => r.t < i && r.f[i].length);
    const keys = now.flatMap(r => r.f[i].flatMap(c => fixKeys2(c, [r.n])));
    const pr = [1, 2, 3, 4].map(p => { const c = now.filter(r => priRank(r.n) === p).length; return c ? (p < 4 ? 'P' + p : 'none') + ' ' + c : ''; }).filter(Boolean).join(' · ');
    return `<div class="tcard${now.length ? '' : ' clear'}"><span class="tn">Tier ${i + 1}</span><b>${esc(t[0])}</b><span class="s m">${esc(t[1])}</span>
      <div class="tnow">${now.length ? srcN(now.length, keys, `Tier ${i + 1} fix now: the Jama items behind the failing checks`) : '0'} <span>fix now</span></div><div class="s">${pr || '&nbsp;'}</div>
      <div class="tck">${t[2].map(c => { const ns = now.filter(r => r.f[i].includes(c)).map(r => r.n); return `<span title="${esc(c + ': ' + CKN(c))}">${c} ${ns.length ? srcN(ns.length, fixKeys2(c, ns), c + ' (' + CKN(c) + ')') : '<span class="m">0</span>'}</span>`; }).join('')}</div>
      <div class="s m">${held.length ? held.length + ' more fail here but wait on an upper tier' : '&nbsp;'}</div></div>`; }).join('');
  const q = rows.filter(r => r.t < T.length).sort((a, b) => a.t - b.t || priRank(a.n) - priRank(b.n) || numSort(a.n, b.n));
  const qrow = r => `<tr><td><a href="#${fnSlug(r.n)}">${r.n}</a> <span class="s">${esc(short(CAT.fns[r.n].name, 46))}</span></td><td class="c">${SE.fdc[r.n].pri ? 'P' + SE.fdc[r.n].pri : '<span class="m">–</span>'}</td><td class="s">${r.t + 1} · ${esc(T[r.t][0])}</td>
    <td>${r.f[r.t].map(c => `<span class="qck">${srcN(c, fixKeys2(c, [r.n]), r.n + ' ' + c + ' (' + CKN(c) + ')')}</span>`).join(' ')}</td><td class="s m">${r.f.slice(r.t + 1).flat().join(' ') || '–'}</td></tr>`;
  const head = `<thead><tr><th>Function</th><th class="c">Priority</th><th>Fix now in tier</th><th>Failing there (opens the items in Jama)</th><th>Waiting below</th></tr></thead>`;
  return `<section class="panel" id="dash-fix"><div class="wh"><h2>Fix order: top down</h2><span class="s m">${esc(scope)} · ${q.length} with an open tier</span></div>
  <p class="s" style="margin:2px 0 10px">Work each function from its highest open tier. Lower tiers are written from the ones above, so their gaps wait until the tier above is clean.</p>
  <div class="tiers">${cards}</div>
  ${q.length ? `<div class="scroll"><table class="stack fixq">${head}<tbody>${q.slice(0, 12).map(qrow).join('')}</tbody></table></div>${q.length > 12 ? `<details class="more"><summary>Show the other ${q.length - 12} functions</summary><div class="scroll"><table class="stack fixq">${head}<tbody>${q.slice(12).map(qrow).join('')}</tbody></table></div></details>` : ''}` : '<p class="m">Every function in scope is clean through tier 4.</p>'}
  <details class="more"><summary>How the tiers are set</summary><p class="s">Order: priority 1 first, then 2, 3, untagged; then function number. FDAL (FD3) is left out: ARR 1's state a1. DRAFT (SEI-2567) excludes FDAL, SAL and HLCL assignments from ARD Rev. B. ACF status (FD8) is a review outcome, not a data hole, and stays in the criteria table. FD4 and FD6 apply to every function here, not only Priority 1 and 2. Tier 4 is not in the AMMP 02 Draft column; it shows where flowdown would carry a gap into system work.</p>
  <label class="chk"><input type="checkbox" id="ar3t"${st.ar3 ? ' checked' : ''}> Count AR3 in tier 2 (stakeholder trace read as a PLR upstream of each ACR, [ASSUMPTION])</label></details></section>`;
}
function wireFixOrder() { const c = $('#ar3t'); if (c) c.onchange = () => { st.ar3 = c.checked; store.set('ar3', c.checked ? '1' : '0'); const y = scrollY; route(); scrollTo(0, y); }; }

/* ---------- Topics follow the left panel ---------- */
const topicSet = () => { const R = rel(); if (!st.navSys && !R) return null; return new Set(scopeFns()); };
const inTopic = fn => { const S = topicSet(); return !S || S.has(fn); };
const SYSR_SYS = () => (SYSR_SYS.m = SYSR_SYS.m || (() => { const m = {}; Object.values(D.sysf).forEach(x => (x.sysr || []).forEach(k => { m[typeof k === 'string' ? k : k.key] = x.system; })); return m; })());
const sysOfKey = o => (D.sysf[o.key] || {}).system || SYSR_SYS()[o.key] || '';
const topicKeep = o => { const S = topicSet(); if (!S) return true; if (o.fn) return S.has(o.fn); return !!st.navSys && !rel() && sysOfKey(o) === st.navSys; };
const topicNote = () => { const S = topicSet(); if (!S) return ''; const R = rel(); return ` Filtered to ${[st.navSys && 'the ' + st.navSys + ' lens', R && R.f + ' and its related functions'].filter(Boolean).join(' and ')}: ${S.size} of ${Object.keys(CAT.fns).length} functions.`; };
