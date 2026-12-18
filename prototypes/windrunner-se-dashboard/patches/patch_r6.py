"""Deployment 2 rev6 page patch. usage: python3 patch_r6.py <rev5 index.html> <out index.html>
- Trace figure boxes whose text is cut short show a local tooltip with the full box text on hover or keyboard focus,
  in addition to the existing right-pane detail."""
import sys
src, out = sys.argv[1:3]
s = open(src).read()
def rep(a, b, n=1):
    global s
    c = s.count(a)
    assert c == n, f'anchor found {c}x (want {n}): {a[:110]!r}'
    s = s.replace(a, b)

# mark truncated boxes with their full text
rep("""    return `<g class="n k-${n.kind}" data-id="${esc(n.id)}" data-col="${n.col}" data-rel="${esc(rel)}" data-tip="${n.tip ? tipId(n.tip) : ''}"${pick ? ` data-pick="${esc(pick)}"` : ''} tabindex="0\"""",
    """    const full = /…<\\/text>/.test(lab) ? ` data-full="${esc(JSON.stringify([String(n.label), String(n.sub || '')]))}"` : '';
    return `<g class="n k-${n.kind}" data-id="${esc(n.id)}" data-col="${n.col}" data-rel="${esc(rel)}" data-tip="${n.tip ? tipId(n.tip) : ''}"${pick ? ` data-pick="${esc(pick)}"` : ''}${full} tabindex="0\"""")
# the local tooltip element and its style
rep('<div id="pop" role="tooltip"></div>', '<div id="pop" role="tooltip"></div><div id="btip" role="tooltip" hidden></div>')
rep('#pop{position:fixed;', '#btip{position:fixed;z-index:60;max-width:min(380px,90vw);background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:6px;box-shadow:0 6px 20px rgba(0,0,0,.22);padding:6px 9px;pointer-events:none;font-size:12.5px;line-height:1.4}#btip b{display:block;margin-bottom:2px}\n#pop{position:fixed;')
# wire it in every figure that has such boxes
rep("""function wireFig(root) {
  const panel = root.querySelector('.tip'), svg = root.querySelector('.hfig') || root.querySelector('svg'); let pinned = null;""",
    """let btEl = null;
function boxTip(el, on) {
  const t = document.getElementById('btip'); if (!t) return;
  if (!on) { t.hidden = true; btEl = null; return; }
  btEl = el;
  let v; try { v = JSON.parse(el.dataset.full); } catch (e) { return; }
  t.innerHTML = `<b>${esc(v[0])}</b>${v[1] ? esc(v[1]) : ''}`; t.hidden = false;
  const r = (el.querySelector('rect') || el).getBoundingClientRect(), w = t.offsetWidth, h = t.offsetHeight;
  const x = Math.min(Math.max(6, r.left + r.width / 2 - w / 2), innerWidth - w - 6);
  const y = r.top - h - 6 >= 6 ? r.top - h - 6 : Math.min(r.bottom + 6, innerHeight - h - 6);
  t.style.left = x + 'px'; t.style.top = y + 'px';
}
addEventListener('scroll', () => { if (btEl) { if (btEl.isConnected) boxTip(btEl, true); else boxTip(null, false); } }, true);
function wireFig(root) {
  const panel = root.querySelector('.tip'), svg = root.querySelector('.hfig') || root.querySelector('svg'); let pinned = null;
  svg.querySelectorAll('[data-full]').forEach(el => { el.addEventListener('pointerenter', () => boxTip(el, true)); el.addEventListener('pointerleave', () => boxTip(el, false)); el.addEventListener('focus', () => boxTip(el, true)); el.addEventListener('blur', () => boxTip(el, false)); });""")
rep("function route() {\n  let h = location.hash.slice(1) || 'dash';", "function route() {\n  boxTip(null, false);\n  let h = location.hash.slice(1) || 'dash';")
open(out, 'w').write(s)
print('ok', len(s))
