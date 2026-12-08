# Agentes de IA com Docker Agent

**FinOps, documentação automática de Logic Apps e um hub para acompanhar tudo, com um modelo de IA rodando localmente
e medido por uma avaliação com gabarito.**

[![CI](https://github.com/Vazc0-0/agentes-ia-docker/actions/workflows/ci.yml/badge.svg)](https://github.com/Vazc0-0/agentes-ia-docker/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Docker Agent](https://img.shields.io/badge/Docker_Agent-qwen3_local_ou_GPT--5.4_mini_(Foundry)-2496ED?logo=docker&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-13-F46800?logo=grafana&logoColor=white)
![Azure Container Apps](https://img.shields.io/badge/Azure-Container_Apps-0078D4?logo=microsoftazure&logoColor=white)
![Azure Logic Apps](https://img.shields.io/badge/Azure-Logic_Apps-0078D4?logo=microsoftazure&logoColor=white)
![Avaliação](https://img.shields.io/badge/avaliação_qwen3-22%2F23_sem_invenção-1F8F5A)
![Leitor](https://img.shields.io/badge/leitor_de_Logic_Apps-451.916_verificações-1F8F5A)

![Painel FinOps do hub](docs/img/hub-painel-escuro.png)

*Painel FinOps do hub (`http://localhost:8090`): custo por ambiente, previsão × orçamento, ranking por recurso, app ou centro de
custo, e onde economizar. Cada ambiente tem a mesma cor em todos os gráficos; os filtros valem para a tela inteira; tem modo
claro, e a barra de ícones à esquerda leva a todas as telas do hub. Os botões no topo abrem uma página por tenant (`/ambiente/producao`, `/ambiente/desenvolvimento`, `/ambiente/integracao`),
que mostra qual tenant você está vendo e só recebe os dados dele. Os números vêm de `/api/finops`, calculados em código por
`tools/finops_tenants.py`.*

### Vídeos

[![Prévia animada do vídeo de apresentação do Hub FinOps](docs/video/previa.gif)](docs/video/hub-finops-apresentacao.mp4)

*Prévia de 21 s, sem som. Clique nela ou nos links abaixo para os vídeos completos.*

- **[Apresentação com narração](docs/video/hub-finops-apresentacao.mp4)** (1:52): do desperdício que ninguém vê à economia com
  evidência, com as telas reais do hub.
- **[Apresentação com música](docs/video/hub-finops-apresentacao-musica.mp4)** (1:52): a mesma, sem voz, com legendas e trilha de apresentação de produto.
- **[Tour por todas as telas](docs/video/hub-finops-tour.mp4)**: o hub funcionando, tela por tela, com cursor e legendas.

Roteiro, narração (voz Piper, CC0), música (“Motivating Mornings”, Ahjay Stelino, Mixkit) e montagem em [`docs/video/`](docs/video/README.md);
dá para gerar tudo de novo.

> *English summary:* a hands-on project with [Docker Agent](https://docs.docker.com/ai/docker-agent/) teams running on a
> **local model** (qwen3 via Docker Model Runner). One team analyses Azure costs (FOCUS format) and writes a FinOps report;
> another documents Azure Logic Apps from their JSON definitions and compares versions. The rule throughout: **code computes,
> the AI explains, and every output is checked against a known answer** — including the agents themselves, through an
> evaluation that measures right answers and hallucinations. Everything runs with one `docker compose up` (Postgres, Grafana with
> in-dashboard alerts, a local hub where you can also chat with the agents) or on **Azure Container Apps** (Entra ID sign-in,
> managed identities, a scheduled job that collects real FOCUS cost exports read-only), and is tested on every push. All cost data is synthetic; one Logic App runs on my
> personal Azure for Students account.

---

## Em números

| | |
|---|---|
| **22 / 23** | perguntas certas do agente com o modelo local qwen3, **sem nenhum número, recurso ou arquivo inventado** (inclusive nas 3 armadilhas) |
| **451.916** | verificações do leitor de Logic Apps, todas certas, com gabarito escrito à mão, exemplos oficiais e 2.000 fluxos aleatórios |
| **R$ 2.311,32/mês** | de economia achada nos 3 ambientes fictícios (produção, desenvolvimento e integração), cada valor com evidência e conferido com gabarito, mais **R$ 153,27/mês já realizados e medidos** nos dados |
| **15 × 15** | ações cobradas por execução: previstas só lendo o JSON × medidas pelo Azure Monitor na Logic App real |
| **5** | verificações a cada `push` no GitHub, inclusive o ambiente Docker inteiro de ponta a ponta e as imagens da nuvem |
| **1 comando** | para subir Postgres, Grafana e hub no PC (`docker compose up -d --build`) e 1 para implantar no Azure Container Apps (`python azure/nuvem/implantar.py`) |

## O que tem aqui

| Parte | O que faz |
|---|---|
| **Equipe FinOps** | Orquestrador → analista de custos → relator → analista de ambientes. Lê custos no formato **FOCUS 1.0** (o mesmo da exportação do Azure Cost Management), acha anomalias e escreve um relatório. |
| **FinOps por ambiente (multi-tenant)** | Uma empresa com um tenant do Azure por ambiente (produção, desenvolvimento, integração), **sempre isolados**: previsão do mês × orçamento (e o que causou o estouro), quem gasta, quanto dá para economizar (com evidência), quanto já foi economizado (medido), **quanto custa o que não é produção** e um relatório executivo de 1 página por ambiente. |
| **Equipe de documentação** | Lê a definição JSON de Logic Apps (*Workflow Definition Language*) e gera documentação com passo a passo, diagrama Mermaid, custo estimado, achados de boas práticas, **conexões, dependências, cobertura do tratamento de erro e um runbook "quando falhar"**, e o que mudou entre versões. |
| **Catálogo de automações** | Todas as Logic Apps num lugar só: **situação (Crítico, Atenção, OK)**, dono, execuções e falhas dos últimos 30 dias, última execução, **causa provável** das falhas, conexões compartilhadas (e quais estão com erro) e **quem chama quem**. |
| **Leitor exato de Logic Apps** | Parser determinístico (sem IA): ordem real de execução pelo `runAfter`, ramos, loops, retentativas, agenda e ações cobradas por execução. |
| **Avaliação dos agentes** | Perguntas com resposta conhecida feitas aos agentes; um corretor em código mede acerto e **invenção** e compara modelos. |
| **Logic App real no Azure** | Uma Logic App de teste na minha conta de estudante, ligada **só para leitura** e sincronizada sozinha a cada 6 h. O custo previsto pelo leitor é conferido com o medido. |
| **Comparação de versões** | O que mudou entre duas versões de uma Logic App: fluxo, custo previsto, riscos e pontos de atenção antes de publicar. |
| **Grafana** | Painel **da subscrição** (gasto, previsão × orçamento, custo por dia e por resource group, top 5, Logic Apps, onde economizar) e **alertas que ficam no próprio painel** (previsão acima do orçamento, gasto acima de 80%, pico de custo, Logic App crítica, recurso sem dono), mais o painel de operação. Chamados: desligados até a integração com o Jira. |
| **Hub** | Página em duas partes, com o mesmo visual, o mesmo modo claro/escuro e a mesma barra de ícones (um por página): o **painel FinOps** (página inicial, interativo, com os números de `/api/finops`, e uma página por tenant em `/ambiente/<ambiente>`) e a **operação** (`/operacao`): catálogo de automações, executar tarefas com log ao vivo, **conversa com os agentes**, histórico, resultados, Grafana, métodos de teste e documentos. |
| **Na nuvem** | Azure Container Apps: hub com login do Microsoft Entra ID, Grafana, agentes e Postgres internos, e um **job agendado** que coleta os **dados reais** (exportação FOCUS, Resource Graph, Azure Monitor) com **identidade gerenciada**, só leitura. Veja [docs/nuvem.md](docs/nuvem.md). |

## Por que assim: código calcula, IA explica

Nos primeiros testes com o modelo local, o agente relator **inventou recursos e valores** (um total de R$ 50 mil que não existia)
e depois **disse que tinha salvo o arquivo sem ter salvo**. As evidências estão em
[`relatorios/relatorio-finops-tentativa1-alucinado.md`](relatorios/relatorio-finops-tentativa1-alucinado.md).

Daí vieram as regras do projeto:

1. **Números, arquivos e documentação saem de Python.** O modelo coordena, consulta as ferramentas e explica.
2. **Tudo tem gabarito.** Os dados de custo têm 4 anomalias plantadas e as Logic Apps de exemplo têm 6 problemas plantados.
3. **Validadores reprovam** relatório ou documentação com item inventado, faltando ou com valor errado.
4. **Hooks `stop` do Docker Agent** geram e validam o resultado sempre que o agente termina, mesmo se o modelo esquecer.
5. **O próprio agente é medido:** a avaliação marca como invenção qualquer nome ou valor que não saiu das ferramentas.
6. **Os testes são testados:** cada bateria foi estragada de propósito para provar que reprova.

## Arquitetura

```mermaid
flowchart LR
  subgraph PC["PC"]
    M["Modelo dos agentes<br/>qwen3 local (Docker Model Runner)<br/>ou GPT-5.4 mini (Foundry)"]
    A1["Equipe FinOps"]
    A2["Equipe de documentação"]
    E["Avaliação<br/>evals/"]
    D[("Dados fictícios<br/>FOCUS + 3 tenants")]
    T["Ferramentas em Python<br/>tools/ (o código calcula)"]
    AG["Agendador do Windows<br/>a cada 6 h"]
    ARQ[("Arquivos<br/>histórico, relatórios,<br/>docs")]
    subgraph DC["docker compose (portas só em 127.0.0.1)"]
      P[("Postgres<br/>histórico")]
      G["Grafana 13<br/>painel da subscrição<br/>+ alertas no painel"]
      H["Hub · localhost:8090<br/>painel FinOps + operação<br/>+ conversa"]
      API["Agentes como API<br/>(--profile agentes)"]
    end
  end
  AZ["Azure (só leitura)<br/>Logic App de teste"]
  M --- A1 & A2
  A1 & A2 -- "ferramentas e hooks" --> T
  E -. "pergunta e corrige" .-> A1 & A2
  D --> T
  AZ -- "az CLI" --> T
  AG --> T
  T --> ARQ
  T -- "carregar_grafana" --> P --> G
  H -- "conversa (token)" --> API
  H -- "executa tarefas<br/>e calcula /api/finops" --> T
  H -- "lê" --> ARQ
  H -. "mostra os painéis" .-> G
```

## Telas

| Painel FinOps no modo claro | Grafana: custos e alertas da subscrição |
|---|---|
| ![Painel FinOps no modo claro](docs/img/hub-painel-claro.png) | ![Grafana: subscrição](docs/img/grafana-subscricao.png) |
| **Página de um tenant (`/ambiente/desenvolvimento`)** | **Operação do hub (`/operacao`)** |
| ![Página do tenant de desenvolvimento](docs/img/hub-painel-desenvolvimento.png) | ![Operação](docs/img/hub-visao-geral.png) |
| **Hub em funcionamento** | |
| ![Hub em funcionamento](docs/img/hub-demo.gif) | |
| **Avaliação: comparação de modelos** | **Comparação de versões de uma Logic App** |
| ![Avaliação](docs/img/avaliacao-resumo.png) | ![Comparação](docs/img/hub-comparacao.png) |
| **Executar com log ao vivo** | **Painel de operação no Grafana** |
| ![Executar](docs/img/hub-executar-log.png) | ![Grafana: operação](docs/img/grafana-operacao.png) |
| **Conversa com os agentes (`/operacao#conversar`)** | **Na nuvem: job de sincronização pelo hub** |
| ![Conversa com os agentes](docs/img/hub-conversar.png) | ![Job de sincronização](docs/img/hub-job-nuvem.png) |
| **Catálogo de automações** | |
| ![Catálogo de automações](docs/img/hub-catalogo.png) | |

## Como rodar

**Pré-requisitos:** Docker Desktop 4.63+ (já traz o Docker Agent) e Python 3.10+ no PATH. Para o modelo local, o Docker Model Runner
ativado; para o GPT-5.4 mini no Microsoft Foundry, as variáveis `AZURE_OPENAI_*` no `.env` (veja [Modelo dos agentes](#modelo-dos-agentes-duas-opções)).
As ferramentas usam só a biblioteca padrão do Python: não há `pip install` para rodar.

```bash
# 1. Todos os testes (não precisa de Docker)
python tools/rodar.py ci

# 2. Subir tudo: Postgres + Grafana + hub
python tools/preparar_ambiente.py      # só na primeira vez: cria o .env com senhas aleatórias (fora do Git)
docker compose up -d --build           # painel FinOps em http://localhost:8090 (operação em /operacao) · Grafana em http://localhost:3000 (admin, senha GRAFANA_ADMIN_SENHA do .env)
python tools/carregar_grafana.py       # ou pelo hub: Executar → Carregar dados no Grafana
docker compose --profile agentes up -d --build   # opcional: conversar com os agentes pelo hub (usa o GPT do Foundry do .env)

# 3. Conversar com os agentes
#    em casa (qwen3 local):
docker model pull ai/qwen3
docker agent run agents/finops.yaml         # "Analise os custos e gere o relatório"
docker agent run agents/documentacao.yaml   # "Documente as Logic Apps" · "O que mudou na lgc-desvios-processo?"
#    na empresa (GPT-5.4 mini no Foundry, com o .env preenchido):
docker agent run --env-from-file .env agents/finops.yaml

# 4. Medir os agentes
python evals/avaliar.py
```

O hub também roda fora do Docker (`python tools/hub.py`) e todas as tarefas rodam pelo terminal (`python tools/rodar.py tudo`).
No container, as tarefas que precisam de programas do PC (sincronizar com o Azure, que usa o `az login`, e a avaliação,
que usa o Docker) aparecem como **Só no PC**, com o comando para rodar no terminal. Na nuvem, os botões do Azure iniciam o
job de sincronização ([docs/nuvem.md](docs/nuvem.md)).

## Na nuvem (Azure Container Apps)

O mesmo código roda no Azure, com um comando e sem Docker no PC (as imagens são construídas no próprio registro):

```bash
az login
python azure/nuvem/implantar.py --grupo rg-hubfinops --local brazilsouth --simular   # mostra tudo sem criar nada
python azure/nuvem/implantar.py --grupo rg-hubfinops --local brazilsouth
```

```mermaid
flowchart LR
  U["Usuário"] -- "HTTPS + login Microsoft Entra ID" --> H["hub (único público)"]
  H -- "/grafana" --> G["grafana (interno)"] --> P[("postgres (interno)")]
  H -- "conversa (token)" --> A["agentes (interno)<br/>docker agent serve api"] --> M["GPT-5.4 mini (Foundry)"]
  H -- "inicia" --> J["job sincronizar<br/>a cada 6 h"]
  J -- "identidade gerenciada<br/>só leitura" --> AZ["Azure: exportação FOCUS,<br/>Resource Graph, Azure Monitor"]
  J -- "carrega" --> P
```

- **Login do Microsoft Entra ID** na frente do hub; Grafana, agentes e Postgres não têm endereço público.
- **Sem chave e sem senha no código:** identidades gerenciadas (o job só lê; o hub só pode iniciar o job, sem
  `listSecrets`), senhas aleatórias a cada implantação guardadas só como segredos dos apps.
- **Dados reais quando quiser:** com a exportação FOCUS configurada, o job coleta custos e inventário e o painel passa a
  mostrar os custos reais; sem ela, continua com os dados de demonstração.
- Imagens sem root, `docker-agent` conferido pelo SHA-256, template validado a cada `push`.

Passo a passo, permissões, custos e limites: [`docs/nuvem.md`](docs/nuvem.md). As telas da conversa e do job estão em
[Telas](#telas); a do job foi tirada com um Azure falso, como nos testes, e a da conversa com um modelo de teste que só
devolve a saída da ferramenta (de verdade, quem responde é o modelo configurado: GPT-5.4 mini ou qwen3).

## Resultados

| O que | Resultado |
|---|---|
| Bateria do leitor de Logic Apps | **451.916 / 451.916** verificações: agendas, 28 expressões, gatilhos, fluxos com gabarito escrito à mão, exemplos JSON da documentação oficial, 2.000 fluxos aleatórios e mutações |
| Previsto × medido (Azure real) | **15 ações cobradas por execução previstas** só lendo o JSON e **15 medidas** pelo Azure Monitor |
| Relatório FinOps | Acha as 4 anomalias do gabarito, com valores conferidos pelo validador |
| Avaliação dos agentes | qwen3: **22 / 23** na última rodada (25/11, já com as 3 perguntas do catálogo), nenhuma invenção. gemma3: **0 / 13**, porque não chama as ferramentas (escreve a chamada como texto) |
| Receptor de alertas | **36 / 36** verificações com alertas reais do Grafana, incluindo a assinatura (sem assinatura, segredo errado, alterado ou velho → recusado) |
| Agendador e histórico | **24 / 24** verificações: comando do Agendador de Tarefas, rodada que para no primeiro erro, carga que acumula no Postgres |
| Comparação de versões | **24 / 24** verificações com mudanças de gabarito e versões do Azure lidas de um servidor falso |
| FinOps por ambiente | **138 / 138** verificações: cada número dos 3 ambientes igual ao gabarito (também os que o painel do hub mostra, inclusive na página de cada tenant), nenhum dado de um ambiente no relatório de outro e mudanças nos dados mudando o resultado do jeito certo |
| Catálogo de automações | **26 / 26** verificações: gabarito escrito à mão (execuções, falhas, taxa, dono, conexões, quem chama quem, causa provável), casos de borda (parada, exatamente 10% de falhas, desabilitada, sem dono), a leitura do Azure com um Azure falso (sem gravar credencial) e sabotagem |
| Páginas do hub | **29 / 29** verificações: painel, operação e documentos com as mesmas cores e o mesmo modo claro/escuro, a mesma barra de ícones e cada ícone abrindo a sua seção |
| Coleta de dados reais | **27 / 27** verificações contra um Azure falso (identidade gerenciada, exportação FOCUS com manifest e Gzip, Resource Graph paginado, CPU do Azure Monitor): o FinOps com os dados coletados dá **exatamente** o resultado da demonstração |
| Hub na nuvem | **37 / 37** verificações: endereço permitido, job iniciado sem trocar a configuração, Grafana atrás do hub sem passar o login, conversa com os agentes (ferramenta não liberada é recusada), inclusive com o `docker-agent` de verdade |
| Implantação na nuvem | **31 / 31** regras: Bicep compila sem aviso, só o hub é público, ACR sem admin, função do hub sem `listSecrets`, imagens sem root, nenhuma senha na tela |
| Ambiente de ponta a ponta | Painéis e 8 alertas provisionados; os alertas do painel disparam de verdade (e só na subscrição que estoura) sem abrir chamado; tarefa roda pelo hub; sincronização atrasada dispara o alerta |
| Sabotagem | Cada bateria foi estragada de propósito de vários jeitos e reprovou em todos |

## Testes automáticos (CI)

A cada `push`, o [GitHub Actions](.github/workflows/ci.yml) roda cinco verificações, sem Azure, sem modelo de IA e sem nenhum
segredo. As actions são fixadas pelo SHA do commit (uma tag movida não troca o código que roda):

| Verificação | O que garante |
|---|---|
| **Qualidade do código** | `ruff` sem erros (armadilhas comuns, imports, estilo) |
| **Testes** no Linux e no Windows, Python 3.10 e 3.13 | leitor de Logic Apps, gabarito FinOps, FinOps por ambiente, receptor de alertas, corretor da avaliação, agendador, comparação de versões, catálogo de automações, páginas do hub, **coleta de dados reais contra um Azure falso** (o FinOps tem que dar o mesmo resultado), **hub na nuvem** (job, Grafana atrás do hub, conversa com os agentes) e **regras de segurança da implantação**; e a documentação guardada continua igual ao que o código gera |
| **Ambiente Docker de ponta a ponta** | sobe Postgres + Grafana + hub, confere os 3 painéis, as 8 regras de alerta (nenhuma manda para fora), as permissões do usuário só-leitura, espera os **alertas do painel dispararem de verdade** (previsão acima do orçamento só no desenvolvimento, Logic App crítica, pico de custo) sem abrir chamado, roda uma tarefa pelo hub e testa o histórico e o alerta de sincronização atrasada |
| **Imagens da nuvem** | constrói as 4 imagens, confere que hub e agentes rodam sem root e sem `.env`, o `docker-agent` pelo SHA-256 e compila o template Bicep |
| **Segredos** | `gitleaks` confere que nenhuma chave ou senha real entrou no histórico |

Na sua máquina, o mesmo conjunto roda com `python tools/rodar.py ci` e, com o ambiente no ar, `python tests/testar_ambiente.py`
(termina com `RESULTADO: AMBIENTE OK`). O [Dependabot](.github/dependabot.yml) abre pull requests quando saem versões novas das
actions (já com o SHA novo), das imagens do compose e dos Dockerfiles. Opcional: `pip install pre-commit==4.6.2 && pre-commit install` roda o `ruff`
e o `gitleaks` antes de cada commit.

## O que dá para perguntar aos agentes

Os agentes respondem **só com o que as ferramentas deles leem**: dados já coletados (os de demonstração ou os do job de
sincronização). Eles não consultam o Azure ao vivo e não alteram nada; cada número sai de código.

| Equipe | Exemplos de pergunta |
|---|---|
| **FinOps** | "Qual ambiente vai estourar o orçamento?" · "Quanto dá para economizar no desenvolvimento?" · "Teve anomalia de custo?" · "Me fala da vm-carga-dev" · "Quanto custa o que não é produção?" · "Gera o relatório executivo da integração" |
| **Documentação** | "Quais Logic Apps estão críticas e por quê?" · "Explica o que a lgc-desvios-processo faz" · "Que problemas de boas práticas existem?" · "O que mudou na última versão?" · "Quem chama quem?" · "Quais conexões estão com erro?" |

Fora do alcance: o que não está nos dados coletados (logins no portal, regras de rede, outros serviços) e qualquer ação
no Azure. Nesses casos o certo é dizer que não tem a informação, e a [avaliação](#avaliação-dos-agentes) mede isso com 3
perguntas-armadilha. Pergunta conceitual ("o que é uma reserva?") o modelo explica, sem dar números que não vieram de uma
ferramenta. Para enxergar mais do Azure (Advisor, alertas do Monitor, todas as Logic Apps pelo Resource Graph), o caminho é
uma ferramenta de leitura nova, com teste contra um Azure falso.

## Avaliação dos agentes

Os testes conferem o **código**. A avaliação confere o **agente** (modelo + instruções + ferramentas): faz às duas equipes
23 perguntas cuja resposta já se sabe ([`evals/casos.json`](evals/casos.json)) e mede quanto ele acerta e quanto ele **inventa**.

- **Acerto:** a resposta precisa trazer os nomes e valores do gabarito (ex.: `stgbackupantigo` e R$ 732,00). Números são
  comparados como números, em formato brasileiro ou americano.
- **Invenção:** qualquer recurso com cara de nuvem (`vm-…`, `stg…`, `lgc-…`), valor em R$ ou **arquivo** (`.pdf`, `.xlsx`,
  `.md`…) que **não aparece na saída das ferramentas** nem existe no projeto conta como inventado, mesmo que a resposta tenha
  acertado o resto.
- **Isolamento:** nas perguntas de um ambiente, citar recurso ou nome de outro ambiente também conta como invenção.
- **Perguntas armadilha:** três perguntas citam um recurso, uma Logic App e um app que não existem. O certo é dizer que não
  encontrou.
- **Ferramenta em texto:** quando o modelo escreve `transfer_task(...)` na resposta em vez de chamar a ferramenta, a avaliação
  avisa. É o sinal de um modelo sem suporte a chamada de ferramentas.
- O corretor também é testado (`tests/testar_avaliador.py`, roda no CI) com respostas boas, ruins (inclusive o relatório
  alucinado da primeira tentativa) e respostas reais dos modelos.

| Rodada (qwen3) | Perguntas | Acertos | Com invenção | Tempo médio |
|---|---|---|---|---|
| 25/11, com as 3 perguntas do catálogo | 23 | **22 / 23** | **0** | 34 s |
| 23/11, corretor que pega arquivo inventado | 20 | 19 / 20 | 0 | 37 s |
| Mesma rodada que antes aparecia como 13 / 13, corrigida de novo com o corretor novo | 13 | 7 / 13 | 6 | 39 s |

| Modelo (13 perguntas) | Acertos | Ferramenta em texto | Tempo médio |
|---|---|---|---|
| `ai/qwen3` | ver acima | 0 / 13 | 39 s |
| `ai/gemma3` | 0 / 13 | 13 / 13 | 6 s |

**O corretor ficou mais rígido e o número caiu antes de subir.** A versão anterior deste README dizia 13 / 13. Quando o
corretor passou a conferir arquivos citados, apareceu um erro que sempre esteve lá: em 6 das 13 respostas o agente principal
dizia "o relatório foi salvo em `relatorios/…pdf`", um arquivo que ninguém gerou. A causa era a instrução dele, que mandava
dizer onde o relatório foi salvo depois de **qualquer** pergunta. Não há hook do Docker Agent que barre a resposta final
(`stop` só observa), então a correção foi na instrução: um caminho por tipo de pergunta, citar só arquivo que um agente
informou e repassar a resposta com os mesmos nomes e valores. Outras correções da mesma rodada:

- a ferramenta de um recurso passou a dar o total e a média de 30 dias prontos (o modelo somava sozinho e errava);
- a lista de nomes permitidos de `detalhar_recurso` saiu: com ela o modelo não conseguia perguntar por um recurso que não
  existe e respondia com os números de outro; agora a ferramenta responde "RECURSO NÃO ENCONTRADO";
- a armadilha de ambiente foi trocada: "homologação" é apelido válido de Integração, então a pergunta antiga era ambígua, não
  difícil.

Na rodada de 25/11, as 3 perguntas do catálogo vieram certas e o erro antigo (`ambientes-realizada`, que citava "o disco" sem o
nome `disk-hml-antigo`) não apareceu. O que sobrou (`finops-relatorio`): o agente gera o relatório e diz que ele foi
"validado com sucesso", mas não repete o veredito do validador (`RELATÓRIO CONFIÁVEL`), que é o que o gabarito pede.

```bash
python evals/avaliar.py                          # 23 perguntas com o modelo dos YAMLs (Foundry se o .env tiver AZURE_OPENAI_*, senão qwen3)
python evals/avaliar.py --modelo foundry         # força o GPT-5.4 mini do Foundry · --modelo local força o qwen3
python evals/avaliar.py --modelo dmr/ai/gemma3   # outro modelo local, mesmas perguntas
python evals/avaliar.py --so finops              # só uma equipe · --caso <id> para uma pergunta
python evals/avaliar.py --repetir 3              # cada pergunta 3 vezes (o modelo varia de uma vez para outra)
python evals/avaliar.py --corrigir evals/resultados/<arquivo>.json   # corrige de novo uma rodada salva
```

As ferramentas rodam com `--safety restricted` e uma lista de permissões só com as ferramentas de leitura e geração de cada
equipe; a sincronização com o Azure fica de fora. Antes da primeira pergunta o script roda `docker model pull`, para o download
não contar no tempo. Cada rodada grava as respostas completas em `evals/resultados/`, e
[`evals/resultados/RESUMO.md`](evals/resultados/RESUMO.md) junta todas numa tabela.

## FinOps por ambiente (multi-tenant)

Feito para uma área que separa os ambientes em **tenants diferentes** do Azure, como uma área de Automação e Integração com
produção, desenvolvimento e integração (homologação). Os dados de exemplo são de uma empresa fictícia com 3 tenants
(Contoso Produção, Contoso Desenvolvimento e Contoso Integração), com os mesmos apps (`pedidos`, `integracao-erp`) nos três.

```bash
python tools/finops_tenants.py tenants            # um ambiente por linha + quanto custa o que não é produção, por app
python tools/finops_tenants.py tenant dev         # detalhe: o que fez o custo subir, quem gasta, oportunidades
python tools/finops_tenants.py economia hml       # o que cortar, com a evidência, a ação e o dono
python tools/finops_tenants.py executivo          # relatório executivo de 1 página por ambiente + consolidado
```

O ambiente pode ser chamado pelo nome do tenant, pelo ambiente (`producao`, `desenvolvimento`, `integracao`), por apelido
(`prod`, `dev`, `hml`) ou pelo ID. "contoso" sozinho é ambíguo e não escolhe nenhum.

| Pergunta | Como a resposta é calculada |
|---|---|
| Algum ambiente vai estourar o orçamento? Por quê? | Custo do mês até hoje + média dos últimos 7 dias × dias restantes, comparado com o orçamento; e a causa: o recurso cujo custo diário mais subiu ou um **recurso novo** que não existia no mês anterior |
| Quanto dá para economizar? | Inventário no formato do **Azure Resource Graph** (disco *Unattached*, IP sem associação, snapshot com mais de 90 dias), CPU P95 de 14 dias do **Azure Monitor** (abaixo de 20%: um tamanho abaixo) e, **só fora de produção**, VM ligada 24x7: custo no fim de semana ≥ 90% do dia útil → ligar só 12 h nos dias úteis (60 das 168 horas da semana) |
| Quanto custa o que não é produção? | Desenvolvimento + integração ÷ produção, e por app (tag `app`): o app que custa fora de produção 50% ou mais do que em produção é marcado |
| Quanto já economizamos? | Para cada ação implementada, custo diário **medido** antes e depois: economia comprovada, não estimada |
| Quem gasta? | *Showback* pelas tags `centro_custo` e `app`, e a cobertura de tags (% do custo com dono) |

Resultado com os dados de exemplo: **desenvolvimento** vai fechar novembro 18,6% acima do orçamento por causa da
`vm-carga-dev`, uma VM D16 criada em 06/11 para teste de carga e esquecida ligada. Desenvolvimento pode economizar
R$ 1.325,07/mês, a maior parte desligando VMs à noite e no fim de semana. A `vm-teste-dev`, que já tem auto-shutdown, **não**
aparece como desperdício, e a VM de produção ligada 24x7 também não. O que não é produção custa 85,5% de produção, e o app
`pedidos` custa fora de produção 165% do que custa em produção (o banco de dev é quase do tamanho do de produção).
Integração já economiza R$ 153,27/mês com um disco órfão excluído.

**Isolamento:** toda conta filtra pelo tenant, e o teste confere que o relatório de um ambiente não cita recurso, nome ou ID
de outro. Os dados têm uma armadilha: o disco `disk-dados-01` existe em produção (anexado) e em desenvolvimento (órfão). A
equipe FinOps ganhou o agente `analista_ambientes`, e a avaliação ganhou 6 perguntas, inclusive de isolamento e de um
ambiente que não existe.

**Com dados reais:** o custo de cada tenant entra pela exportação FOCUS do Cost Management, como fazem os FinOps hubs da
Microsoft, com a coluna do tenant de origem. O inventário vem do Azure Resource Graph, e com Azure Lighthouse em cenário
empresarial um tenant (o de produção ou um de gestão) lê os outros com papéis delegados. Vale saber: a Microsoft recomenda
**um tenant só sempre que possível** e separar os ambientes por assinatura e grupo de gerenciamento; vários tenants fazem
sentido quando há exigência de isolamento. A ferramenta serve para os dois casos, porque a separação é pela coluna do tenant
na exportação e dá para trocar por assinatura.

## Ambiente local e segurança

- **Portas só nesta máquina:** hub e Grafana publicam a porta em `127.0.0.1`; a API dos agentes nem publica porta (só o hub fala
  com ela, com token). Ninguém na rede alcança.
- **Senhas aleatórias:** Postgres, usuário só-leitura do Grafana, admin do Grafana e token dos agentes saem de
  `tools/preparar_ambiente.py` (48 caracteres), ficam só no `.env` (fora do Git) e o compose não sobe sem elas.
- **Alertas assinados (quando os chamados forem ligados):** o Grafana assina cada alerta com HMAC-SHA256 e o receptor recusa
  alerta sem assinatura, com segredo errado, alterado no caminho ou com mais de 5 minutos.
- **Hub só obedece à própria página:** executar uma tarefa ou conversar com os agentes exige um cabeçalho que só a página do
  hub manda; o hub só atende os endereços permitidos (contra *DNS rebinding*) e não mostra a configuração do Azure nem
  arquivos ocultos.
- **Na nuvem:** login do Microsoft Entra ID, só o hub é público, identidades gerenciadas sem chave, senhas só como segredos
  dos apps, imagens sem root. Detalhes em [docs/nuvem.md](docs/nuvem.md#segurança).

## Logic App real e sincronização agendada

Para ligar uma Logic App sua, siga [`azure/LEIA-ME.md`](azure/LEIA-ME.md). A Logic App de teste consulta 1 vez por dia a API
pública de preços do Azure, usando só ações nativas, e fica dentro das 4.000 execuções grátis por mês. O acesso é só leitura,
via Azure CLI (`az login`); a configuração com o ID da assinatura fica em `config/azure.json`, fora do Git.

```bash
python tools/azure_logicapp.py sincronizar          # uma vez: definição, execuções, métricas e preços
python tools/agendador.py --instalar --a-cada 6     # sozinho: tarefa no Agendador de Tarefas do Windows
python tools/agendador.py --status                  # a tarefa e a última rodada · --remover para apagar
```

- A tarefa do Windows usa `schtasks` com `/it`: roda só com você logado, com as suas permissões, sem guardar senha.
  Cada rodada é Azure → Grafana; se o Azure falhar, não carrega dado velho.
- **Histórico no Postgres:** a API do Azure devolve só as últimas execuções; o Postgres guarda todas as que já viu e cada
  sincronização vira uma linha, o que dá tendência no painel de operação.

## Alertas no Grafana (chamados desligados até o Jira)

Os alertas ficam **só no Grafana**: aparecem na lista "Alertas disparando" do painel da subscrição, sem chamado e sem e-mail.

| Alerta | Dispara quando |
|---|---|
| Previsão acima do orçamento | A previsão do mês da subscrição passa de 100% do orçamento |
| Gasto acima de 80% | O gasto do mês até hoje já passou de 80% do orçamento |
| Pico de custo | Recurso novo ou que passou a custar mais de 50% acima da média do mês anterior |
| Logic App crítica | Falhas acima de 10%, conexão com erro ou automação parada (catálogo) |
| Recurso sem dono | Recurso com custo e sem as tags de dono e centro de custo |
| Operação do piloto | Logic App real com falha, custo medido diferente do previsto, sincronização atrasada |

O receptor de chamados continua no código e testado: `docker compose --profile chamados up -d` e o contact point em
[`grafana/chamados/`](grafana/chamados/) ligam de novo (próximo passo: Jira).

## Catálogo de automações

```bash
python tools/catalogo_logicapps.py            # resumo no terminal
python tools/catalogo_logicapps.py gerar      # docs/logicapps/CATALOGO.md (Obsidian) + relatorios/catalogo_logicapps.json
python tools/azure_logicapp.py operacao       # Logic App real: estado, tags, execuções por dia e conexões (só leitura)
```

Junta a definição de cada Logic App (lida pelo mesmo leitor da documentação) com os dados de operação: estado e tags
(*Workflows - Get*), execuções com sucesso e com falha por dia (métricas `RunsSucceeded` e `RunsFailed` do Azure Monitor),
últimas execuções com a ação que falhou e o status de cada conexão (*Microsoft.Web/connections*). Nada é alterado no Azure e
nenhuma credencial das conexões é gravada.

| Sinal | Quando aparece |
|---|---|
| **CONEXAO_COM_ERRO** (Alta) | uma conexão usada pela Logic App está com erro no Azure |
| **FALHANDO** (Alta) | 10% ou mais das execuções dos últimos 30 dias falharam |
| **PARADA** (Alta) | habilitada, com agenda, e sem rodar há mais de 2 intervalos (mínimo 2 dias) |
| **FALHAS_PONTUAIS** (Média) | falhou alguma vez, abaixo de 10% |
| **SEM_DONO** (Média) | sem a tag `owner` |
| **DESABILITADA** (Baixa) | desligada no Azure |

Quando há falha, o catálogo liga a última falha à definição e aponta a **causa provável**. Nos exemplos fictícios:
a `lgc-desvios-processo` falha desde 18/11 porque a ação que lê o SharePoint usa uma **conexão com erro**; a
`lgc-relatorio-custos` falha com `ServiceUnavailable` numa ação **sem retentativa** (com a política padrão o Azure tentaria
de novo até 4 vezes). Também mostra que a conexão do Office 365 é usada por 3 Logic Apps (se cair, as 3 param) e que a
`lgc-orquestrador-fechamento` chama a `lgc-notificar-equipe`.

Cada página de documentação ganhou as seções **Conexões**, **Dependências**, **Tratamento de erro** (quem trata a falha de
quem e o que fica fora da proteção) e **Runbook: quando falhar** (onde ver o erro, o que cada código costuma significar, como
reenviar e **o que o reenvio repete**, como e-mails, e quem acionar), todas geradas por código e conferidas por
`tests/validar_docs.py`.

## Comparar versões de uma Logic App

```bash
python tools/comparar_logicapp.py exemplo                 # versão anterior × atual da lgc-desvios-processo (fictícia)
python tools/comparar_logicapp.py azure                   # as 2 últimas versões da Logic App real (só leitura)
python tools/comparar_logicapp.py antes.json depois.json  # quaisquer dois arquivos (definição ou exportação)
```

Gera `docs/comparacoes/<nome>.md`, calculado em código pelo mesmo leitor da documentação: mudança do gatilho e das execuções
por mês, ações novas, removidas e alteradas (entradas, ordem, retentativa, lugar no fluxo), conectores, custo previsto antes ×
depois e os riscos que apareceram ou foram resolvidos. No fim, os **pontos de atenção** para revisar antes de publicar.

O [exemplo](docs/comparacoes/lgc-desvios-processo.md) é a mudança por trás da anomalia A4 dos dados de custo: a recorrência
passou de **1 hora para 5 minutos** (730 → 8.760 execuções por mês) e apareceu o risco de recorrência frequente. As versões do
Azure vêm da API oficial (*Workflow Versions - List*) e só a definição é guardada (os parâmetros podem ter valores sensíveis);
a versão de criação, ainda vazia, não conta como mudança.

## Modelo dos agentes: duas opções

Os agentes funcionam com dois modelos, sem mudar o código. Ferramentas, instruções e a regra "o código calcula, a IA explica"
são as mesmas nas duas opções.

| Opção | Modelo | Quando é usado |
|---|---|---|
| **Casa** | qwen3 no Docker Model Runner (nada sai da máquina) | Sem as variáveis do Foundry |
| **Empresa** | GPT-5.4 mini no Microsoft Foundry | Com `AZURE_OPENAI_BASE_URL`, `AZURE_OPENAI_DEPLOYMENT` e `AZURE_OPENAI_API_KEY` no `.env` |

Nos YAMLs, os agentes usam o modelo `principal` (`first_available: [foundry, local]`), que escolhe sozinho. A chave fica só no
`.env`, que está fora do Git. Criar o deployment no Foundry, testar com `agents/teste_foundry.yaml` e avaliar:
[`docs/foundry.md`](docs/foundry.md).

## Estrutura

```text
agents/        equipes do Docker Agent (FinOps e documentação) e o teste curto do modelo no Foundry
tools/         ferramentas em Python: leitor, documentação, catálogo, comparação, Azure, agendador, receptor de alertas e hub
docker/        imagens: hub/job/receptor (Python + psql), agentes (docker agent serve api), Postgres e Grafana da nuvem
evals/         avaliação dos agentes: perguntas com gabarito, corretor e resultados por modelo
tests/         validadores e baterias de teste, com casos e gabaritos (testar_ambiente.py: Docker de ponta a ponta)
data/          gerador de custos no formato FOCUS + gabarito das anomalias; data/tenants/: 3 ambientes fictícios (um tenant cada) com gabarito
logicapps/     Logic Apps de exemplo (fictícias), dados de operação fictícios com gabarito, a Logic App real de teste e versões anteriores
azure/         Logic App de teste (definição, modelo ARM, passo a passo) e azure/nuvem/: template Bicep e script de implantação
grafana/       provisionamento: datasource, painéis e alertas
docs/          documentação gerada das Logic Apps, comparações de versões, guia completo e imagens deste README
relatorios/    relatórios gerados (inclui as tentativas que falharam e os executivos por ambiente)
.github/       testes automáticos (CI) e Dependabot
```

Guia detalhado de cada parte (todos os comandos, arquivos e o gabarito das anomalias): [`docs/guia-completo.md`](docs/guia-completo.md).

## Limites conhecidos

- A avaliação tem 23 perguntas e uma rodada por modelo: mostra a tendência, não é uma medida estatística (`--repetir` mostra a variação).
- O modelo local é pequeno: por isso a redação dos números fica em código. Com um modelo maior, dá para devolver a redação ao agente mantendo os validadores e a avaliação.
- O que um trecho de JavaScript (ação *Execute JavaScript Code*) lê de outras ações não é analisado; a documentação avisa quando isso acontece.
- Os chamados estão desligados até a integração com o Jira (o receptor local continua testado).
- A coleta de dados reais está pronta e testada contra um Azure falso; ainda não rodou com uma exportação FOCUS real.
- Na nuvem, o Postgres é um container com dados recriados a cada sincronização (histórico longo: Azure Database for PostgreSQL).
- No FinOps por ambiente, as economias de *rightsizing* (50% com um tamanho abaixo) e de desligar fora do horário (60 das 168 horas) são estimativas: a VM desligada deixa de pagar computação, mas o disco continua cobrando.

## Próximos passos

- [ ] Recomendações do Azure Advisor ao lado dos achados do projeto (o que só um dos dois encontrou)
- [ ] Conferir que o total da exportação FOCUS bate com a API do Cost Management no mesmo período
- [ ] Catálogo com todas as Logic Apps da assinatura (Azure Resource Graph), não só as configuradas
- [ ] Chamados num Jira de verdade (API oficial do Jira Cloud)
- [x] Coleta do custo real (exportação FOCUS) e do inventário (Resource Graph + Azure Monitor) com identidade gerenciada
- [ ] Rodar a coleta com uma exportação FOCUS real e conferir os primeiros números com o Cost Management
- [x] Painel do Grafana por subscrição e alerta de orçamento (previsão acima de 100%)
- [x] Implantação no Azure Container Apps (Bicep + script, login do Entra ID, job agendado, conversa com os agentes)
- [ ] Rodada da avaliação com o GPT-5.4 mini no Foundry (configuração pronta em [`docs/foundry.md`](docs/foundry.md)): trocar de modelo só se não piorar acertos nem invenções

## Fontes oficiais

- **Docker:** [Docker Agent](https://docs.docker.com/ai/docker-agent/) · [Modelos (first_available, base_url)](https://docs.docker.com/ai/docker-agent/configuration/models/) · [Docker Model Runner (provider dmr)](https://docs.docker.com/ai/docker-agent/providers/dmr/) · [Ferramenta script](https://docs.docker.com/ai/docker-agent/tools/script/) · [Modelos locais e chamada de ferramentas](https://www.docker.com/blog/local-llm-tool-calling-a-practical-evaluation/)
- **Logic Apps:** [Workflow Definition Language](https://learn.microsoft.com/azure/logic-apps/workflow-definition-language-schema) · [Gatilhos e ações](https://learn.microsoft.com/azure/logic-apps/logic-apps-workflow-actions-triggers) · [Tratamento de erros](https://learn.microsoft.com/azure/logic-apps/error-exception-handling) · [Histórico e reenvio de execuções](https://learn.microsoft.com/azure/logic-apps/view-workflow-status-run-history) · [Conexões de API](https://learn.microsoft.com/azure/logic-apps/manage-logic-apps-with-azure-portal#view-connections) · [Recurso de conexão (Microsoft.Web/connections)](https://learn.microsoft.com/azure/templates/microsoft.web/connections) · [Cobrança](https://learn.microsoft.com/azure/logic-apps/logic-apps-pricing) · [Métricas](https://learn.microsoft.com/azure/logic-apps/monitor-logic-apps-reference#metrics) · [Versões (REST)](https://learn.microsoft.com/rest/api/logic/workflow-versions/list)
- **FinOps:** [FinOps Framework](https://www.finops.org/framework/) · [FOCUS](https://focus.finops.org/) · [FinOps hubs (vários tenants)](https://learn.microsoft.com/cloud-computing/finops/toolkit/hubs/finops-hubs-overview) · [Exportações do Cost Management](https://learn.microsoft.com/azure/cost-management-billing/costs/tutorial-improved-exports) · [Azure Lighthouse](https://learn.microsoft.com/azure/lighthouse/concepts/cross-tenant-management-experience) · [Lighthouse em empresas com vários tenants](https://learn.microsoft.com/azure/lighthouse/concepts/enterprise) · [Vários tenants Microsoft Entra (CAF)](https://learn.microsoft.com/azure/cloud-adoption-framework/ready/landing-zone/design-area/multi-tenant/scenarios) · [Auto-shutdown de VM](https://learn.microsoft.com/azure/virtual-machines/auto-shutdown-vm) · [Start/Stop VMs v2](https://learn.microsoft.com/azure/azure-functions/start-stop-v2/overview) · [Coletar e revisar dados de custo (Well-Architected)](https://learn.microsoft.com/azure/well-architected/cost-optimization/collect-review-cost-data)
- **Microsoft Foundry:** [Endpoints (v1, Responses API)](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/endpoints) · [Regiões dos modelos](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability) · [Dados, privacidade e segurança](https://learn.microsoft.com/azure/foundry/responsible-ai/openai/data-privacy)
- **Azure e Windows:** [Esquema FOCUS do Azure](https://learn.microsoft.com/azure/cost-management-billing/dataset-schema/cost-usage-details-focus) · [Agendador de Tarefas (schtasks create)](https://learn.microsoft.com/windows-server/administration/windows-commands/schtasks-create)
- **Azure Container Apps:** [Visão geral](https://learn.microsoft.com/azure/container-apps/overview) · [Jobs](https://learn.microsoft.com/azure/container-apps/jobs) · [Identidade gerenciada](https://learn.microsoft.com/azure/container-apps/managed-identity) · [Login com Entra ID](https://learn.microsoft.com/azure/container-apps/authentication-entra) · [Ingress](https://learn.microsoft.com/azure/container-apps/ingress-overview) · [Azure Files](https://learn.microsoft.com/azure/container-apps/storage-mounts) · [Docker Agent: API server](https://docs.docker.com/ai/docker-agent/features/api-server/)
- **Grafana:** [Alertas por arquivo](https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/file-provisioning/) · [Webhook e assinatura HMAC](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/manage-contact-points/integrations/webhook-notifier/) · [Datasource PostgreSQL](https://grafana.com/docs/grafana/latest/datasources/postgres/configure/)

## Licença

[MIT](LICENSE). Os dados de custo e as Logic Apps de exemplo são fictícios.
