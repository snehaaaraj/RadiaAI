<#
.SYNOPSIS
Configures Microsoft Entra ID for the Radia MCP gateway (Claude / VS Code / Claude Code).

.DESCRIPTION
Idempotent. Run after deploying infra/mcp-gateway.bicep (or aca-apps.bicep with
enableMcpGateway=true), passing its mcpGatewayUrl output. Supports -WhatIf.

On the existing Radia API app registration (ENTRA_CLIENT_ID) it:
  1. Switches access tokens to v2.0 (requestedAccessTokenVersion = 2). The
     backend accepts v1 and v2 tokens and keys users on tid/oid, so existing
     SPA sign-ins and Jama/Violet links keep working. Entra only allows an
     Application ID URI on an unverified domain (the Container Apps default
     domain) for v2 apps.
  2. Adds the gateway's MCP URL as an Application ID URI. Claude sends it as the
     OAuth 'resource' value; without it Entra fails with AADSTS9010010.
  3. Verifies the delegated access_as_user scope and the Radia.User/Radia.Admin
     app roles, creating any that are missing.
  4. Pre-authorizes the MCP client registrations for access_as_user.

It creates or updates two client registrations, because Entra supports neither
dynamic client registration nor Client ID Metadata Documents:
  - Claude (confidential web client): redirect https://claude.ai/api/mcp/auth_callback.
    Enter its client ID and secret under Advanced settings when adding the custom
    connector in Claude (claude.ai, Desktop, mobile).
  - Desktop clients (public client): VS Code (http://127.0.0.1:33418/ and
    https://vscode.dev/redirect, as listed in VS Code's client metadata) and
    Claude Code loopback redirects
    (http://localhost/callback, http://127.0.0.1/callback; Entra ignores the
    port on loopback redirects). Use it as VS Code's oauth.clientId.

Optionally grants tenant-wide consent, assigns Radia.User to users/groups and
pre-authorizes the VS Code and Azure CLI first-party clients.

Requires Azure CLI signed in to the tenant as an owner of the API app. Tenant-wide
consent and role assignment need Cloud Application Administrator / Application
Administrator (consent to Microsoft Graph scopes needs Privileged Role Administrator).

.EXAMPLE
./Configure-McpGatewayEntra.ps1 -ApiClientId <api-client-id> -McpGatewayUrl https://radia-ai-mcp-gateway.<env-domain>/mcp -NewClaudeClientSecret -WhatIf
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9a-fA-F-]{36}$')]
    [string]$ApiClientId,

    [Parameter(Mandatory = $true)]
    [string]$McpGatewayUrl,

    [string]$ClaudeClientDisplayName = 'Radia AI MCP - Claude',
    [string]$DesktopClientDisplayName = 'Radia AI MCP - Desktop clients',
    [string]$ScopeName = 'access_as_user',

    [switch]$SkipClaudeClient,
    [switch]$SkipDesktopClient,

    # Adds a new secret to the Claude client and prints it once.
    [switch]$NewClaudeClientSecret,
    [ValidateRange(1, 730)]
    [int]$SecretValidityDays = 180,

    # VS Code's built-in Microsoft sign-in can request the scope with its own
    # first-party client ID when no oauth.clientId is configured.
    [switch]$PreAuthorizeVSCode,
    # Lets operators get a gateway test token with `az account get-access-token`
    # (used by `mcp-radia check-gateway`).
    [switch]$PreAuthorizeAzureCli,

    [switch]$SkipAdminConsent,

    # Object IDs of users or groups to receive the Radia.User app role.
    [string[]]$AssignUserRoleTo = @()
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

$GraphAppId = '00000003-0000-0000-c000-000000000000'
$VSCodeClientId = 'aebc6443-996d-45c2-90f0-388ff96faa56'
$AzureCliClientId = '04b07795-8ddb-461a-bbee-02f9e1bf7b46'
$ClaudeRedirectUri = 'https://claude.ai/api/mcp/auth_callback'
$DesktopRedirectUris = @(
    'http://127.0.0.1:33418/',
    'https://vscode.dev/redirect',
    'http://localhost/callback',
    'http://127.0.0.1/callback'
)
$ClaudeTag = 'radia-mcp-gateway-client:claude'
$DesktopTag = 'radia-mcp-gateway-client:desktop'
$GraphBase = 'https://graph.microsoft.com/v1.0'

$parsedUrl = $null
if (-not [Uri]::TryCreate($McpGatewayUrl, [UriKind]::Absolute, [ref]$parsedUrl) -or
    $parsedUrl.Scheme -ne 'https' -or $parsedUrl.Query -or $parsedUrl.Fragment -or
    $McpGatewayUrl.EndsWith('/')) {
    throw 'McpGatewayUrl must be the exact https MCP URL without a trailing slash, e.g. https://<host>/mcp.'
}

