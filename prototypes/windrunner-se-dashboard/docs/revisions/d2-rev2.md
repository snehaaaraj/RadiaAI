# Function Navigator deployment 2, rev2 (2026-12-10)

Artifact 487ebeb1-76df-499c-9169-a1e994e8a23a, published as version 1796920262-a7a2 over rev1 (1796874766-da29). The capability declaration was updated first, as 1796920256-5cff. Read mode is `users`.

- **Changed files:** `index.html`, `data.json`, `catalog.json`, `se.json`, plus the new `jira.json`.
- **Unchanged files:** `ops.json` (2026-12-07), `wtb.json` and `img/` are as published at rev1; see the rev1 README.
- **Declared capability:** mcp VioletGov `exploreEntities` and Atlassian `searchJiraIssuesUsingJql`.

Rollback: republish the rev1 files from `..\rev1\` and declare VioletGov alone.

## Data: all 107 functions

The detail set grew from 3 functions to all 107. Every function page now has:

- the trace figure
- the requirement trace
- the ACFD IDEF0 with its library items
- behaviors × systems
- the mechanism rows
- the consistency checks

### Jama

Read through Jama REST v1 in the signed-in built-in browser on 2026-12-10, roughly 08:55–09:10 MST. The full dump is `raw/jama_dump_2026-12-10.json.gz`.

- **Items by type (full text):**
  - ACF: 224
  - ADD (ACFD, mechanisms, figures, WR-ADD library): 1,951
  - ACR: 1,785
  - SYSF: 1,090
  - SYSR: 5,880
  - SySFD
- **Relationships:** all 22,320 project-46 relationships.
- **ACFD folders:** the folder tree under each ACFD (HMI Controls, Functional Inputs, Functional Outputs, Mechanisms).
- **ACF tags:** `CP Priority N`, read for all 224 ACFs.
- **Lookups:** picklist and relationship-type names.
- **Items in other projects:** 1,550 items outside project 46 that ACR, SYSR, SYSF, ACF or ADD items link to, such as PLR, CSS and UC.

### Genesys

- **Items, Links and Functions:** unchanged from se.json (Violet, entity updatedAt 2026-12-03, pulled 2026-12-04).
- **Per function:** inputs, outputs and controls come from each Item's producer, consumer and control lists. Decomposition comes from ops.json `dec`.

### Jira

Pulled 2026-12-10 through the Atlassian connector; stored as `jira.json` and `raw/jira_threads.json`.

- SEI-2293 and SEI-2923.
- Their maturity states.
- The states' sub-tasks (three collectors under SEI-3132).
- SEI fix versions with their release dates.

### Behavior allocation diagrams

Not transcribed for the 104 new functions (Brandon, 2026-12-10). Those pages link to the FIGURE item in Jama. FN.3.1.1, FN.3.1.2 and FN.7.9.1 keep their 2026-12-03 transcriptions and images.

### Changes in how the data is read

- **Mechanism Design Background:** now taken verbatim from the Jama Reference Information field. Before, it was a summary.
- **ACFD references:** taken from the ACFD Reference Information field.
- **ACFD text:** no longer truncated, because Jama REST returns the full description.
- **AMMP 02 checks (`se.json` fdc):** rebuilt from the dump.
  - FD3 reads the ACF FDAL field.
  - AR3 [ASSUMPTION]: an ACR counts as traced to stakeholder needs when a PLR item is upstream of it.
  - AR4: the ACR is "Allocated to" an SOS element.
  - The [PROPOSED] ARR 1 (Draft) rule itself is unchanged.

## Page changes

1. **Top bar:**
   - It reads "Data snapshot as of 2026-12-10 | 09:10 MST" and has a **Pull latest data** button.
   - The button refreshes Jira thread, state and sub-task statuses (Atlassian) and ACF statuses (VioletGov), and applies them to the open view.
   - Relationships, folders and requirement text still need a Jama REST rebuild in a Claude session; the page cannot reach Jama.
2. **Dashboard:**
   - It is aimed at ARR 1 only. The Preliminary tile, text and column are gone, and "Draft" now reads "ARR 1".
   - A new tile shows the days to ARR 1 ([AMMP-A1], Jira release date 2027-04-05).
3. **AMMP threads panel:**
   - Shows SEI-2293 and SEI-2923, each with its status and every maturity state with its fix version and date.
   - The state due at ARR 1 (SEI-2567 a1. DRAFT) is highlighted.
   - For 06 it states that no maturity state targets ARR 1; its first state, SEI-3132, is due at ARR 2, and its 3 collector sub-tasks are linked.
4. **Source links:** counts with no link of their own now open the items behind them.
   - Jama counts open a search, `documentKey:"…" OR …`, which was tested to return exactly those items.
   - Jira counts open a JQL `key in (…)` search.
   - Examples: Priority 1, 2 and 3 and untagged ACFs; ACF status counts; ACFs not meeting ARR 1; mechanism items still on template rows; WRI epics; Jama pair components.
   - Every failing count in the criteria table links to the items to fix: ACFs, ACFDs, mechanism items, or ACRs without rationale, V&V method, PLR trace or SOS allocation.
5. **Interface section:** links the thread by its title, 06 - Aircraft Systems Interface Definition, instead of the page ID.
6. **Orientation map:** "Where this page's data comes from" sits at the top of the Dashboard.
   - It is a redrawn, clickable version of the WindRunner Digital Thread Schema (Radia Digital Engineering Plan, Confluence 449511439).
   - Each box shows its snapshot count and opens the view built from it.
7. **Interface orientation:**
   - The Key Genesys relationship types pattern is drawn live on every interface pair page, filled with that pair's components, Links, Items and function counts.
   - A generic copy sits in a closed "How Genesys models an interface" box under the Aircraft N2.
   - The 3D visualization is linked as a reference only. It is too dense to work as an active element.
8. **Allocation split:**
   - The Aircraft page has only "Aircraft functions → systems".
   - Each System page has "System functions → system elements" for that system.
9. **Aircraft N2:**
   - The interface pair list now sits inside the N2 panel.
   - The "Crew, ground, environment" toggle filters both the matrix and the list.
10. **System N2 strip:**
    - The rows are now "AMS inputs", "AMS outputs" and "Not on a Link". The Links and Jama rows are gone, and the Internal column is gone; internal Links stay further down the page.
    - A cell now picks out that pair's row in the System page's pair list (`#system-ams-pr-eps`) instead of going to the Aircraft page.
