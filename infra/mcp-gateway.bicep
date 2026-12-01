// Experimental, read-only external MCP gateway (`mcp-radia gateway`).
//
// Deploy standalone into an environment whose backend is already running
// (see docs/azure-deployment.md), or through aca-apps.bicep with
// enableMcpGateway=true. Claude / VS Code -> this app (public HTTPS, Entra
// user token) -> backend /api/v1/mcp-gateway (internal HTTPS, same token) ->
// private mcp-radia (internal HTTPS, service token + the user's linked creds).
targetScope = 'resourceGroup'

@description('Azure region of the existing Container Apps environment.')
param location string = resourceGroup().location

param containerAppsEnvironmentName string
param containerRegistryName string

@description('User-assigned identity with AcrPull on the registry.')
param acrPullIdentityName string = 'radia-ai-acr-pull'

@description('Existing backend Container App. The gateway calls its internal HTTPS ingress.')
param backendAppName string

@description('Container App name of the gateway. Also determines its public host name.')
@maxLength(32)
param mcpGatewayAppName string

@description('mcp-radia image; the gateway is the same package run with a different command.')
param mcpGatewayImage string

@description('Microsoft Entra tenant ID; the gateway advertises this tenant\'s v2.0 issuer.')
param entraTenantId string

@description('Client ID of the Radia API app registration that exposes access_as_user and the Radia app roles.')
param entraApiClientId string

@description('Delegated scope MCP clients must request. Must be the scope the backend validates (ENTRA_REQUIRED_SCOPE, default access_as_user).')
param mcpGatewayRequiredScope string = 'api://${entraApiClientId}/access_as_user'

@description('Exact browser origins allowed to call the gateway. Native MCP clients and Claude send no Origin and are unaffected.')
param mcpGatewayAllowedOrigins array = []

@description('Display name advertised in the gateway\'s OAuth Protected Resource Metadata.')
param mcpGatewayResourceName string = 'Radia AI MCP'

@description('Optional CIDR allow-list for the public ingress. Empty allows any address (every request still needs a valid Entra user token). Claude connects from Anthropic\'s egress range (160.79.104.0/21); VS Code connects from each user\'s own network.')
param mcpGatewayAllowedIpRanges array = []

@description('Claude allows 10 seconds for OAuth discovery; a replica scaled to zero can miss that, so keep at least one warm.')
@minValue(0)
param mcpGatewayMinReplicas int = 1

@minValue(1)
param mcpGatewayMaxReplicas int = 3

resource containerAppsEnvironment 'Microsoft.App/managedEnvironments@2026-07-01' existing = {
  name: containerAppsEnvironmentName
}

resource containerRegistry 'Microsoft.ContainerRegistry/registries@2026-11-01' existing = {
  name: containerRegistryName
}

resource acrPullIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: acrPullIdentityName
}

resource backendApp 'Microsoft.App/containerApps@2026-07-01' existing = {
  name: backendAppName
}

var mcpGatewayHost = '${mcpGatewayAppName}.${containerAppsEnvironment.properties.defaultDomain}'
var mcpGatewayPublicUrl = 'https://${mcpGatewayHost}'
var entraIssuer = '${environment().authentication.loginEndpoint}${entraTenantId}/v2.0'

resource mcpGatewayApp 'Microsoft.App/containerApps@2026-07-01' = {
  name: mcpGatewayAppName
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${acrPullIdentity.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: containerAppsEnvironment.id
    configuration: {
      // Public HTTPS: Container Apps terminates TLS for the default domain and
      // redirects plain HTTP. The gateway holds no service token or connector
      // secret; it only relays the caller's Entra token to the backend.
      ingress: {
        external: true
        targetPort: 8081
        transport: 'http'
        allowInsecure: false
        ipSecurityRestrictions: [
          for (range, index) in mcpGatewayAllowedIpRanges: {
            name: 'allow-${index}'
            ipAddressRange: range
            action: 'Allow'
          }
        ]
      }
      registries: [
        {
          server: containerRegistry.properties.loginServer
          identity: acrPullIdentity.id
        }
      ]
    }
    template: {
      // Stateless Streamable HTTP: any replica can serve any request.
      scale: {
        minReplicas: mcpGatewayMinReplicas
        maxReplicas: mcpGatewayMaxReplicas
      }
      containers: [
        {
          name: 'mcp-gateway'
          image: mcpGatewayImage
          command: [
            'mcp-radia'
          ]
          args: [
            'gateway'
          ]
          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
          env: [
            { name: 'MCP_RADIA_ENVIRONMENT', value: 'production' }
            { name: 'MCP_RADIA_LOG_LEVEL', value: 'INFO' }
            { name: 'MCP_RADIA_HOST', value: '0.0.0.0' }
            { name: 'MCP_RADIA_PORT', value: '8081' }
            { name: 'RADIA_GATEWAY_BACKEND_URL', value: 'https://${backendApp.properties.configuration.ingress.fqdn}' }
            { name: 'RADIA_GATEWAY_ALLOWED_HOSTS', value: mcpGatewayHost }
            { name: 'RADIA_GATEWAY_ALLOWED_ORIGINS', value: join(mcpGatewayAllowedOrigins, ',') }
            { name: 'RADIA_GATEWAY_PUBLIC_URL', value: mcpGatewayPublicUrl }
            { name: 'RADIA_GATEWAY_AUTHORIZATION_SERVER', value: entraIssuer }
            { name: 'RADIA_GATEWAY_REQUIRED_SCOPE', value: mcpGatewayRequiredScope }
            { name: 'RADIA_GATEWAY_RESOURCE_NAME', value: mcpGatewayResourceName }
          ]
          probes: [
            {
              // Every MCP path requires a user token, so this only verifies
              // the process accepted its configuration and is listening.
              type: 'Startup'
              tcpSocket: {
                port: 8081
              }
              initialDelaySeconds: 3
              periodSeconds: 5
              timeoutSeconds: 3
              failureThreshold: 12
            }
            {
              type: 'Liveness'
              tcpSocket: {
                port: 8081
              }
              periodSeconds: 10
              timeoutSeconds: 3
              failureThreshold: 3
            }
          ]
        }
      ]
    }
  }
}

output mcpGatewayContainerAppId string = mcpGatewayApp.id
output mcpGatewayHost string = mcpGatewayHost
@description('Remote MCP server URL for Claude / VS Code. Register it verbatim as an Application ID URI on the API app (infra/scripts/Configure-McpGatewayEntra.ps1).')
output mcpGatewayUrl string = '${mcpGatewayPublicUrl}/mcp'
@description('Issuer the gateway advertises; must match the backend\'s accepted v2.0 issuer.')
output entraIssuer string = entraIssuer