$script:GraphToken = $null
function Invoke-Graph {
    param(
        [Parameter(Mandatory = $true)][string]$Method,
        [Parameter(Mandatory = $true)][string]$Path,
        [object]$Body = $null,
        [switch]$AllowNotFound
    )
    if (-not $script:GraphToken) {
        $script:GraphToken = az account get-access-token --resource-type ms-graph --query accessToken -o tsv
        if ($LASTEXITCODE -ne 0 -or -not $script:GraphToken) { throw 'Sign in with `az login --tenant <tenant>` first.' }
    }
    $request = @{
        Method      = $Method
        Uri         = "$GraphBase$Path"
        Headers     = @{ Authorization = "Bearer $($script:GraphToken)" }
        ErrorAction = 'Stop'
    }
    if ($null -ne $Body) {
        $request.Body = [Text.Encoding]::UTF8.GetBytes(($Body | ConvertTo-Json -Depth 20 -Compress))
        $request.ContentType = 'application/json'
    }
    try {
        return Invoke-RestMethod @request
    }
    catch {
        $status = $null
        if ($_.Exception.Response) { $status = [int]$_.Exception.Response.StatusCode }
        if ($AllowNotFound -and $status -eq 404) { return $null }
        throw "Graph $Method $Path failed ($status): $($_.ErrorDetails.Message)"
    }
}

function Get-ServicePrincipal([string]$AppId) {
    return Invoke-Graph GET "/servicePrincipals(appId='$AppId')" -AllowNotFound
}

function Confirm-ServicePrincipal([string]$AppId, [string]$Label) {
    $sp = Get-ServicePrincipal $AppId
    if (-not $sp -and $PSCmdlet.ShouldProcess($Label, 'Create service principal')) {
        $sp = Invoke-Graph POST '/servicePrincipals' @{ appId = $AppId }
    }
    return $sp
}

function Confirm-ClientApplication {
    param([string]$DisplayName, [string]$Tag, [hashtable]$Platform, [object[]]$RequiredResourceAccess)
    $found = Invoke-Graph GET "/applications?`$filter=tags/any(t:t eq '$Tag')&`$select=id,appId,displayName"
    $definition = @{
        displayName            = $DisplayName
        signInAudience         = 'AzureADMyOrg'
        tags                   = @($Tag)
        requiredResourceAccess = $RequiredResourceAccess
    }
    foreach ($key in $Platform.Keys) { $definition[$key] = $Platform[$key] }
    $tagged = @($found.value)
    if ($tagged.Count -gt 1) { throw "More than one application is tagged '$Tag'; remove the duplicates." }
    if ($tagged.Count -eq 1) {
        $app = $tagged[0]
        if ($PSCmdlet.ShouldProcess("$DisplayName ($($app.appId))", 'Update redirect URIs and API permissions')) {
            Invoke-Graph PATCH "/applications/$($app.id)" $definition | Out-Null
        }
        return $app
    }
    if ($PSCmdlet.ShouldProcess($DisplayName, 'Create client app registration')) {
        $app = Invoke-Graph POST '/applications' $definition
        Write-Host "  + client registration '$DisplayName' ($($app.appId))"
        return $app
    }
    return $null
}

function Confirm-ConsentGrant([object]$ClientSp, [object]$ResourceSp, [string[]]$Scopes, [string]$Label) {
    if ($SkipAdminConsent -or -not $ClientSp -or -not $ResourceSp) { return }
    $grants = Invoke-Graph GET "/oauth2PermissionGrants?`$filter=clientId eq '$($ClientSp.id)' and resourceId eq '$($ResourceSp.id)' and consentType eq 'AllPrincipals'"
    $existing = @($grants.value)
    if ($existing.Count -gt 0) {
        $have = @($existing[0].scope -split ' ' | Where-Object { $_ } | Sort-Object -Unique)
        $merged = @(($have + $Scopes) | Where-Object { $_ } | Sort-Object -Unique)
        if (($merged -join ' ') -ne ($have -join ' ') -and
            $PSCmdlet.ShouldProcess($Label, "Extend tenant-wide consent to '$($merged -join ' ')'")) {
            Invoke-Graph PATCH "/oauth2PermissionGrants/$($existing[0].id)" @{ scope = ($merged -join ' ') } | Out-Null
        }
        return
    }
    $wanted = @($Scopes | Sort-Object -Unique) -join ' '
    if ($PSCmdlet.ShouldProcess($Label, "Grant tenant-wide consent for '$wanted'")) {
        Invoke-Graph POST '/oauth2PermissionGrants' @{
            clientId    = $ClientSp.id
            consentType = 'AllPrincipals'
            resourceId  = $ResourceSp.id
            scope       = $wanted
        } | Out-Null
        Write-Host "  + consent: $Label ($wanted)"
    }
}

