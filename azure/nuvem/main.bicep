// Hub FinOps no Azure Container Apps: tudo o que o projeto precisa num grupo de recursos.
// Quem usa: azure/nuvem/implantar.py (duas passadas: base -> imagens no ACR -> apps). Leia docs/nuvem.md antes.
//
//   hub (público, login do Microsoft Entra ID) ──► grafana (interno, só pelo hub em /grafana)
//        │  └──► agentes (interno, docker agent serve api, token)          └──► postgres (interno, TCP 5432)
//        └── inicia ──► job "sincronizar" (cron) ── identidade gerenciada (só leitura) ──► Azure (custos, recursos)
//   pasta compartilhada /dados (Azure Files): histórico, logs e dados reais coletados, lidos pelo hub e gravados pelo job.
//
// Segurança: nenhuma senha no template nem no repositório (parâmetros @secure, gerados pelo implantar.py e guardados
// como segredos dos apps); ACR sem usuário admin (pull pela identidade); só o hub tem endereço público; o hub só
// inicia o job (função personalizada, sem listSecrets); a identidade do job só lê.
//
// Referências oficiais:
//   https://learn.microsoft.com/azure/templates/microsoft.app/2025-07-01/containerapps
//   https://learn.microsoft.com/azure/templates/microsoft.app/2025-07-01/jobs
//   https://learn.microsoft.com/azure/container-apps/storage-mounts
//   https://learn.microsoft.com/azure/container-apps/authentication-entra
//   https://learn.microsoft.com/azure/container-apps/managed-identity-image-pull
//   https://learn.microsoft.com/azure/container-apps/jobs#permissions

@description('Prefixo dos nomes (letras minúsculas e números).')
@minLength(3)
@maxLength(12)
param prefixo string = 'hubfinops'

param location string = resourceGroup().location

@description('false = só a base (registro, identidades, armazenamento, ambiente). true = também os apps e o job.')
param implantarApps bool = true

@description('Tag das imagens no ACR (hubfinops, hubfinops-agentes, hubfinops-postgres, hubfinops-grafana).')
param tagImagem string = 'v1'

@secure()
param senhaPostgres string = ''
@secure()
param senhaLeitorGrafana string = ''
@secure()
param senhaAdminGrafana string = ''
@secure()
param tokenAgentes string = ''

@description('Modelo dos agentes (GPT-5.4 mini no Foundry). Vazio = a conversa fica sem modelo.')
param foundryBaseUrl string = ''
param foundryDeployment string = ''
@secure()
param foundryApiKey string = ''

@description('Login do Microsoft Entra ID no hub: client id do registro de aplicativo (vazio = sem login, use ipsPermitidos).')
param entraClientId string = ''
@secure()
param entraClientSecret string = ''

@description('Faixas de IP (CIDR) que podem abrir o hub. Vazio = qualquer IP (então use o login do Entra ID).')
param ipsPermitidos array = []

@description('Agenda da sincronização (cron, UTC). Padrão: a cada 6 horas.')
param cronSincronizacao string = '0 */6 * * *'

@description('Exportação FOCUS do Cost Management (dados reais). Vazio = painéis com os dados de demonstração.')
param coletaConta string = ''
param coletaContainer string = ''
param coletaPrefixo string = ''

@description('Logic App real (opcional): assinatura, grupo e nome.')
param logicAppAssinatura string = ''
param logicAppGrupo string = ''
param logicAppNome string = ''

var sufixo = uniqueString(resourceGroup().id)
var nomeAcr = take('${prefixo}${sufixo}', 50)
var nomeStorage = take('st${prefixo}${sufixo}', 24)
var coletaLigada = !empty(coletaConta) && !empty(coletaContainer)
var logicAppLigada = !empty(logicAppAssinatura) && !empty(logicAppGrupo) && !empty(logicAppNome)
var foundryLigado = !empty(foundryBaseUrl) && !empty(foundryDeployment) && !empty(foundryApiKey)
var acrPull = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
var montagemDados = 'uid=10001,gid=10001,dir_mode=0750,file_mode=0640'
var tags = { projeto: 'hub-finops', ambiente: 'piloto' }

// ------------------------------------------------------------------ base
resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: 'log-${prefixo}'
  location: location
  tags: tags
  properties: { retentionInDays: 30, sku: { name: 'PerGB2018' } }
}

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: nomeAcr
  location: location
  tags: tags
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: false }
}

resource idHub 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-${prefixo}-hub'
  location: location
  tags: tags
}
resource idJob 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-${prefixo}-job'
  location: location
  tags: tags
}
resource idApps 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-${prefixo}-apps'
  location: location
  tags: tags
}

