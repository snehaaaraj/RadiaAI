# Authentication and authorization

WindRunner's per-user Jira OAuth linking and API contract are documented in
[WindRunner Atlassian account linking](windrunner-atlassian.md).

Radia AI uses **Microsoft Entra ID single sign-on** for the app and **per-user
linked Jama accounts** for everything that touches Jama. Every API endpoint is
protected by default. Only the health probes and the Microsoft Graph webhook
receiver are public, and the receiver authenticates each notification by its
subscription secret.

## How it works

```
Browser (MSAL)                   Radia API                          Jama Connect
───────────────                  ─────────                          ────────────
Sign in with Microsoft  ──►  Bearer <Entra access token>
                             • RS256 signature (tenant JWKS)
                             • issuer, audience, exp/nbf, tenant
                             • scope access_as_user
                             • app role Radia.*
                             │
                             ├─ /jama/* and approved review write-back
                             │            ──► decrypt *this user's* Jama
                             │                API credentials ──────────► OAuth client-credentials
                             │                                           token for that user;
                             │                                           Jama enforces their own
                             │                                           project permissions
                             └─ review history stored with owner id
```

### Why Jama needs a one-time link

Jama Connect has **no OAuth authorization-code ("Sign in with Jama") flow**.
Its REST API does not accept Microsoft or SAML sessions, even when the Jama web
UI uses Entra SSO, and it has no service-account impersonation. The only
Jama-supported way to act *as the individual user* is the user's own API
credentials, created in Jama under **profile → Set API Credentials**. Each user:

1. Signs in to Radia with Microsoft (no extra password).
2. Opens **Settings → Jama account**, creates API credentials in Jama, and
   pastes the client ID and secret once.
3. Radia exchanges them for a token, calls `GET /rest/v1/users/current`,
   checks that the Jama email or username matches the Microsoft sign-in
   (`JAMA_REQUIRE_EMAIL_MATCH`), and stores them encrypted.

The optional **Test connection** button performs the same credential and
identity checks without saving or replacing the user's link. Select **Link
Jama account** to save; saving verifies the credentials again.

From then on, every Jama request runs as that user. Jama itself decides which
projects they can read or write, and Jama's audit trail shows the real person.
The reviewer can import requirements from Jama. Writing a revised Description
back requires a saved accepting decision on a review of that Jama item; only the
Description is changed, and a modification-time check prevents overwriting an
item changed since the review.
If the user revokes the credentials in Jama, Radia returns
`JAMA_CREDENTIALS_INVALID` and the UI asks them to re-link.

There is **no shared Jama service account** in any environment, including
local development. A user who has not linked an account gets
`JAMA_ACCOUNT_NOT_LINKED`; if linking is not configured
(`JAMA_CREDENTIAL_ENCRYPTION_KEY` unset), Jama returns `JAMA_NOT_CONFIGURED`.

### Credential storage

- Encrypted with Fernet (AES-128-CBC + HMAC-SHA256) using
  `JAMA_CREDENTIAL_ENCRYPTION_KEY`.
- Stored one blob per user in a dedicated private container
  (`JAMA_CREDENTIAL_CONTAINER_NAME`, default `radia-user-secrets`), separate
  from the document container, so ingestion can never read it. Blob names are a
  SHA-256 of the user's tenant and object id.
- The ciphertext embeds the owner's identity and is verified on decrypt, so a
  blob copied to another user's name is useless.
- Secrets are never returned by the API or logged.
- **Key rotation:** set `JAMA_CREDENTIAL_ENCRYPTION_KEY=<new>,<old>`. New links
  use the first key, and existing links still decrypt with the old one. Remove
  the old key once users have re-linked. Links encrypted only with a removed
  key can no longer be used: Settings asks the user to re-link
  (`relink_required: true`) and Jama endpoints return `JAMA_CREDENTIALS_INVALID`.
  Keep the key identical across every deployment and instance that shares the
  credential container, or users will appear linked on one and not another.

### Personal Violet accounts

Radia Settings can verify and save a personal Violet API key when
`MCP_VIOLET_PERSONAL_KEYS_ENABLED=true` and
`MCP_VIOLET_CREDENTIAL_ENCRYPTION_KEY` is configured. Verification calls the
private MCP service's `violet_list_programs` using the submitted key. It checks
access, not whether the Violet identity matches the Microsoft identity.
Keys are Fernet-encrypted in `MCP_VIOLET_CREDENTIAL_CONTAINER_NAME` (default
`radia-user-secrets`), with the tenant-qualified owner inside the ciphertext.
Use comma-separated keys for rotation, as for Jama; all backend replicas sharing
the container must use the same keys. An undecryptable link must be replaced.

