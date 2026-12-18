# Function navigator, deployment 2, rev12 (2026-12-11)

Artifact 487ebeb1-76df-499c-9169-a1e994e8a23a, version 1797025929-0780 (base 1797024535-f805). Changed: index.html, data.json, se.json, ops.json, sysmat.json (source-note text only in the data files). Unchanged: catalog.json, jkeys.json (rev11); agents.md (rev8); jira.json (rev7); wtb.json (rev5); img/ (rev4).

## Changes (Brandon, 2026-12-11)
- Data-source figure: Operational use cases are upstream of ACF ("refines" arrow from ACF to UC). ADD box absorbed into "Aircraft function design · ADD / ACFD · IDEF0" (mechanisms dropped from the label); Genesys Functions and Items both trace to that block. ACFD → ACR line enters ACR left of the blue flow-down arrows. SOS allocations moved right of System design, matched 1:1 to Genesys Components; ACR "allocated to" SOS.
- No data-file names (.json) in page text: removed the sysmat.json links on the Dashboard and System page, the decision-table wording, and file names in source notes inside the data. The files themselves and the <link rel="alternate"> in <head> (agent access) stay.

Tests: scripts/r12_test.py, 196/196 pass.