11. **Interface pairs:** the Genesys pattern panel described in item 7.
12. **Trace and Topics:**
    - Trace has a function-set picker: any of the 38 functional subgroups, or any single function. It defaults to the filtered function's subgroup.
    - The Topics scope texts and the Associated functions figure cover all functions, with the same set picker.
13. **Removed:**
    - the "(three detail functions only; earlier System view)" and "three functions" notes;
    - the "trace" tags;
    - the "EPS pilot" kick text, which now shows the function's group path.

## Data findings worth acting on

- **ACF status:**
  - No ACF is Approved in Jama on 2026-12-10.
  - WR-ACF-321 (FN.3.1.1) and WR-ACF-322 (FN.3.1.2) were Approved in the 2026-12-03 snapshot and now read Ready for Stakeholder Review; Jama modified date 2026-12-07.
  - Most of the others moved from Ready for SoS Review to SoS Review in Progress.
- **FDAL:** the FDAL field is TBD on all 107 ACFs, so FD3 fails everywhere. The Gaps only filter leaves FD3 out.
- **AR3:** only 5 of the 1,594 function ACRs have a PLR upstream. AR3 fails for 105 functions; the 2 without function ACRs are not applicable.
  - [ASSUMPTION] PLR is the stakeholder-need item type. Confirm or name the right type.
- **AR4:** ACRs not allocated to an SOS element in FN.2.3.3, FN.5.1.1, FN.5.4.5, FN.7.3.1 and FN.7.7.3.
- **No ACFD → SYSF link:** 15 functions.
  - FN.1.1.1, FN.2.1.9, FN.6.2.1, FN.6.2.2, FN.6.3.3, FN.6.3.5, FN.7.1.1, FN.7.2.3
  - FN.7.2.6, FN.7.7.2, FN.7.7.6, FN.7.8.2, FN.7.9.3, FN.8.2.2, FN.8.2.3
- **FN.7.2.3:**
  - It has two "Function Design" items, WR-ACFD-267 and WR-ACFD-280; the page uses -267.
  - Its folder has no HMI, Inputs, Outputs or Mechanisms sub-folders.
- **06 thread:** no maturity state is due at ARR 1, and the 3 Draft collector sub-tasks are Not Started.

## Assumptions and limits

- **[ASSUMPTION] AR3 definition:** see Data.
- **[ASSUMPTION] LDS read as LAND:** carried from earlier revisions.
- **[UNVERIFIED] Pull latest data:** written against the VioletGov and Atlassian tool shapes but not run live. VioletGov is not a connector in this Claude org on 2026-12-10, and the Atlassian call has not been exercised from the page.
- **data.json size:** 8.4 MB (1.3 MB gzipped), one file. A per-function split is still open (handover §5.6).
- **Snapshot time:** "09:10 MST" is when the Jama REST pull finished. Genesys data is still 2026-12-04, and the page says so in "About this snapshot".

## Build

From the working folder (paths in the scripts point at the cloud workspace; adjust to run elsewhere):

1. `gen_raw.py`: dump → `raw_all/` in the shapes `build_data.py` reads.
2. `build_all.py`: rev8 `build_data.py` adapted. It writes `data.json` and `catalog.json` for every catalog function.
3. `update_fdc.py <se.json in> <catalog.json> <se.json out>`: rebuilds the fdc checks.
4. `patch_r2.py <rev1 index.html> r2_module.js <out>`: every anchor is asserted.
5. `test_page.py <site> --port 8781`: 141/141 pass (`test_results_rev2.txt`). It adds 16 rev2 checks and replaces the rev19 allocation-tab and catalog-IDEF0 checks.

`join.py` reassembles base64 slices moved out of the browser.

## Raw files

| File | What it holds |
|---|---|
| `raw/jama_dump_2026-12-10.json.gz` | Jama REST dump |
| `raw/tags.json` | ACF tags and picklist names |
| `raw/jira_threads.json` | Jira threads, states and fix versions |
| `raw/schema.png`, `raw/reltypes.png`, `raw/rel3d.png` | The three Confluence figures reviewed, copied for reference and not published |
| `_inputs/navigator_inputs.tgz` | The rev5–rev17 raw files and scripts copied from 03-Digital-Engineering-MBSE |