resource pullHub 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: acr
  name: guid(acr.id, idHub.id, acrPull)
  properties: { principalId: idHub.properties.principalId, principalType: 'ServicePrincipal', roleDefinitionId: acrPull }
}
resource pullJob 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: acr
  name: guid(acr.id, idJob.id, acrPull)
  properties: { principalId: idJob.properties.principalId, principalType: 'ServicePrincipal', roleDefinitionId: acrPull }
}
resource pullApps 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: acr
  name: guid(acr.id, idApps.id, acrPull)
  properties: { principalId: idApps.properties.principalId, principalType: 'ServicePrincipal', roleDefinitionId: acrPull }
}

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: nomeStorage
  location: location
  tags: tags
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: {
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
    allowBlobPublicAccess: false
    // o Azure Files montado no Container Apps usa a chave da conta (doc storage-mounts); ela fica só no ambiente
    allowSharedKeyAccess: true
  }
}
resource arquivos 'Microsoft.Storage/storageAccounts/fileServices@2023-05-01' = {
  parent: storage
  name: 'default'
}
resource pastaDados 'Microsoft.Storage/storageAccounts/fileServices/shares@2023-05-01' = {
  parent: arquivos
  name: 'dados'
  properties: { shareQuota: 5 }
}

resource ambiente 'Microsoft.App/managedEnvironments@2025-07-01' = {
  name: 'cae-${prefixo}'
  location: location
  tags: tags
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: { customerId: logs.properties.customerId, sharedKey: logs.listKeys().primarySharedKey }
    }
  }
}
resource dadosNoAmbiente 'Microsoft.App/managedEnvironments/storages@2025-07-01' = {
  parent: ambiente
  name: 'dados'
  properties: {
    azureFile: { accountName: storage.name, accountKey: storage.listKeys().keys[0].value, shareName: pastaDados.name, accessMode: 'ReadWrite' }
  }
}

var hubFqdn = 'hub.${ambiente.properties.defaultDomain}'
var registro = [{ server: acr.properties.loginServer, identity: idApps.id }]
var volumeDados = [{ name: 'dados', storageType: 'AzureFile', storageName: dadosNoAmbiente.name, mountOptions: montagemDados }]
var montaDados = [{ volumeName: 'dados', mountPath: '/dados' }]
var envDados = [
  { name: 'TZ', value: 'America/Sao_Paulo' }
  { name: 'PILOTO_HISTORICO', value: '/dados/historico.jsonl' }
  { name: 'PILOTO_LOGS', value: '/dados/execucoes' }
  { name: 'PILOTO_AGENDADOR_ESTADO', value: '/dados/agendador.json' }
  { name: 'PILOTO_PSQL', value: 'psql -h postgres -U finops_admin -d finops' }
  { name: 'PGPASSWORD', secretRef: 'pg-senha' }
]
var envColeta = coletaLigada ? [
  { name: 'PILOTO_TENANTS_DIR', value: '/dados/reais' }
  { name: 'COLETA_CONTA', value: coletaConta }
  { name: 'COLETA_CONTAINER', value: coletaContainer }
  { name: 'COLETA_PREFIXO', value: coletaPrefixo }
] : []
var envLogicApp = logicAppLigada ? [
  { name: 'AZURE_ASSINATURA', value: logicAppAssinatura }
  { name: 'AZURE_GRUPO', value: logicAppGrupo }
  { name: 'AZURE_LOGICAPP', value: logicAppNome }
] : []

// ------------------------------------------------------------------ apps
resource postgres 'Microsoft.App/containerApps@2025-07-01' = if (implantarApps) {
  name: 'postgres'
  location: location
  tags: tags
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${idApps.id}': {} } }
  properties: {
    environmentId: ambiente.id
    configuration: {
      ingress: { external: false, transport: 'tcp', targetPort: 5432, exposedPort: 5432 }
      registries: registro
      secrets: [
        { name: 'pg-senha', value: senhaPostgres }
        { name: 'leitor-senha', value: senhaLeitorGrafana }
      ]
    }
    template: {
      containers: [{
        name: 'postgres'
        image: '${acr.properties.loginServer}/hubfinops-postgres:${tagImagem}'
        resources: { cpu: json('0.5'), memory: '1Gi' }
        env: [
          { name: 'POSTGRES_DB', value: 'finops' }
          { name: 'POSTGRES_USER', value: 'finops_admin' }
          { name: 'POSTGRES_PASSWORD', secretRef: 'pg-senha' }
          { name: 'GRAFANA_LEITOR_SENHA', secretRef: 'leitor-senha' }
        ]
      }]
      // dados recriados pelo job a cada rodada; para guardar histórico longo, troque por um Azure Database for PostgreSQL
      scale: { minReplicas: 1, maxReplicas: 1 }
    }
  }
  dependsOn: [pullApps]
}

