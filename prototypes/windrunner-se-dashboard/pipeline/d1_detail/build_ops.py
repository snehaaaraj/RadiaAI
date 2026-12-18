"""rev12: build ops.json (flight phases, use cases, associated-function rows for all ACFs,
SoS allocation tree, Genesys decomposition) from raw Jama/Genesys pulls.
Inputs (../raw): jama_sos_aua_tree.json, jama_acf_full_rel.json, genesys_fn0_rel.json; site/catalog.json, site/se.json"""
import json, re, html, collections, sys
RAW = '/home/claude/w12/raw/'; SITE = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/w12/site/'
tree = json.load(open(RAW + 'jama_sos_aua_tree.json')); J = json.load(open(RAW + 'jama_acf_full_rel.json'))
CAT = json.load(open(SITE + 'catalog.json')); SE = json.load(open(SITE + 'se.json')); G = json.load(open(RAW + 'genesys_fn0_rel.json'))
I = J['items']
def txt(h): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h or ''))).replace('​', '').strip()
def rows(tbl): return [re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S) for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', tbl, re.S)]
api2fn = {v['jamaId']: k for k, v in CAT['fns'].items()}
out = {'meta': {'snapshot': '2026-12-07', 'sources': [
  'Jama AUA "Aircraft Utilization Analysis (R010106-801)" (WR-CMP-1092, container 771533, project 46): 84 items read through the Jama REST API in the signed-in browser on 2026-12-07',
  'Jama SOS ALLOCATIONS (WR-CMP-648, container 515925, project 46): 326 items with upstream and downstream relationships, REST API, 2026-12-07',
  'Jama ACF full descriptions (107 catalog ACFs) and their upstream relationships (use cases "Refined by"), REST API, 2026-12-07; 4,892 related items resolved for key, type and name',
  'Genesys function decomposition (isDecomposedFrom) from the FN.0 pull of 2026-12-03 (rev5 raw/genesys_fn0_rel.json)'],
  'notes': ['Use case to flight phase: from the phase code in the use case title, e.g. "Cruise (CRS)". Titles without a code are matched by keyword (Takeoff, Landing, Approach, Taxi, Climb, Descent, Cruise, Departure, Go-Around, Engine Start, Shutdown) [ASSUMPTION]; the rest are listed as ground or event use cases with no phase.',
            'SoS element kind comes from the item name prefix (SYS, SubSYS, EQUIP, CMP, ITM). Items without a prefix are shown as untyped. EQUIP is functional equipment (WR-GDEF-1694); CMP is a component, a simple part whose behavior can be determined through simple methods (WR-GDEF-1692).']}}

# ---------- AUA flight phases ----------
A = {a['key']: a for a in tree['aua']}
ORDER = ['PWR-UP', 'STAT', 'ENGST', 'TAXI', 'TO', 'DEP', 'CLB', 'CRS', 'DES', 'APP', 'LDG', 'TAXI-IN', 'ENGSD', 'PWR-DN']
PH = {}
for a in tree['aua']:
    m = re.match(r'^(.*)\(([A-Z-]+)\)\s*$', a['name'].strip())
    if a['type'] == 165 and m and a['key'] not in ('WR-DOC-686',):
        PH[m.group(2)] = {'name': m.group(1).strip(), 'key': a['key'], 'api': a['id'], 'desc': txt(a['desc'])}
ev = A['WR-DOC-686']; out_ev = [{'code': 'RTO', 'name': 'Rejected Takeoff', 'key': ev['key'], 'api': ev['id'], 'desc': txt(ev['desc'])}]
def cellv(c):
    c = txt(c); return c
w = rows(A['WR-DOC-694']['desc']); hdr = [txt(c) for c in w[0]][1:]; val = [txt(c) for c in w[1]][1:]
wavg = {}; seen = 0
for h, v in zip(hdr, val):
    k = h
    if h == 'TAXI': k = 'TAXI' if seen == 0 else 'TAXI-IN'; seen += 1
    wavg[k] = v
for k in PH: PH[k]['wavg'] = wavg.get(k)
PH['TAXI-IN'] = dict(PH['TAXI']); PH['TAXI-IN']['name'] = 'Taxi (in)'; PH['TAXI-IN']['wavg'] = wavg.get('TAXI-IN'); PH['TAXI']['name'] = 'Taxi (out)'
wnote = txt(A['WR-DOC-694']['desc']); wnote = wnote[wnote.find('NOTE:'):]
# flight types and durations
dist = {}
for r in rows(A['WR-DOC-710']['desc'])[1:]:
    c = [txt(x) for x in r]
    if len(c) >= 2 and c[0] and c[0] != 'TOTAL': dist[c[0]] = c[1]
