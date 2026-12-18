# Function navigator, deployment 2, rev11 (2026-12-11)

Artifact 487ebeb1-76df-499c-9169-a1e994e8a23a, version 1797024535-f805 (base 1797013663-56f9). Changed: index.html, data.json, catalog.json, se.json, jkeys.json, sysmat.json. Unchanged: agents.md (rev8), jira.json (rev7), wtb.json (rev5), ops.json, img/ (rev4).

## Jama refresh (2026-12-11 14:35 MST)
Delta over the 2026-12-10 read, through Jama REST v1 in the signed-in built-in browser:
- all 33,598 project-46 items listed (id, type, parent): no item removed or moved since 2026-12-10
- 104 items of the dumped types modified since 2026-12-09 12:00Z re-read in full (60 SYSF, 24 SYSR, 11 ADD, 4 ACF, ...), 4 of them new
- all 22,320 project relationships re-read (86 relationship ids replaced)
- tags on all 224 ACFs re-read; RECYCLE descendants recomputed from the parent list (375 items)
Result: FD2 (CP Priority tag) passes for all 106 functions. Newly tagged WR-ACF-732 (FN.6.3.3) and WR-ACF-733 (FN.6.3.5) are Priority 2, so FD4 now applies to them and fails: both drop out of the [PROPOSED] ARR 1 Draft rule (86 of 106, was 88). WR-ACF-430 (FN.2.1.9, P2) was already not Draft.
raw/jama_delta_2026-12-11.tgz holds idx.json, chg.json, rels.json, tags_acf.json. The full merged dump stays in the cloud workspace (raw2/jama_dump.json, 26 MB).

## Data-source figure
Rebuilt after the RM Best Practice information models: aircraft-level band (PLR, UC, ACF, ACFD, ACR, ADD) and system-level band (SOS, SYSF, SySFD, SYSR, DES, FICD/INT), all in Jama; Genesys model (via Violet) with Functions linked to the ACFD (ID map, diagram image) and Items synced with ADD IDEF0 parameters; no requirements flow into Genesys; AMMP (Jira, Confluence, Forge Close-out Board) and SharePoint as governance. Counts from the refresh (se.json meta.jamaTypeCounts).

Tests: scripts/r11_test.py, 195/195 pass.
