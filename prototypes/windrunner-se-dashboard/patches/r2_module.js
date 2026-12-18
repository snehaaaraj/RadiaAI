
/* ================= deployment 2 rev2: source-list links, AMMP thread tracking, orientation graphics, pull latest data ================= */
const JAMA_Q = keys => 'https://radia.jamacloud.com/perspective.req?projectId=46#/search?term=' + encodeURIComponent(keys.slice(0, 200).map(k => `documentKey:"${k}"`).join(' OR ')) + '&projectId=46&scope=GLOBAL';
const JQL = q => 'https://radiainc.atlassian.net/issues/?jql=' + encodeURIComponent(q);
const JIRA_KEYS = ks => JQL('key in (' + ks.join(',') + ') ORDER BY key');
/* a count that opens the items behind it in the tool that holds them */
const srcN = (n, keys, what, kind) => {
  keys = [...new Set((keys || []).filter(Boolean))];
  if (!n || !keys.length) return String(n);
  const tool = kind === 'jira' ? 'Jira' : 'Jama', url = kind === 'jira' ? JIRA_KEYS(keys) : JAMA_Q(keys);
  return `<a class="srcl" href="${esc(url)}" target="_blank" rel="noopener" title="${esc(`${what}: open ${keys.length > 200 ? 'the first 200 of ' : ''}${keys.length} ${keys.length === 1 ? 'item' : 'items'} in ${tool}`)}">${n}</a>`;
};
const acfKeys = ns => ns.map(n => (CAT.fns[n] || {}).key).filter(Boolean);
const acfdKeys = ns => ns.map(n => ((SE.fdc[n] || {}).acfd || [])[0]).filter(Boolean).map(x => x.key);
/* the Jama items a person edits to clear a failing check */
function fixKeys(c, ns) {
  const A = n => SE.fdc[n].acr || {};
  switch (c) {
    case 'FD4': case 'FD5': case 'FX2': return acfdKeys(ns);
    case 'FD6': return ns.flatMap(n => (CAT.fns[n].mech || []).filter(m => !m.filled).map(m => m.key));
    case 'AR2': return ns.flatMap(n => A(n).norat || []);
    case 'VV1': return ns.flatMap(n => A(n).novv || []);
    case 'AR3': return ns.flatMap(n => A(n).noplr || []);
    case 'AR4': return ns.flatMap(n => A(n).nosos || []);
    case 'FD7': return [];
    default: return acfKeys(ns);
  }
}
const FIXWHAT = { FD4: 'ACFD items to add a mechanism item under', FD5: 'ACFD items without a behavior allocation diagram', FX2: 'ACFD items without an IDEF0 figure', FD6: 'mechanism items with template rows only', AR2: 'ACRs without rationale', VV1: 'ACRs without a primary V&V method', AR3: 'ACRs with no PLR upstream', AR4: 'ACRs not allocated to an SOS element' };

