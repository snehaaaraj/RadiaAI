"""Build the snapshot data file for the function navigator prototype.

Inputs (raw/): Violet Explore exports of Jama items, Jama relationship lists,
Genesys relationship lists and hydrated Genesys entities.
Output: data.json
"""
import json, re, html
from html.parser import HTMLParser

RAW = 'raw/'
JAMA_URL = 'https://radia.jamacloud.com/perspective.req#/items/{}?projectId=46'

def load_violet(fn):
    d = json.load(open(RAW + fn))
    return {e['key']: e for e in d['entities']}

V = {}
for f in ['violet_fn31_p1.json', 'violet_fn791.json', 'violet_sysf_eps.json', 'violet_sysr_eps.json']:
    V.update(load_violet(f))
REL = json.load(open(RAW + 'jama_rel.json'))
GL = json.load(open(RAW + 'genesys_links.json'))
GE = json.load(open(RAW + 'genesys_entities.json'))

def txt(h):
    if not h:
        return ''
    h = re.sub(r'<(br|/p|/li|/h\d|/tr)[^>]*>', '\n', h)
    h = re.sub(r'</t[dh]>', ' ', h)
    t = html.unescape(re.sub(r'<[^>]+>', '', h)).replace('\xa0', ' ').replace('​', '')
    t = re.sub(r'[ \t]+', ' ', t)
    return re.sub(r'\n\s*\n+', '\n', t).strip()

def one_line(h):
    return re.sub(r'\s+', ' ', txt(h)).strip()

def item(key):
    e = V.get(key)
    if not e:
        return None
    p = e['properties']
    return {
        'key': key, 'jamaId': int(e['externalId']), 'url': JAMA_URL.format(e['externalId']),
        'name': re.sub(r'\s+', ' ', (p.get('Jama-Item-name') or e['name']).replace('\xa0', ' ')).strip(),
        'status': p.get('Jama-Item-status'), 'type': p.get('Jama-Item-itemType'),
        'violetSynced': e['updatedAt'][:10],
        '_html': p.get('Jama-Item-description') or '', '_rat': p.get('Jama-Item-rationale') or '',
    }

REG_RE = re.compile(r'§\s?(\d{2,3}\.\d+[a-z]?(?:\([a-z0-9]+\))*)')
FN_RE = re.compile(r'\bFN\.\d+(?:\.\d+){0,2}\b')
TAG_RE = re.compile(r'\{ACF\.B\.IDs?:\s*([0-9,\s]+)\}')

def regs(t):
    out = []
    for m in REG_RE.finditer(t):
        r = m.group(1)
        part = r.split('.')[0]
        base = re.match(r'\d+\.\d+[a-z]?', r).group(0)
        out.append({'cite': '§' + r, 'section': '§' + base, 'part': part})
    return out

class Rows(HTMLParser):
    """Collects table rows as lists of cell texts."""
    def __init__(self):
        super().__init__(); self.rows = []; self.row = None; self.cell = None
    def handle_starttag(self, tag, a):
        if tag == 'tr': self.row = []
        elif tag in ('td', 'th') and self.row is not None: self.cell = []
        elif tag in ('br', 'p') and self.cell is not None: self.cell.append('\n')
    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(re.sub(r'[ \t]+', ' ', ''.join(self.cell)).replace('\xa0', ' ').strip()); self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.rows.append(self.row); self.row = None
    def handle_data(self, d):
        if self.cell is not None: self.cell.append(d)

def table_rows(h):
    p = Rows(); p.feed(h or ''); return p.rows

CATS = {'0': 'Function behavior', '1': 'Crew function control', '2': 'Fault detection and isolation',
        '3': 'Crew situational awareness (normal)', '4': 'Crew situational awareness (non-normal)',
        '5': 'Function protection'}

def parse_acf(it):
    rows = table_rows(it['_html'])
    behaviors, assoc = [], []
    cat = None
    for r in rows:
        cells = [c for c in r]
        joined = ' '.join(cells)
        mcat = re.match(r'^(\d)X\.\s*(.*)', cells[0] if cells else '')
        if mcat:
            cat = mcat.group(2).strip()
            cells = cells[1:]
        while cells and not cells[0].strip() and len(cells) > 1 and re.match(r'^\d{2}\.', cells[1].strip()):
            cells = cells[1:]
        if not cells:
            continue
        mb = re.match(r'^(\d{2})\.\s*(.*)', cells[0], re.S)
        if mb:
            scope = cells[1].strip() if len(cells) > 1 else ''
            note = cells[2].strip() if len(cells) > 2 else ''
            behaviors.append({'num': mb.group(1), 'category': cat or CATS.get(mb.group(1)[0], ''),
                              'text': re.sub(r'\s+', ' ', mb.group(2)).strip(),
                              'inScope': scope.upper().startswith('X'), 'note': re.sub(r'\s+', ' ', note)})
        elif len(cells) >= 3 and cells[1].strip() in ('-', '–') and FN_RE.search(cells[2] or ''):
            assoc.append({'text': re.sub(r'\s+', ' ', cells[0]).strip(), 'fn': FN_RE.search(cells[2]).group(0),
                          'fnName': re.sub(r'\s+', ' ', cells[2]).strip(), 'category': cat})
    full = txt(it['_html'])
    defn = ''
    m = re.search(r'(The aircraft function .*?)(?:\n|$)', full)
    if m: defn = m.group(1).strip()
    notes = re.findall(r'(NOTE \d+[:\s].*?)(?=\nNOTE \d+|\Z)', full, re.S)
    return behaviors, assoc, defn, [re.sub(r'\s+', ' ', n).strip() for n in notes][:6]

