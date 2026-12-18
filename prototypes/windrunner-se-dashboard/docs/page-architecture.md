# Page architecture (index.html)

There is one file, about 900 lines: CSS in `<head>`, the HTML shell, then one script. Data comes from `data.json` and `catalog.json` beside the page, and images from `img/`. The line numbers below drift; find things by function name.

## Contents

1. Visual system
2. Layout and fixed pane heights
3. Routes and views
4. Code map
5. Interaction patterns to keep
6. Data shapes
7. Artifact constraints

## 1. Visual system

The colors come from Radia Basic Slide Template v2.2 (theme "2022 Radia"; values from the `windrunner-slide-deck` skill table). They are CSS tokens in `:root`, each light and dark through `light-dark()`:

| Token | Use | Value |
|---|---|---|
| `--navy` / `--co` | header strip, function boxes | #2B3F4D |
| `--co2` | accent, links, filled mechanism rows, behavior allocation diagram lines | teal #076557 (dark mode mint #41CDB4) |
| `--mint`, `--gen` | Genesys lines, nav underline | #41CDB4 (light mode uses #1fa88f for line contrast) |
| `--jl` | Jama-link-only lines | blue #23A4DE (light #1c8fc2) |
| `--yellow`, `--note` | diagram sticky notes, search marks | #FED14A, pale tint #fff6cf |
| `--red` | flags | #FF4334 (text uses #d0382a for contrast) |
| `--amb` | template rows and warnings | darkened yellow #8a6a00 |
| `--ln` | neutral edges that must read in dark mode | navy / #c9d3da |
| `--zone` | pale panels | #eefaf7 |

- **Fonts:** `"FK Grotesk"` / `"FK Grotesk Medium"` (Radia fonts, used only where installed) with Inter from Google Fonts as the fallback. `--hf` is the heading stack.
- **Header:** white Radia logo (`img/radia-logo-white.png`, 34 px tall), a divider, the title, the snapshot date and the tabs.
- **Text:** red and yellow text use darkened tints of the brand colors; brand values are kept for fills and lines.

## 2. Layout and fixed pane heights

- **Page width:** `.wrap` max-width 1760 px, left navigation 330 px.
- **Figures:** each figure is a `.figwrap` with the variable `--fh` (figure height) and a `.tip` hover panel.
  - At 1280 px and wider the tip sits beside the figure at the same height (`--tw`, defaulting to `--fh`).
  - Below 1280 px the tip sits below the figure at a fixed 200 px.
  - Below 700 px the heights are released.
- **Current heights:**
  - Trace figure 480 px
  - IDEF0 620 px
  - Requirement figure 540 px, inside a `.rqbody` of 660 px (900 px below 1280)
  - Trace tab: the figure takes its natural height; the tip is 560 px and sticky
  - Associated-function network: `targets × 30 + 50`
- **Why the heights are fixed:** hover and selection may change content only, never layout. Brandon reported the page as "very jumpy" when the tip panels resized; the fix was these fixed heights, and `scripts/test_page.py` checks them. New panels that change content on hover or click get a fixed height too.
- **Collapsed by default:** status and troubleshooting text goes in a `<details>` box:
  - "About this snapshot" in the left navigation
  - "Model consistency checks" (flags, allocation by source, Jama versus Genesys decomposition)
  - IDEF0 parameter and library item table
  - untagged statements, use cases, change requests, references

## 3. Routes and views

Routes use plain hash names (`#name` only; the artifact viewer passes nothing else).

| Hash | View | Function |
|---|---|---|
| `#fn-3-1-1` (detail set) | Full function page | `renderFn` |
| `#fn-x-y-z` (any other catalog function) | Catalog page: definition with Jama links, allocated systems, behaviors | `renderStub` |
| `#trace` | Group trace (FN.3.1 or all detail functions) with IDEF0 flow arcs | `renderTrace` |
| `#system-eps` | What aircraft functions ask of a system | `renderSystem` |
| `#topics` | Tabs: Behavior category, Regulation, ATA / JASC code, Associated functions, Keyword search | `renderTopics` → `tBeh`, `tReg`, `tAta`, `tAssoc`, `tKw` |
| `#dash`, `#aircraft`, `#n2`, `#if-a-b`, `#system-xxx`, `#checks` | rev10/11 systems-engineering layer | `renderDash`, `renderAircraft`, `renderPair`, `renderWorkspace`, `renderChecks` |
| `#fn-x-y-z-<sec>` | Function page scrolled to a section (`uc`, `trace`, `req`, `idef`, `dec`, `beh`, `alloc`, `assoc`, `ref`) | `route` → `afterFn(num, sec)` |
| `#phases`, `#phases-crs` | Mission profile, phase detail, function × phase matrix | `renderPhases`, `phDetail`, `phMatrix` |
| `#alloc` | Allocation: tabs "Aircraft functions → systems" and "System functions → system elements" (state in localStorage `fnav.alv`, `fnav.asys`) | `renderAlloc`, `allocFn`, `allocSys` |

