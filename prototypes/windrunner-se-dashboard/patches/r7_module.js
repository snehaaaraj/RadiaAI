
/* ---------- rev7: system maturity by thread (02 System Level Definition, 03 Aircraft Architecture & Design, 03 Systems Architectures & Design) ---------- */
let SM = null;
const smVal = (r, path) => path ? path.split('.').reduce((o, k) => o == null ? o : o[k], r) : null;
function smCell(r, m) {
  if (!m.num) return `<td class="c m" title="${esc(m.def)}">–</td>`;
  const n = smVal(r, m.num), d = m.den ? smVal(r, m.den) : null;
  if (!m.den) return `<td class="num${n ? '' : ' m'}">${n}</td>`;
  if (!d) return `<td class="c m" title="no denominator">–</td>`;
  const p = n / d, bg = `color-mix(in srgb, var(--co2) ${Math.round(p * 38)}%, transparent)`;
  return `<td class="num" style="background:${bg}" title="${esc(m.id + ': ' + n + ' of ' + d)}">${Math.round(p * 100)}%<br><span class="m s">${n}/${d}</span></td>`;
}
function sysMatSection() {
  if (!SM) return '';
  const th = k => (JR && JR.threads.find(t => t.key === k)) || { name: k, states: [], page: '' };
  const next = t => { const s = t.states.find(x => !/done|complete/i.test(x.status)); return s ? `${esc(s.name.split('->')[0].trim())} · ${esc(msCode(s.fix))}` : ''; };
  const groups = ['SEI-2242', 'SEI-2886', 'SEI-2900'].map(k => [k, SM.metrics.filter(m => m.thread === k)]);
  const rows = SM.systems.filter(r => !r.mapsTo).flatMap(r => [r, ...SM.systems.filter(x => x.mapsTo === r.sys)]);
  const sysName = r => (SE.systems.find(s => s[0] === r.sys) || [])[2] || r.sys;
  return `<section class="panel" id="dash-sysmat"><div class="wh"><h2>System maturity by thread</h2><span class="s m">Jama ${esc(SM.snapshot.jama)} · Jira and Confluence ${esc(SM.snapshot.jira)} · ${link('sysmat.json', 'sysmat.json')}</span></div>
  <p class="s m" style="margin:0 0 6px">Evidence counts per system against the DRAFT and PRELIMINARY criteria of three threads. Shading shows the share only: the thread pages set no pass thresholds, so nothing here is pass or fail. Hover a column for its definition.</p>
  <div class="smwrap" style="overflow-x:auto"><table class="smt"><thead><tr><th rowspan="2">System</th>${groups.map(([k, ms]) => { const t = th(k); return `<th colspan="${ms.length}" class="c smg"><a href="${esc(CONF(t.page))}" target="_blank" rel="noopener">${esc(t.name)}</a><br><span class="m s">${link(JIRA(k), k)} · next ${next(t)}</span></th>`; }).join('')}</tr>
  <tr>${groups.map(([, ms]) => ms.map(m => `<th class="c s" title="${esc(m.id + ' ' + m.label + ' · ' + m.objective + ' · ' + m.state + ': ' + m.def)}">${esc(m.short || m.label)}<br><span class="m">${esc(m.id)}</span></th>`).join('')).join('')}</tr></thead>
  <tbody>${rows.map(r => `<tr${r.mapsTo ? ' class="smsub"' : ''}><td>${r.mapsTo ? '↳ ' : ''}<a href="#system-${esc(r.sys.toLowerCase())}" title="${esc(sysName(r))}">${esc(r.sys)}</a>${r.genesys ? '' : ` <span class="m s" title="Jama SYSF prefix; not one of the ${SE.systems.length} Genesys systems${r.mapsTo ? '; picklist places it under ' + r.mapsTo : ''}">${r.mapsTo ? 'in ' + esc(r.mapsTo) : 'Jama only'}</span>`}${r.nums && r.nums.dup.length ? ` <span class="amb s" title="${esc('SYSF numbers used twice: ' + r.nums.dup.join(', '))}">dup ${r.nums.dup.length}</span>` : ''}</td>${groups.map(([, ms]) => ms.map(m => smCell(r, m)).join('')).join('')}</tr>`).join('')}</tbody></table></div>
  <details class="more"><summary>Thread plan checks and data notes</summary>
  <ul class="s">${['SEI-2886', 'SEI-2242', 'SEI-2900'].flatMap(k => (th(k).checks || []).map(c => `<li><b>${esc(th(k).name)}</b>: ${esc(c)}</li>`)).join('')}
  <li>${SM.noPrefix} SYSF items carry no system prefix (legacy CSF-/TF- items) and are not counted against any system.</li>
  <li>Jama SYSF prefixes that are not Genesys systems: ${esc(SM.prefixMap.unmapped.join(', '))}. BAMS and ECS are shown under AMS from the Jama Subsystem Allocation picklist; the others are not mapped [ASSUMPTION withheld].</li>
  <li>SySFD items: ${Object.entries(SM.sdAssign).map(([k, v]) => v + ' ' + esc(k)).join(', ')}. Design folders copied under another functional group, not counted: ${esc(SM.sdCopied.join('; '))}.</li>
  <li>System Physical Architecture (03 Systems Architectures & Design) has no source in the snapshot and is not measured. High Priority systems (Supply Chain Groups 1 and 2) are not identified in the snapshot, so DRAFT scope cannot be filtered.</li></ul></details></section>`;
}