class Statements(HTMLParser):
    """Walks the ACFD description into blocks (p or li text). A block whose text is all bold is a heading."""
    def __init__(self):
        super().__init__(); self.stack = []; self.items = []; self.in_table = 0; self.strong = 0
    def _emit(self, b):
        t = re.sub(r'\s+', ' ', ''.join(b['buf']).replace('\xa0', ' ').replace('\u200b', '')).strip()
        if t:
            heading = b['sc'] >= len(t.replace(' ', '')) * 0.9 and len(t) < 120
            depth = sum(1 for x in self.stack if x['tag'] == 'li')
            if b['tag'] == 'p' and depth and heading: pass
            self.items.append({'t': t, 'h': heading, 'li': depth})
        b['buf'] = []; b['sc'] = 0
    def handle_starttag(self, tag, a):
        if self.in_table and tag != 'table': return
        if tag == 'table': self.in_table += 1; return
        if tag in ('strong', 'b'): self.strong += 1; return
        if tag in ('ul', 'ol') and self.stack and self.stack[-1]['tag'] == 'li':
            self._emit(self.stack[-1]); return
        if tag in ('p', 'li'):
            if tag == 'p' and self.stack and self.stack[-1]['tag'] == 'li':
                self._emit(self.stack[-1])
            self.stack.append({'tag': tag, 'buf': [], 'sc': 0})
    def handle_endtag(self, tag):
        if tag == 'table': self.in_table -= 1; return
        if self.in_table: return
        if tag in ('strong', 'b'): self.strong -= 1; return
        if tag in ('p', 'li'):
            while self.stack:
                b = self.stack.pop()
                if b['tag'] == 'li' and tag == 'li':
                    self.stack.append(b); depth_fix = True
                    self._emit(b); self.stack.pop(); break
                self._emit(b)
                if b['tag'] == tag: break
    def handle_data(self, d):
        if self.in_table or not self.stack: return
        b = self.stack[-1]; b['buf'].append(d)
        if self.strong: b['sc'] += len(d.replace(' ', '').replace('\xa0', ''))

SKIP_RE = re.compile(r'^(The following|FIGURE\s*-|This section outlines)')

def parse_acfd(it):
    s = Statements(); s.feed(it['_html'])
    out, section, topic = [], '', ''
    for x in s.items:
        t = x['t']
        if x['h']:
            if x['li'] <= 1 and (t.isupper() or t.endswith('Considerations') or x['li'] == 0):
                if x['li'] == 0: section, topic = t.rstrip(':'), ''
                else: topic = t.rstrip(':')
            else: topic = t.rstrip(':')
            continue
        if SKIP_RE.match(t): continue
        tags = []
        for m in TAG_RE.finditer(t):
            tags += [n.strip().zfill(2) for n in m.group(1).split(',') if n.strip()]
        clean = TAG_RE.sub('', t).strip()
        if len(clean) < 25: continue
        fns = sorted(set(FN_RE.findall(clean)))
        out.append({'section': section, 'topic': topic, 'text': clean, 'tags': tags,
                    'regs': regs(clean), 'fns': fns,
                    'allocatedElsewhere': bool(re.search(r'allocated to|provided by associated', clean))})
    return out


TAILS = json.load(open(RAW + 'acfd_tails.json'))
SECTIONS = {'Human Machine Interface (Operational) Considerations', 'OPERATIONAL EQUIPAGE CONSIDERATIONS',
            'AIRCRAFT FUNCTION ARCHITECTURE', 'AIRCRAFT BEHAVIOR ALLOCATION DESCRIPTION'}
TOPIC1 = {'HMI Controls', 'HMI Indications & Alerts'}
STARTERS = ('Part ', '§', 'Note', 'Refer', 'The ', 'This ', 'If ', 'Equipment', 'Returning', 'Presentation')

def parse_tail(text):
    out, section, t1, t2 = [], '', '', ''
    for line in [l.strip() for l in text.split('\n') if l.strip()]:
        if line in SECTIONS:
            section, t1, t2 = line, '', ''; continue
        if line in TOPIC1:
            t1, t2 = line, ''; continue
        if len(line) < 60 and 'will need' not in line and not line.startswith(STARTERS) and not TAG_RE.search(line):
            if line.rstrip(':') in ('Part 121',):
                t2 = line.rstrip(':'); continue
            t2 = line; continue
        tags = []
        for m in TAG_RE.finditer(line):
            tags += [n.strip().zfill(2) for n in m.group(1).split(',') if n.strip()]
        clean = TAG_RE.sub('', line).strip()
        topic = ' / '.join(x for x in (t1, t2) if x)
        out.append({'section': section, 'topic': topic, 'text': clean, 'tags': tags, 'regs': regs(clean),
                    'fns': sorted(set(FN_RE.findall(clean))),
                    'allocatedElsewhere': bool(re.search(r'allocated to|provided by associated', clean)), 'src': 'jama'})
    return out

