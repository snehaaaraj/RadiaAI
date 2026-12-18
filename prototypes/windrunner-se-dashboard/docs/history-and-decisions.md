# History, decisions and open findings

The record of what Brandon asked for, what was decided and what the data showed, from the build sessions on 2026-12-03 and 04. Read this before changing behavior the page already has, so earlier rulings are not undone.

## Original intent

Build a dashboard that helps teams navigate aircraft functions as they are allocated and decomposed into system functions. For each allocation or decomposition it should show:

- the relevant design information from the ACFD mechanisms
- the ACRs and SYSRs involved
- a format that is easy to read for one function or one topic at a time

The planned trace chain is: stakeholder needs → ConOps → use cases → ACF → ACFD → ACR → ADD (SEMP §4.1.2.1–4.1.2.4).

Brandon's answers that set the scope:

- **Home:** long term, the Radia AI suite (https://radia-ai-gilt.vercel.app/); for concept development, a Claude page.
- **Pilot:** FN.3.1.x / EPS, plus FN.7.9.1 as the reference function with filled mechanisms.
- **Topic views:** behavior category, regulation, associated functions, keyword search. ATA / JASC was added later.
- **Mechanism → system function link:** infer it now, add real links in Jama later.

## Revision log

| Rev | Date | Change and the reason for it |
|---|---|---|
| 1 | 2026-12-03 | Function page, behaviors × systems matrix, system view, topics. Data from Radia AI MCP + Violet. |
| 2 | 2026-12-03 | Graphics: trace figure with hoverable lines; IDEF0 redrawn as live hover elements with definitions from the Jama Inputs folders. Switched from Radia AI MCP to VioletGov and the browser (per-call approvals). |
| 3 | 2026-12-03 | Requirement trace pane under the functional trace: behavior → ACR → SOS → SYSR, a SYSR focus view, and function-path SYSRs kept visually separate from direct links. |
| 4 | 2026-12-03 | Fixed pane heights, after Brandon said moving the mouse between the views was "very jumpy". |
| 5 | 2026-12-03 | Radia template colors; 20–30% wider; left nav with all 107 ACFs in 8 groupings with carets, search, and an allocated-system filter; status text collapsed; smaller title; definition with Jama links and image popups; PUID chip removed; button renamed "Retrieve Current Data" with a tooltip; pinned trace selection; behavior allocation diagram dotted lines; IDEF0 library-item links. |
| 6 | 2026-12-03 | Use cases and change requests as separate collapsed lists with Jama links; references split onto separate lines with eCFR and JASC links. |
| 7 | 2026-12-04 | eCFR paragraph links on the Regulation topic; associated-function network with line tooltips (ACF row text), table with a "what it provides" column. |
| 8 | 2026-12-04 | Full JASC definition popups (from the FAA PDF); new ATA / JASC topic pane; associated-functions names fixed. |
| 9 | 2026-12-04 | White Radia logo and name at the upper left of the top bar. |
| 10 | 2026-12-04 | Systems-engineering layer (`se.json`): Dashboard, Aircraft N² and interface pair pages, System workspace, Checks; page retitled "WindRunner Systems Engineering". Function tab removed from the top bar. |
| 11 | 2026-12-05 | AMMP 02 function checks (FD1–FD8, FX1, FX2, AR1–AR4, VV1); a click in the left nav filters the current page to that function (filter bar with "Open function page"), except on function pages. |
| 12 | 2026-12-07 | Sticky top bar and breadcrumb; function-page section ribbon with scroll tracking and deep links (`#fn-3-1-1-idef`); ↗ icon on each nav entry opens the page; scroll chaining over figures (`overscroll-behavior:auto`); IDEF0 source/destination function IDs; red dashed one-way associated-function lines; Allocation tab (ACF × system J/M/G matrix; per-system SOS element table and SYSF × element matrix); Genesys IDEF0 for the 104 non-detail functions; decomposition view with filters and drill-down; Flight phases tab (AUA mission profile, phase detail, function × phase matrix) and a phase strip and use-case list on every function page. New data file `ops.json`. |

The files for each revision are in `03-Digital-Engineering-MBSE\Outputs\_work_function_navigator\revN\`, and the pointer and summary files are in `Outputs\Function-Navigator-Concept_2026-12-03*.md`. Later revisions hold only the files they changed; their README says where the rest are.

## Standing UI rulings (keep unless Brandon changes them)

- Use the Radia template colors; text tints may be darker for contrast.
- Wide layout. Most users have wide screens.
- Left navigation:
  - The emphasis is the X.X.X functions, organized under the 8 groupings and the X.X sub-groupings.
  - Search filters the list.
  - The system filter answers "which functions should an EPS engineer look at".
- Collapse anything users won't read regularly but that helps troubleshooting.
- Hover tips everywhere a line or code carries meaning. Content shown on hover has to be the source text, not a paraphrase: JASC definitions are verbatim and ACF associated-function rows are shown as written.
- Selections persist; the page must not jump.
- Every reference links to its source:
  - Jama items (with the correct project)
  - eCFR at paragraph level
  - the JASC PDF page
- Live Jama images can't load in a Claude page (CSP). Snapshot copies are acceptable; say so where they appear.
- (rev11) A left-nav click filters the current page; it opens a function only on function pages. (rev12) The ↗ icon always opens the function page.
- (rev12) The top bar and breadcrumb stay on screen; function pages carry the section ribbon in page order. New function-page sections get an `id="sec-<key>"` and a ribbon entry.
- (rev12) Figures must not trap the mouse wheel: no `overscroll-behavior:contain` on figure panes.
- (rev12) One-way references are drawn red dashed. IDEF0 arrows name their source or destination function (aircraft parent of a system function, else its own number).
- (rev12) Flight phase definitions come from the AUA (ASoT); function marks from the ACF "Applicable Flight Phases" table; use cases from Use Case items that refine the ACF ("Refined by").

## Data findings to carry into reports (as of 2026-12-03/04)

**Mechanisms and allocation**

- Mechanism items carry no trace links; ACFD → SYSF links exist only at function level.
- The FN.3.1.x mechanism items (WR-ACFD-375, -379, -377) still hold template rows. WR-ACFD-377 (IPPS, FN.3.1.1) sits outside its folder, and the behavior allocation diagram allocates nothing to IPPS.
- Behavior allocation diagrams:
  - FN.3.1.1 and FN.3.1.2: every behavior goes to EPS, "Responsible for all behaviors".
  - FN.7.9.1: every behavior goes to IPPS and FUEL, with sticky notes. These match the filled mechanism rows.
- ACR allocation: every ACR has one "Allocated to" link to an SOS Allocation item, and 21 of the 37 are suspect. FN.7.9.1 ACRs go to FUEL except WR-ACR-2509, which goes to IPPS. That differs from the mechanism rows, which allocate every FN.7.9.1 behavior to both.

**Requirement trace**

- Direct ACR → SYSR links exist only for FN.3.1.1: 15 links, 6 ACRs, 11 SYSRs, all of the generic "Related to" type.
- WR-SYSR-10137 is reachable only through WR-ACR-216.
- WR-ACFD-269 links to no FUEL system function.
- Recommendation: a dedicated derivation relationship type for ACR → SYSR.

**Jama and Genesys disagreements**

- The two disagree on the FN.3.1.x decomposition.
- Two SYSFs are both numbered EPS.FN.7.1 (WR-SYSF-1760 and -1767).
- EPS.FN.8.1 and 8.2 have no SYSRs.
- IDEF0:
  - FN.3.1.2: APU Power Takeoff has no Genesys link, Essential Electrical Power is typed Analog in Jama and Utility in Genesys, and four definitions read "TBD".
  - FN.7.9.1: Hydraulic Control Inputs has a different name in Genesys.

**Catalog**

- Self-links in ACF definitions: FN.3.1.1, FN.5.7.1, FN.7.2.1. For example, in WR-ACF-321 the "FN 3.1" link points to WR-ACF-321 itself.
- WR-ACF-362 (RESERVED) and WR-ACF-365 share FN.7.2.3.
- FN.7.2.6 is in Jama only.
- Landing system naming: Jama mechanism names use LDS, Genesys uses LAND [UNVERIFIED whether they are the same system].
- One mechanism name is misspelled "LiIGHT".
- Ten mechanism items match no live function.
- One IDEF0 global ID (GID-182453, a WR-TXT note) has no library item.

**rev12 findings (2026-12-07)**

- 6 ACFs have no "Allocated to" link to an SOS element: FN.2.1.9, FN.5.1.3, FN.6.3.3, FN.6.3.5, FN.7.2.6, FN.7.9.3. 4 ACFs are refined by no use case: FN.2.1.9, FN.6.3.3, FN.6.3.5, FN.7.2.6.
- FN.7.2.6 has no Applicable Flight Phases table; FN.3.1.2's table header reads "ENDGD" (read as ENGSD).
- 196 of 639 associated-function references between catalog ACFs are one-way.
- SYSF allocations in SOS ALLOCATIONS: SubSYS 503, CMP 23, SYS 13, untyped 10, EQUIP 0. ACF allocations: SYS 242, CMP 8, ITM 7, SubSYS 1.
- EPS SYSFs allocated in SOS are numbered EPS.FN.9.x; Genesys EPS system functions are EPS.FN.1.1–7.2.
- 19 SOS items have no kind prefix in their name (FPS, IPPS, Nacelle children).
- 66 of 97 use cases carry no phase code in their title; 14 are mapped by title keyword [ASSUMPTION].

## Open items

- Detail pages (trace, requirement, ACFD IDEF0) exist for FN.3.1.1, FN.3.1.2 and FN.7.9.1 only; the other 104 functions have catalog pages with Genesys IDEF0, decomposition, phases, use cases, SoS allocation and associated functions (rev12).
- Use-case list for the tool itself: Claude Doc "WindRunner SE tool: user use cases" (https://claude.ai/artifact/1RTtSfhSN5XEcHW6wDufnn), with ranked gaps and open questions.
- Behavior-category filter on the decomposition view needs a Genesys attribute; not derived from names.
- The behavior allocation diagram transcriptions are interim until the mechanism items are filled (JDP).
- Radia AI migration has not started; see radia-ai-migration.md.
