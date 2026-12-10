# mcp-radia

A standalone [Model Context Protocol](https://modelcontextprotocol.io) server exposing
RadiaAI's engineering systems of record, with explicitly confirmed Jama field writes.

> **Status: Phases 0-2, 4, and 5 implemented.** The server exposes Jama, Jira,
> Confluence, cross-system linking, and read-only Violet tools. Synced Vitech
> GENESYS data is accessible through Violet; the direct GENESYS connector remains
> a [placeholder](#vitech-genesys--placeholder) and registers no tools.
> Radia AI chat can optionally use Jama and Violet tools; Jira/Confluence tools are not
> currently in the chat allowlist. See [the architecture guide](../docs/architecture.md)
> for the distinction between the standalone MCP surface and the chat integration.

## Claude Desktop: simple Jama installation (Windows and macOS)

Use the **Radia Jama desktop extension** for colleagues who should not need a
checkout, terminal commands, a Python installation, or hand-edited JSON. The same
`.mcpb` bundle supports Windows and macOS using Claude Desktop's managed UV
runtime. It requires a current Claude Desktop version with MCPB 0.4 / UV
extension support; organization policy must also permit local extensions.
An older client must be updated, rather than installing Python manually.

### For colleagues

1. Get `radia-jama-0.1.0.mcpb` from your RadiaAI maintainer.
2. Open it with Claude Desktop and approve installing **Radia Jama**. If file
   association is unavailable, use Claude's Settings > Extensions > Advanced
   settings > Install Extension and select the file (labels may vary by version).
3. In the extension's configuration form, enter:
   - **Jama URL:** the HTTPS instance root, e.g. `https://yourorg.jamacloud.com`.
     Do not include `/rest` or an item URL.
   - **Your Jama OAuth client ID** and **client secret:** your own API
     credentials, not your email/password. Ask your Jama administrator how to
     obtain them if API credentials are unavailable.
4. Save/enable the extension. Claude manages Python 3.13 and the locked
   dependencies; the first launch needs internet access to download them.
5. Ask Claude: **"Use Radia Jama to list the Jama projects I can access."**
   This checks authentication and read access without changing anything.

Claude collects both credential fields as **sensitive configuration**, using its
host-managed secure storage. They are passed only to the local server's process
environment, never written into this bundle or supplied as command-line
arguments. Do not paste credentials into a conversation. Local software with
access to your account/process can still access process credentials.
Linking an account in the RadiaAI website does not configure this extension.

Your computer connects directly to Jama. Connect to your company VPN when
needed. TLS verification is always enabled; for private certificate authorities,
have IT configure the local trust store instead of disabling verification.
Startup errors appear in Claude's extension logs. Authentication/permission
errors from the connection check appear as tool errors; correct credentials in
the extension's configuration and restart it. Never send secrets with support logs.

### What colleagues can do

- List projects, search items, read item details and children, and inspect item
  types, picklists, and item version history.
- Read native upstream/downstream traceability using `jama_get_relationships`.
  Request each direction separately and follow `next_start_at` until null for
  all pages. These are one-hop links, not containment children/grandchildren or
  relationship type/ID records. Claude can follow additional hops with more calls.
- Update **existing item fields**: Claude prepares a before/after preview in its
  own conversation, then must wait for an explicit approval in a later message
  before calling the confirm tool. Jama permissions still govern every operation.
- No item creation/deletion, standards documents, RAG, Jira, Confluence, GENESYS,
  or dependency on the RadiaAI web backend is included in this desktop entry point.

Keep Claude's approval requirement enabled for `jama_confirm_field_update`
rather than granting unattended write access. The MCP preview token validates
the account, expiry and snapshot; it does not independently prove a human approved
the change. Confirmation in an external client is that client's responsibility.
Previews expire after 10 minutes and become invalid when the local server
restarts. On an uncertain write outcome, check Jama rather than retrying blindly.

### For maintainers: build and distribute

From `mcp-radia`, with Python 3.12+:

```text
python build_desktop.py
npx --yes @anthropic-ai/mcpb@2.1.2 validate manifest.json
```

The output is `dist/radia-jama-0.1.0.mcpb`. The build uses an explicit allowlist:
the manifest, package metadata, dependency lock, README, desktop launcher and
runtime Python source. It excludes `.env`, virtualenvs, caches, tests and other
workspace files. **Do not zip the entire working directory for distribution.**
The bundle contains the MCP source, but colleagues do not need to work with it.
No shared Azure credentials or HTTP service token is needed.

`manifest.json` and `pyproject.toml` versions must match; also update
`mcp_radia/__init__.py` when releasing. When dependencies change, regenerate
`uv.lock` using `uv lock`, test, and rebuild. The launcher uses `uv run --locked`
so installation cannot silently resolve a different dependency set.

This local build is unsigned and is not published or automatically updated.
Use your organization's trusted distribution channel; if signing is required,
sign the bundle with your organization's certificate using `mcpb sign`.
Installing an updated bundle is a manual maintainer/user action. Pilot the
installation on both target platforms and a non-production Jama project before
team rollout. Unit/protocol tests do not replace testing inside Claude Desktop.

## Relationship to the rest of this repo

`mcp-radia/` is a separately packaged and deployed service, independent of the
backend's Python package and the frontend:

- Its own `pyproject.toml`, `.env`, tests and virtualenv.
- It **never imports** from `app` or `radia_ai`, and nothing in `backend/` imports from it.
- It reads only `mcp-radia/.env` — never `backend/.env` or the repo-root `.env`.

The RadiaAI backend talks to this server as an MCP client over Streamable HTTP;
it does not import this package. The chat integration is optional and disabled
by default. See [`docs/architecture.md`](../docs/architecture.md) for its
allowlist, identity forwarding, and deployment details, and [Deploy](#deploy)
for running this server itself.

## Requirements

- Python 3.12+ (developed against 3.13)

## Install

Use a virtualenv dedicated to this package — do not install it into the backend's environment.

```bash
cd mcp-radia
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -e ".[dev]"
```

> **VS Code:** select `mcp-radia/.venv` as the interpreter when working in this folder, otherwise
> the editor resolves imports against the backend's environment and reports `mcp`, `pydantic` etc.
> as missing.

## Configure

```bash
cp .env.example .env
```

The stdio server can start with an empty `.env`; the HTTP transport additionally
requires `MCP_RADIA_SERVICE_TOKEN`. Unconfigured connectors still list their
tools, but a call fails with a message naming the variable to set. Server
settings are prefixed `MCP_RADIA_`:

| Variable                | Default     | Purpose                                        |
| ----------------------- | ----------- | ---------------------------------------------- |
| `MCP_RADIA_ENVIRONMENT` | `local`     | `local`/`development` ⇒ console logs, else JSON |
| `MCP_RADIA_LOG_LEVEL`   | `INFO`      | `DEBUG`…`CRITICAL`                             |
| `MCP_RADIA_HOST`        | `127.0.0.1` | HTTP transport bind address                    |
| `MCP_RADIA_PORT`        | `8081`      | HTTP transport bind port                       |
| `MCP_RADIA_HTTP_PATH`   | `/mcp`      | Path the HTTP transport is mounted at           |
| `MCP_RADIA_SERVICE_TOKEN` | *empty*   | Bearer token the HTTP transport requires on every request — **required** to start `http` |

Port `8081` is the default specifically so it does not collide with the RadiaAI backend on `8000`.

`MCP_RADIA_SERVICE_TOKEN` is a shared secret between this server and its one legitimate caller,
the RadiaAI backend — not a per-user credential. Generate one with `openssl rand -hex 32` and
configure the identical value as the backend's `MCP_SERVICE_TOKEN` (see
[`docs/architecture.md`](../docs/architecture.md)). The `http` subcommand refuses to start without
it: an empty token almost always means it was forgotten, not that auth should be skipped.

### Jama (`JAMA_*`)

| Variable               | Default | Purpose                                          |
| ---------------------- | ------- | ------------------------------------------------ |
| `JAMA_BASE_URL`        | *empty* | Instance root, e.g. `https://org.jamacloud.com`  |
| `JAMA_API_VERSION`     | `v1`    | REST version path segment                        |
| `JAMA_TIMEOUT_SECONDS` | `20`    | Per-request timeout                              |
| `JAMA_VERIFY_SSL`      | `true`  | Only disable for a self-signed test instance     |
| `JAMA_CLIENT_ID`       | *empty* | **stdio only** - *your own* Jama OAuth client id |
| `JAMA_CLIENT_SECRET`   | *empty* | **stdio only** - *your own* Jama OAuth secret    |

**There is no shared Jama account.** Every Jama call - the `jama_*` tools and the Jama side of
`list_related_items` - runs as an individual user via OAuth client-credentials, so Jama itself
enforces what that person can read:

- **HTTP (deployed; used by RadiaAI chat).** The backend forwards the signed-in user's own linked
  Jama account (linked in the RadiaAI UI under Settings - the same link the Jama Requirement
  Reviewer uses) as the `X-Radia-Jama-Client-Id` / `X-Radia-Jama-Client-Secret` headers. A call
  without them fails with "Link your Jama account in RadiaAI Settings". `JAMA_CLIENT_ID` /
  `JAMA_CLIENT_SECRET` are never read over HTTP. See
  [`mcp_radia/tools/_identity.py`](mcp_radia/tools/_identity.py).
- **stdio (local GitHub Copilot / Claude Desktop).** Set `JAMA_CLIENT_ID` / `JAMA_CLIENT_SECRET`
  to *your own* Jama OAuth client. Only the stdio entry point loads them.

### Violet (`VIOLET_*`) — read-only

The MCP service acts as a client of Violet's remote MCP endpoint and exposes a curated set of
`violet_*` tools alongside the existing tools. Violet is optional: without an API key, its tools
remain discoverable but return a configuration error when called. Violet connection failures do
not prevent Jama, Jira, or Confluence calls from working.

The backend allows at least 128,000 response bytes for `violet_get_instructions`
and passes up to 48,000 characters to the model, since Violet's guidance exceeds
the normal tool-result budget. Other tools retain their existing response limits
and 6,000-character model-context cap. Deploy the updated backend as well as the
MCP service; increasing `MCP_MAX_RESPONSE_BYTES` alone does not remove the normal
model-context truncation.

`violet_get_schema_model` returns a bounded section/page rather than the entire
catalogue. It defaults to `section="entitySchemas"`; other sections are
`applications`, `relationshipSpecifications`, and `allRelationshipTypes`.
Use `application`/`schema_name` filters and `include_properties=false` to narrow
large results. `offset` (default 0) and `limit` (default 5, maximum 20) page the
selected section. Follow `next_offset` until null; `total` counts that section's
entries, not workspace entities. Pagination refetches the upstream model, so
concurrent workspace changes can affect subsequent pages. An oversized single
item fails explicitly instead of looking like an empty page.

The backend uses the compact structured schema page and explicitly labels
overlong Violet context as truncated. Partial results are not evidence that an
application, schema, or issue is absent. Deploy both MCP and backend updates
for this behavior.

| Variable             | Default                              | Purpose |
| -------------------- | ------------------------------------ | ------- |
| `VIOLET_SERVER_URL`  | `https://mcp.violetgov.com/mcp`     | VioletGov MCP endpoint; use `https://mcp.violetlabs.com/mcp` for standard Violet |
| `VIOLET_AUTH_MODE`   | `apikey`                             | Pilot API-key mode; OAuth is not implemented |
| `VIOLET_API_KEY`     | *empty*                              | API key created in Violet under **Settings > API Keys** |
| `VIOLET_TIMEOUT_SECONDS` | `20`                             | MCP initialization/call timeout |
| `VIOLET_REQUIRE_USER_API_KEY` | `false` | Require an individual key on every Violet tool request; no shared-key fallback |

For local use:

Use the MCP endpoint above, not the workspace website (`https://radia.violetgov.com/`).
An explicit `VIOLET_SERVER_URL` in an existing environment overrides the default; update it
to `https://mcp.violetgov.com/mcp` when switching to VioletGov.

1. In the intended Violet workspace, create a user API key at **Settings > API Keys**.
2. Copy `.env.example` to `.env` and set `VIOLET_API_KEY` there. Keep `.env` untracked; never
   paste the key into chat, commit it, or put it in `backend/.env`.
3. Run `npx @modelcontextprotocol/inspector mcp-radia stdio` from this directory. The inspector
   should list `violet_*` tools; call `violet_list_programs` or `violet_explore_entities` to verify
   read access.

This pilot API key acts as its owning Violet user in its workspace for every Radia request. It
does not carry each Radia user's independent Violet permissions. Azure deployments should store
the key in Key Vault and inject it into the MCP Container App as a secret. The MCP wrappers expose
read-only Violet calls; they do not expose Violet's `handleChatMessage` meta-tool or any write
operation.

#### Reading GENESYS through Violet

The path is GENESYS → Violet sync → Violet MCP → Radia MCP. No direct GENESYS
credentials or `genesys_*` tools are required. The connected Violet account must
be able to read the synced data; results reflect that account's permissions and
the data available in Violet, not necessarily all records in GENESYS.

Call `violet_explore_entities` with the following arguments (or ask RadiaAI
live-data chat to list GENESYS entities):

```json
{
  "filter_model": {
    "application": {"filterType": "set", "values": ["Genesys"]}
  },
  "limit": 10
}
```

Use the returned Violet entity `id`, not its `externalId`, with
`violet_get_entity_relationships`. Discover available relationship types with
`violet_get_relationship_model` and resolve related Violet IDs with
`violet_get_entities_by_ids`. Follow search pagination as needed. The Violet
route is read-only; `list_related_items` with `system="genesys"` still uses
the unimplemented direct connector.

For user-scoped integration, the **trusted backend** may forward a user's key in the
`X-Radia-Violet-Api-Key` header. Each such call uses a separate, short-lived Violet session.
Set `VIOLET_REQUIRE_USER_API_KEY=true` to reject missing keys even when a shared key is configured.
The Radia backend adapter refuses to send a personal Violet key over HTTP; configure a verified HTTPS
connection to the private MCP service before enabling this path. Existing deployment templates that
use an `http://` backend-to-MCP URL must be updated before personal keys can be used.
This header is trusted only behind the existing private-network and service-token boundary:
never expose this endpoint or token to Claude, VS Code, or other untrusted clients. Per-user
Violet account storage and Radia settings are available when configured. An experimental
authenticated external MCP gateway is also available; see the
[centralized MCP architecture](../CENTRALIZED_MCP_ARCHITECTURE.md) for its deployment and
validation limits. Turning on this flag before a trusted caller supplies keys will make Violet
calls fail.

Violet's public MCP documentation recommends OAuth and documents interactive sign-in plus
workspace selection, but does not publish the custom-client authorization/token/refresh details.
Per-user OAuth linking is therefore deferred until Violet confirms those details. See the [Violet
MCP guide](https://docs.violetlabs.com/ai/mcp.md) and its [security
overview](https://docs.violetlabs.com/resources/security-and-compliance/mcp-security-and-architecture.md).

### Atlassian Cloud — Jira + Confluence (`ATLASSIAN_*`)

| Variable                    | Default | Purpose                                      |
| --------------------------- | ------- | -------------------------------------------- |
| `ATLASSIAN_SITE_URL`        | *empty* | Site root, e.g. `https://org.atlassian.net`  |
| `ATLASSIAN_EMAIL`           | *empty* | Account email owning the token               |
| `ATLASSIAN_API_TOKEN`       | *empty* | API token (**not** the account password)     |
| `ATLASSIAN_TIMEOUT_SECONDS` | `20`    | Per-request timeout                          |
| `ATLASSIAN_VERIFY_SSL`      | `true`  | Verify TLS certificates                      |

**Jira and Confluence share one credential set.** That is how Atlassian Cloud works: both products
sit under the same site and accept the same API token, and the owning account's product
permissions decide what is readable. Confluence is reached at `{site}/wiki` automatically — don't
put `/wiki` in `ATLASSIAN_SITE_URL`.

Create a token at
[id.atlassian.com/manage-profile/security/api-tokens](https://id.atlassian.com/manage-profile/security/api-tokens).
Prefer a dedicated service account over a person's credentials.

### Vitech GENESYS — placeholder

**Direct connector not implemented.** No `genesys_*` tools are registered, and
`list_related_items` returns a note rather than results for `system="genesys"`.
For synced data, use the [Violet route](#reading-genesys-through-violet).

This is Vitech GENESYS, the MBSE tool now owned by Zuken — **not Genesys Cloud CX**, the
contact-centre platform that shares the name. Its REST contract could not be verified: Vitech's
public API docs (the Getting Started PDF, the AdminTools help page) now redirect to Zuken
marketing pages, and the reference sits behind a customer login or each instance's own Swagger.

Rather than ship a speculative client, [`connectors/genesys.py`](mcp_radia/connectors/genesys.py)
keeps only `GenesysSettings` (so a `.env` written today stays valid), the model shapes the real
connector should return, and a client whose operations raise `ConnectorNotImplementedError`.

**To implement:** enable Swagger in *AdminTools → Configure REST API*, read the real contract from
its Swagger UI, and build against it. The data model to expect: a **project** is a model
repository; an **entity** is the unit of content (Requirement, Component, Function, …) with
free-form **attributes** and typed **relationships** — those relationships being exactly what the
linking layer wants.

## Run

Two transports share one tool registry.

### stdio (default)

For local MCP clients that launch the server as a subprocess:

```bash
mcp-radia              # or: mcp-radia stdio
python -m mcp_radia    # equivalent, no console script needed
```

Under stdio, **stdout is the JSON-RPC channel**. All logging therefore goes to **stderr** — see
[`mcp_radia/logging.py`](mcp_radia/logging.py). Anything printed to stdout will corrupt the
protocol stream and the client will drop the connection.

To register with Claude Desktop, add to its `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "radia": {
      "command": "/absolute/path/to/mcp-radia/.venv/bin/mcp-radia",
      "args": ["stdio"]
    }
  }
}
```

(On Windows use `...\\.venv\\Scripts\\mcp-radia.exe`.)

### Experimental read-only gateway

The separate `mcp-radia gateway` command uses this package's MCP SDK to proxy
read-only Jama and Violet tools through the Radia backend's delegated-user
authorization. Configure `RADIA_GATEWAY_BACKEND_URL` as an HTTPS Radia backend
URL and set `RADIA_GATEWAY_ALLOWED_HOSTS` to exact comma-separated Host values.
Optionally set `RADIA_GATEWAY_ALLOWED_ORIGINS` to exact browser origins. Also
configure `RADIA_GATEWAY_PUBLIC_URL` as the external HTTPS origin (without a
path), `RADIA_GATEWAY_AUTHORIZATION_SERVER` as the single-tenant Entra v2.0
issuer URL, and `RADIA_GATEWAY_REQUIRED_SCOPE` as the delegated scope exposed by
the Radia API app registration (for example
`api://<api-client-id>/access_as_user`). The public URL's host must exactly
match one of the allowed hosts. Optional `RADIA_GATEWAY_RESOURCE_NAME` defaults
to `Radia AI MCP`.

The gateway publishes OAuth Protected Resource Metadata at
`/.well-known/oauth-protected-resource` and
`/.well-known/oauth-protected-resource/mcp`, and sends a `WWW-Authenticate`
challenge that points clients to this metadata and the required scope. Entra is
the authorization server: the gateway does not issue tokens. Every request is
still checked by the Radia backend for the configured tenant, API audience,
delegated scope and Radia role. The backend must enable `MCP_GATEWAY_ENABLED`,
use Entra authentication and reach the private MCP service over HTTPS. It
resolves only the signed-in user's linked credentials; the private service
token and caller-supplied identity headers are not forwarded from the client.

OAuth clients and their redirect URIs must be pre-registered in the Entra
tenant; dynamic client registration is not provided.
[`infra/scripts/Configure-McpGatewayEntra.ps1`](../infra/scripts/Configure-McpGatewayEntra.ps1)
creates them (see [authentication](../docs/authentication.md#3-mcp-gateway-clients)).
For Claude, add a custom connector with the MCP URL. Under *Advanced settings*,
enter the Claude client's ID and secret; its redirect is
`https://claude.ai/api/mcp/auth_callback`. Anthropic's developer documentation
describes custom OAuth client connections as access-controlled, so confirm the
option is available to your organization. For VS Code, set `"oauth":
{"clientId": "<Desktop client ID>"}` on the HTTP server in `mcp.json` (Copilot
CLI uses the flat `oauthClientId`). For Claude Code, use
`claude mcp add --transport http --client-id <Desktop client ID> radia <url>`.

Verify a deployment with `mcp-radia check-gateway https://<gateway-host>/mcp`.
It checks HTTPS-only access, both metadata documents (exact `resource`, within
Claude's 10-second limit), the 401 challenge and the Entra discovery document.
If `RADIA_GATEWAY_TEST_TOKEN` (or `--token-env`) holds a user token, it also
checks its v2 issuer, scope and role without printing it, and opens a real MCP
session that must list only read-only tools. `--call jama_list_projects` then
runs one tool end to end against the real tenant. It exits non-zero on any FAIL.

This remains an experimental gateway, not a production-verified connector.
[`infra/mcp-gateway.bicep`](../infra/mcp-gateway.bicep) deploys it to an
existing Container Apps environment, and
[`infra/aca-apps.bicep`](../infra/aca-apps.bicep) can deploy it with
`enableMcpGateway=true`. Both put it behind public TLS ingress; see the
[deployment runbook](../docs/azure-deployment.md#14-external-mcp-gateway-for-claude-and-vs-code-experimental).
Real Claude and VS Code OAuth sign-in and production Jama calls are only proven
by running that runbook against a live deployment. Do not expose it publicly
until then. Jama writes through the gateway are future scope; use Radia Chat's
in-app confirmation to write to Jama.
See [the centralized MCP assessment](../CENTRALIZED_MCP_ARCHITECTURE.md), the
[MCP authorization specification](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization),
[Claude connector authentication guide](https://claude.com/docs/connectors/building/authentication),
[VS Code MCP configuration reference](https://code.visualstudio.com/docs/agents/reference/mcp-configuration),
and [Microsoft Entra OIDC discovery](https://learn.microsoft.com/en-us/entra/identity-platform/v2-protocols-oidc).

### Streamable HTTP

For running as a deployed network service:

```bash
mcp-radia http                              # http://127.0.0.1:8081/mcp
mcp-radia http --host 0.0.0.0 --port 9000   # CLI flags override the environment
```

`MCP_RADIA_SERVICE_TOKEN` must be set before this starts — see the table above. Every request must
carry it as `Authorization: Bearer <token>`; anything else gets a `401`, logged as
`mcp_service_auth_rejected`.

### Inspect it

```bash
npx @modelcontextprotocol/inspector mcp-radia stdio
```

The inspector should show the registered Jama, Jira, Confluence, linking, and
read-only Violet tools. An unconfigured connector still appears in discovery,
but its calls fail with a configuration message.

## Test

```bash
cd mcp-radia
pytest                  # all tests
pytest -m unit          # unit tests only
ruff check . && ruff format --check . && mypy mcp_radia
```

No test in this suite touches the network, and that is **enforced, not assumed**: an autouse
fixture in [`tests/conftest.py`](tests/conftest.py) fails any test that resolves a hostname or
opens a non-loopback socket. Connector tests serve canned responses through
`httpx2.MockTransport`; tool tests drive a **real MCP client session over in-memory streams**, so
handshake, schema generation, `tools/call` and error translation are all exercised for real
without binding a port or spawning a process.

There is currently **no CI workflow** for this package — the repo's existing workflows are
path-filtered to `backend/**` and `frontend/**`, so they neither run against nor are affected by
this directory. Run the commands above locally before committing.

## Layout

```
mcp-radia/
├── mcp_radia/
│   ├── auth.py              # bearer service-token check for the HTTP transport
│   ├── cli.py              # argparse entrypoint; stdio, http, gateway, check-gateway
│   ├── config.py           # pydantic-settings, MCP_RADIA_* prefix
│   ├── gateway.py          # experimental external gateway (Entra-protected, read-only)
│   ├── gateway_check.py    # `check-gateway`: post-deployment discovery + end-to-end check
│   ├── logging.py          # structlog -> stderr
│   ├── server.py           # build_server(): constructs the MCPServer
│   ├── connectors/         # one module per external system
│   │   ├── errors.py       # shared ConnectorError hierarchy + remote-message extraction
│   │   ├── retry.py        # bounded 429 backoff with jitter
│   │   ├── text.py         # HTML / ADF -> plain text
│   │   ├── atlassian.py    # shared Cloud settings + HTTP base
│   │   ├── jama.py         # Jama settings, models, async client
│   │   ├── jira.py         # Jira Cloud v3
│   │   ├── confluence.py   # Confluence Cloud v2 + v1 search
│   │   └── genesys.py      # Vitech GENESYS - placeholder, not implemented
│   ├── linking/            # cross-system tracing, no datastore
│   │   ├── models.py
│   │   ├── references.py   # finds item keys written into prose
│   │   └── service.py      # queries every connector live
│   └── tools/              # single registration point for every MCP tool
│       ├── _guard.py       # ConnectorError -> ToolError, READ_ONLY annotation
│       ├── _identity.py    # per-user Jama credential passthrough from request headers
│       ├── jama.py
│       ├── jira.py
│       ├── confluence.py
│       ├── genesys.py      # registers nothing (placeholder)
│       └── linking.py
└── tests/
```

Connectors know nothing about MCP; the `tools/` layer knows nothing about HTTP. The only thing
crossing that line is the `ConnectorError` hierarchy, which `tools/jama.py` translates into
`ToolError` so the client gets an actionable message.

The importable package is `mcp_radia` (underscore) inside the `mcp-radia` project directory, since
a hyphen is not legal in a Python package name.

## Deploy

Two deployment shapes are supported, both documented end to end in
[`docs/architecture.md`](../docs/architecture.md) section 11:

### Vercel (demo)

Mirrors how the RadiaAI backend itself deploys to Vercel: `api/index.py` and
`vercel.json` in this directory build a **stateless** Streamable HTTP ASGI app
(see [`mcp_radia/asgi.py`](mcp_radia/asgi.py)) as mcp-radia's own, separate
Vercel project. Set `MCP_RADIA_SERVICE_TOKEN` and `JAMA_BASE_URL` as that
project's environment variables (not `.env` — Vercel never sees it).
`JAMA_CLIENT_ID` and `JAMA_CLIENT_SECRET` are for stdio only; the RadiaAI
backend forwards each signed-in user's linked credentials to the HTTP server.

**This path has no network isolation** — Vercel gives the deployment a public
URL, and `MCP_RADIA_SERVICE_TOKEN` is the *only* access control in front of
it. Accepted for a demo against a scoped Jama trial instance only; see
`docs/architecture.md` section 10.1 for the explicit tradeoff. Do not point a
Vercel deployment of this kind at a production Jama tenant.

### Azure Container Apps (production posture)

This server is meant to run as its own service, reachable only from the RadiaAI backend — never
from the browser or the public internet.

```bash
docker build -t mcp-radia .
docker run --rm -p 127.0.0.1:8081:8081 --env-file .env mcp-radia
```

The [`Dockerfile`](Dockerfile) runs `mcp-radia http` (stateful mode — a session persists in
memory across requests, since this is a long-running process) and binds to `0.0.0.0:8081`
*inside* the container; the container itself should only ever be reachable on a private
network — map it to a loopback address locally (as above), and use internal-only ingress in
Azure Container Apps (see [`infra/mcp-radia.bicep`](../infra/mcp-radia.bicep)).

Two things are required before the HTTP transport will start at all:

1. `MCP_RADIA_SERVICE_TOKEN` — the shared bearer token described above.
2. A network that the backend can reach but the public internet cannot.

Neither TLS termination nor certificate handling lives in this server; terminate TLS at the
platform (Container Apps ingress) in front of it.

`register_tools()` in [`mcp_radia/tools/__init__.py`](mcp_radia/tools/__init__.py) is the one place
that lists the server's entire surface area. Each phase adds its registration call there.

## Roadmap

| Phase | Scope                                                              | Status |
| ----- | ------------------------------------------------------------------ | ------ |
| 0     | Scaffold: server, config, logging, both transports, smoke tests     | ✅ done |
| 1     | Jama connector — `jama_get_item`, `jama_search`                     | ✅ done |
| 2     | Jira + Confluence — `jira_get_issue`, `jira_search`, `confluence_*` | ✅ done |
| 3     | GENESYS                                                             | ⏸️ placeholder |
| 4     | `list_related_items(system, item_id)` cross-system linking          | ✅ done |
| 5     | Jama hierarchy — `jama_get_children`; tool descriptions tuned for selection | ✅ done |

### Deliberate non-goals for this pass

- **Read-only.** No tool creates, updates or deletes anything in Jira, Confluence, Jama or Genesys.
  Write capability is a later, deliberate decision.
- **No persisted link store.** Phase 4's cross-system linking queries each connector's native
  cross-reference fields live, on every call. A persisted/indexed link graph — which is what would
  make reverse lookups and whole-thread traversal fast — is a **future enhancement, not part of
  this pass**.
- **Limited chat surface.** The RadiaAI backend is an MCP client, but its chat
  allowlist currently enables Jama tools only. Jira and Confluence tools are
  available to direct MCP clients when configured; per-user Atlassian linking
  and enabling those tools in Radia AI chat remain on hold.

## Tools

All tools except `jama_confirm_field_update` are annotated `readOnlyHint: true`.
The confirmation tool is marked destructive and not read-only.

| Tool                   | Arguments                                                        | Returns                       |
| ---------------------- | ---------------------------------------------------------------- | ----------------------------- |
| `jama_get_item`        | `item_id` (required)                                             | Full item + custom fields     |
| `jama_search`          | `query`, `project_id`, `item_type_id`, `start_at`, `max_results` | Summaries + total             |
| `jama_get_children`    | `item_id` (required), `start_at`, `max_results`                  | Direct children + total       |
| `jama_get_relationships` | `item_id`, `direction` (`upstream`/`downstream`), `start_at`, `max_results` | Related item summaries + total (if supplied) + next offset |
| `jama_list_projects`   | None                                                          | Visible projects              |
| `jama_get_item_type`   | `item_type_id`                                                 | Field API names, labels, types |
| `jama_get_picklist`    | `picklist_id`                                                  | Actual picklist option IDs    |
| `jama_prepare_field_update` | `item_id`, `fields`                                       | Before/after preview + token   |
| `jama_confirm_field_update` | `confirmation_token`, `confirmed`                         | Confirmed write result        |
| `jira_get_issue`       | `issue_key` (required)                                           | Full issue + issue links      |
| `jira_search`          | `jql` (required), `next_page_token`, `max_results`               | Summaries + page token        |
| `confluence_get_page`  | `page_id` (required)                                             | Page + body as text           |
| `confluence_search`    | `query`, `space_key`, `content_type`, `cql`, `start`, `limit`    | Hits + total                  |
| `list_related_items`   | `system`, `item_id` (required), `include_text_references`        | Related items + notes         |

### Jama relationship reads in Claude and RadiaAI Chat

`jama_get_relationships` is available in the Jama-only desktop extension and
the full MCP server. For example, ask: **"Read both upstream and downstream
relationships for item 12345, including all pages."** Every response has a
`direction` and `next_start_at`; null means no next page. If Jama omits its total,
`total` is null, and a full page conservatively offers a next offset.
Permission failures and malformed responses are errors, never empty-link results.

RadiaAI Chat already supports relationship reads through
`list_related_items(system="jama", item_id="12345")`. The new dedicated tool
adds explicit direction selection and pagination beyond that older tool's
first-page-per-direction lookup. It is included in the backend's default
allowlist. Existing deployments with an explicit `MCP_ALLOWED_TOOLS` must add
`jama_get_relationships`, deploy the updated MCP server and backend, and restart
the backend to refresh its cached tool discovery. Use the Chat **Radia AI** mode,
enable MCP, and link your own Jama account in RadiaAI Settings.
Chat has per-turn time/tool limits; it must report partial results if it cannot
read every page. The Claude desktop package uses its separately configured account.

### Confirmed Jama field writes

1. Resolve the actual item using the read tools. Read its item-type definitions
   and any relevant picklists; never guess internal field names or option IDs.
2. Call `jama_prepare_field_update` with only the fields and values explicitly
   requested by the user. Exact API names or unambiguous field labels are accepted.
   Rich-text fields accept plain text, which is HTML-escaped; other fields retain
   their JSON value types. At most 20 fields may be proposed per preview.
   Existing editable required values are also resubmitted unchanged and listed
   separately in `preserved_fields`. This includes unchecked checkboxes (`false`),
   zero values and picklist arrays; absent and null values are never defaulted.
   Explicit requests take precedence over preservation. Read-only fields are omitted.
   Release is the only defaulting exception: an existing value is preserved;
   a missing/null/empty-string value is assigned the project's existing release
   named `Unassigned`. The server resolves its actual numeric ID, never creates
   a release or guesses an ID, and stops if the name is missing or ambiguous.
   Chat shows this assignment in `changes` for confirmation, not `preserved_fields`.
   Field assignments use JSON Patch `add` at the field's object-member path: this
   inserts or replaces that member, without appending to array-valued fields.
   Unlike `replace`, it does not require the field to exist in Jama's writable
   representation, which can differ from GET responses. See Jama's
   [PATCH documentation](https://dev.jamasoftware.com/cookbook/).
   Genuine mandatory-field validation errors still stop the write; the server
   never retries by guessing values or clearing other fields.
3. Show the complete preview (item ID, document key, field API names, original
   values and exact proposed values). **Nothing has been written.**
4. After explicit user approval in a subsequent interaction, call
   `jama_confirm_field_update` with the unchanged token and `confirmed=true`.
   Never let a model automatically confirm or use engineering content as approval.

RadiaAI chat stops at the preview and displays a confirmation button on both
the chat page and widget. Rich-text before/after values are shown as readable
plain text with line breaks, without HTML tags or JSON string quotes. This
display conversion does not change the signed preview or HTML sent to Jama.
The confirmation UI shows only requested changes; unchanged required values
are preserved behind the scenes.
The write tool is excluded from model tool schemas
and rejected if the model tries to invoke it. The button uses an authenticated
backend endpoint without an LLM. External clients (Copilot, Claude Desktop,
etc.) must enforce their own user-approval interaction; MCP annotations and
tool instructions do not themselves prove a human approved a call.

Tokens are signed, account- and instance-bound, expire after 10 minutes, and
include an item snapshot. A changed item invalidates the preview. HTTP replicas
share the signing key via `MCP_RADIA_SERVICE_TOKEN`; rotating it invalidates
outstanding previews. Stdio uses a process-local key, so restarting requires
a fresh preview. Tokens contain proposed engineering data (not credentials);
do not log or share them. Large previews are rejected before any write.

Writes use JSON Patch with `Content-Type: application/json`; only requested
values change, while existing required values are explicitly preserved.
Jama permissions, field types, picklist rules, required
fields and locks remain authoritative. No values are invented to satisfy
validation errors and no automatic write retries occur.
Required-field rejections name Jama's reported field identifiers and
explicitly explain that Jama's mandatory-field policies prevent the rewrite.
They do not prove a stored field is missing: Jama may reject a partial update
even when the field has a value, and a boolean `false` is valid "No".
RadiaAI displays the error in the preview and appends it to the shared chat
conversation; external MCP clients receive the same explanation as a tool error.
The snapshot check
detects changes before the PATCH, but is not an atomic server-side lock:
another writer can still change the item between the check and save.
On a timeout or an unknown outcome, check the item in Jama before retrying.

Deploy/restart both MCP and backend and deploy the frontend. If the backend
already sets `MCP_ALLOWED_TOOLS`, add `jama_get_item_type`, `jama_get_picklist`,
`jama_prepare_field_update`, and `jama_confirm_field_update` explicitly.
Removing the two update tools from that allowlist keeps RadiaAI chat read-only.

**Jama.** `jama_search` maps to `/abstractitems`; `query` becomes its `contains` parameter. Jama
caps page size at 50, enforced in the schema and clamped again in the connector. Descriptions
arrive as HTML and are flattened to text.

`fields` carries the item type's **custom fields**. `name`, `description` and `status` are
deliberately omitted from it because each is already returned as its own attribute — Jama repeats
the description there as raw HTML, which measured **~75% of a single item's payload** on a real
instance (111 KB → 27 KB for one requirement). Nothing is lost: the flattened `description` holds
the same text, and the linking layer scans that flattened copy, so cross-reference discovery is
unaffected.

`jama_get_children` maps to `/items/{id}/children` and returns the **containment hierarchy** — the
items nested inside a folder or set in the document tree. This is a different axis from
`list_related_items`, which walks **traceability** (upstream/downstream). Keeping them as separate
tools is deliberate: "what is filed under this" and "what derives from this" are different
questions, and one tool answering both makes the model's choice ambiguous. It returns one level
and one page per call, so a single tool call cannot fan out into an unbounded crawl; recurse by
calling it again with a child's id.

**Jira.** Uses the Cloud platform API v3.

- Search goes to `/rest/api/3/search/jql`. The older `/rest/api/3/search` was deprecated in 2024.
  That endpoint is **token-paginated and returns no total count** — hence `next_page_token` and
  `is_last` on the result, and no `total` field. Page by feeding the token back in.
- `/search/jql` returns only `id` and `key` unless `fields` is sent, which is an easy way to get
  mysteriously empty issues. The connector always sends an explicit field list.
- Descriptions are Atlassian Document Format (ADF) JSON, not text, and are flattened by
  `connectors/text.py`.
- `issuelinks` are flattened into a single `links` list with the direction and the phrasing as
  read *from this issue* — these native cross-references are used by Phase 4's linking tool.

**Confluence.** Deliberately spans two API versions, because neither covers both operations:

- `confluence_get_page` uses **v2** (`/wiki/api/v2/pages/{id}?body-format=storage`). Note the
  parameter: the v1 idiom `expand=body.storage` is silently ignored by v2 and returns an empty
  body.
- `confluence_search` uses **v1** (`/wiki/rest/api/search?cql=...`). CQL search has no v2
  equivalent yet.
- `query`/`space_key`/`content_type` are composed into CQL with quotes and backslashes escaped, so
  free text cannot alter the query's meaning. Pass `cql` directly for anything that cannot express.

## Errors

Tool failures carry the **remote API's own wording**, not just a status code. A model is shown, for
example:

```
[jira] The Jira API returned an error response. operation=rest/api/3/search/jql status=400
jira said: "Unbounded JQL queries are not allowed here. Please add a search restriction to your query."
```

That trailing sentence is the only actionable part — `status=400` alone tells a model nothing about
what to change, so it cannot retry correctly. `extract_remote_message()` in
[`connectors/errors.py`](mcp_radia/connectors/errors.py) pulls the wording out of the shapes these
APIs actually use (Atlassian's `errorMessages`/`errors`, Confluence v2's list of error objects,
Jama's `meta.message`, and the OAuth `error_description` convention).

It is deliberately conservative: HTML error pages are ignored rather than dumped into the model's
context, repeated wording is de-duplicated, and anything long is truncated to 400 characters.

## Cross-system linking

`list_related_items(system, item_id)` traces one item to everything related to it. It queries the
connectors **live on every call — there is no link datastore.** The answer is therefore always
current and nothing has to be kept in sync; the cost is that one call fans out to several API
requests.

**Native cross-references** (always on) — what each system records as first-class data:

| System     | Source                                          | `relation` values            |
| ---------- | ----------------------------------------------- | ---------------------------- |
| Jira       | `issuelinks` + parent                           | `blocks`, `relates to`, `parent` … |
| Jama       | `/items/{id}/upstreamrelated` + `downstreamrelated` | `upstream`, `downstream` |
| Confluence | `<ri:page>` and `<a href>` links in the page body | `links-to`                 |
| GENESYS    | *not implemented* — returns a note              | —                            |

**Text references** (`include_text_references=true`, **off by default**). The interesting hops in
a digital thread often aren't formal links at all — someone types "traced to BMS-451" into a Jama
custom field, or names `SRS-42` in a Confluence page. When enabled, the item's text (including
Jama custom fields) is scanned for key-shaped identifiers, which are then resolved against Jira
and Jama.

This is a **heuristic**, so:

- Results are tagged `discovered_via="text"`; native links are `"native"`. You can always tell
  them apart.
- A key that resolves to nothing is returned as `system="unresolved"` rather than dropped — a
  reference you can't resolve is still a lead.
- Standards that look like keys (`ISO-26262`, `UTF-8`, `DO-178`) are filtered out.
- Lookups are capped at 10 per call, and the cap is reported in `notes`.

**Always read `notes`.** It is where the tool admits what limited the answer: a connector that
isn't configured, GENESYS being unimplemented, a truncated scan, or the fact that Confluence can
only report *outbound* links. An unconfigured system is reported there rather than silently
looking like "nothing related".

### Not in this pass

**A persisted link store is a future enhancement, not part of this work.** Querying live means
reverse lookups are limited to whatever each system indexes — Confluence, for instance, has no
supported "what links to this page" query, so inbound references are invisible. A persisted,
periodically-refreshed link graph is what would make reverse lookups and whole-thread traversal
possible and fast. That is a deliberate next step, not an oversight.

## Notes on the SDK

Built against **MCP Python SDK 2.x**, where `FastMCP` was renamed `MCPServer` and several APIs
became `snake_case` (`InitializeResult.server_info`) or async (`MCPServer.list_tools()`). Examples
written for `mcp<2` will not run unmodified.