def parse_acfd_full(it):
    head = [s for s in parse_acfd(it) if s['section'] not in SECTIONS]
    for s in head: s['src'] = 'violet'
    tail = TAILS.get(it['key'])
    return head + (parse_tail(tail['tail']) if tail else []), (tail or {}).get('modified'), TAILS['references'].get(it['key'], '')


IDP = json.load(open(RAW + 'idef0_params.json'))
ASOT = json.load(open(RAW + 'asot_links.json'))['map']
ROLE = {'c': 'control', 'i': 'input', 'o': 'output'}

def norm(t): return re.sub(r'[^a-z0-9]', '', (t or '').lower())

def idef0_for(fn, mechs, performers):
    g = GL.get(fn, {})
    gitems = []
    for k, role in (('inputs', 'input'), ('outputs', 'output')):
        for iid in g.get(k, []):
            e = GE.get(iid, {})
            a = ASOT.get(e.get('num'), [None, None])
            gitems.append({'num': e.get('num'), 'name': e.get('name'), 'type': e.get('type'), 'desc': e.get('desc', ''),
                           'role': role, 'gid': a[1], 'lib': a[0]})
    params, notes, seen = [], [], set()
    for r in ('c', 'i', 'o'):
        for jid, key, name, typ, gid in IDP['items'][fn][r]:
            text, mod = IDP['text'][key]
            if typ == 33:
                notes.append({'key': key, 'url': JAMA_URL.format(jid), 'text': text, 'role': ROLE[r]}); continue
            d = re.sub(r'^' + re.escape(name) + r'\s*:\s*', '', text)
            mt = re.search(r'\(([A-Za-z]+)\)\s*$', d)
            jtype = mt.group(1) if mt else ''
            d = re.sub(r'\s*\(([A-Za-z]+)\)\s*$', '', d)
            m = next((x for x in gitems if x['gid'] == gid), None)
            flags = []
            if not m: flags.append('No Genesys Item with this global ID is linked to ' + fn)
            else:
                seen.add(gid)
                if (m['role'] == 'output') != (r == 'o'): flags.append('Role differs: Jama ' + ROLE[r] + ', Genesys ' + m['role'])
                if jtype and m['type'] and jtype.lower() != str(m['type']).lower(): flags.append('Type differs: Jama ' + jtype + ', Genesys ' + str(m['type']))
                if norm(name) != norm(m['name']): flags.append('Name differs: Genesys calls it "' + m['name'] + '"')
                if m['desc'] and d and not (norm(d)[:60] in norm(m['desc']) or norm(m['desc'])[:60] in norm(d)): flags.append('Definition text differs from the Genesys description')
            params.append({'key': key, 'url': JAMA_URL.format(jid), 'name': name, 'gid': gid, 'role': ROLE[r], 'def': d, 'jtype': jtype,
                           'modified': mod, 'folder': IDP['folders'][fn][r][1], 'genesys': m, 'flags': flags})
    gonly = [x for x in gitems if x['gid'] not in seen]
    for x in gonly: x['flags'] = ['Linked in Genesys; no item with this global ID in the Jama ' + ('Functional Outputs' if x['role'] == 'output' else 'HMI Controls or Functional Inputs') + ' folder']
    return {'params': params, 'genesysOnly': gonly, 'notes': notes,
            'mechanisms': [{'system': m['system'], 'key': m['key'], 'url': m['url'], 'inFolder': m['inFolder'], 'template': m['template']} for m in mechs],
            'performers': performers}

def parse_mech(it):
    rows = table_rows(it['_html'])
    out, template = [], True
    for r in rows:
        if len(r) < 3 or r[0].startswith('Enabling'): continue
        desc = r[2]
        if '<describe' in desc or 'describe high-level behavior' in desc:
            continue
        template = False
        summ = re.search(r'Behavior Summary:\s*(.*?)(?:System Behavior Mechanism|$)', desc, re.S)
        mech = re.search(r'System Behavior Mechanisms?\(s\):\s*(.*)', desc, re.S)
        pb = re.match(r'(\d{2})\.\s*(.*)', r[1].strip())
        out.append({'enabling': re.sub(r'\s+', ' ', r[0]).strip(),
                    'parentNum': pb.group(1) if pb else '', 'parentCat': pb.group(2).strip() if pb else r[1],
                    'summary': re.sub(r'\s+', ' ', summ.group(1)).strip() if summ else re.sub(r'\s+', ' ', desc),
                    'mechanism': re.sub(r'\s+', ' ', mech.group(1)).strip() if mech else ''})
    full = txt(it['_html'])
    notes = ''
    m = re.search(r'NOTES:\s*(.*)', full, re.S)
    if m:
        notes = re.sub(r'\s+', ' ', m.group(1)).strip()
        if notes.strip('. ') == '': notes = ''
    return out, template, notes

def sys_of(name):
    n = name.strip().lstrip('[').strip()
    m = re.match(r'^([A-Z]+)\.FN', n)
    if m: return m.group(1), False
    m = re.match(r'^([A-Z]+):', n)
    if m: return m.group(1), False
    if re.match(r'^(CSF|TF)-', n): return n.split('-')[0], True
    return '', False