# --- API app registration ----------------------------------------------------
$api = Invoke-Graph GET "/applications(appId='$ApiClientId')?`$select=id,appId,displayName,identifierUris,api,appRoles" -AllowNotFound
if (-not $api) { throw "No app registration with client ID $ApiClientId in this tenant." }
Write-Host "API app: $($api.displayName) ($ApiClientId)"

$apiObject = $api.api
$apiChanged = $false
$scope = @($apiObject.oauth2PermissionScopes | Where-Object { $_.value -eq $ScopeName })
if ($scope.Count -eq 0) {
    $newScope = [pscustomobject]@{
        id                      = [guid]::NewGuid().ToString()
        value                   = $ScopeName
        type                    = 'User'
        isEnabled               = $true
        adminConsentDisplayName = 'Access Radia AI as the signed-in user'
        adminConsentDescription = 'Allows the app to call Radia AI on behalf of the signed-in user.'
        userConsentDisplayName  = 'Access Radia AI as you'
        userConsentDescription  = 'Allows the app to call Radia AI on your behalf.'
    }
    $apiObject.oauth2PermissionScopes = @($apiObject.oauth2PermissionScopes) + $newScope
    $scope = @($newScope)
    $apiChanged = $true
    Write-Host "  + delegated scope '$ScopeName'"
}
elseif (-not $scope[0].isEnabled) {
    throw "The '$ScopeName' scope on the API app is disabled; enable it first."
}
$scopeId = $scope[0].id

if ($apiObject.requestedAccessTokenVersion -ne 2) {
    # Must be saved before an unverified-domain identifier URI is added.
    $apiObject.requestedAccessTokenVersion = 2
    $apiChanged = $true
}

$roles = @($api.appRoles)
$rolesChanged = $false
$roleSpecs = @(
    @{ value = 'Radia.User'; displayName = 'Radia user'; members = @('User'); description = 'Use Radia AI: chat, search, standards, reviews, Jama and the MCP gateway.' },
    @{ value = 'Radia.Admin'; displayName = 'Radia administrator'; members = @('User', 'Application'); description = 'Everything, including document management and all users'' review history.' }
)
foreach ($role in $roleSpecs) {
    if (@($roles | Where-Object { $_.value -eq $role.value }).Count -eq 0) {
        $roles += [pscustomobject]@{
            id                 = [guid]::NewGuid().ToString()
            value              = $role.value
            displayName        = $role.displayName
            description        = $role.description
            allowedMemberTypes = $role.members
            isEnabled          = $true
        }
        $rolesChanged = $true
        Write-Host "  + app role '$($role.value)'"
    }
}
$userRoleId = @($roles | Where-Object { $_.value -eq 'Radia.User' })[0].id

if (($apiChanged -or $rolesChanged) -and
    $PSCmdlet.ShouldProcess($api.displayName, 'Set v2.0 access tokens, delegated scope and app roles')) {
    $patch = @{ api = $apiObject }
    if ($rolesChanged) { $patch.appRoles = $roles }
    Invoke-Graph PATCH "/applications/$($api.id)" $patch | Out-Null
    Write-Host '  = requestedAccessTokenVersion 2'
}

$identifierUris = @($api.identifierUris)
$missingUris = @(@("api://$ApiClientId", $McpGatewayUrl) | Where-Object { $identifierUris -notcontains $_ })
if ($missingUris.Count -gt 0 -and
    $PSCmdlet.ShouldProcess($api.displayName, "Add Application ID URI(s) $($missingUris -join ', ')")) {
    Invoke-Graph PATCH "/applications/$($api.id)" @{ identifierUris = @($identifierUris + $missingUris) } | Out-Null
    Write-Host "  + identifier URI(s) $($missingUris -join ', ')"
}

$apiSp = Confirm-ServicePrincipal $ApiClientId $api.displayName
$graphSp = Get-ServicePrincipal $GraphAppId
$graphScopes = @{}
foreach ($s in $graphSp.oauth2PermissionScopes) { $graphScopes[$s.value] = $s.id }
$requiredResourceAccess = @(
    @{ resourceAppId = $ApiClientId; resourceAccess = @(@{ id = $scopeId; type = 'Scope' }) },
    @{ resourceAppId = $GraphAppId; resourceAccess = @(
            @{ id = $graphScopes['openid']; type = 'Scope' },
            @{ id = $graphScopes['offline_access']; type = 'Scope' }) }
)

