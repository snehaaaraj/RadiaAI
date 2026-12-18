"""Deployment 2 rev8 page patch. usage: python3 patch_r8.py <rev7 index.html> <out index.html>
- System maturity panel: SOS ALLOCATIONS top-level rows, follows the System lens, bars, duplicate-number note under SLD-M1;
  lower-level systems broken out on the System page
- Check and metric register on the Checks page (#checks-def-<ID>); bare check IDs anywhere in the page link to it
- ATA / JASC tab: links to the FAA JASC code table (definitions) and the WindRunner tailored JASC Code Table.xlsx"""
import sys, re
src, out = sys.argv[1:3]
s = open(src).read()
def rep(a, b, n=1):
    global s
    c = s.count(a)
    assert c == n, f'anchor found {c}x (want {n}): {a[:110]!r}'
    s = s.replace(a, b)

# remove the rev7 module (from its banner to the end of sysMatSection) and append the rev8 module
i = s.index('\n/* ---------- rev7: system maturity by thread')
j = s.index("</ul></details></section>`;\n}\n", i) + len("</ul></details></section>`;\n}\n")
s = s[:i] + s[j:]
k = s.rindex('\n}\n</script>')
s = s[:k] + open(sys.argv[0].replace('patch_r8.py', 'r8_module.js')).read() + s[k:]

# system page panel
rep("  ${n2Strip(sys)}\n  <section class=\"panel\" id=\"sys-pairs\">", "  ${sysMatSys(sys)}\n  ${n2Strip(sys)}\n  <section class=\"panel\" id=\"sys-pairs\">")
# checks page: register on top; route #checks-def-<ID>
rep("""$('#main').innerHTML = `${fnfBar(R ? 'Hygiene findings are limited to the Links and Items of these pairs' : '')}<section class="panel zone"><p class="kick">Checks</p><h1>What disagrees across the sources</h1>""",
    """const openId = (location.hash.match(/^#checks-def-(.+)$/) || [])[1] || '';
  $('#main').innerHTML = `${fnfBar(R ? 'Hygiene findings are limited to the Links and Items of these pairs' : '')}<section class="panel zone"><p class="kick">Checks</p><h1>What disagrees across the sources</h1>""")
# register goes right after the zone header section; find end of that first section in the template
i = s.index("const openId = (location.hash.match(/^#checks-def-(.+)$/)")
j = s.index('</section>', i) + len('</section>')
s = s[:j] + '${ckRegister(openId)}' + s[j:]
rep("else if (h.startsWith('checks')) { renderTree(); renderChecks(); }",
    "else if (h.startsWith('checks')) { renderTree(); renderChecks(); const cd = h.match(/^checks-def-(.+)$/); if (cd) { const el = document.getElementById('ckdef-' + cd[1]); if (el) { el.scrollIntoView({ block: 'center' }); return; } } }")
# start the ID linker once the page has booted
rep("D = d; CAT = c; SE = x; OPS = o; WTB = w; JR = j; JK = k; SM = sm; boot(); })", "D = d; CAT = c; SE = x; OPS = o; WTB = w; JR = j; JK = k; SM = sm; boot(); watchCheckIds(); })")
# ATA / JASC tab
JX = 'https://radia99.sharepoint.com/:x:/s/sysengint/cQqGLXo2qJW2QalIeRy9lJ0OEgUDMrjLPEDQm4PYFGc0-9VY3g'
rep("Definitions come from the FAA Joint Aircraft System/Component code table, which follows ATA chapter numbering.</p></section>",
    "Definitions come from the ${link('https://sdrs.faa.gov/documents/JASC_Code.pdf', 'FAA JASC code table')} (Joint Aircraft System/Component), which follows ATA chapter numbering. WindRunner tailored codes: ${link('" + JX + "', 'JASC Code Table.xlsx')} (SE&I SharePoint).</p></section>")
rep("""<div class="note" style="margin-top:6px">FAA JASC code table, page ${esc(j.page || '?')}. ${fam.length""",
    """<div class="note" style="margin-top:6px">${link(j.url || 'https://sdrs.faa.gov/documents/JASC_Code.pdf', 'FAA JASC code table, page ' + (j.page || '?'))} · WindRunner tailoring: ${link('""" + JX + """', 'JASC Code Table.xlsx')}. ${fam.length""")
# css
rep('.smt th.smg{', '.smt td{white-space:nowrap}.smt td.smb{font-size:12px}.smt td.smb{text-align:center}.smt td.smb .bar{width:44px}.smt td.smb .s{font-size:11.5px}a.ckid{text-decoration:none;border-bottom:1px dotted currentColor}#ckreg tr.prsel td{background:color-mix(in srgb,var(--amb) 18%,transparent)}\n.smt th.smg{')
open(out, 'w').write(s)
print('ok', len(s))
