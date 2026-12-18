"""Rebuild se.json fdc (AMMP 02 function data checks) and fmeta from the Jama REST dump of 2026-12-10.
Same rules as rev11 build_fn.py, with FD3 (FDAL), AR3 (stakeholder trace) and AR4 (ACR allocation) now computed from Jama fields and relationships.
usage: python3 update_fdc.py <se.json in> <catalog.json> <se.json out>
"""
import json, re, html, collections, sys, os
SE = json.load(open(sys.argv[1])); CAT = json.load(open(sys.argv[2]))
W = os.environ.get('FNAV_WORK', '/home/claude/w/')
D = json.load(open(W + 'raw2/jama_dump.json')); TG = json.load(open(W + 'raw2/tags.json'))
RECYCLE = set(json.load(open(W + 'raw2/recycle_ids.json')))
D['rels'] = [r for r in D['rels'] if r[1] not in RECYCLE and r[2] not in RECYCLE]
I = {int(k): v for k, v in D['items'].items() if int(k) not in RECYCLE}; PICK = dict(D['pick']); PICK.update(TG['pk'])
K = {o['k']: o for o in I.values() if o.get('k')}
nm = lambda o: re.sub(r'\s+', ' ', html.unescape(o['f'].get('name') or '').replace('\xa0', ' ')).strip()
st = lambda o: PICK.get(str(o['f'].get('status')), None) if o['f'].get('status') is not None else None
pk = lambda v: PICK.get(str(v), str(v))
up = collections.defaultdict(list); down = collections.defaultdict(list)
for rid, f, t, ty, s in D['rels']:
    down[f].append((t, ty)); up[t].append((f, ty))
ACRRX = re.compile(r'^\s*FN[\s.]?(\d+\.\d+\.\d+)\s*[-–]\s*\[?\s*(\d+)\b')

acf = {}
for num, r in CAT['fns'].items():
    o = K.get(r['key'])
    if not o: continue
    tags = TG['tags'].get(r['key']) or []
    pris = sorted(int(t.split()[-1]) for t in tags if re.fullmatch(r'CP Priority \d', t))
    fd = o['f'].get('fdal$177')
    acf[num] = dict(st=st(o), pri=pris[0] if pris else None, pris=pris, tags=tags, fdal=pk(fd) if fd is not None else None, id=o['id'])

acfd = collections.defaultdict(list); figs = collections.defaultdict(lambda: dict(bad=[], idef=[]))
for o in I.values():
    if o['t'] != 184 or not o.get('k'): continue
    n = nm(o)
    if n.upper().startswith('DELETE'): continue
    m = re.match(r'^Function Design:\s*FN[\s.]?(\d+\.\d+\.\d+)\b', n)
    if m: acfd['FN.' + m.group(1)].append(dict(key=o['k'], api=str(o['id']), st=st(o)))
    if n.upper().startswith('FIGURE') and 'RESERVED' not in n.upper():
        m = re.search(r'FN[\s.]?(\d+\.\d+\.\d+)(?:-\d+)?\s', n + ' ')
        if m:
            k = 'FN.' + m.group(1)
            if 'Behavior Allocation' in n: figs[k]['bad'].append(dict(key=o['k'], api=str(o['id'])))
            elif 'IDEF0' in n: figs[k]['idef'].append(dict(key=o['k'], api=str(o['id'])))

acrs = collections.defaultdict(list)
for o in I.values():
    if o['t'] != 67 or not o.get('k'): continue
    n = nm(o)
    if n.upper().startswith('DELETE'): continue
    m = ACRRX.match(n)
    if not m: continue
    vm = o['f'].get('verification_method$67') or []
    vm = [pk(v) for v in (vm if isinstance(vm, list) else [vm])]
    vm = [v for v in vm if v and v not in ('Undetermined', 'TBD', 'N/A', 'NA')]
    ratv = re.sub(r'<[^>]+>|&nbsp;|\s', '', o['f'].get('rationale$67') or '')
    plr = [K2 for K2 in (I.get(f) for f, ty in up[o['id']]) if K2 and K2['t'] == 45]
    sos = [K2 for K2 in (I.get(t) for t, ty in down[o['id']] if ty == 11) if K2 and K2['t'] == 169] + \
          [x for x in (t for t, ty in down[o['id']] if ty == 11) if x not in I]
    acrs['FN.' + m.group(1)].append(dict(key=o['k'], api=str(o['id']), b=m.group(2).zfill(2), st=st(o), rat=bool(ratv), vm=vm,
                                        plr=len(plr), sos=len(sos)))

PAST_DRAFT = {'Ready for SoS Review', 'SoS Review in Progress', 'SoS Review In Progress', 'SoS Review Complete',
              'Ready for Stakeholder Review', 'Ready for Review', 'Ready For Formal Review', 'Under Formal Review', 'Approved', 'Peer Review'}
