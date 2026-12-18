"""Per-system maturity evidence for the dashboard and for agents (metrics.json).
usage: python3 build_sysmat.py <site dir>   (reads <site>/data.json, <site>/se.json, raw2/jama_dump.json, raw2/tags.json, raw2/pick_sysalloc.json, raw2/jira_arch_threads.json)
Every metric is a count from the 2026-12-10 Jama snapshot (RECYCLE excluded) or data.json; nothing is scored by hand."""
import json, sys, collections, re, datetime, os
W = os.environ.get('FNAV_WORK', '/home/claude/w/')
site = sys.argv[1]
D = json.load(open(W + 'raw2/jama_dump.json'))
REC = set(json.load(open(W + 'raw2/recycle_ids.json')))
I = {int(k): v for k, v in D['items'].items() if int(k) not in REC}
PK = json.load(open(W + 'raw2/tags.json'))['pk']; PK.update(json.load(open(W + 'raw2/pick_sysalloc.json')))
N = json.load(open(site + '/data.json')); SE = json.load(open(site + '/se.json')); JT = json.load(open(W + 'raw2/jira_arch_threads.json'))
F = lambda v, k: (v.get('f') or {}).get(k)
nm = lambda v: F(v, 'name') or ''
REL = [r for r in D['rels'] if r[1] in I and r[2] in I]
T = {k: v['t'] for k, v in I.items()}
up = collections.defaultdict(set); dn = collections.defaultdict(set)
for r in REL: dn[r[1]].add(r[2]); up[r[2]].add(r[1])

GEN = [s[0] for s in SE['systems']]
# Jama SYSF prefix -> Genesys system, only where a Jama picklist names the parent system (raw2/pick_sysalloc.json)
PREFIX_MAP = {'BAMS': 'AMS', 'ECS': 'AMS'}
sysOf = lambda name: (re.match(r'^\[?([A-Z]+)\.FN', name.strip()) or [None, ''])[1]
sysf = {k: v for k, v in I.items() if v['t'] == 113}
sfSys = {k: sysOf(nm(v)) for k, v in sysf.items()}
# SYSR -> system through its SYSF parent(s)
sysr = {k: v for k, v in I.items() if v['t'] == 86}
srSys = {}
for k in sysr:
    ss = {sfSys[u] for u in up[k] if u in sysf and sfSys[u]}
    if len(ss) == 1: srSys[k] = ss.pop()
# SySFD -> system: related SYSF/SYSR system, else "(SYS)" in the name, else exact SYSF-name match
sysfd = {k: v for k, v in I.items() if v['t'] == 185}
byName = {re.sub(r'^\[?[A-Z]+\.FN[\d.]*\s*', '', nm(v)).strip().lower(): sfSys[k] for k, v in sysf.items()}
sdSys, sdHow, sdFn = {}, collections.Counter(), {}
FOLD = {}
for key, ids in json.load(open(W + 'raw2/sysfd_folders.json'))['by'].items():
    g, fn, fg, top = key.split('|')
    for i in ids: FOLD[i] = (g == '1', fn, fg, {'ELECTRICAL POWER SYSTEM': 'EPS', 'AUXILIARY POWER - APU': 'APU', 'LANDING SYSTEM': 'LAND'}.get(top, ''))
# a function-design folder counts for a SYSF only when its FG group matches the SYSF number (LAND.FG.2/.3 hold copied LAND.FN.1.x / EPS.FN.6.5 folders)
copied = set()
for k, v in sysfd.items():
    fo = FOLD.get(v['p'])
    if fo and fo[0]: sdHow['glossary (not a design)'] += 1; sdSys[k] = None; continue
    if fo and (fo[2] or fo[3]):
        s0 = fo[2].split('.')[0] if fo[2] else fo[3]; sdSys[k] = s0; sdHow['folder'] += 1
        if fo[1] and fo[2] and fo[1].split('.FN.')[0] == fo[2].split('.FG.')[0] and fo[1].split('.FN.')[1].split('.')[0] == fo[2].split('.FG.')[1]: sdFn[k] = fo[1]
        elif fo[1]: copied.add(fo[2] + ' > ' + fo[1])
        continue
