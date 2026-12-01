targetScope = 'resourceGroup'

@description('Azure region of the existing Container Apps environment.')
param location string = resourceGroup().location

param containerAppsEnvironmentName string
param containerRegistryName string
param frontendAppName string
param backendAppName string
param mcpAppName string
param ingestionWorkerAppName string
param frontendImage string
param backendImage string
param mcpImage string
param ingestionWorkerImage string

@description('VioletGov MCP endpoint. Override for a standard Violet tenant.')
param violetServerUrl string = 'https://mcp.violetgov.com/mcp'

@description('Violet user API key for the read-only pilot. Leave empty to deploy Violet unconfigured.')
@secure()
param violetApiKey string = ''

@description('Enable internet-reachable ingress for the frontend. The backend and MCP stay internal.')
param enablePublicFrontend bool = true

@description('The worker is staged at zero replicas until its required secrets are configured.')
param ingestionWorkerMinReplicas int = 0

@description('Shared bearer token: mcp-radia requires it (MCP_RADIA_SERVICE_TOKEN) and the backend presents it (MCP_SERVICE_TOKEN). Supply from Key Vault or a pipeline secret, never from source control.')
@secure()
@minLength(32)
param mcpServiceToken string

@description('Microsoft Entra tenant ID. The production backend refuses to start without Entra, and the MCP gateway advertises this tenant\'s v2.0 issuer.')
param entraTenantId string

@description('Client ID of the Radia API app registration (the one exposing the delegated access_as_user scope and the Radia app roles).')
param entraApiClientId string

@description('Jama Connect instance root URL, e.g. https://yourorg.jamacloud.com. Leave empty to deploy with Jama unconfigured.')
param jamaBaseUrl string = ''

@description('Require a per-user Violet key on every Violet call to mcp-radia. Enable together with the backend\'s MCP_VIOLET_PERSONAL_KEYS_ENABLED; the MCP gateway only serves Violet tools with personal keys.')
param violetRequireUserApiKey bool = false

@description('Additional non-secret backend settings as [{ name: \'AZURE_OPENAI_ENDPOINT\', value: \'https://...\' }]. Do not repeat names this template already sets.')
param backendAdditionalEnv array = []

@description('Additional secret backend settings as { AZURE_OPENAI_API_KEY: \'...\' }. Each becomes a Container Apps secret referenced by that environment variable name.')
@secure()
param backendSecretEnv object = {}

@description('Deploy the experimental, read-only external MCP gateway (mcp-radia gateway). It gets public HTTPS ingress, so review CENTRALIZED_MCP_ARCHITECTURE.md before enabling.')
param enableMcpGateway bool = false

@description('Container App name of the MCP gateway. Also determines its public host name.')
@maxLength(32)
param mcpGatewayAppName string = '${mcpAppName}-gateway'

@description('Gateway image. Defaults to the mcp-radia image; the gateway is the same package run with a different command.')
param mcpGatewayImage string = mcpImage

@description('Delegated scope MCP clients must request. Must be the scope the backend validates (ENTRA_REQUIRED_SCOPE, default access_as_user).')
param mcpGatewayRequiredScope string = 'api://${entraApiClientId}/access_as_user'

@description('Exact browser origins allowed to call the gateway. Native MCP clients send no Origin and are unaffected.')
param mcpGatewayAllowedOrigins array = []

@description('Display name advertised in the gateway\'s OAuth Protected Resource Metadata.')
param mcpGatewayResourceName string = 'Radia AI MCP'

@description('Optional CIDR allow-list for the gateway\'s public ingress. Empty allows any address (every request still needs a valid Entra user token). Claude connects from Anthropic\'s egress range (160.79.104.0/21); VS Code connects from each user\'s own network.')
param mcpGatewayAllowedIpRanges array = []

@description('Warm gateway replicas. Claude allows 10 seconds for OAuth discovery, which a cold start can miss.')
@minValue(0)
param mcpGatewayMinReplicas int = 1

@description('Warm backend replicas. Defaults to 1 with the gateway, because every gateway request is authorized by the backend and a cold start can exceed the gateway\'s 30-second backend timeout.')
@minValue(0)
param backendMinReplicas int = enableMcpGateway ? 1 : 0

var mcpServiceTokenSecretName = 'mcp-service-token'
var backendExtraSecrets = [
  for item in items(backendSecretEnv): {
    name: 'env-${toLower(replace(item.key, '_', '-'))}'
    value: item.value
  }
]
var backendExtraSecretEnv = [
  for item in items(backendSecretEnv): {
    name: item.key
    secretRef: 'env-${toLower(replace(item.key, '_', '-'))}'
  }
]

resource containerAppsEnvironment 'Microsoft.App/managedEnvironments@2026-07-01' existing = {
  name: containerAppsEnvironmentName
}