rev12 shell: `.strip` (sticky) → `.wrap` → `aside` + `.col` (`#crumbs` sticky breadcrumb and ribbon, then `#main`). `crumbs(h)` runs at the top of `route()`; `--hh` and `--ch` CSS variables hold the bar heights for `scroll-margin-top`. rev12 code is the block after "rev12: orientation …" near the end of the script (source `scripts/r12_module.js`); helpers: `XI()` index of `se.json` Items by number and functions by number, `ends(uuids, selfNum)` source/destination labels, `decModel(num)`, `recip(s, t)` reverse-reference check.

The function page runs from top to bottom:

1. header: kick line, title, definition with links, figure buttons, Retrieve Current Data
2. trace figure
3. requirement trace pane
4. IDEF0 figure with the library table
5. behaviors × systems matrix
6. detail panel
7. associated functions
8. model consistency checks
9. details (untagged statements, use cases, change requests, references)

Function page order at rev12: header → use cases and phases (`sec-uc`) → trace → requirement trace (`sec-req`) → IDEF0 (`sec-idef`) → decomposition (`sec-dec`) → behaviors × systems (`sec-beh`) → detail → SoS allocation (`sec-alloc`) → associated (`sec-assoc`) → checks → references (`sec-ref`). Catalog pages: header → `sec-uc` → allocated systems → `sec-beh` → Genesys IDEF0 → `sec-dec` → `sec-alloc` → `sec-assoc`.

## 4. Code map

| Area | Functions |
|---|---|
| Boot and navigation | `boot`, `renderTree`, `fnMatch`, `fnSystems`, `sysWhy`, `hiTxt`, `route`, `store` (localStorage wrapped in try/catch) |
| Popups and lightbox | `defHtml` (definition segments → links, self-link flag), `popHtml` (handles `data-img`, `data-doc`, `data-jasc`), `wirePop` (one delegated handler; `#pop` is position:fixed and pointer-events:none), `figBtn` |
| Function page | `renderFn`, `mechCell`, `badOf`, `allocPanel`, `detail`, `decomp`, `assocFn`, `flagsOf`, `upList`, `refBlock`, `refTok`, `libTable` |
| Shared figure engine | `TIPS` + `tipId` (tip HTML registry), `wireFig(root)`, `syncPin(f)`, `legend` |
| Trace figure | `drawTrace(root, fns, flows)`. Node ids `F:`, `B:fn:num`, `S:sys`, `Y:num`, `R:sysfKey`; columns 0–4 carry `data-col`. Edge kinds: def, mech, bad, mechTemplate, mechOutside, genOnly, linkOnly, both, jama, gen, legacy, req, flow. |
| Tip builders | `tipFn`, `tipBeh`, `tipMechRow`, `badTip`, `tipBad`, `tipMechTemplate`, `tipGenOnly`, `tipLinkOnly`, `sysfTip`, `tipLink`, `tipReq`, `tipSys`, `paramTip` |
| IDEF0 | `drawIdef(root, f)`: controls from the top, inputs from the left, outputs to the right, mechanisms from below; Jama folder items joined to Genesys Items by global ID through ASOT |
| Requirement pane | `behReq`, `reqCoverage`, `drawLayered` (generic layered SVG; the column with the most nodes anchors it), `drawReqBeh`, `drawReqSysr`, `renderReqPane`, `pickReq` |
| Live check | `liveCheck`: `exploreEntities` on connector `SERVER` = "Violetgov MCP", 2 calls, through `claude.use('mcp')`; errors branch on code |
| Topics | `corpus`, `tReg` + `ecfr`, `cfrA`, `linkRegs`; `tAta`; `assocEdges`, `grpOf`, `fnName`, `fnLink`, `tAssoc`; `tKw` |

## 5. Interaction patterns to keep

- **wireFig:** every figure node or edge is `<g class="n|e" data-id data-rel data-tip [data-pick] [data-col] tabindex="0" role="button">`, with an invisible wide hit path `path.h` and a visible `path.v`.
  - Hover, focus or click shows the tip.
  - When nodes carry `data-col`, the highlight follows the whole path in both directions (`walk`).
  - An element with `data-pick` pins itself and calls `root.onPick(pick)`.
  - Clicking empty figure space releases the pin.
  - `root.pinBy(pick)` restores a pin after a redraw.
  - Brandon asked that selections persist when the mouse moves away.
- **Links back to the source:** every item shown links to its home.
  - Jama items use the URL formats in data-sources.md, with the right projectId.
  - CFR citations go to eCFR at paragraph level.
  - ATA codes go to the JASC PDF page, with the definition shown in a popup.
  - Definition links keep the original Jama hrefs; a popup shows the target item or the snapshot image.
- **Allocation lines:**
  - Solid lines are filled mechanism rows.
  - Dotted lines are behavior allocation diagram allocations not yet in a mechanism item; they replace the function-level template line.
  - A function-level line stays only for a system with a mechanism item but no diagram allocation.
- **Text from data:** escape it with `esc()` before it joins HTML or SVG. External links get `target="_blank" rel="noopener"`.

