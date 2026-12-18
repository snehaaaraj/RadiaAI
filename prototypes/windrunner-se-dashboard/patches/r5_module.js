
/* ---------- rev5 (new deployment): IF-001 drill-down on demand, Structures Control Model prototype rows ---------- */
const drillOn = sys => { const W = wtbFor(sys); return !!W && location.hash.toLowerCase().startsWith('#system-' + sys.toLowerCase() + '-' + drillSlug(W)); };
function cmGraph(C) {
  const P = C.rels.filter(r => r.proto), ids = [...new Set(P.flatMap(r => [r.fr, r.to]))];
  const hub = 'IF-001', ORD = ['REQ-001', 'IF-006', 'WP-001', 'WP-002', 'GOV-001', 'EXE-004'], others = ids.filter(i => i !== hub).sort((a, b) => (ORD.indexOf(a) + 99) % 99 - (ORD.indexOf(b) + 99) % 99), cx = 330, cy = 150, R = 118;
  const pos = { [hub]: [cx, cy] };
  others.forEach((id, i) => { const a = -Math.PI / 2 + i * 2 * Math.PI / others.length; pos[id] = [cx + 250 * Math.cos(a), cy + R * Math.sin(a)]; });
  const col = t => /Interface/.test(t) ? 'var(--blue)' : /Work Package/.test(t) ? 'var(--co2)' : /Requirement/.test(t) ? 'var(--amb)' : /Governance/.test(t) ? 'var(--mut)' : 'var(--red)';
  const edge = r => { const [x1, y1] = pos[r.fr], [x2, y2] = pos[r.to], mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
    return `<g><title>${esc(r.id + ': ' + r.fr + ' ' + r.ty + ' ' + r.to + ' (' + r.st + ')')}</title><line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="var(--mut)" stroke-width="1.2"${r.st === 'Planned' ? ' stroke-dasharray="4 3"' : ''} marker-end="url(#cmArr)"/><text x="${mx}" y="${my - 3}" text-anchor="middle" font-size="10" fill="var(--ink)" style="paint-order:stroke;stroke:var(--bg);stroke-width:3px">${esc(r.ty)}</text></g>`; };
  const node = id => { const [x, y] = pos[id], o = C.objs[id] || {}, w = 150;
    return `<g><title>${esc(id + ' · ' + (o.t || '') + ' · ' + (o.nm || ''))}</title><rect x="${x - w / 2}" y="${y - 17}" width="${w}" height="34" rx="5" fill="var(--bg)" stroke="${col(o.t || '')}" stroke-width="${id === hub ? 2.5 : 1.5}"/><text x="${x}" y="${y - 3}" text-anchor="middle" font-size="10.5" font-weight="600" fill="var(--ink)">${esc(id)}</text><text x="${x}" y="${y + 10}" text-anchor="middle" font-size="10" fill="var(--ink)">${esc((o.nm || '').slice(0, 26))}</text></g>`; };
  return `<svg viewBox="0 0 660 300" style="width:100%;max-width:760px;height:auto;display:block" role="img" aria-label="Prototype relationships around IF-001"><defs><marker id="cmArr" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="var(--mut)"/></marker></defs>${P.map(edge).join('')}${ids.map(node).join('')}</svg>`;
}
function cmPanel(W) {
  const C = W.cm; if (!C) return '';
  const cfr = t => esc(t).replace(/§?(25\.\d{3})(\/(\d{3}))?/g, (m, a, b, c) => `<a href="${C.cfr[a] || 'https://www.ecfr.gov/current/title-14/section-' + a}" target="_blank" rel="noopener">§${a}</a>` + (c ? `/<a href="https://www.ecfr.gov/current/title-14/section-25.${c}" target="_blank" rel="noopener">${c}</a>` : ''));
  const ob = id => { const o = C.objs[id] || {}; return `<span class="m s">${esc(id)}</span> ${esc(o.nm || '')}`; };
  const relRow = r => `<tr data-proto="${r.proto}"${r.proto ? '' : ' class="cmx"'}><td class="num">${esc(r.id)}</td><td>${ob(r.fr)}</td><td>${esc(r.ty)}</td><td>${ob(r.to)}</td><td class="s">${esc(r.card)}</td><td class="s">${esc(r.st)}</td><td class="s">${esc(r.rev)}</td><td class="s">${r.proto ? 'Yes' : ''}</td><td class="s">${esc(r.com || '')}</td></tr>`;
  const sym = v => v === 'pass' ? '<span style="color:var(--co2)">✓</span>' : v === 'fail' ? '<span class="red">✕</span>' : v === 'check' ? '<span class="amb">!</span>' : '<span class="m">–</span>';
  const RS = C.rasci;
  return `<div class="cmp" id="cm-if001"><h3>Structures Control Model · prototype rows <span class="chip snapc">spreadsheet snapshot</span></h3>
  <p class="note" style="margin:0 0 8px">Read ${esc(C.src.asOf)} from ${esc(C.src.folder)}. Not authoritative source of truth: these relationships will be captured in ${esc(C.src.target)}. Rows shown are the ${C.nProto} rows with Prototype (column N) = Yes on the "Object Relationships WtF only" sheet; ${C.rels.length - C.nProto} more rows sit on that sheet.</p>
  <div style="display:grid;gap:12px">
  <div><p class="s" style="margin:0"><b>Ownership</b> (Framework, RASCI workbook)</p>
  <table class="stack"><tbody><tr><td class="s">Interface Owner</td><td>${esc(C.owner.owner)}</td></tr><tr><td class="s">Hierarchy · class</td><td>${esc(C.owner.hier)} · ${esc(C.owner.cls)}</td></tr><tr><td class="s">Decision authority</td><td class="s">${esc(C.owner.decision)}</td></tr><tr><td class="s">ICD ownership</td><td class="s">${esc(C.owner.icd)}</td></tr></tbody></table></div>
  <div><p class="s" style="margin:0"><b>RASCI</b> (WR Interfaces RASCI, Top-level Interfaces)</p>
  <div class="scroll"><table class="stack"><thead><tr><th>Interface</th><th>Owner</th>${RS.cols.map(c => `<th class="c s">${esc(c)}${RS.sup[c] ? '<br><span class="m">' + esc(RS.sup[c]) + '</span>' : ''}</th>`).join('')}</tr></thead><tbody>
  ${RS.rows.map(r => `<tr><td><span class="m s">${esc(r.id)}</span> ${esc(r.nm)}${r.parent ? ' <span class="m s">· child of ' + esc(r.parent) + ' · ' + esc(r.cls) + '</span>' : ' <span class="m s">· ' + esc(r.cls) + '</span>'}</td><td class="s">${esc(r.owner)}</td>${r.r.map(v => `<td class="c"${v === '?' ? ' title="[UNVERIFIED] column position"' : ''}>${v === '?' ? '<span class="amb">?</span>' : esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
  <p class="note" style="margin:4px 0 0">${esc(RS.legend)} ${esc(RS.note)}</p></div></div>
  <p class="s" style="margin:10px 0 2px"><b>Prototype relationships</b> <span class="m s">(dashed = Planned; hover for the row)</span></p>
  ${cmGraph(C)}
  <div class="scroll"><table class="stack" id="cmrels"><thead><tr><th>Row</th><th>From</th><th>Type</th><th>To</th><th>Card.</th><th>Status</th><th>Last reviewed</th><th>Prototype</th><th>Comments</th></tr></thead><tbody>${C.rels.map(relRow).join('')}</tbody></table></div>
  <label class="s" style="display:inline-flex;gap:6px;align-items:center;margin:4px 0 0"><input type="checkbox" id="cmall"> Show all ${C.rels.length} rows on the sheet</label>
  <h3>Wing ↔ Fuselage interface elements <span class="m s">(RASCI workbook, Wing ↔ Fuselage sheet)</span></h3>
  <div class="scroll"><table class="stack"><thead><tr><th>Element</th><th>Description</th><th>Owner (decision / definition)</th><th>Responsible (execution)</th><th>Class</th><th>Driver</th><th class="c">Drives arch.</th><th>Constraints</th><th>ICD topic (Framework §10) <span class="m">[ASSUMPTION]</span></th></tr></thead><tbody>
  ${C.elements.map(e => `<tr><td>${esc(e[0])}<br><span class="m s">${esc(e[8])}</span></td><td class="s">${esc(e[1])}${e[10].length ? '<br>' + e[10].map(x => `<span class="m">${esc(x[0])}: ${esc(x[1])} / ${esc(x[2])}</span>`).join('<br>') : ''}</td><td class="s">${esc(e[2])}</td><td class="s">${/^Suppliers \(r\)$/.test(e[3]) ? '<span class="amb">' + esc(e[3]) + '</span>' : esc(e[3])}</td><td class="s">${esc(e[4])}</td><td class="s">${esc(e[5])}</td><td class="c">${esc(e[6])}</td><td class="s">${cfr(e[7])}</td><td class="s">${esc(e[9]) || '–'}</td></tr>`).join('')}</tbody></table></div>
  <details style="margin-top:8px"><summary class="s">Model rules on the prototype rows (${C.rules.filter(r => r[2] === 'fail' || r[2] === 'check').length} to resolve) and Control Model findings (${C.findings.length})</summary>
  <table class="stack" style="margin-top:6px"><tbody>${C.rules.map(r => `<tr><td class="num">${esc(r[0])}</td><td class="s">${esc(r[1])}</td><td class="c">${sym(r[2])}</td><td class="s">${esc(r[3])}</td></tr>`).join('')}</tbody></table>
  <ol class="s" style="margin:8px 0 0 18px">${C.findings.map(f => `<li>${esc(f)}</li>`).join('')}</ol>
  <p class="note" style="margin:6px 0 0">Sources: ${C.src.files.map(f => `${esc(f[0])} (${esc(f[1])}; ${esc(f[2])})`).join(' · ')}. ${link(C.src.rasciUrl, 'Open the RASCI workbook')}.</p></details></div>`;
}
function wireCm() {
  const cb = document.getElementById('cmall'); if (!cb) return;
  const ap = () => document.querySelectorAll('#cmrels tr.cmx').forEach(t => t.style.display = cb.checked ? '' : 'none');
  cb.onchange = ap; ap();
}