resource containerRegistry 'Microsoft.ContainerRegistry/registries@2026-11-01' existing = {
  name: containerRegistryName
}

resource acrPullIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'radia-ai-acr-pull'
}

resource backendApp 'Microsoft.App/containerApps@2026-07-01' = {
  name: backendAppName
  location: location
  identity: {
    type: 'SystemAssigned, UserAssigned'
    userAssignedIdentities: {
      '${acrPullIdentity.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: containerAppsEnvironment.id
    configuration: {
      ingress: {
        external: false
        targetPort: 8000
        transport: 'http'
        allowInsecure: false
      }
      secrets: concat([
        {
          name: mcpServiceTokenSecretName
          value: mcpServiceToken
        }
      ], backendExtraSecrets)
      registries: [
        {
          server: containerRegistry.properties.loginServer
          identity: acrPullIdentity.id
        }
      ]
    }
    template: {
      scale: {
        minReplicas: backendMinReplicas
        maxReplicas: 3
      }
      containers: [
        {
          name: 'backend'
          image: backendImage
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          env: concat([
            { name: 'ENVIRONMENT', value: 'production' }
            { name: 'DEBUG', value: 'false' }
            { name: 'LOG_LEVEL', value: 'INFO' }
            { name: 'API_PREFIX', value: '/api/v1' }
            { name: 'ENTRA_TENANT_ID', value: entraTenantId }
            { name: 'ENTRA_CLIENT_ID', value: entraApiClientId }
            { name: 'JAMA_BASE_URL', value: jamaBaseUrl }
            { name: 'MCP_ENABLED', value: 'true' }
            // HTTPS through the environment's ingress: the backend forwards
            // per-user Jama/Violet credentials and refuses to do so over HTTP,
            // and allowInsecure: false would redirect a plain-HTTP call anyway.
            { name: 'MCP_SERVER_URL', value: 'https://${mcpApp.properties.configuration.ingress.fqdn}/mcp' }
            { name: 'MCP_SERVICE_TOKEN', secretRef: mcpServiceTokenSecretName }
            { name: 'MCP_CONNECT_TIMEOUT_SECONDS', value: '30' }
            { name: 'MCP_GATEWAY_ENABLED', value: enableMcpGateway ? 'true' : 'false' }
          ], backendAdditionalEnv, backendExtraSecretEnv)
          probes: [
            {
              type: 'Startup'
              httpGet: {
                path: '/api/v1/health/live'
                port: 8000
                scheme: 'HTTP'
              }
              initialDelaySeconds: 5
              periodSeconds: 5
              timeoutSeconds: 3
              failureThreshold: 24
            }
            {
              type: 'Liveness'
              httpGet: {
                path: '/api/v1/health/live'
                port: 8000
                scheme: 'HTTP'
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

resource mcpApp 'Microsoft.App/containerApps@2026-07-01' = {
  name: mcpAppName
  location: location
  identity: {
    type: 'SystemAssigned, UserAssigned'
    userAssignedIdentities: {
      '${acrPullIdentity.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: containerAppsEnvironment.id
    configuration: {
      ingress: {
        external: false
        targetPort: 8081
        transport: 'http'
        allowInsecure: false
      }
      secrets: concat([
        {
          name: mcpServiceTokenSecretName
          value: mcpServiceToken
        }
      ], empty(violetApiKey) ? [] : [
        {
          name: 'violet-api-key'
          value: violetApiKey
        }
      ])
      registries: [
        {
          server: containerRegistry.properties.loginServer
          identity: acrPullIdentity.id
        }
      ]
    }
    template: {
      scale: {
        minReplicas: 0
        maxReplicas: 1
      }
      containers: [
        {
          name: 'mcp-radia'
          image: mcpImage
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          env: concat([
            { name: 'MCP_RADIA_ENVIRONMENT', value: 'production' }
            { name: 'MCP_RADIA_LOG_LEVEL', value: 'INFO' }
            { name: 'MCP_RADIA_HOST', value: '0.0.0.0' }
            { name: 'MCP_RADIA_PORT', value: '8081' }
            { name: 'MCP_RADIA_HTTP_PATH', value: '/mcp' }
            { name: 'MCP_RADIA_SERVICE_TOKEN', secretRef: mcpServiceTokenSecretName }
            // No Jama credentials: every Jama call runs as the signed-in user,
            // whose linked OAuth client the backend forwards per request.
            { name: 'JAMA_BASE_URL', value: jamaBaseUrl }
            { name: 'VIOLET_SERVER_URL', value: violetServerUrl }
            { name: 'VIOLET_AUTH_MODE', value: 'apikey' }
            { name: 'VIOLET_REQUIRE_USER_API_KEY', value: violetRequireUserApiKey ? 'true' : 'false' }
          ], empty(violetApiKey) ? [] : [
            { name: 'VIOLET_API_KEY', secretRef: 'violet-api-key' }
          ])
          probes: [
            {
              type: 'Startup'
              tcpSocket: {
                port: 8081
              }
              initialDelaySeconds: 5
              periodSeconds: 5
              timeoutSeconds: 3
              failureThreshold: 24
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

module mcpGateway 'mcp-gateway.bicep' = if (enableMcpGateway) {
  name: 'mcp-gateway'
  params: {
    location: location
    containerAppsEnvironmentName: containerAppsEnvironmentName
    containerRegistryName: containerRegistryName
    acrPullIdentityName: acrPullIdentity.name
    // Passing the deployed app's name orders the module after the backend.
    backendAppName: backendApp.name
    mcpGatewayAppName: mcpGatewayAppName
    mcpGatewayImage: mcpGatewayImage
    entraTenantId: entraTenantId
    entraApiClientId: entraApiClientId
    mcpGatewayRequiredScope: mcpGatewayRequiredScope
    mcpGatewayAllowedOrigins: mcpGatewayAllowedOrigins
    mcpGatewayResourceName: mcpGatewayResourceName
    mcpGatewayAllowedIpRanges: mcpGatewayAllowedIpRanges
    mcpGatewayMinReplicas: mcpGatewayMinReplicas
  }
}

resource frontendApp 'Microsoft.App/containerApps@2026-07-01' = {
  name: frontendAppName
  location: location
  identity: {
    type: 'SystemAssigned, UserAssigned'
    userAssignedIdentities: {
      '${acrPullIdentity.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: containerAppsEnvironment.id
    configuration: {
      ingress: {
        external: enablePublicFrontend
        targetPort: 8080
        transport: 'http'
        allowInsecure: false
      }
      registries: [
        {
          server: containerRegistry.properties.loginServer
          identity: acrPullIdentity.id
        }
      ]
    }
    template: {
      scale: {
        minReplicas: 0
        maxReplicas: 3
      }
      containers: [
        {
          name: 'frontend'
          image: frontendImage
          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
          env: [
            { name: 'BACKEND_URL', value: 'https://${backendApp.properties.configuration.ingress.fqdn}' }
          ]
          probes: [
            {
              type: 'Startup'
              httpGet: {
                path: '/'
                port: 8080
                scheme: 'HTTP'
              }
              initialDelaySeconds: 3
              periodSeconds: 5
              timeoutSeconds: 3
              failureThreshold: 12
            }
            {
              type: 'Liveness'
              httpGet: {
                path: '/'
                port: 8080
                scheme: 'HTTP'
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

resource ingestionWorkerApp 'Microsoft.App/containerApps@2026-07-01' = {
  name: ingestionWorkerAppName
  location: location
  identity: {
    type: 'SystemAssigned, UserAssigned'
    userAssignedIdentities: {
      '${acrPullIdentity.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: containerAppsEnvironment.id
    configuration: {
      registries: [
        {
          server: containerRegistry.properties.loginServer
          identity: acrPullIdentity.id
        }
      ]
    }
    template: {
      scale: {
        minReplicas: ingestionWorkerMinReplicas
        maxReplicas: 1
      }
      containers: [
        {
          name: 'ingestion-worker'
          image: ingestionWorkerImage
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          env: [
            { name: 'FUNCTIONS_WORKER_RUNTIME', value: 'python' }
            { name: 'AzureWebJobsScriptRoot', value: '/home/site/wwwroot' }
            { name: 'AzureFunctionsJobHost__Logging__Console__IsEnabled', value: 'true' }
            { name: 'ENVIRONMENT', value: 'production' }
            { name: 'LOG_LEVEL', value: 'INFO' }
          ]
          probes: [
            {
              type: 'Startup'
              tcpSocket: {
                port: 80
              }
              initialDelaySeconds: 10
              periodSeconds: 5
              timeoutSeconds: 3
              failureThreshold: 24
            }
          ]
        }
      ]
    }
  }
}

output frontendContainerAppId string = frontendApp.id
output frontendFqdn string = frontendApp.properties.configuration.ingress.fqdn
output backendContainerAppId string = backendApp.id
output backendFqdn string = backendApp.properties.configuration.ingress.fqdn
output mcpContainerAppId string = mcpApp.id
output mcpFqdn string = mcpApp.properties.configuration.ingress.fqdn
output mcpGatewayContainerAppId string = mcpGateway.?outputs.mcpGatewayContainerAppId ?? ''
@description('Remote MCP server URL to configure in Claude / VS Code and to register as an Application ID URI (empty when the gateway is disabled).')
output mcpGatewayUrl string = mcpGateway.?outputs.mcpGatewayUrl ?? ''
output ingestionWorkerContainerAppId string = ingestionWorkerApp.id