types = []
for k in ['WR-DOC-697', 'WR-DOC-698', 'WR-DOC-701', 'WR-DOC-700', 'WR-DOC-702', 'WR-DOC-703']:
    R = rows(A[k]['desc']); hh = [txt(c) for c in R[0]]
    # header row may or may not have a leading label cell
    vals = None
    for r in R[1:]:
        c = [txt(x) for x in r]
        if len(c) >= len(hh): vals = c; break
    if vals is None: continue
    off = len(vals) - len(hh); lab = vals[0] if off == 1 else A[k]['name']
    dur = {}; seen = 0
    for h, v in zip(hh[-(len(vals) - off):] if off >= 0 else hh, vals[off:]):
        kk = h
        if h == 'TAXI': kk = 'TAXI' if seen == 0 else 'TAXI-IN'; seen += 1
        dur[kk] = v
    nm = A[k]['name'].replace('TABLE - ', '').replace(' Durations by Flight Phase', '').replace(' Durations by Flight Pha', '')
    pct = next((v for kk, v in dist.items() if kk.lower().startswith(nm.lower()[:18])), None)
    ft = next((a for a in tree['aua'] if a['type'] == 165 and a['depth'] == 3 and a['name'].lower().startswith(nm.lower()[:18]) and not a['name'].startswith('TABLE')), None)
    types.append({'name': nm, 'pct': pct, 'key': A[k]['key'], 'api': A[k]['id'], 'dur': dur, 'defKey': ft and ft['key'], 'defApi': ft and ft['id'], 'def': ft and txt(ft['desc'])})
out['phases'] = {'order': ORDER, 'P': PH, 'ga': 'GA', 'events': out_ev, 'wavgKey': 'WR-DOC-694', 'wavgApi': A['WR-DOC-694']['id'], 'wavgNote': wnote,
    'profile': {'key': 'WR-DOC-712', 'api': A['WR-DOC-712']['id']}, 'intro': {'key': 'WR-DOC-669', 'api': A['WR-DOC-669']['id'], 'text': txt(A['WR-DOC-669']['desc'])},
    'leg': {'key': 'WR-DOC-696', 'api': A['WR-DOC-696']['id'], 'text': txt(A['WR-DOC-696']['desc'])},
    'types': types, 'aua': {'key': 'WR-CMP-1092', 'container': 771533}}

# ---------- ACF: applicable flight phases and associated-function rows ----------
fp, assoc, hyg = {}, {}, []
for api, v in J['acf'].items():
    fn = api2fn.get(int(api)) or api2fn.get(api)
    if not fn: continue
    h = v['desc']; i = h.find('Applicable Flight Phases')
    if i >= 0:
        seg = h[i:]; tb = re.search(r'<table.*?</table>', seg, re.S)
        if tb:
            R = rows(tb.group(0)); hd = [txt(c) for c in R[0]]; mk = [txt(c) for c in R[1]] if len(R) > 1 else []
            after = seg[tb.end():]; nx = after.find('<h5'); after = after[:nx] if nx >= 0 else after
            notes = [txt(li) for li in re.findall(r'<li[^>]*>(.*?)</li>', after, re.S)] or ([txt(after)] if txt(after) else [])
            notes = [n for n in notes if n and n not in ('NOTE (*):', 'NOTE:')]
            fix = {'ENDGD': 'ENGSD'}
            for h_ in hd:
                if h_ in fix: hyg.append([fn, 'Flight phase table header "%s" read as %s' % (h_, fix[h_])])
            fp[fn] = {'m': dict(zip([fix.get(h_, h_) for h_ in hd], mk)), 'n': notes}
    cap = re.search(r'Associated Functions</strong></caption>.*?</table>|<table[^>]*>\s*<caption>.*?Associated Functions.*?</table>', h, re.S)
    rs = []
    if cap:
        cat = ''
        for r in rows(cap.group(0)):
            c = [txt(x) for x in r]
            if len(c) == 4: cat = c[0]
            if len(c) < 3: continue
            last = c[-1]; refs = re.findall(r'FN\.\d+(?:\.\d+)*', last)
            if not refs: continue
            beh = re.sub(r'^\d+\.\s*', '', c[-3]); rs.append([refs, beh, re.sub(r'^\d+X\.\s*', '', cat), last])
    assoc[fn] = rs
out['fp'] = fp; out['assoc'] = assoc; out['hyg'] = hyg

