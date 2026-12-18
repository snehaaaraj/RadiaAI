"""Deployment 2 rev5 page patch. usage: python3 patch_r5.py <rev4 index.html> <out index.html>
- AR3 passes on a PLR upstream OR a filled Rationale; AR3 joins the proposed ARR 1 Draft rule
- every WRI (Jira interface maturity) reference removed: this page replaces interface maturity tracking in Jira
- IF-001 drill-down renders only when its Drill-down link is open
- Structures Control Model prototype rows (Prototype column N = Yes), RASCI and interface elements in the drill-down"""
import sys
src, out = sys.argv[1:3]
s = open(src).read()
def rep(a, b, n=1):
    global s
    c = s.count(a)
    assert c == n, f'anchor found {c}x (want {n}): {a[:110]!r}'
    s = s.replace(a, b)

# ---------- AR3 ----------
rep("'Jama relationships: a PLR (stakeholder need) item upstream of every function ACR'",
    "'Jama: every function ACR has a filled Rationale or a PLR (stakeholder need) item upstream; with Rationale present no PLR trace is needed'")
rep("Necessary, not sufficient: FDAL (FD3), stakeholder-need trace (AR3) and ACR allocation (AR4) are shown",
    "Necessary, not sufficient: FDAL (FD3) and ACR allocation (AR4) are shown")
rep("[PROPOSED] ARR 1 data checks: FD1, AR1, AR2 and VV1 for every function", "[PROPOSED] ARR 1 data checks: FD1, AR1, AR2, AR3 and VV1 for every function")
rep("FD3, AR3 and AR4 are read from Jama and shown in the criteria table but are not part of this rule",
    "FD3 and AR4 are read from Jama and shown in the criteria table but are not part of this rule")
rep("AR3: 'ACRs with no PLR upstream'", "AR3: 'ACRs with neither a Rationale nor a PLR upstream'")
rep("AR3 counts an ACR as traced when a PLR (stakeholder need) item is upstream of it.",
    "AR3 passes an ACR that has a PLR (stakeholder need) item upstream or a filled Rationale.")

# ---------- WRI removal ----------
rep(",\n    wri: P.filter(p => p.wri.length).length, lvA:", ",\n    lvA:")
rep("  const W = SE.wriMeta;\n  const ssR =", "  const ssR =")
rep(", nW = Object.values(SE.wri).filter(e => e.st && e.st !== 'Not Started').length;", ";")
rep(" Asserted maturity (WRI) is shown beside them and never replaced by them.", "")
i = s.index('<div class="kpi"><b>${nW} of ${srcN(W.epics'); j = s.index('</div>', i) + len('</div>')
assert s.count('<div class="kpi"><b>${nW} of ${srcN(W.epics') == 1
s = s[:i].rstrip(' ').rstrip('\n') + s[j:]
rep('<th class="c">WRI epic</th>', '')
rep('<td class="c">${x.wri}</td>', '')
rep("function decisionsHtml() {\n  const W = SE.wriMeta;\n", "function decisionsHtml() {\n")
rep("workflow and maturity state in Jira (Critical Analysis F1)', 'Default used, [PROPOSED]. Maturity master is reopened by D-4.'",
    "workflow in Jira (Critical Analysis F1)', 'Default used, [PROPOSED]. Maturity is set by D-4.'")
i = s.index("['D-4', 'Maturity source', `<b>Open.</b> WRI"); j = s.index("`],", i) + 3
s = s[:i] + "['D-4', 'Maturity source', 'Plan (Brandon, 2026-12-10): this dashboard replaces interface maturity tracking in Jira. Maturity is measured from Genesys and Jama evidence with the [PROPOSED] checks; Jama pair components and sets carry no status field, SYSR and DES items carry document status.']," + s[j:]
rep("['D-6', 'N2 colouring default: measured completeness', 'Default used; asserted maturity is a toggle.']",
    "['D-6', 'N2 colouring: measured completeness', 'Measured completeness is the only colouring (see D-4).']")