/* ---------- AMMP threads in Jira ---------- */
const MSHORT = v => { const m = /^\[AMMP-([A-Z]\d?)\]\s*(.*)$/.exec(v || ''); return m ? m[2].replace('Aircraft Requirements Review', 'ARR').replace('Aircraft ', '') + ' (' + m[1] + ')' : (v || 'no milestone'); };
const daysTo = d => d ? Math.round((new Date(d + 'T00:00:00') - new Date(new Date().toDateString())) / 864e5) : null;
const stCls = s => /done|closed|complete|resolved/i.test(s || '') ? 'ok' : /progress|review/i.test(s || '') ? 'amb' : '';
function ammpPanel(which) {
  if (!JR) return '';
  const T = JR.threads.filter(t => !which || t.key === which), tgt = JR.target, td = (JR.versions[tgt] || {}).date;
  const row = t => {
    const due = t.states.find(s => s.fix === tgt), first = t.states.slice().sort((a, b) => ((JR.versions[a.fix] || {}).date || '9') < ((JR.versions[b.fix] || {}).date || '9') ? -1 : 1)[0];
    const subs = t.states.flatMap(s => s.subs);
    return `<tr><td><b>${link(JIRA(t.key), t.key)}</b> ${link(CONF(t.page), t.name)}<div class="s m">Thread status <span class="stp ${stCls(t.status)}">${esc(t.status)}</span> · ${esc(t.assignee)}</div></td>
      <td><div class="msr">${t.states.map(s => { const v = JR.versions[s.fix] || {}; return `<a class="ms${s.fix === tgt ? ' tgt' : ''}" href="${esc(JIRA(s.key))}" target="_blank" rel="noopener" title="${esc(s.key + ' ' + s.name + ' · ' + s.status + ' · ' + s.fix + (v.date ? ' (' + v.date + ')' : ''))}"><b>${esc(s.name.split(' ->')[0].split('->')[0])}</b><span>${esc(MSHORT(s.fix))}${v.date ? ' · ' + esc(v.date) : ''}</span><span class="stp ${stCls(s.status)}">${esc(s.status)}</span>${s.subs.length ? `<span class="m">${s.subs.length} sub-task${s.subs.length > 1 ? 's' : ''}</span>` : ''}</a>`; }).join('')}</div></td>
      <td class="s">${due ? `${link(JIRA(due.key), due.key)} <b>${esc(due.name.split(' ->')[0])}</b> is due at ${esc(MSHORT(tgt))}${td ? ' (' + esc(td) + ')' : ''}; status <span class="stp ${stCls(due.status)}">${esc(due.status)}</span>.${due.subs.length ? ' Sub-tasks: ' + srcN(due.subs.length, due.subs.map(x => x.key), 'Sub-tasks of ' + due.key, 'jira') + '.' : ' No sub-tasks yet.'}`
        : `<span class="amb">No maturity state targets ${esc(MSHORT(tgt))}.</span> First state: ${link(JIRA(first.key), first.key)} ${esc(first.name.split(' ->')[0].split('->')[0])} at ${esc(MSHORT(first.fix))}${(JR.versions[first.fix] || {}).date ? ' (' + esc(JR.versions[first.fix].date) + ')' : ''}.${subs.length ? ' ' + srcN(subs.length, subs.map(x => x.key), 'Collector sub-tasks', 'jira') + ' collector sub-task' + (subs.length > 1 ? 's' : '') + ', ' + subs.filter(x => !/not started/i.test(x.status)).length + ' started.' : ''}`}</td></tr>`;
  };
  const dd = daysTo(td);
  return `<section class="panel" id="dash-ammp"><h2>AMMP threads against ${esc(MSHORT(tgt))}</h2><p class="note" style="margin-top:0">${esc(tgt)}${td ? `, Jira release date ${esc(td)}${dd !== null ? ` (${dd} days from today)` : ''}` : ''}. Status and child maturity states from Jira (${esc(JR.source.split(':')[0])}, ${esc(JR.pulledAt || JR.pulled)}). Each state opens in Jira; the highlighted state is the one due at ARR 1.</p>
  <div class="scroll"><table class="stack ammp"><thead><tr><th>Thread</th><th>Maturity states (Jira fix version)</th><th>ARR 1</th></tr></thead><tbody>${T.map(row).join('')}</tbody></table></div></section>`;
}

