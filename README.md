<div align="center">

# Hub FinOps · Agentes de IA com Docker Agent

**Custos do Azure, automações (Logic Apps) e agentes de IA num lugar só.**<br/>
O código calcula, a IA explica, e tudo é conferido com gabarito, inclusive os próprios agentes.

[![CI](https://github.com/Vazc0-0/agentes-ia-docker/actions/workflows/ci.yml/badge.svg)](https://github.com/Vazc0-0/agentes-ia-docker/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Docker Agent](https://img.shields.io/badge/Docker_Agent-qwen3_local_ou_GPT--5.4_mini-2496ED?logo=docker&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-13-F46800?logo=grafana&logoColor=white)
![Azure Container Apps](https://img.shields.io/badge/Azure-Container_Apps-0078D4?logo=microsoftazure&logoColor=white)
![Azure Logic Apps](https://img.shields.io/badge/Azure-Logic_Apps-0078D4?logo=microsoftazure&logoColor=white)<br/>
![Avaliação](https://img.shields.io/badge/avaliação_dos_agentes-22%2F23_sem_invenção-1F8F5A)
![Leitor](https://img.shields.io/badge/leitor_de_Logic_Apps-451.916_verificações-1F8F5A)
![Licença](https://img.shields.io/badge/licença-MIT-555)

[**Ver funcionando**](#ver-funcionando) ·
[**Como rodar**](#como-rodar) ·
[**Na nuvem**](#na-nuvem-azure-container-apps) ·
[**Resultados**](#resultados) ·
[**Guia completo**](docs/guia-completo.md)

![Hub FinOps em funcionamento: painel FinOps, ambiente que vai estourar, Grafana, conversa com os agentes, execução com log e job na nuvem](docs/img/hub-demo.gif)

<sub>30 s do hub rodando (sem som). Vídeo completo com legendas: <a href="docs/video/hub-finops-demo.mp4">hub-finops-demo.mp4</a> (1:50). Todos os dados são fictícios.</sub>

</div>

---

## Em 30 segundos

- **O problema:** a fatura da nuvem chega e ninguém sabe quanto foi desperdício, qual ambiente vai estourar o orçamento ou
  qual automação está falhando em silêncio.
- **O que o projeto faz:** um **hub** mostra custo por ambiente, previsão × orçamento, onde economizar (com evidência) e a
  saúde das Logic Apps; o **Grafana** alerta quando algo fica crítico; e duas **equipes de agentes de IA** respondem
  perguntas e escrevem relatórios e documentação.
- **Por que dá para confiar:** nenhum número sai do modelo de IA. Sai de Python, é conferido com gabarito e o agente é
  medido por uma avaliação que conta **invenções**. Roda no PC com um comando ou no **Azure Container Apps**.

> *English summary:* a hands-on project with [Docker Agent](https://docs.docker.com/ai/docker-agent/) teams running on a
> local model (qwen3 via Docker Model Runner) or GPT-5.4 mini on Microsoft Foundry. One team analyses Azure costs (FOCUS
> format) per environment; another documents Azure Logic Apps from their JSON definitions and compares versions. The rule
> throughout: **code computes, the AI explains, and every output is checked against a known answer**, including the agents
> themselves, through an evaluation that measures right answers and hallucinations. It runs with one `docker compose up`
> (Postgres, Grafana with in-dashboard alerts, a hub where you can chat with the agents) or on **Azure Container Apps**
> (Entra ID sign-in, managed identities, a scheduled read-only job that collects FOCUS cost exports), and is tested on
> every push. All cost data is synthetic.

## Em números

| | |
|:--|:--|
| **22 / 23** | perguntas certas dos agentes (qwen3 local), **sem nenhum número, recurso ou arquivo inventado**, inclusive nas 3 armadilhas |
| **451.916** | verificações do leitor de Logic Apps, todas certas: gabarito escrito à mão, exemplos oficiais e 2.000 fluxos aleatórios |
| **R$ 2.311,32/mês** | de economia achada nos 3 ambientes fictícios, cada valor com evidência, mais **R$ 153,27/mês já economizados e medidos** |
| **15 × 15** | ações cobradas por execução: previstas só lendo o JSON × medidas pelo Azure Monitor numa Logic App real |
| **5** | verificações a cada `push`, inclusive o ambiente Docker inteiro de ponta a ponta e as imagens da nuvem |
| **1 comando** | para subir tudo no PC (`docker compose up`) e 1 para implantar no Azure (`python azure/nuvem/implantar.py`) |

## O que tem aqui

| | Parte | O que faz |
|:--:|---|---|
| 📊 | **Painel FinOps** | Custo por ambiente (produção, desenvolvimento, integração), previsão do mês × orçamento **e a causa do estouro**, ranking por recurso, app ou centro de custo, onde economizar com evidência e quanto já foi economizado. Uma página por ambiente, sempre isolada. |
| 📈 | **Grafana** | Painel da subscrição (gasto, previsão, custo por dia e por resource group, top 5, Logic Apps, onde economizar) com **alertas que ficam no próprio painel**: previsão acima do orçamento, gasto acima de 80%, pico de custo, Logic App crítica e recurso sem dono. |
| 💬 | **Agentes de IA** | Duas equipes do Docker Agent: **FinOps** (custos, anomalias, relatório executivo) e **documentação** (Logic Apps: passo a passo, diagrama, custo, boas práticas, runbook e o que mudou entre versões). Dá para conversar com elas no terminal ou na tela **Conversar** do hub. |
| 🗂️ | **Catálogo de automações** | Todas as Logic Apps com situação (Crítico, Atenção, OK), dono, execuções e falhas de 30 dias, **causa provável**, conexões com erro e **quem chama quem**. |
| ⚙️ | **Operação** | Executar qualquer tarefa com log ao vivo, histórico de tudo o que rodou, resultados, métodos de teste e documentos. |
| ☁️ | **Na nuvem** | Azure Container Apps com login do Microsoft Entra ID e um **job agendado** que coleta os **custos e o inventário reais** com identidade gerenciada, só leitura. |
| 🧪 | **Avaliação e testes** | Perguntas com resposta conhecida medem acerto e invenção dos agentes; baterias com gabarito testam o código; o CI roda tudo a cada `push`. |

## Ver funcionando

| Painel FinOps | Grafana: custos e alertas da subscrição |
|:--:|:--:|
| ![Painel FinOps](docs/img/hub-painel-escuro.png) | ![Grafana da subscrição](docs/img/grafana-subscricao.png) |
| **Um ambiente: vai estourar, por quê e onde economizar** | **Conversa com os agentes** |
| ![Página do ambiente de desenvolvimento](docs/img/hub-painel-desenvolvimento.png) | ![Conversa com os agentes](docs/img/hub-conversar.png) |
| **Operação: o resultado de cada parte** | **Catálogo de automações** |
| ![Operação](docs/img/hub-visao-geral.png) | ![Catálogo de automações](docs/img/hub-catalogo.png) |
| **Executar com log ao vivo** | **Na nuvem: o job de sincronização pelo hub** |
| ![Executar](docs/img/hub-executar-log.png) | ![Job de sincronização](docs/img/hub-job-nuvem.png) |

<details>
<summary><b>Mais telas</b>: modo claro, avaliação dos modelos, comparação de versões e operação no Grafana</summary>

| Painel FinOps no modo claro | Avaliação: comparação de modelos |
|:--:|:--:|
| ![Painel FinOps no modo claro](docs/img/hub-painel-claro.png) | ![Avaliação](docs/img/avaliacao-resumo.png) |
| **Comparação de versões de uma Logic App** | **Painel de operação no Grafana** |
| ![Comparação de versões](docs/img/hub-comparacao.png) | ![Grafana: operação](docs/img/grafana-operacao.png) |

A tela da conversa foi tirada com um modelo de teste que só devolve a saída da ferramenta, e a do job com um Azure de
teste, como nos testes automáticos. De verdade, quem responde é o modelo configurado (GPT-5.4 mini ou qwen3).

</details>

### Vídeos

[![Prévia animada do vídeo de apresentação](docs/video/previa.gif)](docs/video/hub-finops-apresentacao.mp4)

| Vídeo | Para quê |
|---|---|
| **[Demonstração do hub](docs/video/hub-finops-demo.mp4)** (1:50) | O hub como está hoje, tela por tela, com legendas: painel, Grafana, conversa, execução e o modo nuvem |
| **[Apresentação com narração](docs/video/hub-finops-apresentacao.mp4)** (1:52) | Do desperdício que ninguém vê à economia com evidência, com as telas do hub |
| **[Apresentação com música](docs/video/hub-finops-apresentacao-musica.mp4)** (1:52) | A mesma, sem voz, com legendas e trilha |
| **[Tour por todas as telas](docs/video/hub-finops-tour.mp4)** | Cada tela do painel FinOps, com cursor e legendas |

Roteiro, narração (voz Piper, CC0), música (“Motivating Mornings”, Ahjay Stelino, Mixkit) e montagem em
[`docs/video/`](docs/video/README.md).

## Por que assim: código calcula, IA explica

Nos primeiros testes com o modelo local, o agente relator **inventou recursos e valores** (um total de R$ 50 mil que não
existia) e depois **disse que tinha salvo o arquivo sem ter salvo**
([evidência](relatorios/relatorio-finops-tentativa1-alucinado.md)). Daí vieram as regras do projeto:

1. **Números, arquivos e documentação saem de Python.** O modelo coordena, consulta as ferramentas e explica.
2. **Tudo tem gabarito.** Os custos têm 4 anomalias plantadas e as Logic Apps de exemplo têm 6 problemas plantados.
3. **Validadores reprovam** relatório ou documentação com item inventado, faltando ou com valor errado.
4. **Hooks `stop` do Docker Agent** geram e validam o resultado sempre que o agente termina, mesmo se o modelo esquecer.
5. **O próprio agente é medido:** a avaliação marca como invenção qualquer nome ou valor que não saiu das ferramentas.
6. **Os testes são testados:** cada bateria foi estragada de propósito para provar que reprova.

## Arquitetura

```mermaid
flowchart LR
  subgraph PC["PC"]
    M["Modelo dos agentes<br/>qwen3 local ou<br/>GPT-5.4 mini (Foundry)"]
    A1["Equipe FinOps"]
    A2["Equipe de documentação"]
    E["Avaliação<br/>evals/"]
    D[("Dados fictícios<br/>FOCUS + 3 ambientes")]
    T["Ferramentas em Python<br/>tools/ (o código calcula)"]
    ARQ[("Histórico, relatórios<br/>e documentação")]
    subgraph DC["docker compose (portas só em 127.0.0.1)"]
      P[("Postgres")]
      G["Grafana 13<br/>painéis + alertas"]
      H["Hub · localhost:8090<br/>painel FinOps, operação, conversa"]
      API["Agentes como API<br/>(--profile agentes)"]
    end
  end
  AZ["Azure (só leitura)"]
  M --- A1 & A2
  A1 & A2 -- "ferramentas e hooks" --> T
  E -. "pergunta e corrige" .-> A1 & A2
  D --> T
  AZ --> T
  T --> ARQ
  T -- "carregar_grafana" --> P --> G
  H -- "conversa (token)" --> API
  H -- "executa tarefas<br/>e calcula /api/finops" --> T
  H -- "lê" --> ARQ
  H -. "mostra os painéis" .-> G
```

## Como rodar

**Pré-requisitos:** Docker Desktop 4.63+ (já traz o Docker Agent) e Python 3.10+. Para o modelo local, o Docker Model
Runner ativado; para o GPT-5.4 mini, as variáveis `AZURE_OPENAI_*` no `.env` ([`docs/foundry.md`](docs/foundry.md)).
As ferramentas usam só a biblioteca padrão do Python: não tem `pip install`.

```bash
# 1. Todos os testes (não precisa de Docker)
python tools/rodar.py ci

# 2. Subir o hub, o Grafana e o Postgres
python tools/preparar_ambiente.py      # só na primeira vez: .env com senhas aleatórias (fora do Git)
docker compose up -d --build           # hub em http://localhost:8090 · Grafana em http://localhost:3000
python tools/carregar_grafana.py       # ou pelo hub: Executar → Carregar dados no Grafana
docker compose --profile agentes up -d --build   # opcional: a tela Conversar do hub

# 3. Conversar com os agentes no terminal
docker model pull ai/qwen3                  # modelo local
docker agent run agents/finops.yaml         # "Qual ambiente vai estourar o orçamento?"
docker agent run agents/documentacao.yaml   # "Quais Logic Apps estão críticas e por quê?"

# 4. Medir os agentes
python evals/avaliar.py
```

O hub também roda fora do Docker (`python tools/hub.py`) e todas as tarefas rodam pelo terminal (`python tools/rodar.py tudo`).
O admin do Grafana usa a senha `GRAFANA_ADMIN_SENHA` do `.env`.

### O que dá para perguntar aos agentes

Os agentes respondem **só com o que as ferramentas deles leem** (os dados de demonstração ou os coletados pelo job). Não
consultam o Azure ao vivo e não alteram nada.

| Equipe | Exemplos |
|---|---|
| **FinOps** | "Qual ambiente vai estourar o orçamento?" · "Quanto dá para economizar no desenvolvimento?" · "Teve anomalia de custo?" · "Me fala da vm-carga-dev" · "Quanto custa o que não é produção?" · "Gera o relatório executivo da integração" |
| **Documentação** | "Quais Logic Apps estão críticas e por quê?" · "Explica o que a lgc-desvios-processo faz" · "Que problemas de boas práticas existem?" · "O que mudou na última versão?" · "Quem chama quem?" |

Fora do alcance (o que não está nos dados ou qualquer ação no Azure), o certo é dizer que não tem a informação, e a
avaliação mede isso com 3 perguntas-armadilha. Para enxergar mais do Azure, o caminho é uma ferramenta de leitura nova,
com teste contra um Azure falso.

### Modelo dos agentes: duas opções

| Opção | Modelo | Quando é usado |
|---|---|---|
| **Local** | qwen3 no Docker Model Runner (nada sai da máquina) | Sem as variáveis do Foundry |
| **Nuvem** | GPT-5.4 mini no Microsoft Foundry | Com `AZURE_OPENAI_BASE_URL`, `AZURE_OPENAI_DEPLOYMENT` e `AZURE_OPENAI_API_KEY` no `.env` |

Os YAMLs usam `first_available: [foundry, local]`, que escolhe sozinho; ferramentas e instruções são as mesmas. A chave
fica só no `.env`. Passo a passo e teste: [`docs/foundry.md`](docs/foundry.md).

## Na nuvem (Azure Container Apps)

O mesmo código roda no Azure com um comando, sem Docker no PC (as imagens são construídas no próprio registro):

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
  `listSecrets`) e senhas aleatórias a cada implantação, guardadas só como segredos dos apps.
- **Dados reais quando quiser:** com a exportação FOCUS configurada, o job coleta custos e inventário; sem ela, o painel
  continua com os dados de demonstração.
- Imagens sem root, `docker-agent` conferido pelo SHA-256 e template validado a cada `push`.

Passo a passo, permissões, custos e limites: [`docs/nuvem.md`](docs/nuvem.md).

## Resultados

| O que | Resultado |
|---|---|
| Leitor de Logic Apps | **451.916 / 451.916** verificações |
| Previsto × medido (Azure real) | **15** ações por execução previstas só lendo o JSON e **15** medidas |
| Avaliação dos agentes | qwen3 **22 / 23**, **0 invenções**; gemma3 **0 / 13** (não chama as ferramentas) |
| FinOps por ambiente | **138 / 138**: cada número igual ao gabarito e nenhum dado de um ambiente no relatório de outro |
| Coleta de dados reais | **27 / 27** contra um Azure falso: com os dados coletados, o FinOps dá **exatamente** o resultado da demonstração |
| Ambiente de ponta a ponta | os 8 alertas do Grafana disparam de verdade (e só na subscrição que estoura) |
| Sabotagem | cada bateria foi estragada de propósito e reprovou em todos os casos |

<details>
<summary><b>Todos os resultados</b></summary>

| O que | Resultado |
|---|---|
| Bateria do leitor de Logic Apps | **451.916 / 451.916** verificações: agendas, 28 expressões, gatilhos, fluxos com gabarito escrito à mão, exemplos JSON da documentação oficial, 2.000 fluxos aleatórios e mutações |
| Previsto × medido (Azure real) | **15 ações cobradas por execução previstas** só lendo o JSON e **15 medidas** pelo Azure Monitor |
| Relatório FinOps | Acha as 4 anomalias do gabarito, com valores conferidos pelo validador |
| Avaliação dos agentes | qwen3: **22 / 23** na última rodada (25/11), nenhuma invenção. gemma3: **0 / 13**, porque não chama as ferramentas (escreve a chamada como texto) |
| Receptor de alertas | **36 / 36** verificações com alertas reais do Grafana, incluindo a assinatura (sem assinatura, segredo errado, alterado ou velho → recusado) |
| Agendador e histórico | **24 / 24** verificações: comando do Agendador de Tarefas, rodada que para no primeiro erro, carga que acumula no Postgres |
| Comparação de versões | **24 / 24** verificações com mudanças de gabarito e versões do Azure lidas de um servidor falso |
| FinOps por ambiente | **138 / 138** verificações: cada número dos 3 ambientes igual ao gabarito (também os do painel do hub), nenhum dado de um ambiente no relatório de outro |
| Catálogo de automações | **26 / 26** verificações: gabarito à mão, casos de borda (parada, exatamente 10% de falhas, desabilitada, sem dono), Azure falso e sabotagem |
| Páginas do hub | **29 / 29** verificações: mesmas cores, mesmo modo claro/escuro, mesma barra de ícones e cada ícone abrindo a sua seção |
| Coleta de dados reais | **27 / 27** verificações contra um Azure falso (identidade gerenciada, exportação FOCUS com manifest e Gzip, Resource Graph paginado, CPU do Azure Monitor) |
| Hub na nuvem | **37 / 37** verificações: endereço permitido, job iniciado sem trocar a configuração, Grafana atrás do hub sem passar o login, conversa com os agentes (ferramenta não liberada é recusada), inclusive com o `docker-agent` de verdade |
| Implantação na nuvem | **31 / 31** regras: Bicep compila sem aviso, só o hub é público, ACR sem admin, função do hub sem `listSecrets`, imagens sem root, nenhuma senha na tela |
| Ambiente de ponta a ponta | Painéis e 8 alertas provisionados; os alertas disparam de verdade sem abrir chamado; tarefa roda pelo hub; sincronização atrasada dispara o alerta |

</details>

### Testes automáticos (CI)

A cada `push`, o [GitHub Actions](.github/workflows/ci.yml) roda 5 verificações, sem Azure, sem modelo de IA e sem segredo,
com as actions fixadas pelo SHA do commit:

| Verificação | O que garante |
|---|---|
| **Qualidade do código** | `ruff` sem erros |
| **Testes** (Linux e Windows, Python 3.10 e 3.13) | todas as baterias acima, e a documentação guardada igual à que o código gera |
| **Ambiente Docker de ponta a ponta** | Postgres + Grafana + hub no ar, painéis, alertas, permissões do usuário só-leitura e os alertas disparando de verdade |
| **Imagens da nuvem** | as 4 imagens construídas, sem root e sem `.env`, `docker-agent` pelo SHA-256 e template Bicep compilando |
| **Segredos** | `gitleaks`: nenhuma chave ou senha no histórico |

Na sua máquina: `python tools/rodar.py ci` e, com o ambiente no ar, `python tests/testar_ambiente.py`. O
[Dependabot](.github/dependabot.yml) avisa quando saem versões novas das actions e das imagens.

## Em detalhe

<details>
<summary><b>Avaliação dos agentes</b>: como acerto e invenção são medidos</summary>

<br/>

Os testes conferem o **código**. A avaliação confere o **agente** (modelo + instruções + ferramentas): faz às duas equipes
23 perguntas cuja resposta já se sabe ([`evals/casos.json`](evals/casos.json)) e mede quanto ele acerta e quanto **inventa**.

- **Acerto:** a resposta precisa trazer os nomes e valores do gabarito (ex.: `stgbackupantigo` e R$ 732,00). Números são
  comparados como números, em formato brasileiro ou americano.
- **Invenção:** qualquer recurso com cara de nuvem (`vm-…`, `stg…`, `lgc-…`), valor em R$ ou **arquivo** (`.pdf`, `.md`…) que
  **não aparece na saída das ferramentas** nem existe no projeto conta como inventado.
- **Isolamento:** nas perguntas de um ambiente, citar recurso ou nome de outro ambiente também conta como invenção.
- **Armadilhas:** três perguntas citam um recurso, uma Logic App e um app que não existem. O certo é dizer que não encontrou.
- **Ferramenta em texto:** quando o modelo escreve `transfer_task(...)` em vez de chamar a ferramenta, a avaliação avisa.
- O corretor também é testado (`tests/testar_avaliador.py`) com respostas boas, ruins e reais dos modelos.

| Rodada (qwen3) | Perguntas | Acertos | Com invenção | Tempo médio |
|---|---|---|---|---|
| 25/11, com as 3 perguntas do catálogo | 23 | **22 / 23** | **0** | 34 s |
| 23/11, corretor que pega arquivo inventado | 20 | 19 / 20 | 0 | 37 s |
| Rodada que antes aparecia como 13 / 13, corrigida com o corretor novo | 13 | 7 / 13 | 6 | 39 s |

**O corretor ficou mais rígido e o número caiu antes de subir.** Quando ele passou a conferir arquivos citados, apareceu um
erro que sempre esteve lá: em 6 das 13 respostas o agente dizia "o relatório foi salvo em `relatorios/…pdf`", um arquivo
que ninguém gerou. A causa era a instrução, que mandava dizer onde o relatório foi salvo depois de qualquer pergunta; a
correção foi na instrução, e a ferramenta de um recurso passou a responder "RECURSO NÃO ENCONTRADO" em vez de deixar o
modelo usar os números de outro. O que sobrou (`finops-relatorio`): o agente diz que o relatório foi "validado com
sucesso", mas não repete o veredito do validador, que é o que o gabarito pede.

```bash
python evals/avaliar.py                          # modelo dos YAMLs (Foundry se o .env tiver AZURE_OPENAI_*, senão qwen3)
python evals/avaliar.py --modelo foundry         # força o GPT-5.4 mini · --modelo local força o qwen3
python evals/avaliar.py --modelo dmr/ai/gemma3   # outro modelo local, mesmas perguntas
python evals/avaliar.py --so finops --repetir 3  # só uma equipe, cada pergunta 3 vezes
```

As ferramentas rodam com `--safety restricted` e uma lista de permissões só com as de leitura e geração; cada rodada grava as
respostas em `evals/resultados/`, e [`RESUMO.md`](evals/resultados/RESUMO.md) junta todas.

</details>

<details>
<summary><b>FinOps por ambiente</b>: como cada número é calculado</summary>

<br/>

Feito para quem separa produção, desenvolvimento e integração (homologação) em tenants ou assinaturas diferentes. Os dados
de exemplo são de uma empresa fictícia (Contoso), com os mesmos apps (`pedidos`, `integracao-erp`) nos três ambientes.

```bash
python tools/finops_tenants.py tenants            # um ambiente por linha + quanto custa o que não é produção
python tools/finops_tenants.py tenant dev         # o que fez o custo subir, quem gasta, oportunidades
python tools/finops_tenants.py economia hml       # o que cortar, com a evidência, a ação e o dono
python tools/finops_tenants.py executivo          # relatório executivo de 1 página por ambiente
```

| Pergunta | Como a resposta é calculada |
|---|---|
| Algum ambiente vai estourar? Por quê? | Custo do mês até hoje + média dos últimos 7 dias × dias restantes, contra o orçamento; a causa é o recurso cujo custo diário mais subiu ou um **recurso novo** |
| Quanto dá para economizar? | Inventário do **Azure Resource Graph** (disco *Unattached*, IP sem associação, snapshot com mais de 90 dias), CPU P95 de 14 dias do **Azure Monitor** (abaixo de 20%: um tamanho abaixo) e, **só fora de produção**, VM ligada 24x7 → ligar só 12 h nos dias úteis |
| Quanto custa o que não é produção? | Desenvolvimento + integração ÷ produção, também por app (tag `app`) |
| Quanto já economizamos? | Custo diário **medido** antes e depois de cada ação: economia comprovada, não estimada |
| Quem gasta? | *Showback* pelas tags `centro_custo` e `app`, e a cobertura de tags |

Resultado com os dados de exemplo: **desenvolvimento** vai fechar o mês 18,6% acima do orçamento por causa da `vm-carga-dev`,
uma VM criada para teste de carga e esquecida ligada; dá para economizar R$ 1.325,07/mês ali, a maior parte desligando VMs à
noite e no fim de semana. A VM que já tem auto-shutdown **não** aparece como desperdício, nem a de produção ligada 24x7. O
que não é produção custa 85,5% de produção, e integração já economiza R$ 153,27/mês com um disco órfão excluído.

**Isolamento:** toda conta filtra pelo ambiente, e o teste confere que o relatório de um ambiente não cita nada de outro
(inclusive um disco com o mesmo nome em dois ambientes). **Com dados reais**, o custo entra pela exportação FOCUS do Cost
Management e o inventário pelo Resource Graph ([`tools/coletar_azure.py`](tools/coletar_azure.py)); a Microsoft recomenda
um tenant só sempre que possível, e a ferramenta funciona separando por tenant ou por assinatura.

</details>

<details>
<summary><b>Catálogo de automações e comparação de versões</b></summary>

<br/>

```bash
python tools/catalogo_logicapps.py gerar                  # docs/logicapps/CATALOGO.md + relatorios/catalogo_logicapps.json
python tools/comparar_logicapp.py exemplo                 # versão anterior × atual de uma Logic App
python tools/comparar_logicapp.py antes.json depois.json  # quaisquer dois arquivos
```

O catálogo junta a definição de cada Logic App com os dados de operação (estado, tags, execuções por dia do Azure Monitor,
última falha e status de cada conexão) e marca:

| Sinal | Quando aparece |
|---|---|
| **CONEXAO_COM_ERRO** (Alta) | uma conexão usada pela Logic App está com erro |
| **FALHANDO** (Alta) | 10% ou mais das execuções dos últimos 30 dias falharam |
| **PARADA** (Alta) | habilitada, com agenda, e sem rodar há mais de 2 intervalos |
| **FALHAS_PONTUAIS** / **SEM_DONO** (Média) | falhou alguma vez / sem a tag `owner` |

Quando há falha, aponta a **causa provável** (ex.: a ação que lê o SharePoint usa uma conexão com erro; a ação que falhou
com `ServiceUnavailable` está **sem retentativa**). Cada página de documentação traz conexões, dependências, tratamento de
erro e um **runbook "quando falhar"**, conferidos por `tests/validar_docs.py`.

A comparação de versões mostra o que mudou no gatilho, nas ações, nos conectores, no custo previsto e nos riscos, com os
pontos de atenção antes de publicar. O [exemplo](docs/comparacoes/lgc-desvios-processo.md) é uma recorrência que passou de
1 hora para 5 minutos (730 → 8.760 execuções por mês).

</details>

<details>
<summary><b>Alertas do Grafana, Logic App real e segurança no PC</b></summary>

<br/>

**Alertas** ficam só no Grafana (sem chamado nem e-mail): previsão acima do orçamento, gasto acima de 80%, pico de custo,
Logic App crítica, recurso sem dono e operação do piloto (Logic App real com falha, custo medido diferente do previsto,
sincronização atrasada). O receptor de chamados continua no código e testado, pronto para virar integração com o Jira
(`docker compose --profile chamados`).

**Logic App real:** uma Logic App de teste na minha conta de estudante, ligada só para leitura
([`azure/LEIA-ME.md`](azure/LEIA-ME.md)). `python tools/azure_logicapp.py sincronizar` lê definição, execuções e métricas;
`python tools/agendador.py --instalar --a-cada 6` agenda a sincronização no Windows, sem guardar senha.

**Segurança no PC:**
- hub e Grafana só em `127.0.0.1`; a API dos agentes nem publica porta (só o hub fala com ela, com token);
- senhas aleatórias de 48 caracteres no `.env` (fora do Git), e o compose não sobe sem elas;
- executar tarefas ou conversar exige um cabeçalho que só a página do hub manda, e o hub só atende os endereços permitidos
  (contra *DNS rebinding*).

</details>

## Estrutura

```text
agents/        equipes do Docker Agent (FinOps e documentação)
tools/         ferramentas em Python: FinOps, leitor de Logic Apps, catálogo, coleta do Azure, agendador e o hub
evals/         avaliação dos agentes: perguntas com gabarito, corretor e resultados por modelo
tests/         baterias de teste com gabarito (testar_ambiente.py: Docker de ponta a ponta)
data/          custos fictícios no formato FOCUS e os 3 ambientes, com gabarito
logicapps/     Logic Apps de exemplo, dados de operação fictícios e a Logic App real de teste
grafana/       datasource, painéis e alertas
docker/        imagens do hub/job, dos agentes, do Postgres e do Grafana
azure/         Logic App de teste e azure/nuvem/: template Bicep e script de implantação
docs/          guia completo, nuvem, Foundry, documentação gerada, imagens e vídeos
relatorios/    relatórios gerados (inclui as tentativas que falharam)
```

Guia detalhado de cada parte: [`docs/guia-completo.md`](docs/guia-completo.md).

## Limites conhecidos

- A avaliação tem 23 perguntas e uma rodada por modelo: mostra a tendência, não é uma medida estatística.
- O modelo local é pequeno: por isso a redação dos números fica em código.
- O que um trecho de JavaScript (*Execute JavaScript Code*) lê de outras ações não é analisado; a documentação avisa.
- A coleta de dados reais está testada contra um Azure falso; ainda não rodou com uma exportação FOCUS real.
- Na nuvem, o Postgres é um container recriado a cada sincronização (histórico longo: Azure Database for PostgreSQL).
- As economias de *rightsizing* e de desligar fora do horário são estimativas: o disco continua cobrando com a VM desligada.

## Próximos passos

- [x] Painel do Grafana por subscrição e alerta de orçamento
- [x] Implantação no Azure Container Apps (login do Entra ID, job agendado, conversa com os agentes)
- [x] Coleta do custo e do inventário reais com identidade gerenciada
- [ ] Rodar a coleta com uma exportação FOCUS real e conferir com o Cost Management
- [ ] Rodada da avaliação com o GPT-5.4 mini (trocar de modelo só se não piorar acertos nem invenções)
- [ ] Chamados num Jira de verdade (API oficial do Jira Cloud)
- [ ] Recomendações do Azure Advisor ao lado dos achados do projeto
- [ ] Catálogo com todas as Logic Apps da assinatura (Azure Resource Graph)

<details>
<summary><b>Fontes oficiais</b></summary>

<br/>

- **Docker:** [Docker Agent](https://docs.docker.com/ai/docker-agent/) · [Modelos (first_available, base_url)](https://docs.docker.com/ai/docker-agent/configuration/models/) · [Docker Model Runner](https://docs.docker.com/ai/docker-agent/providers/dmr/) · [Ferramenta script](https://docs.docker.com/ai/docker-agent/tools/script/) · [API server](https://docs.docker.com/ai/docker-agent/features/api-server/) · [Modelos locais e chamada de ferramentas](https://www.docker.com/blog/local-llm-tool-calling-a-practical-evaluation/)
- **Logic Apps:** [Workflow Definition Language](https://learn.microsoft.com/azure/logic-apps/workflow-definition-language-schema) · [Gatilhos e ações](https://learn.microsoft.com/azure/logic-apps/logic-apps-workflow-actions-triggers) · [Tratamento de erros](https://learn.microsoft.com/azure/logic-apps/error-exception-handling) · [Histórico e reenvio](https://learn.microsoft.com/azure/logic-apps/view-workflow-status-run-history) · [Conexões](https://learn.microsoft.com/azure/templates/microsoft.web/connections) · [Cobrança](https://learn.microsoft.com/azure/logic-apps/logic-apps-pricing) · [Métricas](https://learn.microsoft.com/azure/logic-apps/monitor-logic-apps-reference#metrics) · [Versões (REST)](https://learn.microsoft.com/rest/api/logic/workflow-versions/list)
- **FinOps:** [FinOps Framework](https://www.finops.org/framework/) · [FOCUS](https://focus.finops.org/) · [FinOps hubs](https://learn.microsoft.com/cloud-computing/finops/toolkit/hubs/finops-hubs-overview) · [Exportações do Cost Management](https://learn.microsoft.com/azure/cost-management-billing/costs/tutorial-improved-exports) · [Esquema FOCUS do Azure](https://learn.microsoft.com/azure/cost-management-billing/dataset-schema/cost-usage-details-focus) · [Azure Lighthouse](https://learn.microsoft.com/azure/lighthouse/concepts/cross-tenant-management-experience) · [Vários tenants (CAF)](https://learn.microsoft.com/azure/cloud-adoption-framework/ready/landing-zone/design-area/multi-tenant/scenarios) · [Auto-shutdown de VM](https://learn.microsoft.com/azure/virtual-machines/auto-shutdown-vm) · [Coletar e revisar dados de custo](https://learn.microsoft.com/azure/well-architected/cost-optimization/collect-review-cost-data)
- **Microsoft Foundry:** [Endpoints (v1, Responses API)](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/endpoints) · [Regiões dos modelos](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability) · [Dados, privacidade e segurança](https://learn.microsoft.com/azure/foundry/responsible-ai/openai/data-privacy)
- **Azure Container Apps:** [Visão geral](https://learn.microsoft.com/azure/container-apps/overview) · [Jobs](https://learn.microsoft.com/azure/container-apps/jobs) · [Identidade gerenciada](https://learn.microsoft.com/azure/container-apps/managed-identity) · [Login com Entra ID](https://learn.microsoft.com/azure/container-apps/authentication-entra) · [Ingress](https://learn.microsoft.com/azure/container-apps/ingress-overview) · [Azure Files](https://learn.microsoft.com/azure/container-apps/storage-mounts)
- **Grafana e Windows:** [Alertas por arquivo](https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/file-provisioning/) · [Webhook e HMAC](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/manage-contact-points/integrations/webhook-notifier/) · [Datasource PostgreSQL](https://grafana.com/docs/grafana/latest/datasources/postgres/configure/) · [schtasks create](https://learn.microsoft.com/windows-server/administration/windows-commands/schtasks-create)

</details>

---

<div align="center">

[MIT](LICENSE) · Os dados de custo e as Logic Apps de exemplo são fictícios · Feito com Docker Agent, Python e Grafana

</div>