rep("    if (m.col === 'asrt') cls = 'q0';\n    else { ", "    { ")
rep("""<button data-n2="col:asrt" aria-pressed="${m.col === 'asrt'}">Colour: asserted maturity</button>""", "")
i = s.index("(m.col === 'asrt' ? 'Asserted maturity comes from WRI"); j = s.index("every cell reads the same.' : ", i) + len("every cell reads the same.' : ")
s = s[:i] + "(" + s[j:]
rep(" · WRI: ${p.wri.join(', ') || '–'}</p>", "</p>")
i = s.index('  <div><span class="k">WRI epics (asserted maturity)</span>'); j = s.index('</div>\n', i) + len('</div>\n')
s = s[:i] + s[j:]
rep(""" · asserted: ${p.wri.length ? esc(SE.wri[p.wri[0]].st) + ' (WRI snapshot)' : 'no WRI epic'}</span>""", "</span>")
rep("<th>-501 ICD</th><th>WRI epic</th></tr>", "<th>-501 ICD</th></tr>")
rep("""</td><td class="s">${c.wri.map(k => link(JIRA(k), k)).join(', ') || '–'}</td></tr>`).join('')}""", """</td></tr>`).join('')}""")
rep(", p.wri.length ? '' : 'no WRI epic (information only, see D-4)']", "]")
i = s.index("  Object.entries(SE.wri).forEach(([k, w]) => {"); j = s.index("});\n", i) + len("});\n")
s = s[:i] + s[j:]
rep("<th>Measured</th><th>WRI</th></tr>", "<th>Measured</th></tr>")
rep("""<td>${LVL(p.lvl)}</td><td class="s">${p.wri.map(k => link(JIRA(k), k)).join(', ') || '–'}</td></tr>""", """<td>${LVL(p.lvl)}</td></tr>""")
rep("""${j.wri ? `; ${esc(j.wri[0])} ${esc(j.wri[1])} (asserted)` : '; no WRI epic'}""", "")
rep("""${JP.wri ? ` · ${esc(JP.wri[0])} ${esc(JP.wri[1])} <span class="m s">(asserted maturity, not an input to the computed state)</span>` : ''}""", "")
rep("(example, computed from evidence, no WRI)", "(example, computed from evidence)")
rep(""" · <span class="red">no WRI input</span></p>""", "</p>")
rep("'AMMP threads · WRI epics'", "'AMMP threads'")

# ---------- drill-down on demand ----------
rep("${intSection(sys)}${ifDrill(sys)}", "${intSection(sys)}${drillOn(sys) ? ifDrill(sys) : ''}")
rep("""${W ? `<td>${isDrill(l) ? `<a class="chip" href="#system-${sys.toLowerCase()}-${drillSlug(W)}" style="border-color:var(--amb)">${esc(W.pair.alias)} maturity · example data</a>` : ''}</td>` : ''}""",
    """${W ? `<td>${isDrill(l) ? (drillOn(sys) ? `<a class="chip" href="${intAnchor(sys)}" style="border-color:var(--amb)" aria-expanded="true">Close ${esc(W.pair.alias)} drill-down</a>` : `<a class="chip" href="#system-${sys.toLowerCase()}-${drillSlug(W)}" style="border-color:var(--amb)" aria-expanded="false">${esc(W.pair.alias)} maturity · open drill-down</a>`) : ''}</td>` : ''}""")
rep("""<p class="kick">${esc(sys)} internal interface · maturity drill-down</p>""",
    """<p class="kick">${esc(sys)} internal interface · maturity drill-down · <a href="${intAnchor(sys)}">close</a></p>""")
rep("  ${record}\n  <h3>Maturity along the AMMP path", "  ${record}\n  ${cmPanel(W)}\n  <h3>Maturity along the AMMP path")
# children: Control Model ID column
rep("<th>Child interface</th><th>Class</th>", "<th>Child interface</th><th>Control Model ID</th><th>Class</th>")
rep("const kids = W.children.map(([n, c, df, m, least]) =>", "const kids = W.children.map(([n, c, df, m, least, cid]) =>")
rep("""${esc(n)}</td><td class="s">${esc(c)}</td>""", """${esc(n)}</td><td class="num">${esc(cid || '–')}</td><td class="s">${esc(c)}</td>""")
rep("renderWorkspace((sy || 'eps').toUpperCase());", "renderWorkspace((sy || 'eps').toUpperCase()); wireCm();")
rep("Structural facts (alias, class, parent, children) from the Structures Interface Framework (08 Control Model, 2026-07-16).",
    "Structural facts (alias, class, parent, children) from the Structures Interface Framework (Draft) and the Control Model workbook (2026-12-09).")
# module
k = s.rindex('\n}\n</script>')
s = s[:k] + open(sys.argv[0].replace('patch_r5.py', 'r5_module.js')).read() + s[k:]
open(out, 'w').write(s)
print('ok', len(s))
