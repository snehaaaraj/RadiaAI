"""Generate the build_data.py raw inputs for every catalog function from the Jama REST dump (rev2 of deployment 2).

Inputs:  raw2/jama_dump.json (Jama REST v1, project 46, browser pull 2026-12-10), raw2/tags.json (ACF tags, picklists),
         old raw files (rev5/rev6/rev8 raw) for Genesys and JASC, site se.json / ops.json / catalog.json for Genesys joins.
Output:  raw_all/*.json in the shapes build_data.py reads.
"""
import json, re, html, os, shutil, collections, sys

SNAP = '2026-12-11'
W = os.environ.get('FNAV_WORK', '/home/claude/w/')
SITE = os.environ.get('FNAV_SITE0', '/home/claude/fnav/site/')
OUT = W + 'raw_all/'
os.makedirs(OUT, exist_ok=True)
D = json.load(open(W + 'raw2/jama_dump.json'))
TG = json.load(open(W + 'raw2/tags.json'))
RECYCLE = set(json.load(open(W + 'raw2/recycle_ids.json')))  # everything under WR-CMP-251 RECYCLE (Jama container 474995), read 2026-12-10
I = {int(k): v for k, v in D['items'].items() if int(k) not in RECYCLE}
D['rels'] = [r for r in D['rels'] if r[1] not in RECYCLE and r[2] not in RECYCLE]
D['ftree'] = {k: [x for x in v if x not in RECYCLE] for k, v in D['ftree'].items() if int(k) not in RECYCLE}
D['tree'] = {k: [x for x in v if x not in RECYCLE] for k, v in D['tree'].items() if int(k) not in RECYCLE}
PICK = dict(D['pick']); PICK.update(TG['pk'])
TYPES = {int(k): v for k, v in D['types'].items()}
K = {}
for o in I.values():
    if o.get('k'):
        K.setdefault(o['k'], o)
SE = json.load(open(SITE + 'se.json'))
OPS = json.load(open(SITE + 'ops.json'))
CAT0 = json.load(open(SITE + 'catalog.json'))
_live = {o['k'] for o in I.values() if o.get('k')}
CAT0['fns'] = {n: r for n, r in CAT0['fns'].items() if r['key'] in _live}

def nm(o): return re.sub(r'\s+', ' ', html.unescape((o['f'].get('name') or '')).replace('\xa0', ' ')).strip()
def status(o):
    s = o['f'].get('status')
    return PICK.get(str(s), str(s)) if s is not None else None
def txt(h):
    if not h: return ''
    h = re.sub(r'<(br|/p|/li|/h\d|/tr)[^>]*>', '\n', h)
    h = re.sub(r'</t[dh]>', ' ', h)
    t = html.unescape(re.sub(r'<[^>]+>', '', h)).replace('\xa0', ' ').replace('​', '').replace('‑', '-')
    t = re.sub(r'[ \t]+', ' ', t)
    return re.sub(r'\n\s*\n+', '\n', t).strip()
def one(h): return re.sub(r'\s+', ' ', txt(h)).strip()
def tshort(t):
    s = TYPES.get(t, '')
    m = re.search(r'\(([^)]+)\)\s*$', s)
    return m.group(1) if m else s
def rat(o):
    return next((v for k, v in o['f'].items() if k.startswith('rationale')), '') or ''

# ---------------------------------------------------------------- Violet-shaped entity file (all Jama items in the dump)
ents = []
for o in I.values():
    if not o.get('k'): continue
    ents.append({'key': o['k'], 'externalId': str(o['id']), 'name': nm(o), 'updatedAt': (o.get('m') or SNAP)[:10] + 'T00:00:00Z',
                 'properties': {'Jama-Item-name': nm(o), 'Jama-Item-status': status(o), 'Jama-Item-itemType': TYPES.get(o['t'], str(o['t'])),
                                'Jama-Item-description': o['f'].get('description') or '', 'Jama-Item-rationale': rat(o),
                                'Jama-Item-projectId': o['k']}})
json.dump({'entities': ents}, open(OUT + 'violet_rest_all.json', 'w'))
by_t = collections.defaultdict(list)
for e, o in zip(ents, [o for o in I.values() if o.get('k')]):
    by_t[o['t']].append(e)
json.dump({'entities': by_t[177]}, open(OUT + 'violet_acf_all.json', 'w'))
json.dump({'entities': [e for t in (177, 184) for e in by_t[t] if e['name'].upper().startswith('FIGURE')]}, open(OUT + 'violet_figures_all.json', 'w'))
json.dump({'entities': [e for e in by_t[184] if re.search(r'Mechanism\s*-', e['name'])]}, open(OUT + 'violet_mech_all.json', 'w'))

