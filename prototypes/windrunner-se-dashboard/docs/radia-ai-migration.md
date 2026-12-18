# Moving the navigator into the Radia AI suite

The Claude page is the concept build. The intended long-term home is Radia AI (https://radia-ai-gilt.vercel.app/), the team's web tool that already serves the Jama MCP connector. This file records what was learned about that tool on 2026-12-03 and how the prototype maps onto it. Anything not confirmed in the tool is marked [ASSUMPTION].

## What Radia AI is (observed 2026-12-03 in the browser)

- **Front end:** React/Vite single-page app with MUI/antd components and MSAL Microsoft sign-in.
- **Backend:** `https://radia-ai-backend.vercel.app/api/v1`.
- **Endpoints seen:**
  - `/jama/projects`, `/jama/requirements`, `/jama/requirements/{id}`
  - `/violet/account`, `/violet/account/test`
  - `/review/*`, `/chat/*`, `/auth/me`
- **Settings:** each user stores a Jama client ID and secret, a Violet API key (stored encrypted) and an Atlassian account.
- **Modules:** Jama Requirement Reviewer, Jama Roundtrip, Chat.

## What moves cleanly

| Prototype piece | Radia AI equivalent |
|---|---|
| `build_data.py` snapshot build from raw exports | Backend job or on-request service calling Jama REST with the user's Jama credentials and Violet with the user's key. The parsing functions (`parse_acf`, `parse_acfd`, `parse_mech`, `def_segments`, `ref_lines`, the IDEF0 GID join, the catalog builder) port as they are; they only need the raw JSON. |
| Hand-pulled Jama relationships (`jama_rel`, `reqtrace`, IDEF0 folders) | Live Jama REST calls: `items/{id}/children`, `downstreamrelationships`, `upstreamrelationships`. These need the backend to hold Jama credentials, which it already does. |
| Snapshot images in `img/` | Backend proxy route that fetches `/attachment/{id}` and `/diagram/...` with the user's Jama session and returns the bytes. This removes the snapshot limit. |
| `jasc_defs.json` | Static reference data shipped with the app. Re-extract when the FAA updates the PDF. |
| Behavior allocation diagram transcriptions | Stay manual until mechanism items are filled; afterwards read the mechanism rows directly. |
| VioletGov live check | Direct Violet API with the user's stored key. |
| Page UI (index.html) | React components: nav tree, function page, trace figure, IDEF0, requirement pane, topics. The SVG drawing functions are framework-agnostic and can sit inside components. [ASSUMPTION] Keep the D3-free SVG approach to stay light. |

## Before building in Radia AI, ask Brandon

1. Who owns the Radia AI code base and its deployment, and where is the repository?
2. Should the navigator read live data on every page view, or read a cached snapshot the backend refreshes on a schedule? Jama API limits and page speed both point toward a cache.
3. Do the backend's Jama credentials cover the Use Cases project (projectId 83) as well as the Aircraft Project (46)?
4. Is there a design system in Radia AI to follow, or should the navigator keep the template-based tokens from this page?

## Keep the prototype useful during migration

- Keep `build_data.py` and the output JSON shapes stable. A backend that emits the same `data.json` and `catalog.json` shapes lets the current page run against live data unchanged, which makes a good first step.
- Keep revising the Claude page while Radia AI catches up, and log every UI ruling in history-and-decisions.md so it carries over.
