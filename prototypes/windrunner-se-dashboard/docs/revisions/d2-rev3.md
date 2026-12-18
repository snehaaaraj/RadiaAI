# Function Navigator deployment 2, rev3 (2026-12-10)

Artifact 487ebeb1-76df-499c-9169-a1e994e8a23a, version 1796941036-d7cf, over rev2 (1796920262-a7a2). Read mode `users`.

- **Changed file:** `index.html` only. All data files are as published in rev2 (see `..\rev2\`).
- **Rollback:** republish rev2's `index.html`.

## Changes

1. **Dashboard text condensed.**
   - Static text is now one line, with the detail in collapsed panes:
     - "What ARR 1 asks for and how it is checked" (02 Draft column; SEI-2567 exclusions; [PROPOSED] rule);
     - "What the next state asks for and how pairs are measured" (06);
     - "How the tiers are set".
   - Tile target notes moved to hover titles.
   - The criteria-table legend and the By system notes are shortened.
   - The orientation-map credit moved to the legend line.
2. **AMMP threads against ARR 1: one line per thread on a milestone timeline.**
   - Each maturity state is a chevron at its Jira fix-version release date. States with no release date (E1, F2, H1) sit in a separate zone.
   - Each chevron is coloured by maturity level, using the header colours of the Maturity State table on the 02 thread page (Confluence 448823376 v97):

     | Level | Colour |
     |---|---|
     | Draft | #ffbdad |
     | Preliminary | #fffae6 |
     | Advance | #abf5d1 |
     | Radia Final | #b3f5ff |
     | Regulatory Final | #4c9aff |

   - The state due at ARR 1 is outlined, and the A1 milestone line is drawn in the accent colour.
   - A badge shows the sub-task count.
   - Hovering or focusing a state fills a fixed detail line: key, status, fix version, date, sub-tasks. A click opens the state in Jira.
3. **Fix order: top down.** This replaces the "where the functions stop short" bar. Each function is placed at its highest tier with a failing check.

   | Tier | Covers | Checks |
   |---|---|---|
   | 1 | ACF definition | FD1, FD2, FX1, FX2 |
   | 2 | Aircraft requirements | AR1, AR2, VV1, plus AR3 when its checkbox is on (default off, [ASSUMPTION] rule) |
   | 3 | Allocation to systems | FD4, FD6, FD5, AR4, FD7 |
   | 4 | System flowdown | SF1 (ACFD → SYSF link), SF2 (each linked SYSF has a SYSR). Not in the AMMP 02 Draft column. |

   - **Cards:** each tier card shows:
     - the "fix now" count, which opens the Jama items behind it;
     - the split by priority;
     - per-check counts, each linked to its items;
     - how many more functions fail that tier but wait on an upper tier.
   - **Queue:** sorted by tier, then priority 1, 2, 3 and untagged, then function number. Each failing check links to that function's items; lower-tier gaps are listed as "waiting below".
   - **Left of the queue's scope:**
     - FD3 is excluded because SEI-2567 (a1. DRAFT) leaves FDAL, SAL and HLCL out of ARD Rev. B.
     - FD8 (ACF status) is a review outcome, not a data hole, so it stays in the criteria table only.
   - **Scope:** the cards and queue follow the left-panel lens and function filter.
4. **Interface first-gap order is now model first:** X6 (pair defined in both tools), X1 (Items on Links), X5 (Link type), then X7a (Jama -401 content). It was X6, X7a, X1, X5.
5. **Topics follow the left panel.**
   - The System lens and the function filter limit every topic:
     - Behavior summary and its detail;
     - Regulations;
     - ATA;
     - Associated functions (the set picker is intersected with the scope);
     - Keyword search.
   - System-level items count when their SYSF, or the SYSF a SYSR sits under, belongs to the lens system.
   - The scope line states the filter. For example, with the AMS lens the Topics page covers 34 of 107 functions, and the current behavior category lists 32 of them.
   - Changing the lens re-renders Topics and Trace.
   - Fixed: the Associated functions set picker did not respond in rev2.

## Tests

`scripts/test_page.py`: 148/148 pass (`test_results_rev3.txt`). It adds 9 rev3 checks and replaces the rev2 AMMP-table check.

## Build

`python3 scripts/patch_r3.py <rev2 index.html> scripts/r3_module.js <out index.html>`. Every anchor is asserted.