def sysf_rec(key):
    it = item(key)
    name = it['name'] if it else REL['sysf_names_extra'].get(key, key)
    sysc, legacy = sys_of(name)
    num = re.match(r'^\s*\[?\s*([A-Z]+\.FN\.[\dX]+(?:\.[\dX]+)*)', name)
    rec = {'key': key, 'name': name.strip(), 'system': sysc, 'legacy': legacy,
           'num': num.group(1) if num else '', 'status': it['status'] if it else None,
           'url': it['url'] if it else None, 'inSnapshot': bool(it)}
    if it:
        t = one_line(it['_html'])
        rec['summary'] = t[:600]
        rec['templateParent'] = bool(re.search(r'A/C FN\s*(X\.X|\[ID)', t))
    down = REL['sysf_down'].get(key)
    rec['sysrPulled'] = down is not None
    rec['sysr'] = (down or {}).get('sysr', [])
    rec['sysfd'] = (down or {}).get('sysfd', [])
    rec['other'] = (down or {}).get('other', [])
    return rec

def sysr_rec(key):
    it = item(key)
    if it:
        return {'key': key, 'name': it['name'], 'status': it['status'], 'url': it['url'],
                'text': one_line(it['_html'])[:700], 'regs': regs(one_line(it['_html']))}
    return {'key': key, 'name': REL['sysr_names_extra'].get(key, key), 'status': None, 'url': None, 'text': '', 'regs': []}

SYS_BY_NUM = {'S.1.1.6': 'EPS', 'S.1.1.14': 'IPPS', 'S.1.1.10': 'FUEL', 'S.1.1.2': 'AMS', 'S.1.1.12': 'HPS', 'S.1.1.8': 'FPS'}

def genesys_for(fn):
    g = GL.get(fn, {})
    out = {'puid': g.get('puid'), 'performers': [], 'children': [], 'inputs': [], 'outputs': [], 'asOf': '2026-11-25'}
    if 'performedBy_abbr' in g:
        out['performers'] = g['performedBy_abbr']
    for pid in g.get('performedBy', []):
        e = GE.get(pid)
        if e: out['performers'].append(SYS_BY_NUM.get(e['num'], e['name']))
    for cid, perf in g.get('children', {}).items():
        e = GE.get(cid, {})
        ps = []
        for p in perf:
            pe = GE.get(p, {})
            ps.append({'num': pe.get('num'), 'name': pe.get('name')})
        out['children'].append({'num': e.get('num'), 'name': e.get('name'), 'performers': ps})
    out['children'].sort(key=lambda c: [int(x) if x.isdigit() else 0 for x in re.findall(r'\d+|X', c['num'] or '')])
    for k in ('inputs', 'outputs'):
        for iid in g.get(k, []):
            e = GE.get(iid, {})
            out[k].append({'num': e.get('num'), 'name': e.get('name'), 'type': e.get('type')})
    return out

FUNCS = ['FN.3.1.1', 'FN.3.1.2', 'FN.7.9.1']
data = {'meta': {
    'snapshot': '2026-12-03',
    'sources': [
        'Jama (radia.jamacloud.com, project 46) read via the Radia AI MCP connector on 2026-12-03: relationships, folder contents, mechanism items and their Design Background field',
        'Jama item text from the Violet Explore index (Violet sync 2026-12-01 for FN.3.1.x items, 2026-12-03 for FN.7.9.1 items)',
        'Genesys via Violet (entity updatedAt 2026-11-25)',
        'IDEF0 parameter items (HMI Controls, Functional Inputs, Functional Outputs folders) and Genesys ASOT Link targets read from Jama REST v1 in a signed-in browser session on 2026-12-03',
        'FN.7.9.1 upstream use cases from 01-Function-Design/Inputs/_Source_files/Jama Live/2026-12-01 FN.7.9.x/FN.7.9.x_source_lock_Jama_2026-12-01.md'],
    'notPulled': [REL['not_pulled'],
                  'SySFD IDEF0 tables were not read.',
                  'Behavior Allocation Diagram and IDEF0 figures are images; their content is not read.',
                  'Suspect-link state was not read for FN.3.1.x.']},
    'functions': [], 'sysf': {}, 'sysr': {}, 'mechanisms': {}}