# ---------------------------------------------------------------- relationships
up = collections.defaultdict(list); down = collections.defaultdict(list)
for rid, f, t, ty, sus in D['rels']:
    down[f].append((t, ty, sus)); up[t].append((f, ty, sus))
key = lambda i: (I.get(i) or {}).get('k')
typ = lambda i: (I.get(i) or {}).get('t')

# ---------------------------------------------------------------- per function
fn_of_acf = {}
for num, r in CAT0['fns'].items():
    fn_of_acf[r['key']] = num
acfd_by_fn = {}
for o in I.values():
    if o['t'] == 184 and o.get('k'):
        m = re.match(r'^Function Design:\s*(FN\.\d+\.\d+\.\d+)\b', nm(o))
        if m and not nm(o).upper().startswith('DELETE'):
            acfd_by_fn.setdefault(m.group(1), []).append(o)
FOLD = {'HMI Controls': 'c', 'Functional Inputs': 'i', 'Functional Outputs': 'o', 'Mechanisms': 'm'}
ftree = {int(k): v for k, v in D['ftree'].items()}
tree = {int(k): v for k, v in D['tree'].items()}
REL = {'_source': f'Jama REST v1 (project 46) read in a signed-in browser session on {SNAP}: items by type, all project relationships, ACFD folder trees',
       'functions': {}, 'uc_names': {}, 'sysf_down': {}, 'sysf_names_extra': {}, 'sysr_names_extra': {}, 'mechanism_jama': {}, 'mechanism_background': {},
       'not_pulled': 'Suspect-link state is carried on each relationship but not reviewed here.'}
IDP = {'_source': f'Jama REST v1 ACFD folder contents, {SNAP}', 'folders': {}, 'items': {}, 'text': {}}
TAILS = {'_source': 'Not needed: Jama REST returns full descriptions. References from the ACFD Reference Information field.', 'references': {}}
mech_name_re = re.compile(r'^(FN\.\d+\.\d+\.\d+)\s*Mechanism\s*-\s*([A-Za-z]+)')
mech_items = {}
for o in I.values():
    if o['t'] == 184 and o.get('k'):
        m = mech_name_re.match(nm(o))
        if m: mech_items.setdefault(m.group(1), []).append(o)
