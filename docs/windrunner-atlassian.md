# WindRunner Jira account linking

WindRunner refreshes issues through the Jira Cloud REST API as the signed-in
user. Each person authorizes Radia with Atlassian OAuth 2.0 (3LO); Radia does
not use shared Jira users, passwords, API tokens, or service credentials.

## Atlassian app and backend configuration

1. Register one distributable OAuth 2.0 (3LO) integration in the Atlassian
   Developer Console, enable sharing for its intended users, add Jira API
   permissions, and grant the classic `read:jira-work` scope. Request
   `offline_access` so Radia can rotate refresh tokens after access tokens
   expire.
2. Register the exact value of `ATLASSIAN_REDIRECT_URI` as the app's callback.
   The default local callback is
   `http://localhost:5173/settings/atlassian-callback`. This is a frontend route;
   the host must serve the SPA at that path.
3. Configure the backend environment:

   | Variable | Purpose |
   | --- | --- |
   | `ATLASSIAN_CLIENT_ID` / `ATLASSIAN_CLIENT_SECRET` | Atlassian 3LO app credentials; keep the secret only on the backend. |
   | `ATLASSIAN_REDIRECT_URI` | Exact frontend callback configured in Atlassian, e.g. `https://app.example.com/settings/atlassian-callback`. |
   | `ATLASSIAN_CREDENTIAL_ENCRYPTION_KEY` | Fernet key(s); generate with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. |
   | `ATLASSIAN_CREDENTIAL_CONTAINER_NAME` | Private Azure Blob container for encrypted links and one-time OAuth state; defaults to `radia-user-secrets`. |
   | `ATLASSIAN_TIMEOUT_SECONDS` | Timeout for Atlassian HTTP calls (1–60 seconds; default 15). |

   Copy the example values from `backend/.env.example`. Use HTTPS for the
   registered callback and frontend in deployed environments. The existing
   `AZURE_BLOB_CONNECTION_STRING` must provide access to the private
   credentials container. All replicas sharing it must use the same encryption
   key. Rotate by setting `ATLASSIAN_CREDENTIAL_ENCRYPTION_KEY=<new>,<old>`,
   then remove the old key only after users have re-linked.

## OAuth and token handling

Settings starts authorization with a cryptographically random state bound to
the authenticated tenant/user subject and kept server-side for ten minutes.
Atlassian redirects the browser to the Settings callback with `code` and
`state`. The frontend immediately removes those values from browser history
and sends them via an authenticated POST. The backend checks that the current
Radia user is the state owner *before* atomically consuming it, and exchanges
the code on the backend. A different signed-in user cannot consume the state.
The backend encrypts the access token, rotating refresh token, expiry, site
metadata, and owner subject in the per-user blob. Configure the frontend host,
reverse proxies and monitoring not to log callback query strings; set
`Referrer-Policy: no-referrer` on the frontend callback response. Authorization
codes necessarily pass through the browser and must never be logged. Access and
refresh tokens are never returned to the browser. If a separate Microsoft
sign-in redirect occurs before the callback is submitted, start the Atlassian
link again after signing in.

Tokens refresh server-side before expiry. A per-user conditional blob update
serializes rotation across replicas and prevents an in-flight refresh from
overwriting an unlink, reconnect, or newer record. A concurrent request gets
`ATLASSIAN_RETRY`. If a refresh is interrupted or its response is lost, the
lock remains fail-closed because the old token may already have rotated:
reconnect the account rather than risk overwriting a newer token. Disconnect
deletes the link locally; revoke consent separately in Atlassian account
settings.

When a user grants access to multiple Jira sites, Settings asks them to select
one site for WindRunner. Each user's own Jira permissions remain authoritative.

## WindRunner API contract

All endpoints are under `/api/v1/windrunner/atlassian` and require the normal
Radia Entra bearer token and `Radia.User` role.

| Method and path | Request | Response `data` |
| --- | --- | --- |
| `GET /account` | — | `{linking_enabled, linked, relink_required, linked_at, sites: [{id,name,url}], selected_site_id}` |
| `POST /connect` | — | `{authorization_url}`; the frontend navigates to this URL. |
| `POST /oauth/callback` | `{state, code}` or `{state, error}` | `{connected: boolean, reason: null \| "access_denied"}`. State must be unexpired, unused, and owned by the authenticated caller. |
| `PUT /account/site` | `{cloud_id}` | Updated account status. Only a site returned by this user's grant is accepted. |
| `DELETE /account` | — | Unlinked account status. |
| `POST /issues` | `{issue_keys: string[1..100], next_page_token?: string}` | `{issues, next_page_token, is_last, max_results}`. |

The refresh endpoint accepts no JQL, site URL, cloud ID, field list, or
arbitrary Jira path from callers. It validates and bounds issue keys, builds
the JQL itself (`key in (...) OR parent in (...)`), and requests only Jira `status`, `summary`, `parent`, and
`fixVersions` fields. `issues` contains Jira's issue objects (`key` and
`fields`); the caller passes the returned `next_page_token` with the same keys
to continue paging. `issues` omits any issue the user's Jira grant cannot read.
Errors use the standard Radia error envelope; relevant codes include
`ATLASSIAN_NOT_CONFIGURED`, `ATLASSIAN_ACCOUNT_NOT_LINKED`,
`ATLASSIAN_REAUTHENTICATION_REQUIRED`, and
`ATLASSIAN_SITE_SELECTION_REQUIRED`, `ATLASSIAN_INVALID_STATE`, and
`ATLASSIAN_RETRY`. Jira permission denials and Jira rate
limits are reported as `ATLASSIAN_PERMISSION_DENIED` and
`ATLASSIAN_RATE_LIMITED`.

The endpoint uses Atlassian's current Jira v3 `POST /search/jql` operation,
with a fixed `fields` list and page token. Jira Cloud currently documents the
older `/search` operations as being removed.

## Official API references

- [OAuth 2.0 (3LO) apps](https://developer.atlassian.com/cloud/jira/platform/oauth-2-3lo-apps/)
- [Jira REST API v3 issue search](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issue-search/)
- [Jira OAuth scopes](https://developer.atlassian.com/cloud/jira/platform/scopes-for-oauth-2-3LO-and-forge-apps/)
