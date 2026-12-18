
/* ---------- rev9: function-group filter (FN.x and FN.x.y) from the navigator ---------- */
const grpInfo = k => { for (const g of CAT.groups) { if (g.num === k) return { num: g.num, name: g.name, lvl: 1, fns: g.subs.flatMap(sb => sb.fns) }; const sb = g.subs.find(x => x.num === k); if (sb) return { num: sb.num, name: sb.name, lvl: 2, fns: sb.fns.slice(), parent: g.num }; } return null; };
const rel1 = () => { const R = rel(); return R && !R.grp ? R : null; };
function grpBar(R, note) {
  const fx = [...R.members].sort(numSort);
  return `<div class="fbar"><span>Filtered to <b>${esc(R.f)}</b> ${esc(R.name)}</span><span class="m s">${fx.length} aircraft function${fx.length === 1 ? '' : 's'}${R.all > fx.length ? ` (of ${R.all}; ${esc(st.navSys)} lens)` : ''}: ${fx.map(n => `<a href="#${fnSlug(n)}">${n}</a>`).join(', ')} · ${R.p.size} interface pair${R.p.size === 1 ? '' : 's'} connect their allocated systems or exchange their Items${note ? '. ' + esc(note) : ''}</span><span class="fbtns"><a href="#trace" class="s">Trace these functions</a><button type="button" class="chip" data-clrf>Clear filter</button></span></div>`;
}
function traceEmpty() {
  return `<section class="panel zone"><p class="kick">Trace view</p><h1>Pick a function group or a function</h1><p class="s m">The trace follows the left navigator: click a group heading (FN.x or FN.x.y) for all of its functions, or a function for that function alone. The System lens narrows the navigator first.</p>
  <div class="chips">${CAT.groups.flatMap(g => g.subs).filter(sb => sb.fns.length && (!st.navSys || sb.fns.some(n => fnSystems(CAT.fns[n]).includes(st.navSys)))).map(sb => `<button type="button" class="chip" data-setf="${esc(sb.num)}">${esc(sb.num)} ${esc(sb.name)} <span class="m">(${sb.fns.length})</span></button>`).join('')}</div></section>`;
}
