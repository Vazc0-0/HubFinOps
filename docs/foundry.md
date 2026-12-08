# Modelo dos agentes: duas opções

Os agentes funcionam com dois modelos de IA, sem mudar o código:

| Opção | Onde | Modelo | Quando é usado |
|---|---|---|---|
| **Empresa** | Microsoft Foundry (Azure) | GPT-5.4 mini | Quando o `.env` tem as três variáveis `AZURE_OPENAI_*` |
| **Casa** | Docker Model Runner, no próprio PC | qwen3 | Quando essas variáveis não existem (nada sai da máquina) |

A escolha é automática. Nos dois YAMLs (`agents/finops.yaml` e `agents/documentacao.yaml`) os agentes usam o modelo
`principal`, que pega o primeiro disponível:

```yaml
models:
  local:      # opção 1: qwen3 no Docker Model Runner (casa)
    provider: dmr
    model: ai/qwen3
  foundry:    # opção 2: GPT-5.4 mini no Foundry (empresa)
    provider: openai
    model: ${env.AZURE_OPENAI_DEPLOYMENT}
    base_url: ${env.AZURE_OPENAI_BASE_URL}
    token_key: AZURE_OPENAI_API_KEY
    max_tokens: 4096
    thinking_budget: low
  principal:
    first_available: [foundry, local]
```

As ferramentas, as instruções dos agentes e a regra "o código calcula, a IA explica" são as mesmas nas duas opções.

Conferido com o Docker Agent v1.170 contra um servidor de teste que imita o Foundry:

- **Com as variáveis:** ele chama `POST <base_url>responses` (Responses API do Foundry), com `Authorization: Bearer <chave>`,
  o **nome do deployment** no campo `model` e o raciocínio em `low`.
- **Sem elas:** ele vai para o qwen3 local.
- **Faltando a URL ou o deployment:** o Foundry é pulado, então a chave nunca vai para outro endereço.

## Empresa: GPT-5.4 mini no Foundry

### 1. Criar o deployment (portal do Foundry)

