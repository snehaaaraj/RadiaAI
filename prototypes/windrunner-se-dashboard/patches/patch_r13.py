import sys
src, mod, out = sys.argv[1:4]
s = open(src).read()
def rep(a, b, n=1):
    global s
    c = s.count(a); assert c == n, (c, a[:90]); s = s.replace(a, b)
rep('${sysMatSection()}', '${smSection()}')
rep('${sysMatSys(sys)}', '${sysMatSys2(sys)}')
rep("if (h === 'system') { const v = (lensIn(SYSL()) || 'eps').toLowerCase(); history.replaceState(null, '', '#system-' + v); h = 'system-' + v; }",
    "if (h === 'system') { const v = lensIn(SYSL()); if (v) { history.replaceState(null, '', '#system-' + v.toLowerCase()); h = 'system-' + v.toLowerCase(); } }")
rep("  else if (h.startsWith('system')) { renderTree();", "  else if (h === 'system') { renderTree(); renderSystems(); }\n  else if (h.startsWith('system')) { renderTree();")
rep("renderWorkspace((sy || 'eps').toUpperCase()); wireCm();", "renderWorkspace((sy || 'eps').toUpperCase()); wireCm(); wireSm(document.getElementById('sys-mat'));")
rep("  else { renderTree(); renderDash(); }\n  scrollTo(0, 0);", "  else { renderTree(); renderDash(); wireSm(document.getElementById('dash-sysmat')); }\n  scrollTo(0, 0);")
rep("    afterFn(det || !CAT.fns[fn] ? F.fn : fn, mm[2]);", "    lensBar('fn', det || !CAT.fns[fn] ? F.fn : fn);\n    afterFn(det || !CAT.fns[fn] ? F.fn : fn, mm[2]);")
rep("renderPair(a, b); }", "renderPair(a, b); lensBar('pair', [a, b]); fbar(pairRelNote(a, b)); }")
rep("  if (h.startsWith('system')) { const v = lensIn(SYSL()); if (v) location.hash = 'system-' + v.toLowerCase(); return; }\n  if (/^(dash|aircraft|n2|checks|alloc|topics|trace)/.test(h)) {",
    "  if (h.startsWith('system')) { const v = lensIn(SYSL()), t = v ? 'system-' + v.toLowerCase() : 'system'; if (h !== t) location.hash = t; else { const y = scrollY; route(); scrollTo(0, y); } return; }\n  if (/^(dash|aircraft|n2|checks|alloc|topics|trace|phases|fn-|if-)/.test(h)) {")
rep("`<b>System workspace: ${esc((h.split('-')[1] || 'eps').toUpperCase())}</b>`", "`<b>System workspace: ${esc(h.split('-')[1] ? h.split('-')[1].toUpperCase() : 'all systems')}</b>`")
rep("const G = rel(), R = rel1(), all = Object.keys(CAT.fns).sort(numSort);", "const G = rel(), R = rel1(), all = Object.keys(CAT.fns).filter(phLensOk).sort(numSort);")
rep("Object.keys(CAT.fns).sort(numSort).forEach(n => { const fp = OPS.fp[n]; if (!fp || !(col in fp.m))", "Object.keys(CAT.fns).filter(phLensOk).sort(numSort).forEach(n => { const fp = OPS.fp[n]; if (!fp || !(col in fp.m))")
rep("'<p class=\"s m\">Every catalog ACF against the twelve phase columns", "(st.navSys ? `<p class=\"s m\">Lens <b>${esc(st.navSys)}</b>: rows and phase function lists are narrowed to the ${Object.keys(CAT.fns).filter(phLensOk).length} functions allocating to ${esc(st.navSys)}.</p>` : '') + '<p class=\"s m\">Every catalog ACF against the twelve phase columns")
rep("  $('#tbody').innerHTML = `<div class=\"grid2\"><section class=\"panel\"><h2>Regulations cited (${secs.length})</h2>",
    "  $('#tbody').innerHTML = `<section class=\"panel\" id=\"certplans\"><h2>Certification plans in Jama</h2><p class=\"s\" style=\"margin:4px 0 6px\">The aircraft and system certification plans will be kept in Jama (project 78). How teams will use them with this page is still being defined; their content is not read into this snapshot.</p><ul class=\"s\" style=\"margin:0 0 0 18px\"><li>${link('https://radia.jamacloud.com/perspective.req#/containers/504718?projectId=78', 'Aircraft Certification Plan (ACP)')}</li><li>${link('https://radia.jamacloud.com/perspective.req#/containers/504726?projectId=78', 'System Specific Certification Plans (SSCP)')}</li></ul></section><div class=\"grid2\"><section class=\"panel\"><h2>Regulations cited (${secs.length})</h2>")