NOFDAL = {None, 'TBD', 'N/A', 'NA', 'Unassigned'}
fdc = {}
for num, r in CAT['fns'].items():
    a = acf.get(num, {})
    beh = [b[0] for b in r['beh']]
    A = acrs.get(num, [])
    covered = sorted({x['b'] for x in A} & set(beh)); missing = [b for b in beh if b not in covered]
    mech = r['mech']; filled = [m['system'] for m in mech if m['filled']]
    ck = {
        'FD1': 'pass' if beh else 'fail',
        'FD2': 'pass' if a.get('pri') else 'fail',
        'FD3': 'pass' if a.get('fdal') not in NOFDAL else 'fail',
        'FD4': 'pass' if mech else 'fail',
        'FD5': 'pass' if figs[num]['bad'] else 'fail',
        'FD6': 'pass' if filled else ('fail' if mech else 'na'),
        'FD7': 'pass' if r['gperf'] else 'fail',
        'FD8': 'pass' if (a.get('st') in PAST_DRAFT) else 'fail',
        'FX1': 'pass' if acfd.get(num) else 'fail',
        'FX2': 'pass' if figs[num]['idef'] else 'fail',
        'AR1': 'na' if not beh else ('pass' if not missing else 'fail'),
        'AR2': 'na' if not A else ('pass' if all(x['rat'] for x in A) else 'fail'),
        'AR3': 'na' if not A else ('pass' if all(x['plr'] or x['rat'] for x in A) else 'fail'),
        'AR4': 'na' if not A else ('pass' if all(x['sos'] for x in A) else 'fail'),
        'VV1': 'na' if not A else ('pass' if all(x['vm'] for x in A) else 'fail'),
    }
    pri = a.get('pri')
    ok = lambda c: ck[c] in ('pass', 'na')
    draft = ok('FD1') and ok('AR1') and ok('AR2') and ok('AR3') and ok('VV1') and (ok('FD4') if pri in (1, 2) else True) and bool(A)
    prelim = draft and ok('FD4') and ok('FD2')
    fdc[num] = dict(pri=pri, pris=a.get('pris', []), fdal=a.get('fdal'), st=a.get('st') or r['status'], beh=len(beh), mech=[[m['system'], m['filled']] for m in mech],
                    gperf=r['gperf'], acfd=acfd.get(num, []), bad=figs[num]['bad'], idef=figs[num]['idef'], acfKey=r['key'],
                    acr=dict(n=len(A), cov=covered, miss=missing, rat=sum(x['rat'] for x in A), vv=sum(bool(x['vm']) for x in A),
                             plr=sum(bool(x['plr']) for x in A), sos=sum(bool(x['sos']) for x in A),
                             st=dict(collections.Counter(x['st'] or '?' for x in A)),
                             keys=[x['key'] for x in A], norat=[x['key'] for x in A if not x['rat']], novv=[x['key'] for x in A if not x['vm']],
                             noplr=[x['key'] for x in A if not x['plr'] and not x['rat']], plrrat=sum(bool(x['plr'] or x['rat']) for x in A), nosos=[x['key'] for x in A if not x['sos']]),
                    ck=ck, draft=draft, prelim=prelim)
SE['fdc'] = fdc
SE['fmeta']['notes'] = [n for n in SE['fmeta']['notes'] if not n.startswith('Items under WR-CMP-251')] + ['Items under WR-CMP-251 RECYCLE (Jama 474995) are excluded, with every relationship that touches them.']
SE['fmeta']['sources'] = ['Jama ACF, ACR, ACFD and FIGURE items, ACF tags, FDAL field and all project relationships read through Jama REST v1 in a signed-in browser session on 2026-12-11 (delta over the 2026-12-10 read: items modified since, all relationships, all ACF tags)',
                          'Genesys function decomposition and performers from the FN.0 pull of 2026-12-03',
                          'Criteria: AMMP thread 02 - Aircraft Level Definition (Confluence SEI 448823376, version 97), Draft and Preliminary columns']
SE['fmeta']['notes'] = [n for n in SE['fmeta']['notes'] if not n.startswith('FDAL and SAL') and not n.startswith('Stakeholder-need trace') and not n.startswith('AR3:') and not n.startswith('FD3 reads') and not n.startswith('AR4:')] + [
    'FD3 reads the Jama ACF FDAL field; TBD, N/A and Unassigned count as not captured.',
    'AR3: an ACR passes when a Program Level Requirement (PLR) item, the stakeholder-need item type, is upstream of it, or when its Rationale field is filled; with Rationale present no PLR trace is needed (both rulings by Brandon, 2026-12-10).',
    'AR4: an ACR counts as preliminarily allocated when it has a Jama "Allocated to" relationship to an SOS Allocation item.']
json.dump(SE, open(sys.argv[3], 'w'), separators=(',', ':'))
c = collections.Counter
print('fdc', len(fdc), 'priority', c(v['pri'] for v in fdc.values()))
for k in ['FD1', 'FD2', 'FD3', 'FD4', 'FD5', 'FD6', 'FD7', 'FD8', 'FX1', 'FX2', 'AR1', 'AR2', 'AR3', 'AR4', 'VV1']:
    print(k, dict(c(v['ck'][k] for v in fdc.values())))
print('draft', c(v['draft'] for v in fdc.values()), 'prelim', c(v['prelim'] for v in fdc.values()))
print('fdal values', c(v['fdal'] for v in fdc.values()))
