"""Merge a Jama delta pull into the previous full dump.

usage: python3 merge_delta.py <old dump.json> <delta dir> <new dump.json> <recycle_ids out> [<tags.json in> <tags.json out>]

<delta dir> holds the four files the browser pull returns (data-sources.md §6):
  idx.json      [[id, itemType, parentId], ...] for every item in project 46
  chg.json      [full item, ...] for items modified since the previous snapshot
  rels.json     [[relId, fromId, toId, relType, 1], ...] all relationships
  tags_acf.json {ACF key: [tag names]} for every ACF
Prints removed, moved, changed and new counts so they can go in the README.
"""
import json, sys, collections
old, ddir, out, rec_out = sys.argv[1:5]
D = json.load(open(old))
idx = json.load(open(ddir + '/idx.json'))
chg = json.load(open(ddir + '/chg.json'))
rels = json.load(open(ddir + '/rels.json'))
items = D['items']
live = {str(i): (t, p) for i, t, p in idx}
# only project-46 items can be judged removed; linked items from other projects stay
removed = [k for k, v in items.items() if k not in live and v.get('proj', v.get('f', {}).get('project')) == 46]
moved = [k for k, v in items.items() if k in live and v.get('p') != live[k][1]]
new = [c for c in chg if str(c['id']) not in items]
for c in chg:
    prev = items.get(str(c['id']), {})
    if 'proj' in prev and 'proj' not in c:
        c['proj'] = prev['proj']
    items[str(c['id'])] = c
for k in removed:
    items.pop(k)
D['rels'] = rels
tree = collections.defaultdict(list)
for i, t, p in idx:
    tree[str(p)].append(i)
# D['tree'] (ACFD -> children) is kept as is. D['ftree'] = container -> its children that are in the dump,
# for every container already listed plus the parent of every changed item (ACFD parents stay in D['tree']).
keys = set(D.get('ftree', {})) | {str(c.get('p')) for c in chg if c.get('p') and str(c.get('p')) not in D.get('tree', {})}
D['ftree'] = {p: [c for c in tree.get(p, []) if str(c) in items] for p in keys}
# RECYCLE = every descendant of WR-CMP-251 (Jama 474995)
rec, stack = [], [474995]
while stack:
    for c in tree.get(str(stack.pop()), []):
        rec.append(c); stack.append(c)
json.dump(D, open(out, 'w'), separators=(',', ':'))
json.dump(sorted(rec), open(rec_out, 'w'))
if len(sys.argv) > 6:
    T = json.load(open(sys.argv[5])); T['tags'] = json.load(open(ddir + '/tags_acf.json'))
    json.dump(T, open(sys.argv[6], 'w'), separators=(',', ':'))
print(f'items {len(items)}  changed {len(chg)} (new {len(new)})  removed {len(removed)}  moved {len(moved)}  rels {len(rels)}  recycle {len(rec)}')