for k, v in sysfd.items():
    if k in sdSys: continue
    rel = {sfSys.get(x) or srSys.get(x) for x in up[k] | dn[k]} - {None, ''}
    m = re.search(r'\(([A-Z]{2,6})\)', nm(v)); bn = byName.get(nm(v).strip().lower())
    if len(rel) == 1: sdSys[k] = rel.pop(); sdHow['relationship'] += 1
    elif m: sdSys[k] = m[1]; sdHow['(SYS) in name'] += 1
    elif bn: sdSys[k] = bn; sdHow['SYSF name match'] += 1
    else: sdHow['unassigned'] += 1
numOf = {k: (re.match(r'^\s*\[?([A-Z]+\.FN\.[\d.]+?)\.?\s', nm(v)) or [None, ''])[1] for k, v in sysf.items()}
sdNums = set(sdFn.values())
sfWithSd = {u for k in sysfd for u in up[k] | dn[k] if u in sysf} | {k for k, n in numOf.items() if n and n in sdNums}

# aircraft-function side (data.json)
fnBy = collections.defaultdict(set); mechDef = collections.defaultdict(set); acfdRdy = collections.defaultdict(set)
for f in N['functions']:
    ss = {m['system'] for m in f['mechanisms']} | set(f['genesys']['performers']) | ({a['system'] for a in f['bad']['alloc']} if f.get('bad') else set()) | {N['sysf'][x]['system'] for x in f['sysfLinks'] if x in N['sysf'] and N['sysf'][x]['system']}
    for s in ss:
        fnBy[s].add(f['fn'])
    for m in f['mechanisms']:
        if not m.get('template') and m.get('inFolder'): mechDef[m['system']].add(f['fn'])
        if m['status'] in ('SoS Review Complete', 'Approved'): acfdRdy[m['system']].add(f['fn'])
linked = {x for f in N['functions'] for x in f['sysfLinks']}
keyOf = {k: v.get('k') for k, v in I.items()}

def pick(x): return PK.get(str(x))
# SoS Allocations (ops.json, Jama WR-CMP-648): top-level SYS = depth 2; lower SYS mapped to a Jama SYSF prefix by the
# abbreviation in parentheses, else by a keyword that every SYSF of that prefix carries.
OPS = json.load(open(site + '/ops.json'))['sos']['items']
TOP = [v['sys'] for v in OPS.values() if v['kind'] == 'SYS' and v['depth'] == 2]
KEYW = {'Fuselage Stairs System': ('STAIR', 'Stair'), 'Crew Supplemental Oxygen System': ('OXYGEN', 'Oxygen')}
CHILD, CHOW = {}, {}
for v in OPS.values():
    if v['kind'] != 'SYS' or v['depth'] == 2: continue
    m = re.search(r'\(([A-Z]{2,6})\)\s*$', v['name'])
    nm0 = re.sub(r'^SYS:\s*(?:[A-Z]+ - )?', '', v['name'])
    if m: CHILD[m[1]] = v['sys']; CHOW[m[1]] = f"{v['key']} {v['name']}"
    elif nm0 in KEYW:
        pre, kw = KEYW[nm0]
        if all(kw.lower() in nm(sysf[k]).lower() for k, x in sfSys.items() if x == pre): CHILD[pre] = v['sys']; CHOW[pre] = f"{v['key']} {v['name']} (every {pre} SYSF name contains '{kw}')"