resource grafana 'Microsoft.App/containerApps@2025-07-01' = if (implantarApps) {
  name: 'grafana'
  location: location
  tags: tags
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${idApps.id}': {} } }
  properties: {
    environmentId: ambiente.id
    configuration: {
      ingress: { external: false, targetPort: 3000, transport: 'http' }
      registries: registro
      secrets: [
        { name: 'admin-senha', value: senhaAdminGrafana }
        { name: 'leitor-senha', value: senhaLeitorGrafana }
      ]
    }
    template: {
      containers: [{
        name: 'grafana'
        image: '${acr.properties.loginServer}/hubfinops-grafana:${tagImagem}'
        resources: { cpu: json('0.5'), memory: '1Gi' }
        env: [
          { name: 'GF_SECURITY_ADMIN_USER', value: 'admin' }
          { name: 'GF_SECURITY_ADMIN_PASSWORD', secretRef: 'admin-senha' }
          { name: 'GRAFANA_LEITOR_SENHA', secretRef: 'leitor-senha' }
          { name: 'GF_SERVER_ROOT_URL', value: 'https://${hubFqdn}/grafana/' }
          { name: 'GF_SERVER_SERVE_FROM_SUB_PATH', value: 'true' }
          { name: 'GF_SECURITY_ALLOW_EMBEDDING', value: 'true' }
          { name: 'GF_AUTH_ANONYMOUS_ENABLED', value: 'true' }
          { name: 'GF_AUTH_ANONYMOUS_ORG_ROLE', value: 'Viewer' }
          { name: 'GF_ANALYTICS_REPORTING_ENABLED', value: 'false' }
        ]
      }]
      scale: { minReplicas: 1, maxReplicas: 1 }
    }
  }
  dependsOn: [pullApps]
}

resource agentes 'Microsoft.App/containerApps@2025-07-01' = if (implantarApps) {
  name: 'agentes'
  location: location
  tags: tags
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${idApps.id}': {} } }
  properties: {
    environmentId: ambiente.id
    configuration: {
      ingress: { external: false, targetPort: 8080, transport: 'http' }
      registries: registro
      secrets: concat([{ name: 'agentes-token', value: tokenAgentes }], foundryLigado ? [{ name: 'foundry-chave', value: foundryApiKey }] : [])
    }
    template: {
      containers: [{
        name: 'agentes'
        image: '${acr.properties.loginServer}/hubfinops-agentes:${tagImagem}'
        resources: { cpu: json('0.5'), memory: '1Gi' }
        env: concat([
          { name: 'AGENTES_TOKEN', secretRef: 'agentes-token' }
          { name: 'TZ', value: 'America/Sao_Paulo' }
        ], foundryLigado ? [
          { name: 'AZURE_OPENAI_BASE_URL', value: foundryBaseUrl }
          { name: 'AZURE_OPENAI_DEPLOYMENT', value: foundryDeployment }
          { name: 'AZURE_OPENAI_API_KEY', secretRef: 'foundry-chave' }
        ] : [], coletaLigada ? [{ name: 'PILOTO_TENANTS_DIR', value: '/dados/reais' }] : [])
        volumeMounts: montaDados
      }]
      volumes: volumeDados
      scale: { minReplicas: 1, maxReplicas: 1 }
    }
  }
  dependsOn: [pullApps]
}

resource job 'Microsoft.App/jobs@2025-07-01' = if (implantarApps) {
  name: 'sincronizar'
  location: location
  tags: tags
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${idJob.id}': {} } }
  properties: {
    environmentId: ambiente.id
    configuration: {
      triggerType: 'Schedule'
      replicaTimeout: 1800
      replicaRetryLimit: 1
      scheduleTriggerConfig: { cronExpression: cronSincronizacao, parallelism: 1, replicaCompletionCount: 1 }
      registries: [{ server: acr.properties.loginServer, identity: idJob.id }]
      secrets: [{ name: 'pg-senha', value: senhaPostgres }]
    }
    template: {
      containers: [{
        name: 'sincronizar'
        image: '${acr.properties.loginServer}/hubfinops:${tagImagem}'
        command: ['python', 'tools/agendador.py', '--uma-vez']
        resources: { cpu: json('0.5'), memory: '1Gi' }
        env: concat(envDados, envColeta, envLogicApp, [{ name: 'AZURE_CLIENT_ID', value: idJob.properties.clientId }])
        volumeMounts: montaDados
      }]
      volumes: volumeDados
    }
  }
  dependsOn: [pullJob]
}

