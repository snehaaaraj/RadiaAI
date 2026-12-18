# Function navigator, deployment 2, rev10 (2026-12-11)

Artifact 487ebeb1-76df-499c-9169-a1e994e8a23a. Changed: index.html only.

## Changes
- Jama search links ("Open as Jama search") use documentKey:("K1" OR "K2" ...). Jama's search box rejects four or more documentKey:"K" OR clauses with "Searches containing special characters must be used in the correct syntax" (tested 2026-12-11: 3 clauses ok, 4 and 5 refused). The grouped form returned exact hits for 5 and 7 real keys and no error at 200 keys. Lists over 200 keys get one link per 200.
- Checks page register: "Open now" column. Function checks: failing functions in the navigator scope and the unique Jama items to fix (opens the item list with Jama links and search). Pair checks: failing pairs; the button filters the Checks list to that check (fix in Genesys).

Tests: scripts/r10_test.py, 191/191 pass.