all_sysf = set()
for fn in FUNCS:
    R = REL['functions'][fn]
    acf, acfd = item(R['acf']), item(R['acfd'])
    behaviors, assoc, defn, notes = parse_acf(acf)
    stmts, acfd_mod, acfd_refs = parse_acfd_full(acfd)
    mechs = []
    for mk in R['mech_in_folder'] + [m['key'] for m in R['mech_named_elsewhere']]:
        mi = item(mk)
        rows, template, mnotes = parse_mech(mi)
        sysm = re.search(r'Mechanism - ([A-Z]+)', mi['name'])
        mj = REL['mechanism_jama'].get(mk, {})
        rec = {'key': mk, 'url': JAMA_URL.format(mj.get('jama_id', mi['jamaId'])), 'name': mi['name'], 'status': mi['status'],
               'system': sysm.group(1) if sysm else '', 'rows': rows, 'template': template, 'notes': mnotes,
               'background': REL['mechanism_background'].get(mk, ''), 'modified': mj.get('modified'),
               'inFolder': mk in R['mech_in_folder'],
               'location': next((m['parent'] for m in R['mech_named_elsewhere'] if m['key'] == mk), R['mech_folder'])}
        mechs.append(rec)
    acrs = []
    for ak in R['acfd_up_acr']:
        a = item(ak)
        if not a:
            acrs.append({'key': ak, 'name': ak, 'num': '', 'missing': True}); continue
        m = re.search(r'-\s*(\d{2})\.\s*(.*)$', a['name'])
        t = one_line(a['_html'])
        acrs.append({'key': ak, 'url': a['url'], 'name': a['name'], 'num': m.group(1) if m else '',
                     'category': m.group(2).strip() if m else a['name'].split(' - ')[-1].strip(),
                     'status': a['status'], 'text': t, 'rationale': one_line(a['_rat']), 'regs': regs(t + ' ' + one_line(a['_rat']))})
    acrs.sort(key=lambda x: (x['num'] or '99', x['key']))
    sysf_keys = R['acfd_down_sysf']
    all_sysf.update(sysf_keys)
    acf_regs = regs(txt(acf['_html']))
    fig = {k: item(R[k]) for k in ('figure_bad', 'figure_idef0')}
    data['functions'].append({
        'fn': fn, 'name': re.sub(r'^Function Definition:\s*FN[\d.]+\s*', '', acf['name']),
        'pilot': fn.startswith('FN.3.1'),
        'acf': {'key': acf['key'], 'url': acf['url'], 'status': acf['status'], 'definition': defn,
                'behaviors': behaviors, 'associated': assoc, 'notes': notes, 'regs': acf_regs, 'synced': acf['violetSynced']},
        'acfd': {'key': acfd['key'], 'url': acfd['url'], 'status': acfd['status'], 'statements': stmts, 'synced': acfd['violetSynced'], 'modified': acfd_mod, 'references': acfd_refs},
        'figures': {k: ({'key': v['key'], 'name': v['name'], 'status': v['status'], 'url': v['url']} if v else {'key': R[k]}) for k, v in fig.items()},
        'mechanisms': mechs, 'mechFolder': R['mech_folder'], 'mechFolderId': {'FN.3.1.1': 711161, 'FN.3.1.2': 711175, 'FN.7.9.1': 748599}[fn], 'acfdId': R['acfd_id'], 'acfId': R['acf_id'], 'mechMovedNote': R.get('mech_moved_note', ''),
        'acrs': acrs, 'sysfLinks': sysf_keys,
        'upstream': [{'key': k, 'name': REL['uc_names'].get(k, '')} for k in R['acf_up']],
        'upstreamSource': R.get('acf_up_source', 'Jama relationships, 2026-12-03'),
        'genesys': genesys_for(fn)})
    data['functions'][-1]['idef0'] = idef0_for(fn, mechs, data['functions'][-1]['genesys']['performers'])

# system functions: linked ones plus the whole EPS set from the Violet index
eps_keys = [k for k, e in V.items() if e['properties'].get('Jama-Item-itemType') == 'System Level Function (SYSF)']
for k in sorted(set(all_sysf) | set(eps_keys)):
    r = sysf_rec(k)
    if not r['system'] and not r['legacy']:
        continue
    data['sysf'][k] = r
sysr_keys = set()
for r in data['sysf'].values():
    sysr_keys.update(r['sysr'])
RQ = json.load(open(RAW + 'reqtrace.json'))
for links in RQ['acr'].values():
    sysr_keys.update(k for k, t, sus in links if k.startswith('WR-SYSR'))
for k in sorted(sysr_keys):
    data['sysr'][k] = sysr_rec(k)
pack = lambda m: {k: [{'key': a, 'rel': RQ['reltypes'][str(t)], 'suspect': bool(sus)} for a, t, sus in v] for k, v in m.items()}
data['req'] = {'items': {k: {'jamaId': v[0], 'type': v[1], 'name': v[2], 'url': JAMA_URL.format(v[0])} for k, v in RQ['items'].items()},
               'acr': pack(RQ['acr']), 'up': pack(RQ['sysrUp']), 'down': pack(RQ['sysrDown'])}
data['meta']['sources'].append('ACR and system requirement relationships (Related to, Allocated to, Refined by, Compliance Showing for) read from Jama REST v1 in a signed-in browser session on 2026-12-03')

gparent = {}
for f in data['functions']:
    for c in f['genesys']['children']:
        if c['num']: gparent.setdefault(c['num'], []).append(f['fn'])
data['genesysParent'] = gparent
json.dump(data, open('data.json', 'w'), separators=(',', ':'), ensure_ascii=False)

# quick report
for f in data['functions']:
    print(f['fn'], f['name'], '| beh', len(f['acf']['behaviors']), [b['num'] for b in f['acf']['behaviors']],
          '| assoc', len(f['acf']['associated']), '| stmts', len(f['acfd']['statements']),
          'tagged', sum(1 for s in f['acfd']['statements'] if s['tags']),
          '| mech', [(m['system'], len(m['rows']), m['template']) for m in f['mechanisms']],
          '| acr', len(f['acrs']), '| sysf', len(f['sysfLinks']), '| gen children', len(f['genesys']['children']))
print('sysf', len(data['sysf']), 'sysr', len(data['sysr']))
print('sections', sorted({s['section'] for f in data['functions'] for s in f['acfd']['statements']}))

