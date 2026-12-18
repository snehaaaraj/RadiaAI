# Function navigator, deployment 2, rev5 (2026-12-10)

Artifact 487ebeb1-76df-499c-9169-a1e994e8a23a, version 1796943669-e7f2 (base 1796942077-c83f). Changed files here: index.html, se.json, wtb.json. Unchanged files (data.json, catalog.json, jira.json, jkeys.json, ops.json, img/) are in rev4.

## Changes
- AR3: an ACR passes with a PLR upstream OR a filled Rationale (Brandon, 2026-12-10). AR3 added to the [PROPOSED] ARR 1 Draft rule. Result: AR3 passes on 105 functions, n/a on 1; Draft count unchanged at 88 of 106.
- All WRI references removed from the page and from se.json/wtb.json (KPI tile, System/pair/Jama-component columns, N2 asserted-maturity colouring, Checks rows, X6 note, drill-down text, D-4 rewritten as: this dashboard replaces interface maturity tracking in Jira).
- IF-001 drill-down renders only when its Drill-down link is opened; link toggles to Close.
- New "Structures Control Model, prototype rows" panel in the drill-down: ownership, RASCI, graph and table of the 7 Prototype = Yes rows (all 51 on toggle), 10 Wing <> Fuselage interface elements, Model Rules run on the prototype rows, 6 findings.
- Child interfaces carry Control Model IDs (IF-006, IF-007).
- Removed an unsourced surname from the AR3 note in se.json.

## Sources
- WindRunner_Structures_System_Control_Architecture_and_Object_Inventory.xlsx (SharePoint aircraftstructures, 04. Control Model, modified 2026-12-09)
- WR Interfaces RASCI.xlsm (same folder, modified 2026-12-09), read as text through the Microsoft 365 connector
- WindRunner Structures Interface Framework Philosophy.docx (Draft, modified 2026-08-26). Marked EAR controlled, ECCN 9E991, no license required.

## Open
- [UNVERIFIED] fairing-supplier R column position on RASCI rows 16/17 (text export only; .xlsm could not be fetched as a file).
- ICD topic mapping of the elements is [ASSUMPTION].

Tests: scripts/r5_test.py, 160/160 pass (test_results.txt).