css = """.smt2 td.smc{text-align:left;cursor:pointer;white-space:nowrap;font-size:12px}.smt2 td.smc .bar{width:38px}.smt2 td.smc:hover,.smt2 td.smc:focus-visible{outline:2px solid var(--co2);outline-offset:-2px}
.smt2 .smi{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:middle;background:var(--line)}.smt2 td.met .smi{background:var(--grn)}.smt2 td.open .smi{background:var(--red)}.smt2 td.nocrit .smi{background:transparent;border:2px solid var(--amb);width:5px;height:5px}.smt2 td.notdue{opacity:.62}.smt2 td.notdue .smi{background:transparent;border:1px dashed var(--ln);width:7px;height:7px}
.smk{display:inline-block;padding:0 6px;border-radius:9px;font-size:11.5px;line-height:1.6;border:1px solid var(--line);white-space:nowrap}.smk.met{background:color-mix(in srgb,var(--grn) 18%,transparent);border-color:var(--grn)}.smk.open{background:color-mix(in srgb,var(--red) 14%,transparent);border-color:var(--red)}.smk.nocrit{background:color-mix(in srgb,var(--amb) 16%,transparent);border-color:var(--amb)}.smk.notdue,.smk.na{color:var(--mut);opacity:.8}
.smgrid{display:grid;grid-template-columns:250px minmax(0,1fr);gap:14px;align-items:start}@media(max-width:1100px){.smgrid{grid-template-columns:minmax(0,1fr)}}
.smpie{display:block;margin:0 auto;max-width:100%;height:auto}.smpie .sps path{stroke:var(--bg);stroke-width:1.5;cursor:pointer}.smpie .sps.met path{fill:var(--grn)}.smpie .sps.open path{fill:var(--red)}.smpie .sps.nocrit path{fill:var(--amb)}.smpie .sps.na path{fill:var(--line)}.smpie .sps.na text{fill:currentColor}.smpie .sps text{font-size:10.5px;fill:#fff;font-weight:600;pointer-events:none}.smpie .sps.nocrit text{fill:#2B3F4D}
.smpie .sps.hl path,.smpie .sps:focus-visible path{stroke:var(--ln);stroke-width:3}.smpie .sps.lens path{stroke:var(--ln);stroke-width:2.5;stroke-dasharray:4 2}.smpie .sps:focus{outline:none}.smpie .hole{fill:var(--bg)}.smpie .pn{font-size:18px;font-weight:700;fill:currentColor}.smpie .pl{font-size:11px;fill:currentColor}
.spkey{display:flex;flex-wrap:wrap;gap:4px;margin:8px 0}.spk{font:inherit;font-size:12px;padding:2px 7px;border:1px solid var(--line);border-radius:10px;background:none;color:inherit;cursor:pointer}.spk .lsw{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px;vertical-align:middle}.spk.met .lsw{background:var(--grn)}.spk.open .lsw{background:var(--red)}.spk.nocrit .lsw{background:var(--amb)}.spk.na .lsw{background:var(--line)}.spk.hl,.spk.lens{border-color:var(--ln)}
.spd{height:11.5em;overflow-y:auto;border:1px solid var(--line);border-radius:6px;padding:6px 8px;font-size:12.5px}.spd h4{margin:0 0 4px;font-size:13px}.spd ul{margin:0;padding-left:0;list-style:none}.spd li{margin:2px 0}
#smdlg{max-width:min(920px,94vw);width:920px;border:1px solid var(--line);border-radius:8px;padding:0;color:inherit;background:var(--bg)}#smdlg::backdrop{background:rgba(20,30,38,.45)}#smdlg .dlgb{padding:12px 16px}#smdlg .dlgs{max-height:62vh;overflow:auto}#smdlg h2{font-size:17px;margin:0}
.lensbar{border-left:4px solid var(--jl)}
"""
rep("</style>", css + "</style>")
mod_s = open(mod).read()
rep("\n}\n</script>", "\n" + mod_s + "\n}\n</script>")
open(out, 'w').write(s)
print('ok', len(s))
