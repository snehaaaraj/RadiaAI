# Data sources and refresh recipes

Every input file in the working folder's `raw/`, where it came from, and how to pull it again. `scripts/d1/build_data.py` reads these and writes `data.json` (the three detail functions plus shared data) and `catalog.json` (all aircraft functions for the left navigation).

## Contents

1. Connector and access rules
2. Jama identifiers, URLs and relationship types
3. Raw file inventory
4. Recipes: Violet, Jama REST in the browser, binary transfer, JASC, behavior allocation diagrams
5. Adding a function to the detail set

## 1. Connector and access rules

- **Radia AI MCP (Jama connector): do not use** unless Brandon approves it in the session. Every call needs manual approval. IT has been asked to remove that.
- **VioletGov** (claude.ai connector "Violetgov MCP", tools `mcp__Violetgov_MCP__*`, installed in the Radia org 2026-12-15): the default source for Jama and Genesys content. Load the `windrunner-violet-genesys-check` skill for property keys and token discipline. Load the tools in one ToolSearch call: `select:mcp__Violetgov_MCP__exploreEntities,mcp__Violetgov_MCP__getEntityRelationships,mcp__Violetgov_MCP__getVioletEntitiesByIds`.
- **Built-in browser, signed in to Jama:** use it for anything Violet does not hold. That covers folder contents, relationships, item text past 8,191 characters, diagram and attachment images, and project IDs. Tools are `mcp__remote-devices__Claude_Browser__*`; load the `built-in-browser` skill first. Claude in Chrome has been unavailable in these sessions.
- **Violet limits seen so far:**
  - Jama descriptions are truncated at 8,191 characters.
  - Jama folders are not synced; every item's container is the project node.
  - Jama relationships are not exposed.
  - Genesys `input to` links carry `metadata["Genesys-triggering"]` (control = true), added 2026-12-03.

## 2. Jama identifiers, URLs and relationship types