The backend sends personal keys only over HTTPS, and rejects Violet tool calls
without a key while personal mode is enabled. Set
`VIOLET_REQUIRE_USER_API_KEY=true` on the private MCP server too. The default
shared-key pilot is unchanged when personal mode is disabled; the external MCP
gateway (Claude, VS Code) then also uses the shared key for every user. The current ACA
template uses HTTP and must not be used for this mode without encrypted
transport. This does not yet enable Claude or VS Code account linking.

## Roles

Roles are Entra **app roles** on the API app registration. Assign them to users
or, preferably, security groups under *Enterprise applications → Radia AI API →
Users and groups*.

| App role value        | Grants                                                                                   |
|-----------------------|------------------------------------------------------------------------------------------|
| `Radia.User`          | Chat, search, standards, documents (read), run reviews, own review history, own Jama link |
| `Radia.Admin`         | `Radia.User` plus ingestion trigger/upload/job status, webhook re-subscribe, delete indexed documents, every user's review history and dispositions |

These are the only two allocation types. The profile menu shows one **Admin**
or **User** tag, even though Admin also inherits User permissions.

For a signed-in Microsoft session, the account menu keeps **Sign out** available
even while the API account lookup is loading or has failed (including on the
public landing page). Roles and the Jama account shortcut appear only after the
API verifies the user; Microsoft session details alone do not grant API access.
The Jama account shortcut shows a green tick for a usable linked account and a
warning for an unlinked account, a required re-link, or unavailable linking.
While checking it shows a spinner; lookup errors show a warning with the reason.
Linking or unlinking in Settings refreshes this status automatically.

Assign `Radia.Admin` to anyone who needs document-management permissions;
assign `Radia.User` for read-only document access and running reviews.

### User-specific history

- The API records the verified tenant and object ID as the owner of each
  requirement or delta review. Users see only their own reviews; Admin sees
  all users' reviews by default (or only their own with `mine_only=true`).
  Admin also sees a **Run by** label on each review with the runner's saved
  name; older entries without a name show **Unknown user**. This label is
  not displayed to Users.
- The full chat page and floating chat pop-up share one conversation per
  API-verified tenant and object ID. Chat history is stored in the private
  `radia-chat-history` Azure Blob container, separate from documents and Jama
  credentials. Admin has no special access to anyone else's chats. Clients
  refresh on focus and periodically while open; clearing the conversation
  affects every deployment using that store. History is kept until cleared,
  subject to the storage account's backup and versioning policies.
- Previously browser-local histories are not imported or deleted. The shared
  conversation starts empty unless it already exists on the server.
- A storage error is shown in chat, with a retry option. Unsynchronized messages
  remain in memory and may be lost on reload; an outdated clear request is
  rejected rather than deleting changes made elsewhere.
- Switching accounts remounts the authenticated app with a fresh query cache,
  clearing displayed state and cancelling mounted chat streams. Protected
  content is shown only after the API verifies the current account.

A signed-in user with no Radia role gets `403` (`ENTRA_REQUIRE_APP_ROLE=true`).
For a second layer, also set **Assignment required = Yes** on the enterprise
application.

### Endpoint protection

| Endpoint                                   | Requirement                                   |
|--------------------------------------------|-----------------------------------------------|
| `GET /health/live`, `/health/ready`        | Public (load balancer probes)                 |
| `POST /ingest/webhook`                     | Public; Graph `clientState` + persisted subscription check |
| `GET /auth/me`                             | `Radia.User`                                  |
| `/chat`, `/search`, `/standards`, `/documents` (GET), `/review/*`, `/ingest/status` | `Radia.User` |
| `/jama/account` and `/jama/account/test`   | `Radia.User`; account management does not require an existing link |
| Other `/jama/*` endpoints                   | `Radia.User` + the user's own linked Jama account |
| `POST /ingest`, `/ingest/upload`, `GET /ingest/jobs/{id}`, `POST /ingest/webhook/subscribe`, `DELETE /documents/{id}` | `Radia.Admin` |
| `GET /review/history` (all users)          | `Radia.Admin`; others only see their own      |
| `POST /review/history/{id}/disposition`, `/decision`, `/jama-write` | Review owner or `Radia.Admin`; `/jama-write` also requires the owner's linked Jama account and an eligible saved decision |