# ---------- use cases (Refined by from type 25) ----------
KW = [('Go-Around', 'GA'), ('Balked', 'GA'), ('Takeoff', 'TO'), ('Take-off', 'TO'), ('Landing', 'LDG'), ('Approach', 'APP'), ('Taxi', 'TAXI'), ('Climb', 'CLB'), ('Cruise', 'CRS'), ('Descent', 'DES'), ('Departure', 'DEP'), ('Engine Start', 'ENGST'), ('Shutdown', 'ENGSD')]
uc, fuc = {}, collections.defaultdict(list)
for api, v in J['acf'].items():
    fn = api2fn.get(int(api)) or api2fn.get(api)
    for r in v['up']:
        it = I.get(str(r[0]))
        if not it or it[1] != 25: continue
        k = str(r[0])
        if k not in uc:
            name = it[2].strip(); codes = re.findall(r'\(([A-Z]{2,5})(?:-SPRO)?\)', name); how = 'code' if codes else ''
            codes = [c for c in codes if c in PH or c in ('RTO', 'FLT')]
            if not codes and 'rejected' in name.lower(): codes = ['RTO']; how = 'kw'
            if not codes:
                codes = [c for w_, c in KW if w_.lower() in name.lower().replace('landing gear', 'gear')]; codes = list(dict.fromkeys(codes)); how = 'kw' if codes else ''
            if 'FLT' in codes: codes = ['TO', 'DEP', 'CLB', 'CRS', 'DES', 'APP', 'LDG']
            uc[k] = [it[0], name, it[3], codes, how, txt(it[4])[:320]]
        if fn and k not in fuc[fn]: fuc[fn].append(k)
out['uc'] = uc; out['fuc'] = fuc

# ---------- SoS allocation tree ----------
S = tree['sos']; byid = {s['id']: s for s in S}
def sset(s):
    while s and s['depth'] > 1: s = byid.get(s['parent'])
    return s
items, order = {}, []
for s in S:
    if s['type'] != 169: continue
    st_ = sset(s); m = re.search(r'\(([A-Z]+)\)', st_['name']) if st_ else None
    sysc = m.group(1) if m else ''
    km = re.match(r'^\s*(SubSYS|SubSys|SYS|EQUIP|CMP|ITM)\b', s['name']); kind = (km.group(1) if km else 'untyped').replace('SubSys', 'SubSYS')
    # nearest SOS ancestor
    p = byid.get(s['parent']); par = None
    while p:
        if p['type'] == 169: par = p['id']; break
        if p['depth'] <= 1: break
        p = byid.get(p['parent'])
    folder = byid.get(s['parent']); fname = folder['name'] if folder and folder['type'] == 32 else ''
    rp = s['f'].get('responsible_party$169'); wp = byid.get(rp) if rp else None
    up = J['sos'].get(str(s['id']), {}).get('up', [])
    acf, sysf, cnt = [], [], collections.Counter()
    for r in up:
        it = I.get(str(r[0]))
        if not it or r[2] != 11: continue
        if it[1] == 177:
            acf.append(api2fn.get(int(r[0])) or api2fn.get(str(r[0])) or it[0] + ' ' + it[2])
        elif it[1] == 113: sysf.append([it[0], it[2].strip(), r[0]])
        else: cnt[{67: 'acr', 86: 'sysr', 184: 'acfd', 165: 'doc'}.get(it[1], 'other')] += 1
    items[s['id']] = {'key': s['key'], 'name': s['name'].strip(), 'kind': kind, 'sys': sysc, 'par': par, 'folder': fname, 'depth': s['depth'],
                      'wp': [wp['key'], wp['name']] if wp else None, 'acf': sorted(set(acf), key=lambda x: [int(n) if n.isdigit() else n for n in re.findall(r'\d+|\D+', x)]), 'sysf': sysf, 'n': dict(cnt)}
    order.append(s['id'])
sets = []
for s in S:
    if s['type'] == 31 and s['depth'] == 1:
        m = re.search(r'\(([A-Z]+)\)', s['name'])
        if m: sets.append([m.group(1), s['name'], s['key'], s['id']])
out['sos'] = {'items': items, 'order': order, 'sets': sets, 'container': 515925, 'key': 'WR-CMP-648',
              'defs': {g['name']: [g['key'], txt(g['desc'])] for g in S if g['type'] == 168}}

# ---------- Genesys decomposition (parent number -> child numbers) ----------
F = SE['fns']; ch = collections.defaultdict(list)
for l in G['links']:
    if l['relationshipType'] == 'isDecomposedFrom' and l['sourceId'] in F and l['targetId'] in F:
        a, b = F[l['sourceId']]['n'], F[l['targetId']]['n']
        if a and b and b not in ch[a]: ch[a].append(b)
out['dec'] = {k: sorted(v) for k, v in ch.items()}
json.dump(out, open(SITE + 'ops.json', 'w'), separators=(',', ':'))
print('fp', len(fp), 'assoc', sum(1 for v in assoc.values() if v), 'uc', len(uc), 'fuc', len(fuc), 'sos', len(items), 'dec', len(ch), 'types', len(types))
print({k: (v['wavg'], v['name']) for k, v in PH.items()})
