# Function navigator, deployment 2, rev7 (2026-12-11)

Artifact 487ebeb1-76df-499c-9169-a1e994e8a23a, version 1797002483-609c (base 1796944951-f3a5). Changed or new: index.html, jira.json, sysmat.json (new), agents.md (new). Unchanged: se.json, wtb.json (rev5); data.json, catalog.json, jkeys.json, ops.json, img/ (rev4).

## Changes
- AMMP wire: adds 02 System Level Definition (SEI-2886), 03 Aircraft Architecture & Design (SEI-2242), 03 Systems Architectures & Design (SEI-2900) with maturity states, fix versions and collector sub-tasks. None has a state due at ARR 1.
- Dashboard "System maturity by thread": per-system evidence counts for 14 metrics (AAD-M1..3, SLD-M1..8, SAD-M1..3), from the 2026-12-10 Jama snapshot plus a 2026-12-11 Jama pull of SySFD folder ancestry and Subsystem Allocation picklist names. No thresholds (none defined on the thread pages).
- Thread-plan checks: page milestone rows vs Jira fix versions (02 SLD and 03 SAD disagree; 03 AAD agrees).
- Agent access: sysmat.json (schema radia.windrunner.sysmaturity/1, metric registry with definitions), agents.md, link rel=alternate/help in <head>.

## Sources
Confluence 448823413 v111, 849838081 v32, 1059946499 v28; Jira JQL key/parent in (SEI-2242, SEI-2886, SEI-2900) and sub-tasks; Jama REST picklistoptions and items (parent walk of 176 SySFD folders).

## Open
- System Physical Architecture not measured (no source). High Priority system list (Supply Chain Groups 1-2) not in the snapshot.
- Jama SYSF prefixes CDS, FCL, HYD, OXYGEN, STAIR, WAIS not mapped to Genesys systems.

Tests: scripts/r7_test.py, 170/170 pass.
