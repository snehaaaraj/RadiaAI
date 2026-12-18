# Function Navigator deployment 2, rev4 (2026-12-10)

Artifact 487ebeb1-76df-499c-9169-a1e994e8a23a, version 1796942077-c83f, over rev3 (1796941036-d7cf). Read mode `users`.

- **Changed:** `index.html`, `data.json`, `catalog.json` and `se.json`, plus the new `jkeys.json`.
- **Unchanged:** `ops.json`, `wtb.json`, `jira.json`, `img/`.
- **Source:** the same Jama dump as rev2 (`..\rev2\raw\jama_dump_2026-12-10.json.gz`), now filtered.

## 1. RECYCLE excluded

- **Source:** in project 46, WR-CMP-251 "RECYCLE" (Jama 474995) was walked through REST on 2026-12-10.
- **What it held:** 129 containers, and 177 items that are also in the dump: 88 ADD, 53 folders, 24 ACF and 12 ACR. The full list is in `raw/recycle.json` and `raw/recycle_ids.json`.
- **What is excluded:** those items, and every relationship that touches one, from all builds (`gen_raw.py` and `update_fdc.py` read `recycle_ids.json`).
- **Effects:**
  - **FN.7.2.6:** removed. Its ACF, WR-ACF-558 "Function Definition: FN.7.2.6 RESERVED", and its ACFD, WR-ACFD-642, are both in RECYCLE. The page now has 106 functions.
  - **FN.7.2.3:** now uses WR-ACFD-280. WR-ACFD-267 is in RECYCLE, which also clears the rev2 "two Function Design items" and "no folders" findings.
  - **Check:** no key of a recycled item appears in `data.json`, `catalog.json`, `se.json` or `jkeys.json`. None of the 350 Jama pair components in `se.json`, and no Genesys ASOT link, points into RECYCLE.

## 2. Jama count links

- **Problem:** `#/search?term=documentKey:"…"` links break when Jama's sign-in redirect (`&continue`) re-encodes the hash, so `%3A` becomes `%253A`.
- **Search syntax without quotes, tested 2026-12-10:**
  - Only the quoted form matches document keys.
  - `documentKey:WR-ACF-558`, `||` joins and backslash-escaped hyphens return 0 items or a syntax error, both through the REST `contains` search and in the search UI.
- **Fix:** a Jama count now opens an in-page list, `#srcBox`, built from `jkeys.json` (Jama key to item id and name, 4,926 items: ACF, ADD, ACR and SYSF).
  - Each key links to `perspective.req#/items/<id>?projectId=46`, which has nothing to re-encode.
  - The list has **Copy keys** and **Open as Jama search**; the search link works only in a session that is already signed in.
  - Jira counts keep their JQL links.
- **Saved filters:**
  - REST v1 reads saved filters: `GET filters/{id}` returns the rule tree (for example 1208 "ACF - Group 1 and 2"), and `GET filters/{id}/results` returns the items.
  - A filter created through the API is itself a saved filter, so there is no unsaved, ad-hoc filter URL.
  - Whether REST v1 accepts `POST /filters` on this Jama instance was not tested, because it would write to Jama [UNVERIFIED]. A Jama community thread asks for it as a feature.

## 3. AR3 confirmed

- **Basis:** a PLR is the stakeholder-need item type (B. Wilson, 2026-12-10).
- **Fix order:** AR3 now always counts in tier 2. The checkbox and the [ASSUMPTION] marks are gone.
- **Data:** 5 of the 1,699 function ACRs have a PLR upstream, so AR3 fails for 105 of the 106 functions. The one remaining function has no ACR (n/a).
- **ARR 1 rule:** the [PROPOSED] rule is unchanged (FD1, AR1, AR2, VV1, plus FD4 for P1 and P2).

## Tests

`scripts/test_page.py`: 151/151 pass (`test_results_rev4.txt`). Counts updated to 106; checks added for the item list, Escape to close and AR3 in tier 2.
