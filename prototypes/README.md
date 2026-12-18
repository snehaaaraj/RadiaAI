# WindRunner Systems Engineering dashboard: evaluation package

Snapshot of the function navigator as published at rev14 (2026-12-15, Claude artifact `487ebeb1-76df-499c-9169-a1e994e8a23a`, version `1797362842-5b6c`). Packaged for evaluating a move into the Radia AI web tool (radia-ai-gilt.vercel.app); see `docs/radia-ai-migration.md`.

## Contents

| Folder | What | Notes |
|---|---|---|
| `site/` | The page as published: `index.html` (one file, vanilla JS + inline SVG, no build step), its data files, `img/`, `agents.md` | Runs from any static server: `python3 -m http.server -d site 8000`, open `/index.html`. Data is the 2026-12-11 Jama snapshot (Genesys layer 2026-12-04). |
| `pipeline/` | Python build scripts that produce the `site/*.json` files from a Jama REST dump and Violet exports | Paths default to the author's Claude workspace (`/home/claude/...`); override with `FNAV_WORK` and `FNAV_SITE0`. `SNAP`/`SNAPT` are set at the top of `gen_raw.py` and `build_all.py`. |
| `pipeline/d1_detail/` | Deployment-1 builders, still the source of the per-function detail layer (`ops.json`, parts of `data.json`) | |
| `tests/` | Playwright suite, 218 checks: routes, layout stability, lens/navigator behaviour, every revision's features, connector call stubs | `pip install playwright && playwright install chromium`; `python3 tests/test_page.py site --port 8771`. Rev14 results in `test_results_rev14.txt`. |
| `patches/` | Every deployment-2 page patch and module (rev2–rev14) | Record of how each feature entered `index.html`; reference only. Paths inside are the author's. |
| `docs/` | Architecture, data sources and refresh recipes, migration notes, revision history and standing rulings, per-revision READMEs | Read `page-architecture.md` and `data-sources.md` first. |

Not included: the raw Jama dump and Genesys inputs the pipeline reads. They are in `windrunner-se-navigator.zip` (Brandon, `04-AI-Tool-Dev\Outputs\_work_function_navigator_v2\`); `docs/data-sources.md` §6 says how to use it.

## Data flow today

1. **Fetch (Claude session, manual):** Jama REST v1 from the built-in browser on the user's Jama sign-in (`fetch('/rest/v1/...')` with the `jama-csrf-token` cookie header; `docs/data-sources.md` §4, §6): all items in project 46, all relationships, ACF tags, ACFD folder trees. Genesys via the Violet connector. Jira AMMP threads via the Atlassian connector. SharePoint workbooks via Microsoft 365.
2. **Build (deterministic):** `gen_raw.py` → `build_all.py` → `update_fdc.py` → `build_sysmat.py` (`merge_delta.py` for a delta refresh).
3. **Publish:** the Claude artifact tools upload `site/` files.
4. **In-page refresh:** two buttons call the viewer's claude.ai connectors (statuses only, held in the browser until reload).

## Claude-specific code to replace when hosting elsewhere

| Where (`site/index.html`) | What | Replace with |
|---|---|---|
| `const SERVER = 'Violetgov MCP'`, `liveCheck(f)` | `claude.use('mcp')` → `callTool(SERVER, 'exploreEntities', …)`, 2 calls per function | Backend route calling the Violet API with a stored key |
| `pullLatest()` | `callTool('Atlassian', 'searchJiraIssuesUsingJql', …)` and one Violet `exploreEntities` call | Backend routes for Jira and Violet, or drop once the snapshot refreshes server-side |
| `store` (localStorage, try/catch) | Per-viewer nav state | Unchanged, or user settings |
| `img/` | Snapshot copies of 8 Jama images (FN.3.1.1, FN.3.1.2, FN.7.9.1) plus the logo | Backend proxy for `/attachment/{id}` and `/diagram/...` |

The artifact's connector declaration is `{"mcp":{"servers":[{"server":"Violetgov MCP","tools":["exploreEntities"]},{"server":"Atlassian","tools":["searchJiraIssuesUsingJql"]}]}}`. Everything else in the page reads its own JSON files, so a backend that serves the same file shapes runs the page unchanged.

## Data file contract

| File | Holds | Built by |
|---|---|---|
| `data.json` | All 106 functions: ACF, ACFD, mechanisms, ACRs, SYSF links, upstream items, Genesys, IDEF0, allocation; `sysf`, `sysr`, `req` trace, `jasc`; `meta` (snapshot, sources) | `build_all.py` |
| `catalog.json` | Left-nav tree, per-function summary, systems, links | `build_all.py` |
| `se.json` | Genesys layer (pairs, links, items), function checks `fdc`, meta incl. Jama type counts | `update_fdc.py` over the Genesys build |
| `ops.json` | Flight phases / operational layer | `d1_detail/build_ops.py` |
| `sysmat.json` | System readiness metrics (schema `radia.windrunner.sysmaturity/1`) | `build_sysmat.py` |
| `jira.json` | AMMP threads, states, sub-tasks | Atlassian pull (no script; shape in `docs/data-sources.md` §6) |
| `jkeys.json` | Jama key → [api id, name] for item links | `build_all.py` |
| `wtb.json` | IF-001 Structures Control Model prototype (spreadsheet snapshot) | Manual transcription (`docs/revisions/d2-rev5.md`) |

Shapes: `docs/page-architecture.md` §6 and §8; check definitions: `FCK`, `CK` in `index.html` and `sysmat.json`.

## Standing rules any new host must keep

From `docs/deployment2-history.md` §2: exclude everything under WR-CMP-251 RECYCLE (Jama container 474995); every count with a source opens its items; hover text quotes the source verbatim; fixed-height boxes, no layout shift on hover (tested); left menu re-renders the current page; no data-file names in visible text; Draft rule and readiness thresholds are [PROPOSED].

## Open for the evaluator

Repository owner and deployment for Radia AI; Jama credential model for a shared snapshot (service account or per-user); Use Cases project (83) access; webhook-driven vs scheduled and on-demand refresh; Radia Legal review of hosting Jama content outside Claude Team.
