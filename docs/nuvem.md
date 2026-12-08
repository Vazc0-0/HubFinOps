# Hub FinOps no Azure Container Apps

Como o projeto roda na nuvem, com os mesmos arquivos do PC. Tudo aqui foi testado com dados fictícios e com Azure **falso**
(servidores locais com os formatos da documentação oficial). Os comandos que criam recursos de verdade ficam em
[`azure/nuvem/implantar.py`](../azure/nuvem/implantar.py) e em [`azure/nuvem/main.bicep`](../azure/nuvem/main.bicep).

## O que sobe

```mermaid
flowchart LR
  U["Usuário da empresa"] -- "HTTPS + login Microsoft Entra ID" --> H
  subgraph CAE["Ambiente do Container Apps"]
    H["hub (público)<br/>painel FinOps, operação, conversa"]
    G["grafana (interno)<br/>servido pelo hub em /grafana"]
    A["agentes (interno)<br/>docker agent serve api + token"]
    P[("postgres (interno, TCP 5432)")]
    J["job sincronizar (cron 6 h)<br/>agendador --uma-vez"]
    F[("/dados (Azure Files)<br/>histórico, logs, dados reais")]
  end
  M["GPT-5.4 mini<br/>Microsoft Foundry"]
  AZ["Azure (só leitura)<br/>exportação FOCUS, Resource Graph,<br/>Azure Monitor, Logic App"]
  H -- "repassa /grafana" --> G --> P
  H -- "conversa (token)" --> A --> M
  H -- "inicia (função sem listSecrets)" --> J
  J -- "identidade gerenciada" --> AZ
  J -- "carrega" --> P
  J & H & A --- F
```

| Peça | Imagem | Entrada | Para quê |
|---|---|---|---|
| `hub` | `hubfinops` ([docker/Dockerfile](../docker/Dockerfile)) | **pública**, com login do Entra ID (e IPs permitidos, se quiser) | painel FinOps, operação, conversa com os agentes; repassa o Grafana |
| `grafana` | `hubfinops-grafana` | interna | painéis e alertas (só aparecem dentro do hub) |
| `agentes` | `hubfinops-agentes` ([docker/Dockerfile.agentes](../docker/Dockerfile.agentes)) | interna, com token | as equipes FinOps e de documentação como API |
| `postgres` | `hubfinops-postgres` | interna, TCP | dados dos painéis (recriados pelo job) |
| job `sincronizar` | `hubfinops` | sem entrada | coleta + Logic App + carga no Grafana, a cada 6 h e pelo botão do hub |

## Antes de começar

- **Azure CLI** no PC da empresa (`winget install --exact --id Microsoft.AzureCLI`) e `az login`. **Docker não é necessário**:
  as imagens são construídas no próprio registro (`az acr build`).
- No grupo de recursos: **Owner** (ou Contributor + User Access Administrator). O template cria atribuições de função e uma
  função personalizada (a do hub sobre o job).
- Para o login: permissão para **registrar aplicativos** no Microsoft Entra ID (padrão para usuários na maioria das
  organizações; se não tiver, peça a quem administra o Entra ID ou use `--sem-login --ips <seu IP>/32` só para testar).
- Para o modelo: as variáveis `AZURE_OPENAI_*` no `.env` ([docs/foundry.md](foundry.md)). Sem elas, a conversa fica sem modelo.

## Implantar

```bash
az login
az account set --subscription "<assinatura de teste>"
python azure/nuvem/implantar.py --grupo rg-hubfinops --local brazilsouth --simular   # mostra tudo o que vai fazer
python azure/nuvem/implantar.py --grupo rg-hubfinops --local brazilsouth
```

No fim aparece o endereço `https://hub.<ambiente>.brazilsouth.azurecontainerapps.io`. Na primeira vez o Entra ID pede o
consentimento do aplicativo (só ler o perfil para o login).

Para **atualizar** depois de mudar o código: `python azure/nuvem/implantar.py --grupo rg-hubfinops --tag v2` (imagens novas
com outra tag, apps atualizados, senhas novas). Para só mudar configuração, sem reconstruir: `--sem-imagens --tag v1`.

## Dados reais (sem mudar código)

Sem configuração, os painéis usam os dados de demonstração. Para os dados da empresa:

1. **Exportação FOCUS** (uma vez, por quem administra o Cost Management): portal → Cost Management → Exports → *Cost and usage
   details (FOCUS)*, diária, **formato CSV** (sem compressão ou Gzip), para um container de uma conta de armazenamento.
   [Doc oficial](https://learn.microsoft.com/azure/cost-management-billing/costs/tutorial-improved-exports).
2. No `.env`: `COLETA_CONTA`, `COLETA_CONTAINER` e `COLETA_PREFIXO` (o *StorageDirectory/ExportName* da exportação).
3. Copie [`azure/nuvem/tenants.exemplo.json`](../azure/nuvem/tenants.exemplo.json) para fora do repositório, preencha os
   ambientes, o orçamento e as assinaturas de cada um.
4. Implante com as permissões de leitura e o arquivo:

```bash
python azure/nuvem/implantar.py --grupo rg-hubfinops \
  --assinaturas <id-prod>,<id-dev>,<id-hml> \
  --exportacao /subscriptions/<id>/resourceGroups/<rg>/providers/Microsoft.Storage/storageAccounts/<conta> \
  --tenants C:\caminho\tenants.json
```

A identidade do job recebe **Reader** nas assinaturas e **Storage Blob Data Reader** na conta da exportação: só leitura.
Se você não puder dar essas funções, rode sem `--assinaturas/--exportacao` e peça a quem administra os comandos que o
`--simular` mostra.

O que a coleta faz ([`tools/coletar_azure.py`](../tools/coletar_azure.py)): por mês, lê o `manifest.json` mais recente da
exportação e junta as partes; consulta o Resource Graph (recursos das assinaturas do `tenants.json`) e o Azure Monitor (CPU
das VMs, P95 das médias horárias de 14 dias); grava em `/dados/reais` no mesmo formato dos dados de demonstração. As regras
do FinOps não mudam: o teste [`tests/testar_coleta_azure.py`](../tests/testar_coleta_azure.py) prova que, com os dados
coletados de um Azure falso montado a partir da demonstração, o resultado é **exatamente** o mesmo.

No PC também dá: `PILOTO_TENANTS_DIR=C:\dados\reais python tools/coletar_azure.py tudo` (usa o seu `az login`).

## Segurança

| Camada | Como está |
|---|---|
| Quem abre o hub | Login do **Microsoft Entra ID** (Easy Auth do Container Apps, só contas da organização) e, se quiser, lista de IPs |
| O que é público | Só o hub. Grafana, agentes e Postgres têm entrada **interna**; o Grafana aparece pelo hub, que não repassa cookies nem o login |
| Senhas | Geradas a cada implantação (`secrets.token_hex(24)`), passadas por arquivo temporário e guardadas só como **segredos dos apps**; nada no Git, no template ou em `config/` |
| Acesso ao Azure | **Identidades gerenciadas**, sem chave. O job só **lê** (Reader, Storage Blob Data Reader). O hub só pode ler, iniciar e ver as execuções do job (função personalizada **sem** `listSecrets`, como recomenda a doc de jobs) e inicia o job **sem trocar a configuração** |
| Imagens | Registro sem usuário admin (pull pela identidade); hub, job e agentes rodam com usuário sem privilégios (10001); o `docker-agent` é baixado numa versão fixa e conferido pelo SHA-256; `.dockerignore` deixa `.env`, `config/` e o Git de fora |
| Agentes | API com **token** (obrigatório fora do localhost); só as ferramentas de leitura e relatório rodam sem pedir; o hub **recusa** qualquer outra (ex.: `sincronizar_azure`) |
| Ferramentas do hub | Continua valendo: Host permitido (contra DNS rebinding), cabeçalho da própria página para executar, sem `config/` nem arquivos ocultos |
| CI | Actions fixadas por SHA, imagens construídas e conferidas (usuário, `.env`), template Bicep validado ([`tests/validar_nuvem.py`](../tests/validar_nuvem.py)), gitleaks |

**Cuidado conhecido:** quem pode iniciar um job pode, pela API, iniciar com outra configuração e usar os segredos do job
(doc oficial). Por isso só o hub tem essa permissão, e o job só guarda a senha do Postgres.

## Custos (estimativa)

Plano de consumo do Container Apps: hub, grafana, agentes e postgres ligados o tempo todo com 0,5 vCPU e 1 GiB cada, mais o
job alguns minutos a cada 6 h. Some o registro (Basic), o Log Analytics (30 dias) e o Azure Files (5 GiB). Confira na
[calculadora de preços](https://azure.microsoft.com/pricing/calculator/) para a região escolhida; o modelo no Foundry é
cobrado à parte, por token.

## Limites desta versão

- O Postgres é um container com dados recriados a cada sincronização. Histórico longo no Grafana: trocar por um
  Azure Database for PostgreSQL (o resto não muda).
- Chamados continuam desligados; o próximo passo é o Jira (o contact point está guardado em `grafana/chamados/`).
- Parquet na exportação FOCUS não é lido: escolha CSV.

## Referências oficiais

[Container Apps](https://learn.microsoft.com/azure/container-apps/overview) ·
[Jobs (início sob demanda e permissões)](https://learn.microsoft.com/azure/container-apps/jobs) ·
[Identidade gerenciada (endpoint de token)](https://learn.microsoft.com/azure/container-apps/managed-identity) ·
[Pull de imagem com identidade](https://learn.microsoft.com/azure/container-apps/managed-identity-image-pull) ·
[Autenticação com Entra ID](https://learn.microsoft.com/azure/container-apps/authentication-entra) ·
[Entrada (ingress) e TCP](https://learn.microsoft.com/azure/container-apps/ingress-overview) ·
[Montagem do Azure Files](https://learn.microsoft.com/azure/container-apps/storage-mounts) ·
[Segredos](https://learn.microsoft.com/azure/container-apps/manage-secrets) ·
[az acr build](https://learn.microsoft.com/cli/azure/acr#az-acr-build) ·
[Exportações do Cost Management](https://learn.microsoft.com/azure/cost-management-billing/costs/tutorial-improved-exports) ·
[List Blobs](https://learn.microsoft.com/rest/api/storageservices/list-blobs) ·
[Resource Graph (paginação)](https://learn.microsoft.com/azure/governance/resource-graph/concepts/work-with-data) ·
[Métricas do Azure Monitor](https://learn.microsoft.com/rest/api/monitor/metrics/list) ·
[Docker Agent: API server](https://docs.docker.com/ai/docker-agent/features/api-server/) ·
[Grafana: serve_from_sub_path](https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/#serve_from_sub_path)