Protection is applied when routers are mounted in
[router.py](../backend/app/api/v1/router.py), so a new endpoint is protected
by default.

## Entra ID setup

Create **two app registrations** in the company tenant.

### 1. API app registration (`Radia AI API`)

1. *Expose an API*: set the Application ID URI to `api://<api-client-id>` and
   add the delegated scope **`access_as_user`** (admins and users can consent).
2. *App roles*: create `Radia.User` and `Radia.Admin`
   (allowed member types: Users/Groups).
3. *Manifest*: set `"requestedAccessTokenVersion": 2` (v1 tokens are accepted
   too).
4. *Enterprise application → Users and groups*: assign roles to groups.

### 2. SPA app registration (`Radia AI Web`)

1. *Authentication → Single-page application*: add the redirect URIs, for
   example `http://localhost:5173`, the Vercel URL, and later the internal URL
   (such as `https://radia.corp.local`).
2. *API permissions*: add **Radia AI API → access_as_user** and grant admin
   consent.

### 3. MCP gateway clients

The experimental external MCP gateway ([deployment runbook](azure-deployment.md#14-external-mcp-gateway-for-claude-and-vs-code-experimental))
uses the same API registration. Entra has no dynamic client registration, so
[`infra/scripts/Configure-McpGatewayEntra.ps1`](../infra/scripts/Configure-McpGatewayEntra.ps1)
pre-registers the clients and updates the API:

| Change | Why |
|--------|-----|
| API: `requestedAccessTokenVersion = 2` | Entra only accepts an Application ID URI on an unverified domain (the Container Apps default domain) for v2 apps. Tokens then use the `.../v2.0` issuer and the client-ID audience; the backend accepts both forms and keys users on `tid`/`oid`, so existing SPA sessions and Jama/Violet links are unaffected. |
| API: add the MCP URL (`https://<gateway>/mcp`) as an Application ID URI | Claude sends it as the OAuth `resource`; otherwise Entra fails with AADSTS9010010. |
| New `Radia AI MCP - Claude` (confidential web client) | Redirect `https://claude.ai/api/mcp/auth_callback`. Its ID and secret go in Claude's custom-connector *Advanced settings*. |
| New `Radia AI MCP - Desktop clients` (public client) | Redirects `http://127.0.0.1:33418/`, `https://vscode.dev/redirect` (VS Code), `http://localhost/callback`, `http://127.0.0.1/callback` (Claude Code; Entra ignores loopback ports). Used as VS Code's `oauth.clientId` and Claude Code's `--client-id`. |
| Pre-authorization and tenant-wide consent | Both clients (and optionally VS Code's and Azure CLI's first-party clients) get `access_as_user`, `openid` and `offline_access` without a consent prompt. Azure CLI lets operators fetch a test token for `mcp-radia check-gateway`. |
| `Radia.User` assignment (`-AssignUserRoleTo`) | The backend rejects gateway tokens without a Radia role. |

The script finds its registrations by tag, so re-running it updates rather than
duplicates them. Rotate the Claude secret with `-NewClaudeClientSecret` before
`-SecretValidityDays` (default 180) expires, then update it in Claude.
### Environment variables

Backend (`.env` or host environment):

| Variable | Purpose |
|----------|---------|
| `ENTRA_TENANT_ID` | Company tenant ID |
| `ENTRA_CLIENT_ID` | **API** app registration client ID |
| `ENTRA_AUDIENCE` | Optional; defaults to `api://<ENTRA_CLIENT_ID>` (the bare client ID is also accepted) |
| `ENTRA_REQUIRED_SCOPE` | Default `access_as_user` |
| `ENTRA_REQUIRE_APP_ROLE` | Default `true` |
| `ENTRA_ALLOW_APP_TOKENS` | Default `false`; allow client-credentials tokens that carry Radia roles (automation) |
| `JAMA_BASE_URL` | Jama instance URL |
| `JAMA_CREDENTIAL_ENCRYPTION_KEY` | Fernet key(s). Generate with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` and store it as a secret (Vercel env var, Key Vault, or root-only file on Linux) |
| `JAMA_REQUIRE_EMAIL_MATCH` | Default `true` |
| `ALLOWED_ORIGIN_REGEX` | CORS regex; defaults to `*.vercel.app` previews. Set to an empty value for internal hosting |

Frontend (build-time, `VITE_*`):

| Variable | Purpose |
|----------|---------|
| `VITE_ENTRA_CLIENT_ID` | **SPA** app registration client ID |
| `VITE_ENTRA_TENANT_ID` | Company tenant ID |
| `VITE_ENTRA_API_SCOPE` | `api://<api-client-id>/access_as_user` |
| `VITE_ENTRA_REDIRECT_URI` | Optional; defaults to the page origin |

When the `VITE_ENTRA_*` variables are absent, the SPA skips sign-in. The
backend accepts that only with `ENVIRONMENT=local` or `test`.

## Behaviour by environment

| `ENVIRONMENT` | Entra not configured |
|---------------|----------------------|
| `local`, `test` | Synthetic local user with `LOCAL_DEV_USER_ROLES` (default `Radia.Admin`) |
| `development` | Every protected request returns `503 AUTH_NOT_CONFIGURED` |
| `staging`, `production`, or **unset** | **Startup fails** |

`ENVIRONMENT` defaults to `production`, so a deployment that forgets to set it
fails closed instead of enabling the local bypass. Set `ENVIRONMENT=local` in
your local `.env`.

## Deployment notes

### Vercel (current)

- Set the backend env vars in the backend Vercel project and the `VITE_*` vars
  in the frontend project, then redeploy (Vite inlines them at build time).
- Add the production and preview URLs as SPA redirect URIs.
  Preview URLs change per deployment, so either use a stable preview alias or
  sign in only on the production URL.
- Signing keys are cached per serverless instance (`ENTRA_JWKS_CACHE_TTL_SECONDS`).
- For shared chat with Azure, both backends must use the same Azure Storage
  account in `AZURE_BLOB_CONNECTION_STRING`, recognize the same Entra tenant
  and user object IDs, and run a version with the chat history API. The backend
  creates the private `radia-chat-history` container if needed; the connection
  must allow container creation and blob reads and writes. Sharing the production
  storage credentials with Vercel may also grant access to other production data;
  limit their permissions where possible. Do not copy connection strings into
  source control.

### Internal Linux host behind the VPN (planned)

- Set `ALLOWED_ORIGINS` to the internal URL and leave `ALLOWED_ORIGIN_REGEX`
  empty.
- Users' browsers must reach `login.microsoftonline.com`, which normal Entra
  SSO already requires.
- The **backend host** needs outbound HTTPS to
  `login.microsoftonline.com` (signing keys), the Jama instance, and Azure.
  `httpx` honours `HTTPS_PROXY` and `NO_PROXY` when a corporate proxy is used.
  If signing keys can't be fetched and none are cached, the API returns
  `503 AUTH_PROVIDER_UNAVAILABLE`. Once fetched, keys keep working through
  short outages.
- Add the internal URL as an SPA redirect URI. Nothing else changes, because
  per-user Jama credentials and history stay in the same Blob Storage account.
- Keep `JAMA_CREDENTIAL_ENCRYPTION_KEY` out of the repo: use a systemd
  `EnvironmentFile` readable only by the service user, or Azure Key Vault.

## Error codes

| Code | HTTP | Meaning / UI action |
|------|------|---------------------|
| `AUTHENTICATION_REQUIRED` | 401 | Missing, invalid, or expired token. MSAL refreshes it or redirects to sign-in |
| `FORBIDDEN` | 403 | Missing Radia role, or role insufficient for the action |
| `AUTH_NOT_CONFIGURED` | 503 | Deployed environment without Entra settings (fail closed) |
| `AUTH_PROVIDER_UNAVAILABLE` | 503 | Entra signing keys unreachable |
| `JAMA_ACCOUNT_NOT_LINKED` | 403 | Prompt the user to link Jama in Settings |
| `JAMA_CREDENTIALS_INVALID` | 403 | Linked credentials revoked or wrong. Prompt to re-link |
| `JAMA_ACCOUNT_MISMATCH` | 403 | Submitted credentials belong to someone else |
| `JAMA_PERMISSION_DENIED` | 403 | Jama denied this user access to the project or item |

## Upgrade notes

- **Review history is now private per user.** Entries created before this
  change have no owner and are visible to `Radia.Admin` only. They also expire
  under the existing 10-day retention.
- `reviewer_id` in disposition requests is ignored. The reviewer is always the
  signed-in user.
- `python-jose` was replaced by `PyJWT[crypto]`.