missing = []
for num, r in sorted(CAT0['fns'].items(), key=lambda kv: [int(x) for x in kv[0][3:].split('.')]):
    acf = K.get(r['key'])
    cands = acfd_by_fn.get(num, [])
    pref = [a['key'] for a in SE['fdc'].get(num, {}).get('acfd', [])]
    cands.sort(key=lambda o: (o['k'] not in pref, o['k']))
    if not acf or not cands:
        missing.append([num, 'no ACF' if not acf else 'no ACFD']); continue
    acfd = cands[0]
    par = acfd['p']
    folders = {}
    for cid in ftree.get(par, []):
        c = I.get(cid)
        if c and c['t'] == 32 and nm(c) in FOLD: folders[FOLD[nm(c)]] = c
    mf = folders.get('m')
    in_folder = [I[x] for x in ftree.get(mf['id'], [])] if mf else []
    in_folder = [o for o in in_folder if o['t'] == 184 and re.search(r'Mechanism', nm(o))]
    elsewhere = [o for o in mech_items.get(num, []) if o not in in_folder]
    kids = [I[x] for x in tree.get(acfd['id'], []) if x in I]
    fig_bad = next((o['k'] for o in kids if 'Behavior Allocation' in nm(o)), None) or next((x['key'] for x in SE['fdc'].get(num, {}).get('bad', [])), None)
    fig_idef = next((o['k'] for o in kids if 'IDEF0' in nm(o)), None) or next((x['key'] for x in SE['fdc'].get(num, {}).get('idef', [])), None)
    acrs = [key(f) for f, ty, s in up[acfd['id']] if typ(f) == 67 and ty == 18]
    acrs += [key(t) for t, ty, s in down[acf['id']] if typ(t) == 67 and key(t) not in acrs]
    sysf = [key(t) for t, ty, s in down[acfd['id']] if typ(t) == 113]
    acf_up = [key(f) for f, ty, s in up[acf['id']] if typ(f) in (25, 28) and key(f)]
    for f, ty, s in up[acf['id']]:
        if typ(f) in (25, 28): REL['uc_names'][key(f)] = nm(I[f])
    REL['functions'][num] = {
        'acf': acf['k'], 'acf_id': acf['id'], 'acfd': acfd['k'], 'acfd_id': acfd['id'], 'acfd_folder': (I.get(par) or {}).get('k'),
        'mech_folder': mf['k'] if mf else None, 'mech_folder_id': mf['id'] if mf else None,
        'mech_in_folder': [o['k'] for o in in_folder],
        'mech_named_elsewhere': [{'key': o['k'], 'parent': (I.get(o['p']) or {}).get('k') or str(o['p'])} for o in elsewhere],
        'figure_bad': fig_bad, 'figure_idef0': fig_idef,
        'acfd_up_acr': [a for a in acrs if a], 'acfd_down_sysf': sysf, 'acf_up': acf_up,
        'acf_up_source': f'Jama relationships (Refined by, Caused by), REST v1, {SNAP}'}
    if len(cands) > 1: REL['functions'][num]['mech_moved_note'] = 'More than one "Function Design" item names ' + num + ': ' + ', '.join(o['k'] for o in cands) + '; the page uses ' + acfd['k'] + '.'
    for o in in_folder + elsewhere:
        REL['mechanism_jama'][o['k']] = {'jama_id': o['id'], 'modified': (o.get('m') or '')[:10]}
        bg = txt(o['f'].get('reference_information$184') or '')
        bg = re.sub(r'^\s*DESIGN BACKGROUND INFORMATION:\s*', '', bg).strip()
        if bg: REL['mechanism_background'][o['k']] = re.sub(r'\s+', ' ', bg)
    IDP['folders'][num] = {r_: [folders[r_]['id'], folders[r_]['k']] for r_ in 'cio' if r_ in folders}
    IDP['items'][num] = {}
    for r_ in 'cio':
        lst = []
        if r_ in folders:
            for x in ftree.get(folders[r_]['id'], []):
                o = I.get(x)
                if not o or o['t'] == 32: continue
                lst.append([o['id'], o['k'], nm(o), o['t'], o.get('g')])
                IDP['text'][o['k']] = [one(o['f'].get('description')), (o.get('m') or '')[:10]]
        IDP['items'][num][r_] = lst
    ref = txt(acfd['f'].get('reference_information$184') or '')
    ref = re.sub(r'https?://\S+', '', ref)
    ref = re.sub(r'^\s*REFERENCES:\s*', '', ref).strip()
    TAILS['references'][acfd['k']] = re.sub(r'\s+', ' ', ref).replace(' ATA References', '. ATA References').replace('.. ATA', '. ATA').strip(' .')
for _, sk in [(0, k) for f in REL['functions'].values() for k in f['acfd_down_sysf']]:
    o = K.get(sk)
    if not o: continue
    d = {'sysr': [], 'sysfd': [], 'other': []}
    for t, ty, s in down[o['id']]:
        if typ(t) == 86: d['sysr'].append(key(t))
        elif typ(t) == 185: d['sysfd'].append(key(t))
        elif key(t): d['other'].append(key(t))
    for f, ty, s in up[o['id']]:
        if typ(f) == 185 and key(f) not in d['sysfd']: d['sysfd'].append(key(f))
    REL['sysf_down'][sk] = d
json.dump(REL, open(OUT + 'jama_rel.json', 'w'))
json.dump(IDP, open(OUT + 'idef0_params.json', 'w'))
json.dump(TAILS, open(OUT + 'acfd_tails.json', 'w'))

# ---------------------------------------------------------------- Genesys joins from se.json (Violet 2026-12-04) and ops.json decomposition
fv = {v['n']: k for k, v in SE['fns'].items() if v.get('n')}
GL, GE = {}, {}
sysno = {s[0]: s[1] for s in SE['systems']}
for num in REL['functions']:
    vid = fv.get(num)
    g = {'id': vid, 'puid': CAT0['fns'][num]['key'], 'performedBy_abbr': CAT0['fns'][num].get('gperf', []), 'children': {}, 'inputs': [], 'outputs': []}
    if vid:
        for iid, it in SE['items'].items():
            if vid in it.get('co', []) or vid in it.get('ctl', []): g['inputs'].append(iid)
            if vid in it.get('pr', []): g['outputs'].append(iid)
            if iid in g['inputs'] or iid in g['outputs']:
                GE[iid] = {'num': it['n'], 'name': it['nm'], 'type': it.get('t'), 'desc': it.get('d') or '', 'asot': it.get('asot')}
    for ch in OPS['dec'].get(num, []):
        cv = fv.get(ch); cs = SE['fns'][cv]['s'] if cv else None
        cid = 'F:' + ch
        GE[cid] = {'num': ch, 'name': SE['fns'][cv]['nm'] if cv else ch}
        perf = []
        if cs:
            GE['S:' + cs] = {'num': sysno.get(cs, ''), 'name': cs}; perf = ['S:' + cs]
        g['children'][cid] = perf
    GL[num] = g
