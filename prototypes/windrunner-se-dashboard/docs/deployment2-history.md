# Deployment 2: revision history, rulings and findings (rev1–rev14, 2026-12-09 to 12-15)

Deployment 2 is the current page: the artifact titled "WindRunner Systems Engineering", slug `487ebeb1-76df-499c-9169-a1e994e8a23a`, URL https://claude.ai/artifact/9xDYLjqTqMXh6xxQ9G2vLZ, owned by Brandon Wilson (SE&I, Aircraft Integration Lead) in the Radia Claude Team account and shared with named users. It restarted at rev1 from deployment 1 rev19 (old artifact `6aea8208-…`, in another org, no longer editable) and its handover note.

Each revision's full README (what changed, why, sources, version ids, rollback) is in `references/revisions/d2-revN.md`. Read the README of any revision whose feature you are about to change. Deployment-1 rev13–rev19 are not in `history-and-decisions.md`; their READMEs are in the rev19 zip and the handover note in Brandon's `04-AI-Tool-Dev\Outputs\` folder.

Read this file before changing behavior the page already has. Each entry says what Brandon asked for and why, so a later change does not quietly undo it. Rulings are Brandon's unless marked otherwise.

## Contents

1. Revision log
2. Standing rulings (deployment 2)
3. Check IDs and the check register
4. Data findings worth carrying into reports
5. Open items and offered next steps
6. Relationship to the AMMP Forge app

## 1. Revision log

| Rev | Date | What changed, and why |
|---|---|---|
| 1 | 12-09 | Redeployed deployment-1 rev19 unchanged into a new artifact in the Radia Claude Team org (old page not editable from this account). |
| 2 | 12-10 | Full Jama REST pull: detail data for all 107 functions (was 3). Top bar "Data snapshot as of Date \| Time" + "Pull latest data" (Jira and Violet only). Every count with a source is a link (`srcN`) to its items. Dashboard targets **ARR 1** (not Preliminary) and tracks AMMP threads 02 (SEI-2293) and 06 (SEI-2923). Orientation graphic from the Digital Engineering Plan schema. Allocation split between Aircraft and System pages. External toggle filters the pairs list too. System N2 rows: inputs, outputs, "not on a link". Removed "three detail functions" notes: the tool must work for **all** functions. Full Jama pull for all functions. |
| 3 | 12-10 | Dashboard text condensed into collapsed panes. AMMP threads on one line, coloured like the Confluence maturity table (Draft #ffbdad, Preliminary #fffae6, Advance #abf5d1, Radia Final #b3f5ff, Regulatory Final #4c9aff), drawn as a milestone ("bird on a wire") chart. **Top-down gap triage**: fix order in four tiers so aircraft-level gaps are fixed before they propagate (T1 FD1 FD2 FX1 FX2; T2 AR1 AR3 AR2 VV1; T3 FD4 FD6 FD5 AR4 FD7; T4 SF1 SF2). Topics follow the left-panel filters. |
| 4 | 12-10 | PLR is the stakeholder-need item type (AR3). Jama search links failed after the sign-in redirect, so counts open an in-page list with item links (`perspective.req#/items/{id}?projectId=46` survives the redirect), Copy keys, and a search link. **Everything under WR-CMP-251 RECYCLE (Jama container 474995) is excluded** from every view and list. |
| 5 | 12-10 | AR3 passes if a PLR is upstream **or** Rationale is filled; AR3 joins the [PROPOSED] ARR 1 Draft rule (FD1, AR1, AR2, AR3, VV1; FD4 too for Priority 1 and 2). **All WRI (Jira interface epic) references removed**: this dashboard replaces interface maturity tracking in Jira (decision D-4). IF-001 Wing↔Fuselage drill-down appears only when its link is clicked. Added the Structures Control Model prototype rows (Prototype column N = Yes), RASCI and the 10 Wing↔Fuselage interface elements; labelled a spreadsheet snapshot, target system of record Violet. |
| 6 | 12-10 | Truncated Trace boxes show a local tooltip with the full text, in addition to the right-pane detail. |
| 7 | 12-11 | Threads 02 System Level Definition (SEI-2886), 03 Aircraft Architecture & Design (SEI-2242), 03 Systems Architectures & Design (SEI-2900) added to the AMMP wire. "System maturity by thread" table (14 metrics AAD-M, SLD-M, SAD-M; counts and shares only, no thresholds exist). Page-vs-Jira milestone mismatches listed. Agent access: `sysmat.json` metric registry and `agents.md`. |
| 8 | 12-11 | System maturity rows = the **15 top-level systems of the Jama SOS ALLOCATIONS** (WR-CMP-648); lower-level systems summed into their parent (CDS, STAIR → AFS; BAMS, ECS, WAIS, OXYGEN → AMS) and broken out on the System page. Panel follows the System lens. Shares drawn as pill bars like the System table. Duplicate SYSF-number note sits under SLD-M1. **Check and metric register** on the Checks page; every bare check ID on the page links to `#checks-def-<ID>`. JASC tab links the FAA JASC code table PDF and the WindRunner tailored `JASC Code Table.xlsx` (SE&I SharePoint). |
| 9 | 12-11 | Navigator group headings (FN.x, FN.x.y) filter the page to every function under them; the caret only expands. Trace follows the navigator; the Function set selector was removed. |
| 10 | 12-11 | Jama search links use `documentKey:("K1" OR "K2" …)`; Jama's search box refuses four or more `documentKey:"K" OR` clauses. Over 200 keys: one link per 200. Register "Open now" column with fix links, following the navigator scope. |
| 11 | 12-11 | Jama delta refresh (see data-sources.md §6). Data-source figure rebuilt after the RM Best Practice information models: aircraft-level and system-level bands, tools per box, Genesys linked to the ACFD, no requirements flow into Genesys. |
| 12 | 12-11 | Figure refinements: Use cases upstream of ACF ("Refined by"); ADD absorbed into "Aircraft function design · ADD / ACFD · IDEF0" (no "mechanisms"); Genesys Functions and Items trace to that block; ACFD→ACR line enters ACR left of the blue arrows; SOS allocations right of System design, matched 1:1 to Genesys Components. **No `.json` file names in page text.** |
| 13 | 12-14 | **Left menu always resets the right side**: probe found System page, Flight phases, function and pair pages ignoring the lens (and the pair page ignoring group clicks). `#system` is now an all-systems view; "All systems" on a workspace goes there. Phases narrow to lens functions. Function and pair pages keep the item and add a lens bar (relation, workspace link, Clear lens). **"System maturity by thread" replaced by "System readiness by AMMP thread"**: one column per AMMP thread (all five), pie of the 15 systems with per-thread hover, cell click opens a dialog with the checks (IDs link to the register). Toggle: against ARR 1 / against each thread's next state. **Regulation topic** links the ACP (container 504718) and SSCP (504726) in Jama project 78. Result: 0 of 15 systems ready for ARR 1 under the [PROPOSED] Draft rule. Version `1797274088-c8da`, 211 tests. |
| 14 | 12-15 | **Connector name fixed.** The org installed the VioletGov custom connector as "Violetgov MCP"; the page declared and called "VioletGov", so viewers saw "needs a connector: VioletGov, Not set up yet". Declaration and `const SERVER` now "Violetgov MCP"; error and tooltip text updated; stale "Check Violet now" hint fixed. `exploreEntities` argument and payload shape confirmed against the live connector. Declaration `1797362836-c20d`, page `1797362842-5b6c`, 218 tests. |

