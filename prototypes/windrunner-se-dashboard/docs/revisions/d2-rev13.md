# Function Navigator deployment 2, rev13 (2026-12-14)

Artifact 487ebeb1-76df-499c-9169-a1e994e8a23a, version 1797274088-c8da, over rev12 (1797025929-0780). Read mode `users`.

- **Changed:** `index.html`, `agents.md`. All data files as published in rev12 (see `..\rev12\`, `..\rev11\`).
- **Patch:** `scripts/patch_r13.py` applied to rev12 `index.html` with `scripts/r13_module.js`.
- **Rollback:** republish rev12's `index.html` and `agents.md` (rev8).

## Requests (B. Wilson, 2026-12-14)

1. "When I select "All systems" on the left menu, the System page remains focused on the prior selection. I'd like the left menu to always reset the perspective/focus of the right portion of the page, whichever is selected."
2. "The System maturity by thread section is incomplete and hard to read/absorb. ... complete the table to match the set of AMMP threads above and simplify it to one column per thread ... drill down to the individual checks ... Include a pie chart view of the Systems that indicates which ones are fully ready for ARR 1 as a combination of all threads. Hovering over a slice or system in the key should show the status of thread compliance." Interim example requested where the path is not clear.
3. "On the Topics/regulations page ... Include a reference to both sets of data in Jama" (ACP container 504718, SSCP container 504726, project 78).

## 1. Left menu always resets the right side

Probe before the change (rev12, lens AMS → All → FUEL on each route): System page, Flight phases, function pages and interface pair pages did not change; the pair page also ignored a navigator group click.

- **System page:** `#system` is now an all-systems view (system chips plus the readiness section). Choosing All systems on a system workspace goes there; choosing a system goes to its workspace. The top-bar System tab opens the lens system, or the all-systems view when no lens is set. Breadcrumb: "System workspace: all systems".
- **Flight phases:** the function × phase matrix and the phase function lists narrow to the functions allocating to the lens system (106 → 15 for FUEL).
- **Function and pair pages:** re-render on a lens change with a lens bar ("FN.3.1.1 does not allocate to AMS; it allocates to EPS" / "this pair includes EPS"), a link to the lens system workspace and Clear lens. The pair page now also shows the navigator filter bar and whether the pair is related.
- After the change all 13 probed routes respond to the lens, and all ten probed non-function routes respond to a group click.

## 2. System readiness by AMMP thread (replaces "System maturity by thread")

- **One column per thread**, all five AMMP threads in `jira.json` (02 ALD, 02 SLD, 03 AAD, 03 SAD, 06), one row per SOS ALLOCATIONS top-level system (15).
  - 02 Aircraft Level Definition: functions allocated to the system that meet the [PROPOSED] ARR 1 Draft rule (FD1, AR1, AR2, AR3, VV1; FD4 for P1/P2).
  - 06 Aircraft Systems Interface Definition: system-to-system pairs that meet the [PROPOSED] Maturity A data checks.
  - 02 SLD, 03 AAD, 03 SAD: average share over the thread's sysmat measures. No pass thresholds exist on those pages, so these are never Met or Not met ("No criteria to assess").
- **Two readings, toggle:** "Against ARR 1" counts only threads with a state whose Jira fix version is on or before ARR 1 (2027-04-05). Only 02 ALD a1. DRAFT qualifies; the other four threads show "not due" with their evidence greyed. "Against each thread's next state" judges every thread against its next state.
- **Pie:** 15 equal slices, one per system, coloured Ready / Not ready / Met where criteria exist / Nothing in scope; centre shows the count. Hover or focus a slice or key entry fills a fixed-height box with that system's status per thread; clicking a slice opens the workspace.
- **Drill-down:** clicking any cell opens a dialog: functions with Draft pass/fail and failing check IDs (02 ALD), pairs with level and first failing check (06), or the measures with values and definitions (02 SLD, 03 AAD, 03 SAD; SLD-M1 keeps the duplicate-number note). Check IDs open the Checks page register entry.
- **System page:** same one-column table for the system and its lower-level systems; lower-level rows with nothing in scope show "Nothing in scope", not Ready.
- **Result on 2026-12-11 data:** 0 of 15 systems ready for ARR 1 under the [PROPOSED] Draft rule. Fewest open functions: LIGHT 1 (8/9); HPS, RAT and HLS 2 each.

## 3. Certification plans

Regulation topic: new "Certification plans in Jama" panel linking the ACP (`#/containers/504718?projectId=78`) and SSCP (`#/containers/504726?projectId=78`) containers, noting that the process is still being defined and the content is not read into the snapshot.

## Other

- `agents.md`: new section stating how readiness is computed.
- `fnGap` (dashboard fix-order bucket) still omits AR3; not changed here [noted].

## Tests

`scripts/r13_test.py`: rev12 suite with the rev8 maturity-table checks rewritten for the new table and 16 new rev13 checks. Result in `test_results.txt`.
