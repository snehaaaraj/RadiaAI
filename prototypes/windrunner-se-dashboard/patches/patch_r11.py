"""Deployment 2 rev11 page patch. usage: python3 patch_r11.py <rev10 index.html> <out index.html>
- "Where this page's data comes from": aircraft and system level bands after the RM Best Practice information models,
  tools per box, Genesys linked to the ACFD (no requirements flow into Genesys), AMMP and SharePoint as governance"""
import sys
src, out = sys.argv[1:3]
s = open(src).read()
i = s.index('function orientFig() {'); j = s.index('\n/* ---------- interface pair: the Genesys relationship pattern', i)
s = s[:i] + open(sys.argv[0].replace('patch_r11.py', 'r11_orient.js')).read() + s[j:]
def rep(a, b, n=1):
    global s
    c = s.count(a)
    assert c == n, f'anchor found {c}x (want {n}): {a[:110]!r}'
    s = s.replace(a, b)
rep('.ofig svg,.porient svg{display:block;width:100%;height:auto;max-height:300px}',
    '.ofig svg{display:block;width:100%;height:auto;max-height:520px}.porient svg{display:block;width:100%;height:auto;max-height:300px}\n'
    '.ofig .oband{stroke:var(--line);stroke-width:1.5}.ofig .oband.ac{fill:color-mix(in srgb,var(--blue) 6%,transparent)}.ofig .oband.sy{fill:color-mix(in srgb,var(--teal) 7%,transparent)}\n'
    '.ofig .obt{font:700 13px var(--hf);fill:var(--navy)}.ofig .obs{font:11px Inter,system-ui,sans-serif;fill:var(--mut)}\n'
    '.on.sp rect{fill:#7B5EA7;stroke:#7B5EA7}.oe.rm path{stroke:var(--mut)}.om.rm{fill:var(--mut)}.oe.x path{stroke:var(--blue);stroke-width:2}.om.x{fill:var(--blue)}\n'
    '.ol1.rm{border-top:2px solid var(--mut)}.ol1.x{border-top:2px solid var(--blue)}\n'
    ':root[data-theme=dark] .ofig .obt{fill:var(--mint)}@media(prefers-color-scheme:dark){:root:not([data-theme=light]) .ofig .obt{fill:var(--mint)}}')
open(out, 'w').write(s)
print('ok', len(s))