# ---------------- rev5: catalog of all aircraft functions, definition links, behavior allocation diagrams, library items
def ents(fn): return json.load(open(RAW + fn))['entities']
ACF_ALL, FIG_ALL, MECH_ALL, GEN_ALL = ents('violet_acf_all.json'), ents('violet_figures_all.json'), ents('violet_mech_all.json'), ents('violet_gen_fn_all.json')
GNUM = 'Genesys-Function-number-8a676ae6-2e9c-4f15-a037-b38d623adc1c'
P_ = lambda e, k: e['properties'].get(k)
clean = lambda s: re.sub(r'\s+', ' ', html.unescape(s or '').replace('\xa0', ' ')).strip()
IMG = {'699215': 'img/dec31.png', '712461': 'img/dec79.png'}
BYEXT = {}
for e in ACF_ALL + FIG_ALL + MECH_ALL:
    BYEXT[e['externalId']] = {'key': P_(e, 'Jama-Item-projectId'), 'name': clean(P_(e, 'Jama-Item-name')), 'status': P_(e, 'Jama-Item-status'), 'type': P_(e, 'Jama-Item-itemType')}

def def_segments(h):
    """First paragraph of the ACF Function Definition, kept as text and Jama links: [[text], [text, href, docId]]."""
    for p in re.findall(r'<p[^>]*>(.*?)</p>', h or '', re.S):
        if 'aircraft function' not in p.lower(): continue
        segs, pos = [], 0
        sp = lambda t: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', t)).replace('\xa0', ' '))
        for m in re.finditer(r'<a\s+[^>]*href="([^"]+)"[^>]*>(.*?)</a>', p, re.S):
            if m.start() > pos: segs.append([sp(p[pos:m.start()])])
            href = html.unescape(m.group(1)); doc = re.search(r'docId=(\d+)', href) or re.search(r'/items/(\d+)', href)
            if href.startswith('https://radia.jamacloud.com/'): segs.append([clean(re.sub(r'<[^>]+>', '', m.group(2))), href, doc.group(1) if doc else ''])
            else: segs.append([clean(re.sub(r'<[^>]+>', '', m.group(2)))])
            pos = m.end()
        if pos < len(p): segs.append([sp(p[pos:])])
        if segs and len(segs[0]) == 1: segs[0][0] = segs[0][0].lstrip()
        if segs and len(segs[-1]) == 1: segs[-1][0] = segs[-1][0].rstrip()
        # keep spacing around links
        out = []
        for s in segs:
            if len(s) == 1 and not s[0].strip() and s[0] != ' ': continue
            out.append(s)
        return out
    return []

links_used = set()
def seg_targets(segs):
    for s in segs:
        if len(s) == 3 and s[2]: links_used.add(s[2])
    return segs

BAD = json.load(open(RAW + 'bad_alloc.json'))
LIB = json.load(open(RAW + 'library_items.json'))
for f in data['functions']:
    e = next(x for x in ACF_ALL if P_(x, 'Jama-Item-projectId') == f['acf']['key'])
    f['acf']['defSeg'] = seg_targets(def_segments(P_(e, 'Jama-Item-description')))
    b = BAD.get(f['fn'])
    if b:
        fig = f['figures']['figure_bad']
        f['bad'] = {'fig': fig['key'], 'url': fig['url'], 'img': b['img'], 'note': b['note'], 'alloc': [{'num': n, 'system': s, 'note': t} for n, s, t in b['alloc']]}
    f['figures']['figure_idef0']['img'] = {'FN.3.1.1': 'img/idef311.png', 'FN.3.1.2': 'img/idef312.png', 'FN.7.9.1': 'img/idef791.png'}[f['fn']]
    f['figures']['figure_bad']['img'] = b['img'] if b else None
    for p in f['idef0']['params']:
        l = LIB.get(p['gid'])
        p['lib'] = {'key': l[0], 'url': JAMA_URL.format(l[1]), 'name': l[2]} if l else None
    for x in f['idef0']['genesysOnly']:
        l = LIB.get(x.get('gid'))
        x['libItem'] = {'key': l[0], 'url': JAMA_URL.format(l[1]), 'name': l[2]} if l else None
data['meta']['notPulled'] = [x for x in data['meta']['notPulled'] if not x.startswith('Behavior Allocation Diagram')] + [
    'Behavior Allocation Diagram allocations were transcribed by hand from the diagram images on 2026-12-03; they are not yet formal mechanism-item rows.']
data['meta']['sources'] += [
    'Behavior Allocation Diagram, decomposition and IDEF0 figure images retrieved from Jama in a signed-in browser session on 2026-12-03 (snapshot copies; the page cannot load live Jama images)',
    'Aircraft function list, groupings, mechanism items and FIGURE items from the Violet Explore index of Jama on 2026-12-03; Genesys performers from Violet (FN.0 decomposition with performedBy) on 2026-12-03',
    'IDEF0 parameter library items (WR-ADD) matched by Jama global ID through the Violet Explore index on 2026-12-03']
json.dump(data, open('data.json', 'w'), separators=(',', ':'), ensure_ascii=False)

