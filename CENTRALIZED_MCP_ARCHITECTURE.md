# Centralized MCP: initial architecture assessment

Status: assessment and proposed implementation sequence, not a production
implementation. The existing MCP HTTP endpoint must remain private.

## Existing architecture

- The [MCP service](mcp-radia/mcp_radia/server.py) registers tools centrally and
  supports Streamable HTTP and local stdio. The Claude desktop bundle and the
  VS Code integration currently run a local copy of the server.
- Radia's backend calls the MCP service through a private, shared-service-token
  boundary. For Jama calls it forwards the signed-in user's linked credentials
  in trusted headers. Those headers are not independently authenticated by the
  MCP service; external clients must never be permitted to supply them.
  See [MCP identity handling](mcp-radia/mcp_radia/tools/_identity.py).
- The backend already validates Entra tokens and app roles in
  [security.py](backend/app/core/security.py). The frontend already provides
  [Jama account settings](frontend/src/radia_ai/features/jamaRequirementReviewer/components/JamaAccountCard.tsx).
  Linking verifies the user's personal Jama OAuth client ID and secret before
  saving them. The Jama instance URL is currently a server setting, not a
  per-user setting. Credential verification occurs during linking and can
  also be run separately without saving.
- The [credential repository](backend/radia_ai/features/jama_requirement_reviewer/repositories/jama_credential_repository.py)
  encrypts each tenant-qualified user's credentials with Fernet and stores them
  in a private Blob container. The encryption key can be supplied as a secret,
  but Azure Key Vault managed-key envelope encryption is not implemented. See
  [authentication.md](docs/authentication.md) for existing rotation behavior.
- The [backend MCP adapter](backend/app/services/mcp/client.py) uses a tool
  allowlist, validates arguments, and restricts cross-system linking to Jama
  for chat. The service itself registers additional Jira, Confluence and Violet
  tools backed by configured shared credentials. Those tools cannot be exposed
  to employees as individually authorized tools without additional controls.
- The [combined Container Apps template](infra/aca-apps.bicep) configures the
  backend-to-MCP URL with `https://` through the environment's ingress and
  provisions the shared service token on both apps. It can optionally deploy
  the experimental gateway (see below). Its TLS is the Container Apps
  environment's ingress certificate; it has not been verified in a live
  deployment.
- The current [Container Apps template](infra/mcp-radia.bicep) keeps MCP ingress
  internal and defaults to one replica. The HTTP CLI uses stateful sessions;
  the ASGI builder also supports stateless mode. Neither is evidence that a
  new multi-replica external deployment has been validated.
- The [MCP workflow](.github/workflows/mcp-radia-ci.yml) runs tests, lint and
  type checks. It does not build, deploy or roll back an Azure deployment.

## Proposed architecture and security boundaries

Use one stable HTTPS endpoint for Claude and VS Code, backed by an
MCP-compatible, user-authenticated gateway. Reuse backend Entra validation and
the existing per-user Jama account service rather than exposing the internal
service token, accepting caller-provided identity headers, or copying Jama
credentials to clients. Keep the existing backend-to-MCP path private.

The external gateway must authenticate every request, require a delegated user
token and the appropriate Radia role, derive tenant and user identity only from
validated claims, and retrieve only that user's Jama link. It must filter both
tool discovery and execution against the same server-side authorization policy.
It must strip untrusted identity headers and never let a client use the private
service token. Review log and error handling for secrets.

Focus the external integration on Jama and Violet; leave Jira and Confluence
unchanged and unavailable externally for now. Users link their Jama API
credentials in Radia after connecting their MCP client. The selected approach
for Violet is for each user to link a personal API key stored encrypted in
Radia. Radia Settings and both Radia chat paths now support personal Violet
links when enabled. Verification checks that the key can call `listPrograms`,
but does not prove that the Violet account matches the Entra user. External MCP
OAuth onboarding and account linking from Claude or VS Code are not implemented.
The existing shared-key Violet pilot remains the default and is not per-user.

An experimental, opt-in read-only gateway now uses the MCP SDK's stateless
Streamable HTTP transport and the backend's Entra validation on every request.
The backend restricts both discovery and execution to an explicit Jama/Violet
read-only list, requires each user's linked credentials, ignores client-supplied
identity headers, and refuses an HTTP connection to the private MCP service.
The gateway refreshes its private tool catalogue after 60 seconds; new tools
still require both the backend's `MCP_ALLOWED_TOOLS` and the gateway's explicit
read-only allowlist to be updated; clients may need to refresh their own cached
list.
The gateway sends the delegated bearer token over HTTPS to the backend as part
of the same Radia resource server; it never sends that token to the private
MCP service. The gateway now publishes OAuth 2.0 Protected Resource Metadata at both the
root well-known path and the endpoint-specific path, and includes the metadata
URL and required delegated scope in its bearer challenge. The metadata points
to the configured single-tenant Entra v2.0 authorization server; token issuance
and redemption remain Entra's responsibility. The gateway requires an explicit
HTTPS public origin, Entra issuer, and delegated API scope. Client registrations
and exact redirect URIs must be created in Entra in advance; this gateway does
not implement dynamic client registration. The metadata and challenge have
focused automated tests. Entra registration is scripted, but real Claude/VS
Code sign-in has not been verified against a live deployment. Do not expose it
for production until that is done. It does not expose Jama
write or preview tools.