rows = []
allsys = sorted(set(GEN) | {s for s in sfSys.values() if s} | set(fnBy), key=lambda s: (s not in GEN, s))
for s in allsys:
    fs = [k for k, v in sfSys.items() if v == s]; rs = [k for k, v in srSys.items() if v == s]
    fdalSet = [k for k in fs if pick(F(sysf[k], 'fdal$113')) not in (None, 'TBD')]
    alloc = [k for k in fs if [x for x in (F(sysf[k], 'subsystem_allocation$113') or []) if pick(x) != 'TBD']]
    appr = [k for k in fs if pick(F(sysf[k], 'status')) == 'Approved' or F(sysf[k], 'status') == 293]
    fromAc = [k for k in fs if keyOf[k] in linked]
    traced = [k for k in rs if any(T[u] == 67 for u in up[k]) or (F(sysr[k], 'derived_requirement$86') and (F(sysr[k], 'rationale$86') or '').strip())]
    vv = [k for k in rs if [x for x in (F(sysr[k], 'verification_method$86') or []) if pick(x) != 'Undetermined']]
    sd = [k for k, v in sdSys.items() if v == s]
    if not s or (s not in GEN and not fs): continue
    rows.append(dict(sys=s, genesys=s in GEN, mapsTo=CHILD.get(s, ''), _sets=dict(fns=fnBy[s], mech=mechDef[s], rev=acfdRdy[s]),
        aad=dict(fns=len(fnBy[s]), mech=len(mechDef[s]), rev=len(acfdRdy[s])),
        sld=dict(sysf=len(fs), fdal=len(fdalSet), alloc=len(alloc), appr=len(appr), fromAc=len(fromAc), sysr=len(rs), traced=len(traced), vv=len(vv)),
        sad=dict(sysfd=len(sd), sfWithSd=len({numOf[k] or keyOf[k] for k in fs if k in sfWithSd})),
        nums=dict(distinct=len({numOf[k] or keyOf[k] for k in fs}), dup=sorted(n for n, c in collections.Counter(numOf[k] for k in fs if numOf[k]).items() if c > 1))))

byS = {r['sys']: r for r in rows}
def agg(t):
    parts = [t] + sorted(k for k, v in CHILD.items() if v == t and k in byS)
    rs = [byS[p] for p in parts if p in byS]
    if not rs: return None
    o = dict(sys=t, parts=parts, sos=True,
      aad={k: len(set().union(*[r['_sets'][k] for r in rs])) for k in ('fns', 'mech', 'rev')},
      sld={k: sum(r['sld'][k] for r in rs) for k in rs[0]['sld']}, sad={k: sum(r['sad'][k] for r in rs) for k in rs[0]['sad']},
      nums=dict(distinct=sum(r['nums']['distinct'] for r in rs), dup=sorted(set().union(*[r['nums']['dup'] for r in rs]))))
    return o