// o hub só pode ler o job, iniciar e ver as execuções (sem o curinga jobs/*/action, que inclui listSecrets)
resource papelIniciarJob 'Microsoft.Authorization/roleDefinitions@2022-04-01' = if (implantarApps) {
  name: guid(resourceGroup().id, 'hubfinops-iniciar-job')
  properties: {
    roleName: 'Hub FinOps - iniciar job de sincronização (${resourceGroup().name})'
    description: 'Ler o job, iniciar uma execução e ver as execuções. Sem listSecrets.'
    type: 'CustomRole'
    assignableScopes: [resourceGroup().id]
    permissions: [{
      actions: [
        'Microsoft.App/jobs/read'
        'Microsoft.App/jobs/start/action'
        'Microsoft.App/jobs/executions/read'
        'Microsoft.App/jobs/execution/read'
      ]
    }]
  }
}
resource hubIniciaJob 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (implantarApps) {
  scope: job
  name: guid(job.id, idHub.id, 'iniciar-job')
  properties: { principalId: idHub.properties.principalId, principalType: 'ServicePrincipal', roleDefinitionId: papelIniciarJob.id }
}

resource hub 'Microsoft.App/containerApps@2025-07-01' = if (implantarApps) {
  name: 'hub'
  location: location
  tags: tags
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${idHub.id}': {} } }
  properties: {
    environmentId: ambiente.id
    configuration: {
      ingress: {
        external: true
        targetPort: 8090
        transport: 'http'
        allowInsecure: false
        ipSecurityRestrictions: [for (ip, i) in ipsPermitidos: { name: 'permitido-${i}', action: 'Allow', ipAddressRange: ip }]
      }
      registries: [{ server: acr.properties.loginServer, identity: idHub.id }]
      secrets: concat([
        { name: 'pg-senha', value: senhaPostgres }
        { name: 'agentes-token', value: tokenAgentes }
      ], empty(entraClientId) ? [] : [{ name: 'microsoft-provider-authentication-secret', value: entraClientSecret }])
    }
    template: {
      containers: [{
        name: 'hub'
        image: '${acr.properties.loginServer}/hubfinops:${tagImagem}'
        resources: { cpu: json('0.5'), memory: '1Gi' }
        env: concat(envDados, envColeta, [
          { name: 'HUB_HOST', value: '0.0.0.0' }
          { name: 'HUB_HOSTS_PERMITIDOS', value: hubFqdn }
          { name: 'GRAFANA_URL', value: 'http://grafana/grafana' }
          { name: 'GRAFANA_PROXY', value: '1' }
          { name: 'GRAFANA_URL_NAVEGADOR', value: '/grafana' }
          { name: 'AGENTES_URL', value: 'http://agentes' }
          { name: 'AGENTES_TOKEN', secretRef: 'agentes-token' }
          { name: 'HUB_JOB_SINCRONIZAR', value: job.id }
          { name: 'AZURE_CLIENT_ID', value: idHub.properties.clientId }
        ])
        volumeMounts: montaDados
        probes: [{ type: 'Liveness', httpGet: { path: '/api/estado', port: 8090, httpHeaders: [{ name: 'Host', value: 'localhost' }] }, periodSeconds: 30 }]
      }]
      volumes: volumeDados
      scale: { minReplicas: 1, maxReplicas: 1 }
    }
  }
  dependsOn: [pullHub, postgres, grafana, agentes]
}

resource login 'Microsoft.App/containerApps/authConfigs@2025-07-01' = if (implantarApps && !empty(entraClientId)) {
  parent: hub
  name: 'current'
  properties: {
    platform: { enabled: true }
    globalValidation: { unauthenticatedClientAction: 'RedirectToLoginPage', redirectToProvider: 'azureactivedirectory' }
    identityProviders: {
      azureActiveDirectory: {
        enabled: true
        registration: {
          clientId: entraClientId
          clientSecretSettingName: 'microsoft-provider-authentication-secret'
          openIdIssuer: '${environment().authentication.loginEndpoint}${tenant().tenantId}/v2.0'
        }
        validation: { allowedAudiences: ['api://${entraClientId}'] }
      }
    }
  }
}

output acrLoginServer string = acr.properties.loginServer
output acrNome string = acr.name
output storageNome string = storage.name
output hubUrl string = 'https://${hubFqdn}'
output identidadeJobPrincipalId string = idJob.properties.principalId
output identidadeJobClientId string = idJob.properties.clientId
output jobNome string = implantarApps ? 'sincronizar' : ''
