# rev14 (2026-12-15): VioletGov connector name fixed

## Request

Brandon: "update to use the newly added VioletGov MCP connector. It looks like there is a name mismatch to the actual connector and it isn't calling the right thing."

## Finding

- The installed claude.ai connector is the custom connector **"Violetgov MCP"** (mcp.violetgov.com); its tools surface to Claude as `mcp__Violetgov_MCP__*` (ListConnectors, 2026-12-15).
- The artifact declared, and the page called, server **"VioletGov"** (rev2 declaration, `const SERVER = 'VioletGov'`). claude.ai matches the declaration by connector display name, so viewers saw "This artifact needs a connector: VioletGov, Not set up yet" and both Violet calls would have failed with `server_not_connected`.
- Tool name and shapes were confirmed against the live connector on 2026-12-15 with the page's own queries: `exploreEntities` returns `entities[]` with `key`, `updatedAt`, `properties['Jama-Item-itemType']`, `properties['Jama-Item-status']`, which is what `liveCheck` and `pullLatest` read. Genesys FN.3.1.1 (Violet updatedAt 2026-12-03) and the Jama ACF query (237 items) both returned as expected. Nothing else in the call path needed changing.

## Changes

| Where | Change |
|---|---|
| Artifact declaration (`declare_capabilities`) | mcp server `VioletGov` → `Violetgov MCP`, tool `exploreEntities`; Atlassian `searchJiraIssuesUsingJql` unchanged. Version `1797362836-c20d`. |
| `index.html` (`patch_r14.py`) | `SERVER = 'Violetgov MCP'`; live-check tooltip, live-check and pull-data error messages name "Violetgov MCP"; approval hint said "press Check Violet now", now "press Retrieve Current Data" (the button's label since deployment 1). Version `1797362842-5b6c`. |

Data files unchanged. `se.json` meta still says "Genesys via Violet (VioletGov exploreEntities) … pulled 2026-12-04": that is the provenance of the deployment-1 pull and stays as written.

## Tests

`scripts/r14_test.py` (rev13 suite + 7 rev14 checks): 218/218 pass (`test_results.txt`). The rev14 checks stub `claude.use('mcp')` and assert that Retrieve Current Data makes two `Violetgov MCP / exploreEntities` calls, Pull latest data calls `Atlassian / searchJiraIssuesUsingJql` and `Violetgov MCP / exploreEntities`, both render results rather than connector errors, and `index.html` no longer names `VioletGov`.

[UNVERIFIED] Not exercised end to end from the published page with a real viewer grant. First viewer to press Retrieve Current Data or Pull latest data will get the connector consent prompt for "Violetgov MCP".

## Files

`index.html`, `scripts/patch_r14.py`, `scripts/r14_test.py`, `test_results.txt`. All other site files are unchanged from rev13 (live artifact; `data.json` = `rev12\data.json`).

## Rollback

Republish `..\rev13\index.html` and declare server `VioletGov` again. Not useful unless the connector is renamed back.