# --- Client registrations -----------------------------------------------------
$clientIds = @()
$claudeApp = $null
$desktopApp = $null
if (-not $SkipClaudeClient) {
    $claudeApp = Confirm-ClientApplication -DisplayName $ClaudeClientDisplayName -Tag $ClaudeTag -RequiredResourceAccess $requiredResourceAccess -Platform @{
        web = @{
            redirectUris          = @($ClaudeRedirectUri)
            implicitGrantSettings = @{ enableAccessTokenIssuance = $false; enableIdTokenIssuance = $false }
        }
    }
    if ($claudeApp) { $clientIds += $claudeApp.appId }
}
if (-not $SkipDesktopClient) {
    $desktopApp = Confirm-ClientApplication -DisplayName $DesktopClientDisplayName -Tag $DesktopTag -RequiredResourceAccess $requiredResourceAccess -Platform @{
        publicClient           = @{ redirectUris = $DesktopRedirectUris }
        isFallbackPublicClient = $true
    }
    if ($desktopApp) { $clientIds += $desktopApp.appId }
}
if ($PreAuthorizeVSCode) { $clientIds += $VSCodeClientId }
if ($PreAuthorizeAzureCli) { $clientIds += $AzureCliClientId }

# --- Pre-authorization (no per-user consent prompt for access_as_user) --------
$current = Invoke-Graph GET "/applications/$($api.id)?`$select=api"
$currentApi = $current.api
$preAuthorized = @($currentApi.preAuthorizedApplications)
$preAuthChanged = $false
foreach ($clientId in @($clientIds | Sort-Object -Unique)) {
    $entry = @($preAuthorized | Where-Object { $_.appId -eq $clientId })
    if ($entry.Count -eq 0) {
        $preAuthorized += [pscustomobject]@{ appId = $clientId; delegatedPermissionIds = @($scopeId) }
        $preAuthChanged = $true
    }
    elseif (@($entry[0].delegatedPermissionIds) -notcontains $scopeId) {
        $entry[0].delegatedPermissionIds = @($entry[0].delegatedPermissionIds) + $scopeId
        $preAuthChanged = $true
    }
}
if ($preAuthChanged -and
    $PSCmdlet.ShouldProcess($api.displayName, "Pre-authorize $($clientIds -join ', ') for $ScopeName")) {
    $currentApi.preAuthorizedApplications = $preAuthorized
    Invoke-Graph PATCH "/applications/$($api.id)" @{ api = $currentApi } | Out-Null
    Write-Host '  = pre-authorized clients updated'
}

# --- Tenant-wide consent for the client registrations -------------------------
foreach ($client in @($claudeApp, $desktopApp)) {
    if (-not $client) { continue }
    $clientSp = Confirm-ServicePrincipal $client.appId $client.displayName
    Confirm-ConsentGrant $clientSp $apiSp @($ScopeName) "$($client.displayName) -> $($api.displayName)"
    Confirm-ConsentGrant $clientSp $graphSp @('openid', 'offline_access') "$($client.displayName) -> Microsoft Graph"
}

# --- Radia.User role assignments ----------------------------------------------
foreach ($principalId in $AssignUserRoleTo) {
    if (-not $apiSp) { break }
    $assigned = Invoke-Graph GET "/servicePrincipals/$($apiSp.id)/appRoleAssignedTo?`$filter=principalId eq $principalId"
    if (@($assigned.value | Where-Object { $_.appRoleId -eq $userRoleId }).Count -eq 0 -and
        $PSCmdlet.ShouldProcess($principalId, 'Assign Radia.User')) {
        Invoke-Graph POST "/servicePrincipals/$($apiSp.id)/appRoleAssignedTo" @{
            principalId = $principalId
            resourceId  = $apiSp.id
            appRoleId   = $userRoleId
        } | Out-Null
        Write-Host "  + Radia.User -> $principalId"
    }
}

# --- Claude client secret -----------------------------------------------------
$secretText = $null
if ($NewClaudeClientSecret -and $claudeApp -and
    $PSCmdlet.ShouldProcess($claudeApp.displayName, "Add a client secret valid for $SecretValidityDays days")) {
    $secret = Invoke-Graph POST "/applications/$($claudeApp.id)/addPassword" @{
        passwordCredential = @{
            displayName = "claude-connector-$(Get-Date -Format yyyyMMdd)"
            endDateTime = (Get-Date).ToUniversalTime().AddDays($SecretValidityDays).ToString('o')
        }
    }
    $secretText = $secret.secretText
}

$tenantId = (az account show --query tenantId -o tsv)
[pscustomobject][ordered]@{
    McpServerUrl        = $McpGatewayUrl
    AuthorizationServer = "https://login.microsoftonline.com/$tenantId/v2.0"
    Scope               = "api://$ApiClientId/$ScopeName"
    ClaudeClientId      = $(if ($claudeApp) { $claudeApp.appId } else { $null })
    DesktopClientId     = $(if ($desktopApp) { $desktopApp.appId } else { $null })
}
if ($secretText) {
    Write-Warning 'Claude client secret, shown once. Paste it into Claude''s connector dialog and keep it in your secret manager, never in source control:'
    Write-Host $secretText
}