json.dump(GL, open(OUT + 'genesys_links.json', 'w'))
json.dump(GE, open(OUT + 'genesys_entities.json', 'w'))
asot = {}
for iid, it in SE['items'].items():
    a = it.get('asot')
    o = I.get(int(a)) if a and str(a).isdigit() else None
    if o: asot[it['n']] = [o['k'], o.get('g'), nm(o), o.get('p')]
json.dump({'_source': 'Genesys Item ASOT Link (se.json, Violet 2026-12-04) joined to Jama REST items ' + SNAP, 'map': asot}, open(OUT + 'asot_links.json', 'w'))
lib = {o['g']: [o['k'], str(o['id']), nm(o)] for o in I.values() if o.get('k', '').startswith('WR-ADD') and o.get('g')}
json.dump(lib, open(OUT + 'library_items.json', 'w'))

# ---------------------------------------------------------------- requirement trace (ACR, SYSR)
RQ = {'_source': f'Jama REST v1 relationships, project 46, {SNAP}', 'reltypes': {'4': 'Related to', '5': 'Dependent on', '10': 'Caused by', '11': 'Allocated to', '12': 'Validated By', '13': 'Verified By', '14': 'Satisfied By', '15': 'Compliance Showing for', '17': 'Reference for', '18': 'Refined by', '19': 'Confirmed by', '26': 'Associated with', '34': 'Standard For'},
      'items': {}, 'acr': {}, 'sysrUp': {}, 'sysrDown': {}}
def addit(i):
    o = I.get(i)
    if o and o.get('k'): RQ['items'][o['k']] = [o['id'], tshort(o['t']), nm(o)]
acr_keys = {a for f in REL['functions'].values() for a in f['acfd_up_acr']}
for ak in acr_keys:
    o = K.get(ak)
    if not o: continue
    lst = []
    for t, ty, s in down[o['id']]:
        if key(t): lst.append([key(t), ty, s]); addit(t)
    for f, ty, s in up[o['id']]:
        if key(f) and typ(f) not in (177,): lst.append([key(f), ty, s]); addit(f)
    RQ['acr'][ak] = lst
sysr_keys = {k for d in REL['sysf_down'].values() for k in d['sysr']} | {k for v in RQ['acr'].values() for k, t, s in v if k.startswith('WR-SYSR')}
for sk in sysr_keys:
    o = K.get(sk)
    if not o: continue
    u = [[key(f), ty, s] for f, ty, s in up[o['id']] if key(f) and typ(f) != 113]
    dn = [[key(t), ty, s] for t, ty, s in down[o['id']] if key(t)]
    for f, ty, s in up[o['id']]: addit(f)
    for t, ty, s in down[o['id']]: addit(t)
    if u: RQ['sysrUp'][sk] = u
    if dn: RQ['sysrDown'][sk] = dn
json.dump(RQ, open(OUT + 'reqtrace.json', 'w'))

# ---------------------------------------------------------------- upstream items (UC/CR)
UPI = {}
for k in REL['uc_names']:
    o = K.get(k)
    if o: UPI[k] = {'jamaId': o['id'], 'name': nm(o), 'type': TYPES.get(o['t'], ''), 'status': status(o), 'project': o.get('proj') or 46}
json.dump(UPI, open(OUT + 'upstream_items.json', 'w'))

# ---------------------------------------------------------------- copies (Genesys, BAD, JASC)
for src, dst in [('in/rev5/raw/bad_alloc.json', 'bad_alloc.json'), ('in/rev8/raw/jasc_defs.json', 'jasc_defs.json'),
                 ('in/rev5/raw/violet_gen_fn_all.json', 'violet_gen_fn_all.json'), ('in/rev5/raw/genesys_fn0_rel.json', 'genesys_fn0_rel.json'),
                 ('in/rev5/raw/genesys_performers.json', 'genesys_performers.json')]:
    shutil.copy(W + src, OUT + dst)
print('functions', len(REL['functions']), 'missing', missing)
print('acr', len(RQ['acr']), 'sysf', len(REL['sysf_down']), 'sysr', len(sysr_keys), 'lib', len(lib), 'asot', len(asot), 'upstream', len(UPI))
c = collections.Counter(len(v['mech_in_folder']) for v in REL['functions'].values()); print('mech in folder counts', dict(c))
print('no folders', [n for n, v in IDP['folders'].items() if not v])