/* ---------- orientation: the digital thread schema as a map of this page ---------- */
function orientFig() {
  const nf = Object.keys(CAT.fns).length, nAcr = Object.values(SE.fdc).reduce((n, x) => n + ((x.acr || {}).n || 0), 0), nSysr = Object.keys(D.sysr).length;
  const nPar = new Set(D.functions.flatMap(f => f.idef0.params.map(p => p.key))).size;
  const nGf = Object.values(SE.fns).length, nIt = Object.keys(SE.items).length, nL = Object.keys(SE.links).length;
  const f0 = rel() ? rel().f : 'FN.3.1.1';
  const N = [ // id, x, y, w, label, count line, href, tool
    ['req', 20, 46, 200, 'Requirements', `${nAcr} ACRs · ${nSysr} SYSRs`, '#' + fnSlug(f0) + '-req', 'jama'],
    ['acf', 20, 126, 200, 'ACF / ACFD function items', `${nf} aircraft functions`, '#aircraft', 'jama'],
    ['par', 20, 206, 200, 'Parameters (WR-ADD)', `${nPar} on ACFD IDEF0 folders`, '#' + fnSlug(f0) + '-idef', 'jama'],
    ['gfn', 390, 126, 150, 'Function', `${nGf} Genesys functions`, '#aircraft-alloc', 'gen'],
    ['cmp', 640, 126, 150, 'Component', `${SE.systems.length} systems`, '#system', 'gen'],
    ['itm', 390, 216, 150, 'Item', `${nIt} Items`, '#n2', 'gen'],
    ['lnk', 640, 216, 150, 'Link', `${nL} Links`, '#n2', 'gen'],
    ['jira', 870, 46, 170, 'Jira', 'AMMP threads · WRI epics', '#dash-ammp', 'jira'],
    ['conf', 870, 166, 170, 'Confluence', 'AMMP pages · DE Plan', CONF('449511439'), 'conf'],
  ];
  const B = Object.fromEntries(N.map(n => [n[0], n]));
  const mid = (a, side) => { const n = B[a]; return side === 'r' ? [n[1] + n[3], n[2] + 25] : side === 'l' ? [n[1], n[2] + 25] : side === 't' ? [n[1] + n[3] / 2, n[2]] : [n[1] + n[3] / 2, n[2] + 50]; };
  const E = [ // from, side, to, side, label, kind (impl | plan | intra)
    ['gfn', 'l', 'acf', 'r', 'ID map + image upload', 'impl'], ['itm', 'l', 'par', 'r', 'param. sync', 'impl'], ['req', 'r', 'gfn', 't', 'reqs flow in [TBD]', 'plan'],
    ['gfn', 'r', 'cmp', 'l', 'performed by', 'intra'], ['itm', 't', 'gfn', 'b', 'input to / output from', 'intra'], ['lnk', 'l', 'itm', 'r', 'carries', 'intra'], ['lnk', 't', 'cmp', 'b', 'connects', 'intra'],
    ['jira', 'b', 'conf', 't', 'rolls up', 'impl'], ['conf', 'l', 'cmp', 'r', 'governs', 'impl'],
  ];
  const line = ([a, sa, b, sb, l, k]) => { const [x1, y1] = mid(a, sa), [x2, y2] = mid(b, sb), mx = (x1 + x2) / 2, my = (y1 + y2) / 2, vert = Math.abs(x1 - x2) < 4;
    return `<g class="oe ${k}"><path d="M${x1},${y1} L${x2},${y2}" marker-end="url(#oa-${k})"/><text x="${vert ? mx + 8 : mx}" y="${vert ? my + 4 : my - 6}" text-anchor="${vert ? 'start' : 'middle'}">${esc(l)}</text></g>`; };
  const node = ([id, x, y, w, l, c, h, t]) => `<a href="${esc(h)}"${/^https/.test(h) ? ' target="_blank" rel="noopener"' : ''} class="on ${t}" aria-label="${esc(l + ', ' + c)}"><rect x="${x}" y="${y}" width="${w}" height="50" rx="7"/><text x="${x + w / 2}" y="${y + 21}" text-anchor="middle" class="ol">${esc(l)}</text><text x="${x + w / 2}" y="${y + 39}" text-anchor="middle" class="oc">${esc(c)}</text></a>`;
  return `<section class="panel orient"><div class="ohead"><h2>Where this page's data comes from</h2><p class="s m">The tools behind every view, and what joins them. Click a box to open the view built from it. Adapted from the WindRunner Digital Thread Schema in the ${link(CONF('449511439'), 'Radia Digital Engineering Plan')} (SE&I Confluence, 15 Oct 2026).</p></div>
  <div class="ofig"><svg viewBox="0 0 1060 300" role="img" aria-label="Digital thread map: Jama requirements, functions and parameters; Genesys functions, components, Items and Links; Jira and Confluence">
  <defs>${['impl', 'plan', 'intra'].map(k => `<marker id="oa-${k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="om ${k}"/></marker>`).join('')}</defs>
  <rect class="ozone jama" x="8" y="10" width="224" height="284" rx="10"/><text class="oz" x="20" y="32">Jama Connect</text><text class="oz" x="20" y="282">ASoT: requirements, ACFD items, parameters</text>
  <rect class="ozone gen" x="372" y="104" width="436" height="190" rx="10"/><text class="oz" x="386" y="284">Genesys system model · ASoT: functions, components, Items, Links</text>
  ${E.map(line).join('')}${N.map(node).join('')}</svg></div>
  <div class="legend"><span><b class="ol1 impl"></b> inter-model, implemented</span><span><b class="ol1 plan"></b> inter-model, planned or TBD</span><span><b class="ol1 intra"></b> inside Genesys</span></div></section>`;
}

/* ---------- interface pair: the Genesys relationship pattern filled with this pair ---------- */
function pairOrient(p) {
  const it = p.it.length, x1 = p.x1s.length, fnsA = new Set(), fnsB = new Set();
  [...p.it, ...p.x1s, ...(p.acx || [])].forEach(i => { const x = SE.items[i] || {}; [...(x.pr || []), ...(x.co || [])].forEach(f => { const s = (SE.fns[f] || {}).s; if (s === p.a) fnsA.add(f); if (s === p.b) fnsB.add(f); }); });
  const box = (x, y, w, cls, l1, l2) => `<g class="pb ${cls}"><rect x="${x}" y="${y}" width="${w}" height="46" rx="7"/><text x="${x + w / 2}" y="${y + 19}" text-anchor="middle" class="ol">${esc(l1)}</text><text x="${x + w / 2}" y="${y + 36}" text-anchor="middle" class="oc">${esc(l2)}</text></g>`;
  const ar = (x1_, y1, x2, y2, l, d) => `<g class="oe intra"><path d="M${x1_},${y1} L${x2},${y2}" marker-end="url(#pa)"/><text x="${(x1_ + x2) / 2 + (d || 0)}" y="${(y1 + y2) / 2 - 5}" text-anchor="middle">${esc(l)}</text></g>`;
  return `<div class="porient"><svg viewBox="0 0 720 170" role="img" aria-label="Genesys pattern for ${esc(p.a)} and ${esc(p.b)}"><defs><marker id="pa" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="om intra"/></marker></defs>
  ${box(10, 8, 190, 'fn', 'Function (' + p.a + ')', fnsA.size + ' functions')}${box(265, 8, 190, 'it', 'Item(s)', it + ' on Links · ' + x1 + ' not on a Link')}${box(520, 8, 190, 'fn', 'Function (' + p.b + ')', fnsB.size + ' functions')}
  ${box(10, 116, 190, 'cp', 'Component', p.a + ' ' + (SYSNO(p.a) || 'external'))}${box(265, 116, 190, 'ln', 'Link', p.top.length + ' top-level · ' + p.links.length + ' in all')}${box(520, 116, 190, 'cp', 'Component', p.b + ' ' + (SYSNO(p.b) || 'external'))}
  ${ar(200, 31, 265, 31, 'outputs')}${ar(455, 31, 520, 31, 'inputs')}${ar(105, 116, 105, 54, 'performs', 34)}${ar(615, 116, 615, 54, 'performs', 34)}${ar(360, 116, 360, 54, 'transfers', 36)}${ar(265, 139, 200, 139, 'connects')}${ar(455, 139, 520, 139, 'connects')}</svg>
  <p class="s m">Key Genesys functional and physical relationship types, filled in for this pair. Items not on a Link (X1) are the ones the pattern leaves without a "transfers". Reference: ${link(CONF('449511439'), '3D visualization of relationships between Components, Links and Items')} (Radia Digital Engineering Plan).</p></div>`;
}

/* ---------- function sets for Trace and Topics: functional subgroups ---------- */
const fnSets = () => CAT.groups.flatMap(g => g.subs).filter(s => s.fns.length).map(s => [s.num, s.num + ' ' + s.name, s.fns]);
function curSet(key) {
  const S = fnSets(), R = rel();
  let k = st[key] || (R ? R.f.split('.').slice(0, 3).join('.') : 'FN.3.1');
  if (/^FN\.\d+\.\d+\.\d+$/.test(k) && CAT.fns[k]) return [k, k + ' ' + CAT.fns[k].name, [k]];
  return S.find(s => s[0] === k) || S[0];
}
const setPicker = (key, cur, id) => `<label class="setp">Function set <select id="${id}"><optgroup label="Functional subgroups">${fnSets().map(s => `<option value="${esc(s[0])}"${s[0] === cur[0] ? ' selected' : ''}>${esc(s[1])} (${s[2].length})</option>`).join('')}</optgroup><optgroup label="One function">${Object.keys(CAT.fns).sort(numSort).map(n => `<option value="${n}"${n === cur[0] ? ' selected' : ''}>${n} ${esc(short(CAT.fns[n].name, 50))}</option>`).join('')}</optgroup></select></label>`;

/* ---------- pull latest data (Atlassian + VioletGov through the viewer's connectors) ---------- */
let LIVE = null;
async function pullLatest() {
  const btn = $('#pullBtn'), box = $('#pullBox'); btn.disabled = true; box.hidden = false; box.innerHTML = '<p class="m">Asking Jira and Violet…</p>';
  let mcp = null; try { mcp = await claude.use('mcp'); } catch (e) {}
  if (!mcp) { box.innerHTML = '<p class="err">Pulling data needs this page open in Claude with the Atlassian and VioletGov connectors. The snapshot is still shown.</p><button class="btn" data-pullx>Close</button>'; btn.disabled = false; return; }
  const out = [], call = async (srv, tool, input) => { const r = await mcp.callTool(srv, tool, input); let p = r.payload; if (typeof p === 'string') { try { p = JSON.parse(p); } catch (e) {} } return p || {}; };
  const why = e => { const c = e && e.code; return ({ server_not_connected: 'connector not added in claude.ai Settings → Connectors', needs_reauth: 'reconnect it in claude.ai Settings → Connectors', not_in_manifest: 'not allowed for this page yet; accept the page\'s connector prompt', approval_required: 'needs your approval; press Pull latest data again and allow it', blocked_by_policy: 'blocked by your organization' })[c] || (c || (e && e.message) || 'failed'); };
  const now = new Date(), stamp = now.toLocaleDateString('en-CA') + ' ' + now.toTimeString().slice(0, 5);
  // Jira: thread, state and sub-task statuses
  try {
    const keys = JR.threads.flatMap(t => [t.key, ...t.states.map(s => s.key)]);
    const p = await call('Atlassian', 'searchJiraIssuesUsingJql', { cloudId: 'radiainc.atlassian.net', jql: `key in (${keys.join(',')}) OR parent in (${keys.join(',')}) ORDER BY key`, fields: ['summary', 'status', 'parent', 'fixVersions'], maxResults: 100 });
    const iss = (p.data || p).issues || [], by = Object.fromEntries(iss.map(i => [i.key, i.fields || {}])); let ch = 0;
    JR.threads.forEach(t => { const f = by[t.key]; if (f && f.status && f.status.name !== t.status) { ch++; t.status = f.status.name; }
      t.states.forEach(s => { const g = by[s.key]; if (g && g.status && g.status.name !== s.status) { ch++; s.status = g.status.name; }
        if (g && g.fixVersions && g.fixVersions[0] && g.fixVersions[0].name !== s.fix) { ch++; s.fix = g.fixVersions[0].name; }
        const subs = iss.filter(i => ((i.fields || {}).parent || {}).key === s.key); if (subs.length) { const old = JSON.stringify(s.subs); s.subs = subs.map(i => ({ key: i.key, name: i.fields.summary, status: (i.fields.status || {}).name })); if (old !== JSON.stringify(s.subs)) ch++; } }); });
    JR.pulledAt = stamp; out.push(['Jira', `${iss.length} issues read; ${ch} changes applied`]);
  } catch (e) { out.push(['Jira', 'not refreshed: ' + why(e), 1]); }
  // Violet: ACF and ACR statuses
  try {
    const p = await call(SERVER, 'exploreEntities', { filterModel: { application: { filterType: 'set', values: ['Jama'] }, 'Jama-Item-itemType': { filterType: 'text', type: 'equals', filter: 'Aircraft Function Definition (ACF)' } }, limit: 300 });
    const es = p.entities || []; let ch = 0; const changed = [];
    es.forEach(e => { const k = e.key || (e.properties || {})['Jama-Item-projectId'], s = (e.properties || {})['Jama-Item-status'] || e.status;
      const n = Object.keys(CAT.fns).find(x => CAT.fns[x].key === k); if (!n || !s) return;
      if (SE.fdc[n].st !== s) { changed.push(`${n} ${SE.fdc[n].st} → ${s}`); ch++; SE.fdc[n].st = s; CAT.fns[n].status = s; const f = D.functions.find(x => x.fn === n); if (f) f.acf.status = s; } });
    const sync = es.map(e => String(e.updatedAt || '').slice(0, 10)).sort().pop() || '';
    out.push(['Violet (Jama ACF)', `${es.length} ACFs read, latest Violet sync ${sync || 'unknown'}; ${ch} status changes applied${changed.length ? ': ' + changed.slice(0, 8).join('; ') + (changed.length > 8 ? '; …' : '') : ''}`]);
  } catch (e) { out.push(['Violet', 'not refreshed: ' + why(e), 1]); }
  LIVE = { at: stamp, out };
  $('#meta').innerHTML = snapMeta();
  box.innerHTML = `<h4>Pulled ${esc(stamp)}</h4>${out.map(([s, t, bad]) => `<p><b>${esc(s)}</b>: <span class="${bad ? 'err' : ''}">${esc(t)}</span></p>`).join('')}<p class="note">Statuses are applied to this view until you reload. Relationships, folder contents and requirement text need Jama REST, which a page cannot reach; those refresh when the snapshot is rebuilt in a Claude session.</p><button class="btn" data-pullx>Close</button>`;
  btn.disabled = false; const y = scrollY; route(); scrollTo(0, y);
}
const snapMeta = () => `Data snapshot as of ${esc(D.meta.snapshot)} | ${esc(D.meta.snapshotTime || '')}${LIVE ? ` <span class="live1">· statuses pulled ${esc(LIVE.at)}</span>` : ''}`;