# ---- catalog
leaves, groups, gfig, dropped = {}, {}, {}, []
for e in ACF_ALL:
    key, name, st_ = P_(e, 'Jama-Item-projectId') or '', clean(P_(e, 'Jama-Item-name')), P_(e, 'Jama-Item-status')
    if not key.startswith('WR-ACF-'): dropped.append([key, name, 'not a WR-ACF item']); continue
    if name.upper().startswith('DELETED'): dropped.append([key, name, 'marked DELETED']); continue
    rec = {'key': key, 'jamaId': int(e['externalId']), 'status': st_}
    m = re.match(r'^FIGURE\s*[-–]\s*(FN\.\d+(?:\.\d+)?)\b', name)
    if m: gfig[m.group(1)] = {'key': key, 'jamaId': int(e['externalId']), 'name': name}; continue
    m = re.match(r'^(?:Function Definition:\s*)?(FN\.\d+\.\d+\.\d+)\s+(.*)$', name)
    if m:
        if m.group(1) in leaves:
            if leaves[m.group(1)]['name'].upper() == 'RESERVED':
                dropped.append([leaves[m.group(1)]['key'], 'Function Definition: ' + m.group(1) + ' RESERVED', 'second item with number ' + m.group(1)])
            else:
                dropped.append([key, name, 'second item with number ' + m.group(1)]); continue
        h = P_(e, 'Jama-Item-description') or ''
        beh, assoc, defn, notes = parse_acf({'_html': h})
        leaves[m.group(1)] = dict(rec, name=m.group(2), defSeg=seg_targets(def_segments(h)),
                                  beh=[[b['num'], b['category'], b['text']] for b in beh if b['inScope']])
        continue
    m = re.match(r'^(FN\.\d+(?:\.\d+)?)\s+(.*?)(?:\s+Functional Grouping)?$', name)
    if m: groups[m.group(1)] = dict(rec, name=m.group(2)); continue
    dropped.append([key, name, 'no function number'])

gen = {P_(e, GNUM): e for e in GEN_ALL}
comp = json.load(open(RAW + 'genesys_performers.json'))
abbr_by_num = {v[0]: v[2] for v in comp.values() if v[2] and v[3] == 'System'}
def sys_abbr(cid):
    num = comp.get(cid, [None])[0] or ''
    parts = num.split('.')
    for i in range(len(parts), 3, -1):
        a = abbr_by_num.get('.'.join(parts[:i]))
        if a: return a
    return None
rel = json.load(open(RAW + 'genesys_fn0_rel.json'))
id2num = {e['id']: P_(e, GNUM) for e in GEN_ALL}
perf = {}
for l in rel['links']:
    if l['relationshipType'] == 'performedBy' and l['sourceId'] in id2num:
        a = sys_abbr(l['targetId'])
        if a: perf.setdefault(id2num[l['sourceId']], set()).add(a)

SYSFIX = {'LiIGHT': 'LIGHT', 'Air Management System (AMS)': 'AMS'}
mech_by_fn, mech_unmatched = {}, []
lname = {v['name'].lower(): k for k, v in leaves.items()}
for e in MECH_ALL:
    name, key = clean(P_(e, 'Jama-Item-name')), P_(e, 'Jama-Item-projectId')
    m = re.match(r'^(.*?)\s*Mechanism\s*-\s*(.+)$', name)
    if not m: mech_unmatched.append([key, name]); continue
    head, sysn = m.group(1).strip(), m.group(2).strip()
    sysn = SYSFIX.get(sysn, sysn)
    if not re.fullmatch(r'[A-Z]{2,6}', sysn) or sysn == 'RESERVED': mech_unmatched.append([key, name]); continue
    fm = re.match(r'^(FN\.\d+\.\d+\.\d+)$', head)
    fn = fm.group(1) if fm else lname.get(head.lower())
    if not fn: mech_unmatched.append([key, name]); continue
    rows, template, _ = parse_mech({'_html': P_(e, 'Jama-Item-description') or ''})
    mech_by_fn.setdefault(fn, []).append({'system': sysn, 'key': key, 'jamaId': int(e['externalId']), 'status': P_(e, 'Jama-Item-status'),
                                          'filled': not template, 'typo': m.group(2).strip() if m.group(2).strip() != sysn else ''})

detail = {f['fn'] for f in data['functions']}
systems = {}
cat = {'groups': [], 'fns': {}, 'systems': [], 'dropped': dropped, 'mechUnmatched': mech_unmatched,
       'notInGenesys': sorted(k for k in leaves if k not in gen), 'snapshot': '2026-12-03'}
for num, v in sorted(leaves.items(), key=lambda kv: [int(x) for x in kv[0][3:].split('.')]):
    g = set(perf.get(num, set()))
    sub = set().union(*[perf[k] for k in perf if k.startswith(num + '.')]) if any(k.startswith(num + '.') for k in perf) else set()
    mech = sorted(mech_by_fn.get(num, []), key=lambda m: m['system'])
    rec = dict(v, url=JAMA_URL.format(v['jamaId']), mech=mech, gperf=sorted(g), gsub=sorted(sub - g),
               inGenesys=num in gen, detail=num in detail)
    cat['fns'][num] = rec
    for s in {m['system'] for m in mech} | g | sub:
        systems.setdefault(s, set()).add(num)
