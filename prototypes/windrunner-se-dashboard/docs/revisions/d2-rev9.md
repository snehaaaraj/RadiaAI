# Function navigator, deployment 2, rev9 (2026-12-11)

Artifact 487ebeb1-76df-499c-9169-a1e994e8a23a, base 1797004782-d85c. Changed: index.html only. Data files unchanged (sysmat.json, agents.md rev8; jira.json rev7; se.json, wtb.json rev5; rest rev4).

## Changes
- Navigator: a group heading (FN.x or FN.x.y) filters the current page to every function under it; click again to clear. The caret only expands or collapses. Within a System lens, the group filter keeps only the lens functions.
- Filter bar lists the group's functions and the interface pairs they touch, with "Trace these functions".
- Trace view follows the navigator (group or single function); the Function set selector is removed. With no selection it shows subgroup chips.
- Function-specific panels (flight-phase detail, single-function criteria) ignore a group filter; the flight-phase matrix narrows to the group.

Tests: scripts/r9_test.py, 187/187 pass.