## 6. Data shapes

`data.json` holds:

- `meta {snapshot, sources[], notPulled[]}`
- `functions[]`, each with:
  - `fn`, `name`
  - `acf {key, url, definition, defSeg, behaviors[], associated[], notes, regs}`
  - `acfd {key, url, statements[], references, refLines[], …}`
  - `figures {figure_bad, figure_idef0}`
  - `mechanisms[]`, `mechFolder`
  - `acrs[]`, `sysfLinks[]`
  - `upstream[] {key, name, url, type, status}`
  - `genesys {performers, children, …}`
  - `idef0 {params[] (with lib), genesysOnly[], notes, mechanisms}`
  - `bad {fig, url, img, note, alloc[{num, system, note}]}`
- `sysf{}`, `sysr{}`
- `req {items, acr, up, down}`, each link `{key, rel, suspect}`
- `genesysParent{}`
- `jasc{code: {title, def, page, url}}`

`catalog.json` holds:

- `groups[]`: `{num, name, key, url, fig, subs[{num, name, key, url, fig, fns[]}]}`
- `fns{num: {key, jamaId, status, name, defSeg, beh[[num, category, text]], url, mech[{system, key, jamaId, status, filled}], gperf[], gsub[], inGenesys, detail}}`
- `systems[[sys, count]]`
- `dropped[]`, `mechUnmatched[]`, `notInGenesys[]`
- `links{docId: {key, name, status, type, url, img?}}`

## 7. Artifact constraints

- **What the page can load:** its own files plus fonts.googleapis.com and cdnjs. Remote images and fetches to other hosts are blocked, so Jama images are snapshot copies in `img/` and live Jama data is not possible from the page.
- **Live data:** the only live path is the declared capability `{"mcp":{"servers":[{"server":"Violetgov MCP","tools":["exploreEntities"]},{"server":"Atlassian","tools":["searchJiraIssuesUsingJql"]}]}}` (rev14). `server` is the connector's claude.ai display name, not the tool prefix; the declaration and `const SERVER` must match it exactly, or viewers see "This artifact needs a connector … Not set up yet". Check with ListConnectors.
- **localStorage:** works per viewer; it holds the open nav groups and the system filter.
- **Sandboxing:** no alert, confirm or window.open; links open outside the page.

## 8. Deployment 2 notes (current page)

- **Files:** `index.html` (about 380 kB), `data.json` (about 8 MB, all 106 functions), `catalog.json`, `se.json` (Genesys layer, function checks `fdc`, meta incl. `jamaTypeCounts`), `ops.json`, `wtb.json` (IF-001 drill-down and Control Model `cm`), `jira.json` (AMMP threads), `jkeys.json` (Jama key → [id, name] for item links), `sysmat.json` (system metrics, schema `radia.windrunner.sysmaturity/1`), `agents.md`, `img/`.
- **Script scope:** the main script is one block `{ … }`. Insert new code before the final `\n}\n</script>`, not before `</script>`, or it cannot see `const` declarations. Globals such as `SE` are not reachable from Playwright `page.evaluate`; fetch the JSON there instead.
- **Patching:** one `patch_rN.py` per revision, applied to the previous revision's `index.html`; every anchor asserted to occur exactly once; module code in `rN_module.js`. Run `node --check` on the extracted script after each patch.
- **Key functions:** `rel()` / `rel1()` (navigator filter: single function or group with `grp`, `members`), `scopeFns()`, `fnfBar()` / `grpBar()`, `srcN()` / `openSrc()` / `JAMA_Q` / `JAMA_QL` (count links and item lists), `ckOf`, `fixKeys2`, `FCK`, `CK`, `FIXWHAT`, `TIERS`, `fixOrder`, `ckRegister` / `ckOpen` / `linkCheckIds` (check register and ID links), `ammpWire`, `smSection` / `sysMatSys2` / `smtCell` / `smtSys` / `smDrill` / `wireSm` (readiness by thread; `#smdlg` dialog; `st.smMode` arr1|next, stored), `renderSystems` (all-systems view), `lensBar`, `phLensOk`, `pairRelNote`, `setLens` (re-render list), `orientFig` (data-source figure), `ifDrill` / `cmPanel` (IF-001), `renderChecks`, `renderTrace`.
- **Routes:** `#dash`, `#aircraft…`, `#system` (all systems), `#system-<sys>[-sec]`, `#if-…`, `#n2`, `#checks`, `#checks-def-<ID>`, `#trace`, `#phases`, `#topics`, `#fn-x-y-z[-sec]`.
- **Tests:** `scripts/d2/test_page.py <site dir> --port <p>`: Playwright, about 210 checks (211 at rev13) including layout stability, dark mode and every revision's features. Tests share one page, so reset state they depend on (System lens, navigator filter, "show all" toggles); see the rev7–rev13 blocks for the pattern. `/tmp/lensprobe.py`-style probe: for each route, set lens AMS → All → FUEL and compare `#main`; the rev13 block holds the asserted subset.