Revision folders (Brandon's machine): `C:\AI\WindRunner-SE\04-AI-Tool-Dev\Outputs\_work_function_navigator_v2\revN\`, each with README, scripts and test results. Later revisions hold only changed files; the README says where the rest are.

## 2. Standing rulings (deployment 2)

Keep these unless Brandon changes them.

- **Register:** internal aerospace SE work product. Terse, traceable, no marketing tone. Never invent IDs, dates, figures, org names or gate criteria; mark gaps [UNVERIFIED], [ASSUMPTION] or [PROPOSED].
- **Scope:** every view works for all 106 live functions, not a pilot subset.
- **Target milestone:** ARR 1 ([AMMP-A1], Jira release 2027-04-05). Draft rule is [PROPOSED]; FD3 (FDAL) and AR4 are shown but not part of it.
- **Top-down triage:** aircraft-level gaps first; the four-tier fix order stays.
- **RECYCLE exclusion** (Jama 474995) everywhere, including lists and counts.
- **No WRI / Jira interface-epic maturity** on the page. Interface maturity is measured from Genesys and Jama evidence (D-4).
- **No data-file names in page text.** Keep data files and the `<link rel="alternate">` in `<head>` for agents.
- **Navigator:** System lens narrows the tree; a group heading or function filters the current page; on a function page a function click opens it; the ↗ icon always opens. Trace and Topics follow the navigator.
- **Jama links:** item links `perspective.req#/items/{id}?projectId=46` (UC project 83). Search links use the grouped `documentKey:(…)` form and need the user signed in first.
- **IF-001 drill-down** opens only from its link. Control Model content is a spreadsheet snapshot, not ASoT; relationships will live in Violet.
- **Left menu resets the right side on every page.** Lens or navigator changes re-render the current page. Pages scoped to one item (function, interface pair) keep the item and state its relation to the lens; `#system` with no lens is the all-systems view. Any new page must follow the lens and the navigator filter; the rev13 probe tests cover this.
- **System readiness rows:** SOS ALLOCATIONS top level only; lower levels on the System page; lower-level rows with nothing in scope are never shown as ready. **One column per AMMP thread**, taken from `jira.json` threads (a new thread adds a column). Details live in the cell drill-down dialog, not extra columns.
- **Readiness rules:** 02 ALD = functions meeting the [PROPOSED] Draft rule; 06 = pairs meeting [PROPOSED] Maturity A; 02 SLD, 03 AAD, 03 SAD = average share of their measures, never Met or Not met while the thread pages set no thresholds. "Due at ARR 1" = a state whose Jira fix version date is on or before the target (only 02 ALD a1. DRAFT on 2026-12-11).
- **Data-source figure:** two levels (aircraft, system), tools per box, relationships as in the RM Best Practice information models; Genesys linked to ADD/ACFD, no requirements flow into Genesys; AMMP and SharePoint shown as governance.
- **Inherited from deployment 1** (history-and-decisions.md): Radia template colours, wide layout, fixed pane heights (no jumping), hover text quotes the source verbatim, every reference links to its source, troubleshooting text collapsed, red dashed for one-way references.
- **Data handling:** Radia Legal: no export-controlled ("technical") data in Claude Team. The Structures Interface Framework docx is marked EAR 9E991 (no license required); Brandon cleared the three Structures files as process content. Ask before reading anything else with an export marking.
- **Connectors:** do not use the Radia AI MCP (Jama) connector (manual approval per call). Use the built-in browser signed in to Jama, and the VioletGov connector (display name "Violetgov MCP", tools `mcp__Violetgov_MCP__*`, available from 2026-12-15). The page declaration and `SERVER` must use the display name exactly.

## 3. Check IDs and the check register

| Prefix | Per | Source |
|---|---|---|
| FD, AR, VV | aircraft function | 02 Aircraft Level Definition rows (Function Definition, Aircraft Requirements, V&V) |
| FX | aircraft function | ACFD and IDEF0 existence |
| SF | aircraft function | ACFD → SYSF → SYSR flowdown |
| X | system pair | 06 Aircraft Systems Interface Definition |
| AAD-M, SLD-M, SAD-M | system | threads SEI-2242, SEI-2886, SEI-2900; counts only |
| RULE- | Structures interface | Control Model workbook (external) |
| D- | decision | decisions table, not checks |

Since rev13 the AAD-M, SLD-M and SAD-M IDs appear in the readiness drill-down dialog, not in table columns. Definitions live in the page code (`FCK`, `CK`) and `sysmat.json`. Brandon was asked (rev8) whether to rename to one pattern (e.g. F-ALD-1, I-06-1, S-SLD-1); no answer yet, so IDs stay stable. Add the Forge app's K1–K9 to the register as external if asked.

## 4. Data findings (as of the 2026-12-11 refresh)

- No ACF Approved; FDAL TBD on all 106 ACFs. ACFDs: 104 Ready for Review, 2 Draft.
- Draft [PROPOSED] 86 of 106 after the refresh: WR-ACF-732 and -733 became Priority 2, so FD4 applies and fails.
- 15 functions have no ACFD → SYSF link; AR4 fails for 5 functions.
- No SYSF Approved; only 3 mechanism items at SoS Review Complete; SySFDs exist only for EPS, LAND, APU.
- Duplicate SYSF numbers: APU.FN.1.1–1.4 twice, EPS.FN.7.1, LAND.FN.3.2. LAND.FG.2/.3 hold copied design folders. 352 SYSF carry no system prefix.
- Not placed under any SOS top-level system: EWIS (Genesys system, SOS component "CMP: AFS - EWIS"), FCL, HYD.
- Thread page vs Jira: 02 SLD later states are one milestone later in Jira; 03 SAD header says DRAFT at B2, Jira and the intent text say B1; 03 AAD agrees.
- Readiness (rev13): 0 of 15 systems ready for ARR 1; fewest open functions LIGHT 1 (8/9), HPS, RAT and HLS 2 each. 02 SLD, 03 AAD, 03 SAD and 06 have nothing due at ARR 1 (first states B1, B2, B1, C1).
- Live rev12/rev13 `se.json` repeats the FD3 and AR4 notes three times; the bundle's `update_fdc.py` writes each once, so the next data publish fixes it.
- `fnGap` (dashboard fix-order bucket) omits AR3 from its Draft list; not yet fixed.
- Control Model (IF-001): two ICD objects implement IF-001 (EXE-004 planned, EXE-018 active); RULE-001 fails (no owner in the inventory); REL-001 direction reversed; R/r defined three ways; WtF sheet headers D and G swapped.

## 5. Open items and offered next steps

- **Asked 2026-12-14, no answer yet:** which reading the readiness pie uses: strictly against ARR 1 (current default), against each thread's next state, or against ARR 1 with [PROPOSED] thresholds Brandon sets for the 02 SLD, 03 AAD and 03 SAD measures. Keep both modes until he answers.
- ACP and SSCP (Jama project 78): only linked; how teams will use them is still in work. Do not read or build checks on them until asked.
- Trim overlap with the AMMP Forge app (wire to one line per thread, drop page-vs-Jira checks and the Jira pull, K1–K9 in the register): offered, not yet approved.
- Evidence feed into the Forge Close-out Board (transport: Confluence attachment, Forge storage resolver, or Radia AI): proposal not yet written.
- Thread pages: criterion IDs and thresholds per maturity state (offered draft for champions).
- Mapping HYD → HPS and FCL → FCS is unconfirmed; not applied.
- INTR has no Jama item type of that name; FICD and INT stand in [ASSUMPTION].
- Violet connector installed 2026-12-15 ("Violetgov MCP"). Genesys counts on the page still date from the 2026-12-04 Violet read until a data refresh is run through it.

## 6. Relationship to the AMMP Forge app

The Forge app (Confluence, app id `2263217c-…`, source in `05-Maturity-Management/Outputs/Closeout-Board-Deploy`) has three modules: Milestone Close-out Board (Champion dashboard, page 1343029288), AMMP Executive Summary (Leadership, 1351745539), My Work Timeline (Individual, 1420328962). It measures AMMP **process** from live Jira/Confluence (K1–K9). This page measures **engineering content** evidence from Jama and Genesys. Do not duplicate Forge features here; link to the board instead.