TOPROWS = [x for x in (agg(t) for t in TOP) if x]
SUBROWS = [dict({k: v for k, v in byS[p].items() if k != '_sets'}, parent=c) for p, c in CHILD.items() if p in byS]
UNPLACED = [dict(sys=r['sys'], sysf=r['sld']['sysf'], sysr=r['sld']['sysr'], genesys=r['genesys']) for r in rows if r['sys'] not in TOP and r['sys'] not in CHILD]
METRICS = [
 # id, thread, objective (thread page row), state the criterion belongs to, label, numerator, denominator, definition
 ['AAD-M1', 'SEI-2242', 'Aircraft Functional Architecture', 'DRAFT', 'Aircraft functions on the system', 'aad.fns', None, 'Aircraft functions that name the system through a mechanism item, a behavior allocation diagram row, a Genesys performer or an ACFD link to one of its SYSFs.'],
 ['AAD-M2', 'SEI-2242', 'Aircraft Functional Architecture', 'DRAFT', 'Mechanism defined', 'aad.mech', 'aad.fns', 'Of those functions, how many have a non-template mechanism item for the system inside the ACFD mechanism folder ("Mechanisms Defined").'],
 ['AAD-M3', 'SEI-2242', 'Aircraft Functional Architecture', 'PRELIMINARY', 'Mechanism confirmed by system lead', 'aad.rev', 'aad.fns', 'Functions whose mechanism item for the system has status SoS Review Complete or Approved (PRELIMINARY: confirmed with System Leads, ACFD review sign-off). ACFDs: 104 Ready for Review, 2 Draft, none Approved.'],
 ['SLD-M1', 'SEI-2886', 'System Function Definitions', 'DRAFT', 'System functions (SYSF)', 'sld.sysf', None, 'SYSF items whose name carries the system prefix (e.g. EPS.FN.x).'],
 ['SLD-M2', 'SEI-2886', 'System Function Definitions', 'DRAFT', 'Top-level FDAL captured', 'sld.fdal', 'sld.sysf', 'SYSF with FDAL set to a value other than TBD.'],
 ['SLD-M3', 'SEI-2886', 'System Function Definitions', 'DRAFT', 'Allocated to system elements', 'sld.alloc', 'sld.sysf', 'SYSF with Subsystem Allocation set to a value other than TBD ("preliminary allocation of system-level functions to system elements").'],
 ['SLD-M4', 'SEI-2886', 'System Function Definitions', 'DRAFT', 'Covers allocated aircraft behavior', 'sld.fromAc', 'sld.sysf', 'SYSF linked from an aircraft function ACFD. A count of linked SYSFs, not of covered behaviors [ASSUMPTION: proxy].'],
 ['SLD-M5', 'SEI-2886', 'System Function Definitions', 'DRAFT', 'SYSF Approved', 'sld.appr', 'sld.sysf', 'SYSF status Approved ("reviewed and mutually agreed").'],
 ['SLD-M6', 'SEI-2886', 'System Requirements Definition', 'DRAFT', 'System requirements (SYSR)', 'sld.sysr', None, 'SYSR items under exactly one system through their SYSF parent.'],
 ['SLD-M7', 'SEI-2886', 'System Requirements Definition', 'DRAFT', 'Traced or derived with rationale', 'sld.traced', 'sld.sysr', 'SYSR with an ACR upstream, or Derived = true with Rationale filled.'],
 ['SLD-M8', 'SEI-2886', 'Validation & Verification', 'DRAFT', 'Primary V&V method identified', 'sld.vv', 'sld.sysr', 'SYSR with a Verification Method other than Undetermined.'],
 ['SAD-M1', 'SEI-2900', 'System Functional Design', 'DRAFT', 'Functional design items (SySFD)', 'sad.sysfd', None, 'SySFD items assigned to the system by relationship, "(SYS)" in the name, or an exact SYSF-name match.'],
 ['SAD-M2', 'SEI-2900', 'System Functional Design', 'DRAFT', 'SYSF numbers with a functional design', 'sad.sfWithSd', 'nums.distinct', 'Distinct SYSF numbers with a SySFD design folder named for them (FG group matching), or a SySFD related to the SYSF. Folders copied under another FG group are not counted.'],
 ['SAD-M3', 'SEI-2900', 'System Physical Architecture', 'DRAFT', 'Physical architecture', None, None, 'Not measured: no physical-architecture source in the snapshot.'],
]
SHORT = {'AAD-M1': 'Functions', 'AAD-M2': 'Mech. defined', 'AAD-M3': 'Lead confirmed', 'SLD-M1': 'SYSF', 'SLD-M2': 'FDAL', 'SLD-M3': 'Allocated', 'SLD-M4': 'From ACFD', 'SLD-M5': 'Approved', 'SLD-M6': 'SYSR', 'SLD-M7': 'Traced', 'SLD-M8': 'V&V method', 'SAD-M1': 'SySFD', 'SAD-M2': 'Designed', 'SAD-M3': 'Physical'}
snap = SE['meta']['snapshot'] if isinstance(SE['meta'].get('snapshot'), str) else '2026-12-10'
out = dict(schema='radia.windrunner.sysmaturity/1', generated=datetime.date.today().isoformat(), snapshot=dict(jama='2026-12-11', jira=JT['pulled'], confluence=JT['pulled']),
  thresholds='None. Counts and ratios only; pass/fail thresholds per maturity state are not defined on the thread pages [PROPOSED: set them on each page].',
  threads=JT['threads'], metrics=[dict(zip(['id', 'thread', 'objective', 'state', 'label', 'num', 'den', 'def'], m), short=SHORT[m[0]]) for m in METRICS],
  systems=TOPROWS, sub=SUBROWS, unplaced=UNPLACED, sosTop=dict(source='Jama SOS ALLOCATIONS WR-CMP-648 (pulled 2026-12-07): SYS items at depth 2', systems=TOP), childOf=dict(map=CHILD, how=CHOW), sdAssign=dict(sdHow), sdCopied=sorted(copied), 
  noPrefix=sum(1 for v in sfSys.values() if not v), fnOnlySys=sorted(s for s in fnBy if s not in GEN and s not in {r['sys'] for r in rows}))
json.dump(out, open(site + '/sysmat.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(TOP); print(CHILD); print(UNPLACED); [print(r['sys'], r['parts'], r['aad'], r['sld']['sysf'], r['sad']) for r in TOPROWS]
