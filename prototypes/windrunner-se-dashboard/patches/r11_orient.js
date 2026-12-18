function orientFig() {
  const TC = (SE.meta.jamaTypeCounts || {}).counts || {}, tc = t => TC[t] != null ? TC[t] : '?';
  const nf = Object.keys(CAT.fns).length, nAcr = Object.values(SE.fdc).reduce((n, x) => n + ((x.acr || {}).n || 0), 0);
  const nGf = Object.values(SE.fns).length, nIt = Object.keys(SE.items).length, nL = Object.keys(SE.links).length;
  const f0 = rel1() ? rel1().f : 'FN.3.1.1', nTop = SM ? SM.systems.length : '?';
  // id, x, y, w, label, count line, href, tool, height
  const N = [
    ['plr', 150, 40, 150, 'Stakeholder needs', `PLR · ${tc(45)} items`, '#checks-def-AR3', 'jama'],
    ['uc', 150, 118, 150, 'Operational use cases', `UC · ${tc(25)} in project 46`, '#topics', 'jama'],
    ['acf', 330, 40, 175, 'Aircraft function definition', `ACF · ${nf} functions`, '#aircraft', 'jama'],
    ['acfd', 330, 118, 175, 'Aircraft function design', 'ADD / ACFD · IDEF0', '#' + fnSlug(f0) + '-idef', 'jama'],
    ['acr', 585, 40, 165, 'Aircraft requirements', `ACR · ${nAcr} on functions`, '#' + fnSlug(f0) + '-req', 'jama'],
    ['gfn', 1162, 104, 150, 'Functions', `${nGf} Genesys functions`, '#aircraft-alloc', 'gen', 42],
    ['itm', 1162, 150, 150, 'Items · Links', `${nIt} Items · ${nL} Links`, '#n2', 'gen', 42],
    ['sysf', 330, 238, 175, 'System function definition', `SYSF · ${tc(113)} items`, '#system', 'jama'],
    ['sysfd', 330, 316, 175, 'System functional design', `SySFD · ${tc(185)} items`, '#system', 'jama'],
    ['sysr', 585, 238, 165, 'System requirements', `SYSR · ${tc(86)} items`, '#system', 'jama'],
    ['des', 800, 238, 150, 'System design', `DES · ${tc(95)} items`, '#system', 'jama'],
    ['icd', 800, 316, 150, 'Interface definition', `FICD ${tc(144)} · INT ${tc(188)}`, '#n2', 'jama'],
    ['sos', 980, 238, 150, 'SOS allocations', `SOS · ${nTop} top-level systems`, '#dash', 'jama'],
    ['cmp', 1162, 238, 150, 'Components', `${SE.systems.length} systems`, '#system', 'gen'],
    ['ammp', 150, 418, 355, 'AMMP maturity (Jira · Confluence)', 'threads, states · Close-out Board (Forge app)', '#dash', 'jira'],
    ['sp', 585, 418, 365, 'SharePoint', 'Structures Control Model · JASC Code Table', '#topics', 'sp'],
  ];
  // points, label, label x, label y, anchor, kind. Arrows point at the item that is refined, satisfied or related to (RM Best Practice models)
  const E = [
    [[[417, 118], [417, 90]], 'refines', 423, 108, 'start', 'rm'],
    [[[330, 65], [316, 65], [316, 143], [300, 143]], 'refines', 312, 110, 'end', 'rm'],
    [[[585, 65], [505, 65]], 'associated with', 545, 59, 'middle', 'rm'],
    [[[640, 40], [640, 26], [225, 26], [225, 40]], 'satisfies', 432, 21, 'middle', 'rm'],
    [[[490, 118], [490, 104], [610, 104], [610, 90]], 'refined by', 552, 100, 'middle', 'rm'],
    [[[417, 316], [417, 288]], 'refines', 423, 306, 'start', 'rm'],
    [[[585, 263], [505, 263]], 'associated with', 545, 257, 'middle', 'rm'],
    [[[505, 341], [610, 341], [610, 288]], 'refined by', 552, 336, 'middle', 'rm'],
    [[[800, 263], [750, 263]], 'refines', 775, 257, 'middle', 'rm'],
    [[[800, 341], [725, 341], [725, 288]], 'refines', 763, 336, 'middle', 'rm'],
    [[[417, 238], [417, 168]], 'refines (allocated behavior)', 423, 222, 'start', 'x'],
    [[[675, 238], [675, 90]], 'related to', 681, 222, 'start', 'x'],
    [[[730, 90], [730, 206], [1055, 206], [1055, 238]], 'allocated to', 900, 201, 'middle', 'x'],
    [[[1162, 125], [505, 125]], 'IDEF0 model linked to the ADD / ACFD (ID map, diagram image)', 900, 119, 'middle', 'impl'],
    [[[1162, 160], [505, 160]], 'Items ↔ IDEF0 parameters (sync)', 900, 176, 'middle', 'impl'],
    [[[1130, 263], [1162, 263]], '1:1', 1146, 257, 'middle', 'impl'],
    [[[1312, 125], [1322, 125], [1322, 263], [1312, 263]], 'performed by', 1316, 220, 'end', 'intra'],
    [[[1237, 192], [1237, 238]], 'connect', 1243, 220, 'start', 'intra'],
  ];
  const line = ([pts, l, x, y, an, k]) => `<g class="oe ${k}"><path d="M${pts.map(p => p.join(',')).join(' L')}" marker-end="url(#oa-${k})"/><text x="${x}" y="${y}" text-anchor="${an}">${esc(l)}</text></g>`;
  const node = ([id, x, y, w, l, c, h, t, hh = 50]) => `<a href="${esc(h)}"${/^https/.test(h) ? ' target="_blank" rel="noopener"' : ''} class="on ${t}" aria-label="${esc(l + ', ' + c)}"><rect x="${x}" y="${y}" width="${w}" height="${hh}" rx="7"/><text x="${x + w / 2}" y="${y + (hh < 50 ? 17 : 21)}" text-anchor="middle" class="ol">${esc(l)}</text><text x="${x + w / 2}" y="${y + (hh < 50 ? 33 : 39)}" text-anchor="middle" class="oc">${esc(c)}</text></a>`;
  const K = ['rm', 'x', 'impl', 'intra'];
  return `<section class="panel orient"><div class="ohead wh"><h2>Where this page's data comes from</h2><span class="s m">Jama ${esc((SE.meta.jamaTypeCounts || {}).asOf || D.meta.snapshot || '')} · click a box to open the view built from it</span></div>
  <div class="ofig"><svg viewBox="0 0 1340 478" role="img" aria-label="Aircraft-level and system-level items in Jama and how they trace, the Genesys model linked to the ACFDs, AMMP maturity in Jira and Confluence, and SharePoint workbooks">
  <defs>${K.map(k => `<marker id="oa-${k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="om ${k}"/></marker>`).join('')}</defs>
  <rect class="oband ac" x="8" y="12" width="1132" height="184" rx="10"/><text class="obt" x="20" y="44">Aircraft level</text><text class="obs" x="20" y="62">ARD · ADD</text><text class="obs" x="20" y="78">all in Jama</text>
  <rect class="oband sy" x="8" y="214" width="1132" height="180" rx="10"/><text class="obt" x="20" y="242">System level</text><text class="obs" x="20" y="260">SRD · SDD · SIRD</text><text class="obs" x="20" y="276">all in Jama</text>
  <rect class="ozone gen" x="1150" y="12" width="182" height="382" rx="10"/><text class="oz" x="1162" y="34">Genesys model</text><text class="obs" x="1162" y="50">read through Violet</text><text class="obs" x="1162" y="310">Links between Components</text><text class="obs" x="1162" y="325">give the interface pairs</text><text class="obs" x="1162" y="340">and the N2 on this page.</text><text class="obs" x="1162" y="364">No requirements flow</text><text class="obs" x="1162" y="379">into Genesys.</text>
  <text class="obt" x="20" y="440">Governance</text><text class="obs" x="20" y="456">not in the trace</text>
  ${E.map(line).join('')}${N.map(node).join('')}</svg></div>
  <div class="legend"><span><b class="ol1 rm"></b> trace within a level</span><span><b class="ol1 x"></b> aircraft → system flow-down</span><span><b class="ol1 impl"></b> Jama ↔ Genesys link or match</span><span><b class="ol1 intra"></b> inside Genesys</span><span class="m">Relationships as in the Requirements Management Best Practice information models (aircraft and system level); tools per ${link(CONF('449511439'), 'Radia Digital Engineering Plan')}</span></div></section>`;
}