for g1 in [f'FN.{i}' for i in range(1, 9)]:
    G = groups.get(g1) or {'name': (gen.get(g1) or {}).get('name', '').replace(' Functional Grouping', '')}
    subs = sorted({k for k in groups if k.startswith(g1 + '.')} | {'.'.join(k.split('.')[:3]) for k in leaves if k.startswith(g1 + '.')}, key=lambda k: int(k.split('.')[2]))
    out = {'num': g1, 'name': G.get('name', ''), 'key': G.get('key'), 'url': JAMA_URL.format(G['jamaId']) if G.get('jamaId') else None,
           'fig': ({'key': gfig[g1]['key'], 'url': JAMA_URL.format(gfig[g1]['jamaId'])} if g1 in gfig else None), 'subs': []}
    for s in subs:
        S = groups.get(s) or {}
        gname = S.get('name') or (gen.get(s) or {}).get('name', '').replace(' Functional Grouping', '')
        out['subs'].append({'num': s, 'name': gname, 'key': S.get('key'), 'url': JAMA_URL.format(S['jamaId']) if S.get('jamaId') else None,
                            'fig': ({'key': gfig[s]['key'], 'url': JAMA_URL.format(gfig[s]['jamaId'])} if s in gfig else None),
                            'fns': [k for k in cat['fns'] if k.startswith(s + '.')]})
    cat['groups'].append(out)
cat['systems'] = [[s, len(v)] for s, v in sorted(systems.items())]
cat['links'] = {d: BYEXT[d] for d in sorted(links_used) if d in BYEXT}
for d in cat['links']:
    if d in IMG: cat['links'][d]['img'] = IMG[d]
    cat['links'][d]['url'] = JAMA_URL.format(d)
json.dump(cat, open('catalog.json', 'w'), separators=(',', ':'), ensure_ascii=False)
print('catalog', len(cat['fns']), 'fns;', sum(len(g['subs']) for g in cat['groups']), 'subgroups;', len(cat['systems']), 'systems;',
      'dropped', len(dropped), 'mech unmatched', len(mech_unmatched), 'links', len(cat['links']))

# ---------------- rev6: upstream links, structured references
UPI = json.load(open(RAW + 'upstream_items.json'))
PROJ = {'Radia WindRunner Use Cases': 83, 'Radia WindRunner Aircraft Project': 46}
JASC_URL = 'https://sdrs.faa.gov/documents/JASC_Code.pdf'
JASC = {'24': '2400 Electrical Power System', '24-20': '2420 AC Generation System', '24-30': '2430 DC Generating System',
        '76': '7600 Engine Controls', '76-20': '7620 Engine Emergency Shutdown System'}
JDEF = json.load(open(RAW + 'jasc_defs.json'))
jasc_used = set()
def ref_lines(ref):
    parts = re.split(r'(Regulatory Considerations[^:]*:|Operating Rules[^:]*:|ATA References:)', ref or '')
    out = []
    for i in range(1, len(parts), 2):
        label, body = parts[i].rstrip(':').strip(), parts[i + 1].strip().rstrip('.').strip()
        toks, pos = [], 0
        for m in re.finditer(r'§\s?(\d+)\.(\d+)|ATA (\d{2})\b|\b(\d{2}-\d{2})\b', body):
            if m.start() > pos: toks.append([body[pos:m.start()]])
            if m.group(1):
                toks.append([m.group(0), f'https://www.ecfr.gov/current/title-14/section-{m.group(1)}.{m.group(2)}', f'14 CFR {m.group(1)}.{m.group(2)} on eCFR'])
            else:
                code = m.group(3) or m.group(4)
                jc = (code + '00') if len(code) == 2 else code.replace('-', '')
                pg = JDEF.get(jc, {}).get('page')
                toks.append([m.group(0), JASC_URL + (f'#page={pg}' if pg else ''), 'jasc:' + jc])
                jasc_used.add(jc)
            pos = m.end()
        if pos < len(body): toks.append([body[pos:]])
        out.append({'label': label, 'toks': toks})
    return out
for f in data['functions']:
    for u in f['upstream']:
        i = UPI.get(u['key'])
        if i:
            u.update(name=i['name'].strip(), jamaId=i['jamaId'], type=i['type'], status=i['status'],
                     url=f"https://radia.jamacloud.com/perspective.req#/items/{i['jamaId']}?projectId={PROJ.get(i['project'], 46)}")
    f['acfd']['refLines'] = ref_lines(f['acfd']['references'])
data['jasc'] = {c: dict(JDEF[c], url=JASC_URL + (f"#page={JDEF[c]['page']}" if JDEF[c].get('page') else '')) for c in sorted(jasc_used) if c in JDEF}
data['meta']['sources'].append('JASC code titles and definitions extracted from the FAA Joint Aircraft System/Component Code table (sdrs.faa.gov/documents/JASC_Code.pdf, 73 pages), downloaded 2026-12-04')
data['meta']['sources'].append('Upstream use case and change request items (names, IDs, projects) from the Violet Explore index on 2026-12-03; eCFR section links checked in a browser on 2026-12-03; ATA chapter and section links go to the FAA JASC code table (sdrs.faa.gov)')
json.dump(data, open('data.json', 'w'), separators=(',', ':'), ensure_ascii=False)