For isolated testing, configure the backend with `MCP_GATEWAY_ENABLED=true`,
`MCP_ENABLED=true`, Entra settings, and an HTTPS `MCP_SERVER_URL`. Start the
separate gateway with `mcp-radia gateway`; it requires
`RADIA_GATEWAY_BACKEND_URL` (HTTPS), `RADIA_GATEWAY_ALLOWED_HOSTS` (exact,
comma-separated Host values), `RADIA_GATEWAY_PUBLIC_URL` (HTTPS origin with no
path and a host present in the allowlist),
`RADIA_GATEWAY_AUTHORIZATION_SERVER` (the tenant-specific Entra v2.0 issuer),
and `RADIA_GATEWAY_REQUIRED_SCOPE` (the API's delegated scope). Optionally set
`RADIA_GATEWAY_ALLOWED_ORIGINS` (exact, comma-separated origins) and
`RADIA_GATEWAY_RESOURCE_NAME`. Incoming bearer tokens must be intended for the
Radia backend API and carry its delegated scope and user role. Entra OAuth
clients and their redirect URIs must be pre-registered; dynamic registration
is not implemented. The gateway also requires TLS at its ingress; the
standalone process itself serves HTTP.

To deploy it on Azure Container Apps, set `enableMcpGateway=true` on
[aca-apps.bicep](infra/aca-apps.bicep). The template then adds a separate
`<mcpAppName>-gateway` app (override with `mcpGatewayAppName`) that runs
`mcp-radia gateway` from the mcp-radia image behind public HTTPS ingress, and
sets `MCP_GATEWAY_ENABLED=true` on the backend. It derives every required
`RADIA_GATEWAY_*` setting: the backend's internal HTTPS URL, the gateway's
default-domain host as the only allowed host and public origin, the issuer
`https://login.microsoftonline.com/<entraTenantId>/v2.0`, and the scope
`api://<entraApiClientId>/access_as_user` (override with
`mcpGatewayRequiredScope`). Optional parameters are
`mcpGatewayAllowedOrigins`, `mcpGatewayResourceName` and
`mcpGatewayAllowedIpRanges` (a CIDR allow-list; remote clients such as Claude
connect from the vendor's network). The gateway app receives no service token
or connector secret. The template always requires `mcpServiceToken`,
`entraTenantId` and `entraApiClientId`; supply the backend's remaining
settings (Azure OpenAI, Search, Blob, Jama encryption key and, for Violet
through the gateway, `MCP_VIOLET_PERSONAL_KEYS_ENABLED` and its encryption
key) with `backendAdditionalEnv` and the secure `backendSecretEnv`, and set
`violetRequireUserApiKey=true`. The `mcpGatewayUrl` output is the URL to
configure in MCP clients. Custom domains are not provisioned.

For an existing environment, [mcp-gateway.bicep](infra/mcp-gateway.bicep)
deploys only the gateway app (the same module `aca-apps.bicep` uses), so
hand-configured apps are not overwritten. A live `what-if` against the
`Radia_AI` resource group showed only the gateway app being created.
[Configure-McpGatewayEntra.ps1](infra/scripts/Configure-McpGatewayEntra.ps1)
switches the API registration to v2 tokens and adds the MCP URL as an
Application ID URI, which Claude sends as the OAuth `resource`. It also
pre-registers a Claude web client and a VS Code/Claude Code public client,
grants consent and assigns `Radia.User`; it has only been run with `-WhatIf`.
`mcp-radia check-gateway <url>` verifies a deployment the way Claude
discovers it and, with a user token, runs a real tool call through every hop.
The full rollout is section 14 of
[the Azure deployment guide](docs/azure-deployment.md#14-external-mcp-gateway-for-claude-and-vs-code-experimental).
Peer-to-peer encryption is now enabled by default in
[aca-core.bicep](infra/aca-core.bicep); the live environment still has it
disabled until the runbook's command is run.

To enable personal Violet links, set `MCP_VIOLET_PERSONAL_KEYS_ENABLED=true`
and supply `MCP_VIOLET_CREDENTIAL_ENCRYPTION_KEY` as a secret on every backend
replica. The key is one or more comma-separated Fernet keys (first encrypts,
all decrypt); `MCP_VIOLET_CREDENTIAL_CONTAINER_NAME` defaults to
`radia-user-secrets`. Encrypted records bind the key to the tenant-qualified
user. Removing an old encryption key before re-linking makes those records
unusable. Set `VIOLET_REQUIRE_USER_API_KEY=true` on the private MCP service as
well, and ensure the backend reaches it over verified HTTPS. On
[aca-apps.bicep](infra/aca-apps.bicep), set `violetRequireUserApiKey=true`
and pass the backend settings through `backendAdditionalEnv` /
`backendSecretEnv`. Neither Key Vault envelope encryption nor a production
rollout is implemented.

### Future scope: Jama writes through the external gateway

Writing to Jama from Claude or VS Code is deferred to future scope. The
external gateway stays read-only and does not expose
`jama_prepare_field_update` or `jama_confirm_field_update`. Jama writes remain
available only through Radia Chat, where the user confirms the preview in
Radia's own UI (`POST /api/v1/chat/jama-write`).

Requirements and findings to carry into that future work:

- The user requires an explicit Yes click showing the exact before and after
  values inside Claude or VS Code.
- The current Jama preview binds a signed token to the Jama account, item
  snapshot and expiry, but the model can supply `confirmed=true`; that is not
  proof that a user clicked Yes. Client approval settings may also suppress
  prompts.
- MCP elicitation cannot be treated as proof of a human click: the SDK
  documents that an agent client may answer automatically.
- In a local SDK probe, elicitation failed on the gateway's stateless
  transport ("no back-channel for server-initiated requests"), and a stateful
  probe did not complete within five seconds. Neither was tested with real
  Claude or VS Code clients.
- A likely approach is a trusted approval surface (for example, a Radia web
  page) bound to the exact signed preview, issuing a one-time approval that the
  gateway relays to the backend. It must fail closed where unsupported and be
  tested end-to-end in both clients before any external write is enabled.

### Client compatibility and scaling

Claude remote connectors connect from Anthropic infrastructure, so the public
HTTPS endpoint and enterprise data-sharing policy need IT approval. VS Code
supports native remote HTTP MCP configuration. Current docs describe using
Claude's own or pre-registered OAuth client and VS Code's `oauthClientId`
setting, but Anthropic currently describes custom OAuth client connections as
access-controlled. If the option is not enabled for the organization, Claude
may not support the pre-registration-only approach implemented here; dynamic
registration and Client ID Metadata Documents are not implemented. This
implementation has only added resource discovery; it has not validated either
client's full Entra authorization-code/PKCE exchange, redirect registration,
token audience or scope. Confirm support with the exact client versions and
tenant configuration before rollout.

For scaling, evaluate stateless transport against the actual tool behavior and
clients, including write-preview signing, reconnects and multiple replicas.
Avoid depending on replica-local session state without a verified routing or
state-sharing design. A deployment or tool-list change may require clients to
refresh or reconnect; immediate discovery is not guaranteed.

## Azure resources and operational work

Reuse the existing Container Apps environment, registry and monitoring where
appropriate. The target needs a protected HTTPS ingress, managed identities,
Key Vault-backed application secrets or keys, private service connectivity,
health and readiness probes, monitoring, and environment-specific deployment
configuration. Review the existing deployment templates before modifying live
resources; infrastructure declarations are not proof that resources exist or
are correctly configured. Use least-privilege access, workload identity
federation for CI/CD where available, and a tested revision rollback strategy.

## Implementation sequence

1. Implement user-scoped Jama and Violet authorization. Confirm Claude
   network/data approval and supported Entra client registration, then verify
   client OAuth compatibility.
2. Implement and test a user-authenticated MCP boundary and matching discovery
   and execution authorization, reusing existing backend identity and Jama
   services. Preserve the private service interface and local development.
3. Implement safe replica/session behavior and secure key management; test
   isolation, transport, restart and concurrent calls. External Jama writes
   are future scope (see above); the gateway remains read-only.
4. Configure Azure deployment, health, monitoring and least-privilege identities;
   add CI/CD and rollback verification without embedding secrets.
5. Document administrator and user onboarding, tool development and refresh
   behavior. Test real Claude and VS Code OAuth connections and a staged Azure
   deployment before calling the platform production-ready.

## Assessment validation

Existing focused tests passed locally: 125 backend authentication, Jama
account, MCP client and transport tests, and 51 MCP service authentication,
Jama identity and write tests. The Jama connection-test phase also passed 107
backend authentication and account tests and seven frontend component tests.
These are unit-level tests with test doubles; they do not validate real Entra,
Claude, VS Code, Azure, Key Vault or multi-replica behavior.

References: [Claude remote connector networking and setup](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp),
[Claude OAuth requirements](https://claude.com/docs/connectors/building/authentication),
[VS Code MCP configuration](https://code.visualstudio.com/docs/agents/reference/mcp-configuration),
and [MCP authorization](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization).
