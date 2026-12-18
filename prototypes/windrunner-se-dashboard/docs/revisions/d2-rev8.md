# Function navigator, deployment 2, rev8 (2026-12-11)

Artifact 487ebeb1-76df-499c-9169-a1e994e8a23a, version 1797004782-d85c (base 1797002483-609c). Changed: index.html, sysmat.json, agents.md. Unchanged: jira.json (rev7); se.json, wtb.json (rev5); data.json, catalog.json, jkeys.json, ops.json, img/ (rev4).

## Changes
- System maturity panel: rows are the 15 top-level SYS items of the Jama SOS ALLOCATIONS (ops.json, WR-CMP-648). Lower-level systems are summed into their parent: CDS and STAIR into AFS; BAMS, ECS, WAIS and OXYGEN into AMS. Follows the System lens. Shares shown as bars. The duplicate SYSF-number note sits under SLD-M1.
- System page: new "Maturity by thread" panel with the system row and its lower-level systems.
- Checks page: "Check and metric register", 48 IDs (FD, FX, AR, VV, SF, X, AAD-M, SLD-M, SAD-M, RULE-), with prefix families explained. Route #checks-def-<ID>. Bare check IDs anywhere in #main link to it.
- Topics > ATA / JASC code: links to the FAA JASC code table PDF and to the WindRunner JASC Code Table.xlsx (SE&I SharePoint).

## Open
- Not placed under an SOS ALLOCATIONS system: EWIS (Genesys system; SOS has it as a component, "CMP: AFS - EWIS"), FCL (9 SYSF), HYD (11 SYSF).

Tests: scripts/r8_test.py, 180/180 pass.