1. Entre em [ai.azure.com](https://ai.azure.com) com a conta da empresa e escolha a assinatura do ambiente de teste.
2. Crie (ou use) um recurso do Foundry. A região define os modelos e os tipos de deployment disponíveis: confira o
   `gpt-5.4-mini` (versão `2026-03-17`) na
   [tabela de regiões](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability).
3. **Deployments → Deploy model → Deploy base model → gpt-5.4-mini → Confirm.**
4. Na tela do deployment:
   - **Deployment name:** um nome curto, por exemplo `gpt-54-mini`. É **esse nome** que vai no `.env`.
   - **Deployment type:** define onde o prompt é processado. *Global* pode processar em qualquer região; *Data Zone*
     processa dentro da zona (EUA ou UE). Combine com a segurança da informação.
   - **Tokens per minute:** comece pequeno; dá para mudar depois em **Quota**.
5. Anote o **endpoint** e a **chave** do recurso (*Keys and Endpoint*).

### 2. Testar o deployment (PowerShell, sem instalar nada)

```powershell
$base  = "https://<nome-do-recurso>.openai.azure.com/openai/v1/"
$chave = "<chave>"
$corpo = @{ model = "gpt-54-mini"; input = "Responda só: ok" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri ($base + "responses") -ContentType "application/json" `
  -Headers @{ Authorization = "Bearer $chave" } -Body $corpo | Select-Object -ExpandProperty output
```

| Erro | Causa |
|---|---|
| `404` / `DeploymentNotFound` | O `model` tem que ser o nome do **deployment** |
| `401` | Chave errada, ou URL de outro recurso |
| `429` | Pouco TPM no deployment: aumente em **Quota** |

### 3. Preencher o `.env`

```ini
AZURE_OPENAI_BASE_URL=https://<nome-do-recurso>.openai.azure.com/openai/v1/
AZURE_OPENAI_DEPLOYMENT=gpt-54-mini
AZURE_OPENAI_API_KEY=<chave>
```

O `.env` está no `.gitignore`. Antes de cada commit, confira com `git status` que ele não aparece. O gitleaks do CI
também barra uma chave que escape.

### 4. Testar e rodar

```powershell
# teste curto: o modelo responde, chama uma ferramenta e usa o número dela (deve trazer R$ 4.762,83)
docker agent run --env-from-file .env --exec agents/teste_foundry.yaml "Qual foi o custo total do último mês?"

# os agentes do projeto
docker agent run --env-from-file .env agents/finops.yaml
docker agent run --env-from-file .env --exec agents/documentacao.yaml "Quais Logic Apps estão críticas?"
```

No PC da empresa sem Docker Desktop, o Docker Agent também existe como programa avulso: `winget install Docker.Agent`
(o comando passa a ser `docker-agent` em vez de `docker agent`). As ferramentas são scripts Python, então o Python
precisa estar instalado.

## Casa: qwen3 local

Deixe as variáveis `AZURE_OPENAI_*` vazias (ou não use `--env-from-file`) e rode como antes:

```powershell
docker model pull ai/qwen3
docker agent run agents/finops.yaml
```

## Avaliação nas duas opções

O `evals/avaliar.py` lê o `.env` sozinho e usa o mesmo modelo dos YAMLs:

```powershell
python evals/avaliar.py                    # Foundry se o .env estiver preenchido; senão qwen3
python evals/avaliar.py --modelo foundry   # força o Foundry (erro claro se faltar variável)
python evals/avaliar.py --modelo local     # força o qwen3, mesmo com as variáveis do Foundry
```

As rodadas aparecem em `evals/resultados/RESUMO.md` como `foundry/<deployment>` ou `dmr/ai/qwen3`, lado a lado.
Critério para usar o GPT na empresa: não piorar o qwen3 (**22/23 e 0 invenções**).

## Depois, no Azure Container Apps

Pronto em [`docs/nuvem.md`](nuvem.md): o `azure/nuvem/implantar.py` lê as três variáveis `AZURE_OPENAI_*` do `.env` e as
passa ao app `agentes` (a API do Docker Agent que o hub usa na tela **Conversar**).

- A chave vai como **secret** do Container App, exposta como `AZURE_OPENAI_API_KEY`. Nunca na imagem nem no Git.
- No PC, a mesma conversa pelo hub: `docker compose --profile agentes up -d --build` (o container recebe só as três
  variáveis do modelo, não as senhas do `.env`).
- **Sem chave (Entra ID):** o Foundry aceita token do Entra com a função **Cognitive Services User**. A documentação do
  Docker Agent, porém, só descreve `token_key` (um valor fixo lido do ambiente), e o token do Entra expira. Até isso ser
  resolvido, o caminho documentado é a chave como secret.

## Fontes oficiais

- [Endpoints do Foundry (v1, Responses API, chave como Bearer)](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/endpoints)
- [API v1 do Azure OpenAI no Foundry](https://learn.microsoft.com/azure/foundry/openai/api-version-lifecycle)
- [Regiões do gpt-5.4-mini](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability)
- [Cota (TPM) e deployment pelo portal](https://learn.microsoft.com/azure/foundry/openai/how-to/quota)
- [Autenticação sem chave (Entra ID)](https://learn.microsoft.com/azure/foundry/foundry-models/how-to/configure-entra-id)
- [Dados, privacidade e segurança no Foundry](https://learn.microsoft.com/azure/foundry/responsible-ai/openai/data-privacy)
- [Docker Agent: modelos (`base_url`, `token_key`, `first_available`, `${env.VAR}`)](https://docs.docker.com/ai/docker-agent/configuration/models/)
- [Docker Agent: CLI e instalação (`--env-from-file`, winget)](https://docs.docker.com/ai/docker-agent/)