| Thing | Value |
|---|---|
| Item URL, Aircraft Project | `https://radia.jamacloud.com/perspective.req#/items/{apiId}?projectId=46` |
| Item URL, Use Cases project (UC-OpsCon-*) | same with `projectId=83`; without the right projectId the item does not open |
| docId link (as written in ACF text) | `https://radia.jamacloud.com/perspective.req?projectId=46&docId={apiId}`; keep the original href |
| Item types | ACF 177, ACFD (Aircraft Design Description, ADD) 184, ACR 67, SYSF 113, SYSR 86, SySFD 185, SOS Allocation 169, CMPREQ 178, DES 95, SSCCL 159, ASM 145 |
| Relationship types | 4 Related to, 11 Allocated to, 15 Compliance Showing for, 18 Refined by, 19 Confirmed by, 26 Associated with (SYSF→SYSR) |
| Diagram images (behavior allocation diagrams) | `https://radia.jamacloud.com/diagram/{diagramId}/Diagram_x_y.png` (src in the FIGURE item's description) |
| Attachment images (decomposition, IDEF0 figures) | `https://radia.jamacloud.com/attachment/{id}/imageToSave.png` |

## 3. Raw file inventory

| File | Holds | Source and recipe |
|---|---|---|
| `violet_fn31_p1.json`, `violet_fn791.json` | Jama items naming FN.3.1.x / FN.7.9.1 (ACF, ACFD, ACRs, mechanisms) | Violet exploreEntities, Jama app, keyword = function number, limit 200 |
| `violet_sysf_eps.json`, `violet_sysr_eps.json` | EPS system functions and system requirements | Violet, Jama-Item-itemType SYSF / SYSR, name startsWith EPS |
| `jama_rel.json` | Per function: ACF/ACFD ids, mechanism folder contents, upstream UC/CR keys, ACFD→SYSF links, SYSF→SYSR lists, mechanism Design Background text | Round 1 used Radia AI MCP; refresh through Jama REST in the browser (section 4) |
| `genesys_links.json`, `genesys_entities.json` | Genesys function id, performers, children, inputs/outputs; hydrated entity names, numbers, types, ASOT Link | Violet getEntityRelationships per function (`performedBy,linkedTo,linkedFrom`, nonRecursive), then getVioletEntitiesByIds |
| `acfd_tails.json` | ACFD text from the HMI section onward for WR-ACFD-227, -228, -269 (Violet truncates) plus REFERENCES strings | Jama REST `/rest/v1/items/{id}` in the browser |
| `idef0_params.json` | Folder ids and contents of HMI Controls / Functional Inputs / Functional Outputs / Mechanisms per function, with definitions, global IDs and modified dates | Jama REST `/items/{folderId}/children` and `/items/{id}` |
| `asot_links.json` | Genesys Item number → [WR-ADD key, GID, name, parent id] | Violet: Genesys Item `ASOT Link` → Jama library item |
| `reqtrace.json` | ACR → SOS/SYSR/ACFD links; SYSR up and down links (non-SYSF); item names | Jama REST `downstreamrelationships` / `upstreamrelationships` per ACR and SYSR |
| `violet_acf_all.json` | All 237 ACF items (definitions, behavior tables, groupings, FIGURE items) | Violet, `Jama-Item-itemType equals "Aircraft Function Definition (ACF)"`, limit 300 |
| `violet_mech_all.json` | All 277 "… Mechanism - SYS" items | Violet, `Jama-Item-name contains "Mechanism -"`, limit 300 |
| `violet_figures_all.json` | FIGURE items (img src in description) | Violet, `Jama-Item-name startsWith "FIGURE"`, limit 600 (raise if the count grows) |
| `violet_gen_fn_all.json` | 217 Genesys functions numbered FN.* | Violet, Genesys function number startsWith `FN.`, limit 300 |
| `genesys_fn0_rel.json` | FN.0 decomposition with performedBy links | getEntityRelationships(sourceId = FN.0 Violet id, recursiveRelationshipTypes = `isDecomposedFrom,performedBy`). Safe because performedBy ends at a component. |
| `genesys_performers.json` | Performer component id → [number, name, abbreviation, type] | getVioletEntitiesByIds on the performedBy targets |
| `library_items.json` | GID → [WR-ADD key, apiId, name] for IDEF0 parameters | Violet, `Jama-Item-globalId` set filter of the GIDs + projectId startsWith `WR-ADD` |
| `bad_alloc.json` | Behavior → system allocations and sticky-note text from the behavior allocation diagrams | Transcribed by reading the diagram images (section 4) |
| `upstream_items.json` | UC-OpsCon-* / WR-CR-* → apiId, name, type, status, project | Violet, `Jama-Item-projectId` set filter of the keys |
| `jasc_defs.json` | All 547 JASC codes: title, definition, PDF page | `parse_jasc.py` on the FAA PDF (section 4) |

The images used in the page live in the site's `img/` folder: `bad311/312/791.png`, `dec31.png`, `dec79.png`, `idef311/312/791.png` and `radia-logo-white.png`.

## 4. Recipes

### Violet

- **Count first:** run `isCountQuery: true`, then list with a large limit. Big results save to `/tmp/claude-tool-results/...`; copy that file into `raw/` and parse it with Python.
- **Set filters:** a set filter on `Jama-Item-projectId` or `Jama-Item-globalId` takes up to about 40 values in one call.

### Jama REST from the signed-in browser

Open any `https://radia.jamacloud.com/perspective.req?...` page with `preview_start`, then run code in `javascript_tool`. The request header must be named `jama-csrf-token` and carry the cookie of the same name; other header names return 403 "CSRF Exception".

```js
const tok = (document.cookie.match(/jama-csrf-token=([^;]+)/) || [])[1];
const get = async p => (await fetch('/rest/v1/' + p, { headers: { 'jama-csrf-token': tok, Accept: 'application/json' } })).json();
// items/{id} · items/{id}/children · items/{id}/downstreamrelationships · items/{id}/upstreamrelationships · relationshiptypes/{id} · itemtypes/{id}
```

- **Expired session:** if the page redirects to `saml/login.req`, wait about 10 seconds; SSO usually completes by itself. Wrap each fetch in try/catch, because some items (CMPREQ, SSCCL, ASM) return no fields.
- **Close the tab** when you are done.

### Moving large JSON from the browser into the workspace (rev12)

The device bridge cuts a javascript_tool result at about 260K characters. For a multi-MB result, gzip and base64 it in the page, then read it in slices of 210,000 characters; each slice lands in `/tmp/claude-tool-results/…txt`:

```js
const s = JSON.stringify(window.__J.data); const cs = new Blob([s]).stream().pipeThrough(new CompressionStream('gzip'));
const u = new Uint8Array(await new Response(cs).arrayBuffer()); let bin = ''; for (let i = 0; i < u.length; i += 8192) bin += String.fromCharCode.apply(null, u.subarray(i, i + 8192));
window.__GZ = btoa(bin); window.__GZ.length
// then: 'GZ0:' + window.__GZ.slice(0, 210000), 'GZ1:' + window.__GZ.slice(210000, 420000), …
```

In Python: `json.load(f)[0]['text'].split('\n\n(captured')[0]` → `json.loads` → strip the `GZn:` prefix → join → `gzip.decompress(base64.b64decode(...))`. 3.3 MB of JSON came across as 618K of base64 in three calls.

Long REST walks run as a background async function stored on `window.__J` (`{done, n, phase, data}`) and are polled, because one javascript_tool call times out after 45 s.

### rev12 pulls (Jama REST, 2026-12-07)

| Raw file | Holds | Recipe |
|---|---|---|
| `jama_sos_aua_tree.json` | `{sos:[326], aua:[84], types}`; each `{id, key, type, name, parent, depth, gid, desc, f}` | Recursive `items/{id}/children?maxResults=50&startAt=` from containers 515925 (SOS ALLOCATIONS, WR-CMP-648) and 771533 (AUA, WR-CMP-1092) |
| `jama_acf_full_rel.json` | `{acf:{api:{desc, up}}, sos:{api:{up, down}}, items:{api:[key, type, name, project, desc600, status]}}` | `items/{id}` for the 107 catalog ACFs (Violet truncates descriptions at 8,191 characters), `upstreamrelationships` for ACFs, both directions for SOS items, then `items/{id}` for every related id |

Relationship types used: 18 Refined by (Use Case, item type 25, projects 83 and 76 → ACF), 11 Allocated to (ACF 177, SYSF 113, ACR 67, SYSR 86 → SOS 169). SOS kinds come from name prefixes (SYS, SubSYS, EQUIP, CMP, ITM); `responsible_party$169` is the WPKG item id. AUA phase items are WR-DOC-670…684, 713, 714; weighted averages WR-DOC-694; durations by flight type WR-DOC-697…703; flight type % WR-DOC-710; RTO event WR-DOC-686.

### Moving binary files (images, PDFs) from the browser into the workspace

The workspace shell cannot reach Jama or most sites, so files come through the browser:

1. In `javascript_tool`, fetch the file, base64 it in 32 KB chunks and return `JSON.stringify({name: b64, ...})`.
2. When the result is over about 100 K characters, the harness saves it to `/tmp/claude-tool-results/…txt`. Pad smaller results with `pad: 'x'.repeat(120000)`; otherwise the base64 lands in the conversation and costs tokens.
3. In Python, `json.load` the saved file, take `[0]['text']`, split off the trailing `\n\n(captured …` note, `json.loads` it (twice if it comes back as a string), and base64-decode it to disk.

```js
const b = new Uint8Array(await (await fetch(url, { credentials: 'include' })).arrayBuffer());
let s = ''; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768));
JSON.stringify({ img: btoa(s), pad: 'x'.repeat(120000) })
```

Read every image yourself before publishing it in the artifact. The publishing rules require it, and the same reading is how the allocation diagrams get transcribed.

### Behavior allocation diagrams (BAD)

- **Where they are:** FIGURE items named `FIGURE … Behavior Allocation Diagram`, for example WR-ACFD-1727 (FN.3.1.1), -1728 (FN.3.1.2) and -1815 (FN.7.9.1). Get the diagram PNG URL from the item description.
- **Reading the stickies:** fetch the PNG (binary recipe above) and Read it. Crop the sticky notes with PIL at full resolution to read small text.
- **Recording:** write one `[behavior, system, note]` row per allocation box in `bad_alloc.json`. Copy text exactly; do not summarize. Record the diagram's NOTE and any non-allocation boxes (for example the FN.7.9.1 AVIO display box) in `note`.
- **Status:** the stickies are interim. Per the diagram note they move into the mechanism items during JDP. Once a mechanism item has filled rows, those rows win and the diagram becomes a cross-check (`flagsOf` reports any mismatch).

### FAA JASC code table (ATA descriptions)

- **Source:** `https://sdrs.faa.gov/documents/JASC_Code.pdf`, 73 pages, 352,650 bytes on 2026-12-04. WebFetch only paraphrases it, so get the file itself.
- **Download:** open `https://sdrs.faa.gov/` in the browser (same origin), fetch `/documents/JASC_Code.pdf` and move it with the binary recipe.
- **Extract:** `python3 scripts/parse_jasc.py JASC_Code.pdf raw/jasc_defs.json`. This needs `pdftotext` and `pdfinfo`, which are installed.
- **Spot-check:** 2420 must read "For reports of system parts other than the alternator, regulator, AC inverter or phase adapter generating an alternating current…" on page 20.
- **Mapping:** ATA chapter `ATA 24` → JASC `2400`; section `24-20` → `2420`. Links use `JASC_Code.pdf#page=N`.

### eCFR

- **Section link:** `https://www.ecfr.gov/current/title-14/section-25.1351`, which redirects to the full hierarchy.
- **Paragraph link:** `…/section-25.1189#p-25.1189(b)`. eCFR element ids are `p-<part>.<section>(a)(1)…`.
- **Checking a link:** WebFetch is blocked by eCFR's robots.txt, so check new link formats in the browser.

## 5. Adding a function to the detail set

The detail set is `FUNCS` in `build_data.py`. For each new function:

1. **Violet export:** items naming the function (keyword export), saved as `violet_<fn>.json`. Add the file to the loader list.
2. **Jama structure (`jama_rel.json`):** in the browser, read the ACF and ACFD ids, the ACFD child folders (HMI Controls, Functional Inputs, Functional Outputs, Mechanisms), the mechanism items, the ACFD→SYSF downstream links, the ACF upstream UC/CR links, and the SYSF→SYSR lists.
3. **ACFD tail:** if the ACFD description is 8,191 characters or more, store the HMI-onward text and the REFERENCES string in `acfd_tails.json`.
4. **IDEF0:** folder contents and definitions go in `idef0_params.json`. Library items come from global IDs (`library_items.json`) and Genesys links from Violet (`genesys_links.json`, `genesys_entities.json`, `asot_links.json`).
5. **Requirement trace:** ACR and SYSR relationships go in `reqtrace.json`.
6. **Behavior allocation diagram:** transcribe it into `bad_alloc.json` and save the image as `img/bad<id>.png`. Save the IDEF0 figure as `img/idef<id>.png`, and any decomposition figure linked from the definition. Then add the image mappings in `build_data.py` (the `IMG` dict and the `figure_idef0` image map).
7. **Upstream items and JASC codes:** keys new to `upstream_items.json` and any new JASC codes are picked up automatically once the files are refreshed.

## 6. Deployment 2 pipeline and refresh (current)

Deployment 2 builds every view from one Jama dump plus the Violet/Genesys layer carried from deployment 1. Scripts are in `scripts/d2/`; set `FNAV_WORK` to the working folder (default `/home/claude/w/`) and `FNAV_SITE0` to a folder holding the current `se.json`, `ops.json` and `catalog.json` (read them from the live artifact with `read_file`, or from the newest revision folder).

| Step | Script | Writes |
|---|---|---|
| Jama dump → build inputs | `gen_raw.py` | `raw_all/*` (applies the RECYCLE exclusion) |
| Build page data | `build_all.py` (run inside `out/`) | `data.json`, `catalog.json`; set `SNAP, SNAPT` first |
| Function checks | `update_fdc.py <se.json in> <catalog.json> <se.json out>` | `se.json` `fdc` and `fmeta` (FD/FX/AR/VV, Draft rule) |
| System maturity | `build_sysmat.py <site dir>` | `sysmat.json` |
| Reassemble browser slices | `join.py <PREFIX> <out>` | only if you move data in slices |

`raw2/jama_dump.json` shape: `items` {id: {id, k (documentKey), t (itemType), g (globalId), p (parent item id), m (modifiedDate), f (fields + documentKey, globalId)}}, `rels` [[id, from, to, relType, 1]], `tree`/`ftree` {parent: [child ids]} (derivable from `p`), `pick`, `types`. `raw2/tags.json` {tags: {ACF key: [tag names]}, pk: {picklist option id: name}}. `raw2/recycle_ids.json` = every item under container 474995.

A maintainer without the author's workspace starts from the working bundle `windrunner-se-navigator.zip` (site, merged Jama dump, Genesys inputs, scripts; see its README), which Brandon shares separately. Set `FNAV_WORK` and `FNAV_SITE0` to its `work/` and `site/` folders (trailing slash).

### Delta refresh from Jama (the 2026-12-11 method, about 5 minutes)

In the built-in browser signed in to Jama (header `jama-csrf-token` from the cookie):

1. **List every item:** `abstractitems?project=46&startAt=N&maxResults=50`, 8 requests in parallel (33,598 items in about 2 minutes). Keep `[id, itemType, parent]` for all; keep full items only where `modifiedDate` is after the previous snapshot (minus a day of overlap). A long `await` times out the tool after 45 s but keeps running; poll a `window.__…` variable.
2. **All relationships:** `relationships?project=46&maxResults=50&lastId=<last id>` until a page has fewer than 50 (22,320 in about 3 minutes).
3. **Tags:** `items/{id}/tags` for every ACF (type 177). Tag edits do not change an item's modified date, so always re-read them.
4. **Move results out:** gzip + base64 in the page (`CompressionStream`), then return the string. Results over about 100k characters are saved by the tool to `/tmp/claude-tool-results/…txt` instead of entering the conversation; decode that file in Python (the text is a JSON string at the start of the saved array). Pad a short result past the limit if you want it in a file.
5. **Merge** with `scripts/d2/merge_delta.py` (checked to reproduce the 2026-12-11 dump exactly): replaces changed items, all relationships and ACF tags, recomputes `ftree` and the RECYCLE list, and reports removed, moved and new items. Keep the old files with a date suffix.
6. Run the pipeline above, then diff the function checks (`fdc[*].ck`, `draft`) against the previous `se.json` and report what changed and why.

### Jama search links

The UI search box refuses four or more `documentKey:"K" OR …` clauses ("Searches containing special characters must be used in the correct syntax"). Use `documentKey:("K1" OR "K2" OR …)`: tested to give exact hits for 5 and 7 keys and no error at 200. URL: `https://radia.jamacloud.com/perspective.req?projectId=46#/search?term=<encoded>&projectId=46&scope=GLOBAL`. A sign-in redirect can still mangle it; item links (`#/items/{id}?projectId=46`) survive.

### Other deployment 2 sources

- **AMMP threads (Jira, Confluence):** Atlassian connector. Threads SEI-2293 (02 ALD), SEI-2886 (02 SLD), SEI-2242 (03 AAD), SEI-2900 (03 SAD), SEI-2923 (06); `parent in (…)` for states, then their sub-tasks (collectors). Thread pages 448823376, 849838081, 448823413, 1059946499, 851738625.
- **Structures Control Model (IF-001):** SharePoint `aircraftstructures › … › 04. Control Model` via the Microsoft 365 connector: Object Inventory .xlsx (read as file), WR Interfaces RASCI.xlsm (text only; column positions far right are unreliable), Framework docx (EAR 9E991 marking).
- **Jama item types (project 46):** PLR 45, UC 25 (most in project 83), ACF 177, ADD/ACFD 184, ACR 67, SYSF 113, SySFD 185, SYSR 86, DES 95, FICD 144, INT 188, SOS 169, CMPREQ 178, Folder 32. INTR has no item type of that name.
- **Picklist names** missing from `tags.json` `pk`: `picklistoptions/{id}`.
- **SySFD → system:** parent-folder ancestry via `items/{id}` walks (`raw2/sysfd_folders.json`).

### Certification plans (Jama project 78, linked only)

Aircraft Certification Plan (ACP) container `https://radia.jamacloud.com/perspective.req#/containers/504718?projectId=78`; System Specific Certification Plans (SSCP) container `.../containers/504726?projectId=78`. Linked from the Regulation topic since rev13; content not pulled, process still in work.
