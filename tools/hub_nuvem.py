"""Partes do hub que só entram em ação quando ele roda no Azure Container Apps (ou com o perfil "agentes" do compose).
Sem as variáveis abaixo, nada muda: o hub continua igual ao do PC (só localhost, tarefas rodando no próprio container).

  HUB_HOSTS_PERMITIDOS  nomes (separados por vírgula) que o hub aceita no cabeçalho Host além de localhost; na nuvem,
                        o endereço do app (hub.<domínio do ambiente>). Continua bloqueando DNS rebinding.
  HUB_JOB_SINCRONIZAR   id do Container Apps Job de sincronização (/subscriptions/.../providers/Microsoft.App/jobs/<nome>).
                        Os botões das tarefas que leem o Azure (coleta, azure, agendador) passam a INICIAR esse job
                        (Jobs - Start, sem trocar a configuração dele) em vez de rodar aqui; o hub mostra as execuções.
                        Permissão do hub: "Container Apps Jobs Operator" só nesse job (feito pelo azure/nuvem/main.bicep).
  GRAFANA_PROXY=1       o hub repassa /grafana/... para o Grafana interno (que fica sem endereço público): o navegador
                        só fala com o hub, que está atrás do login do Microsoft Entra ID. O Grafana roda com
                        GF_SERVER_SERVE_FROM_SUB_PATH=true e GF_SERVER_ROOT_URL=https://<hub>/grafana/, e o hub usa
                        GRAFANA_URL=http://grafana/grafana e GRAFANA_URL_NAVEGADOR=/grafana.
  AGENTES_URL           endereço da API do Docker Agent (docker agent serve api), ex.: http://agentes:8080
  AGENTES_TOKEN         token Bearer dessa API (obrigatório fora do localhost, doc oficial do serve api)

Referências oficiais:
  https://learn.microsoft.com/azure/container-apps/jobs#start-a-job-execution-on-demand
  https://learn.microsoft.com/rest/api/resource-manager/containerapps/jobs/start
  https://learn.microsoft.com/azure/container-apps/authentication
  https://docs.docker.com/ai/docker-agent/features/api-server/
  https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/#serve_from_sub_path
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import azure_token  # noqa: E402

HOSTS_LOCAIS = {"localhost", "127.0.0.1", "[::1]"}
API_JOBS = "2025-07-01"
TAREFAS_NO_JOB = {"coleta", "azure", "agendador"}
AGENTES = ("finops", "documentacao")   # equipes que o chat oferece (os YAMLs de agents/)


def hosts_permitidos():
    extras = {h.strip().lower() for h in os.environ.get("HUB_HOSTS_PERMITIDOS", "").split(",") if h.strip()}
    return HOSTS_LOCAIS | extras


def arm():
    return os.environ.get("AZURE_ARM_URL", "https://management.azure.com")


# ------------------------------------------------------------------ Container Apps Job
def job():
    return os.environ.get("HUB_JOB_SINCRONIZAR") or None


def vai_para_o_job(tarefa):
    return bool(job()) and tarefa in TAREFAS_NO_JOB


def _arm(metodo, caminho):
    h = {"Authorization": f"Bearer {azure_token.token(azure_token.ARM)}"}
    if metodo == "POST":
        h["Content-Length"] = "0"
    req = urllib.request.Request(f"{arm()}{caminho}", method=metodo, headers=h, data=b"" if metodo == "POST" else None)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            corpo = r.read()
            return r.status, json.loads(corpo) if corpo.strip() else {}
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("error", {}).get("message", "")
        except ValueError:
            msg = ""
        raise RuntimeError(f"Azure respondeu HTTP {e.code} ao {'iniciar' if metodo == 'POST' else 'consultar'} o job"
                           + (f": {msg}" if msg else "")) from None


def iniciar_job():
    """Jobs - Start SEM corpo: roda a configuração gravada no job (não dá para trocar imagem, comando ou segredos
    por aqui, que é o risco apontado na doc para quem pode iniciar jobs)."""
    status, d = _arm("POST", f"{job()}/start?api-version={API_JOBS}")
    return d.get("name") or f"aceito (HTTP {status})"


def execucoes_job(n=5):
    if not job():
        return None
    try:
        _, d = _arm("GET", f"{job()}/executions?api-version={API_JOBS}")
    except (RuntimeError, azure_token.ErroToken) as e:
        return {"erro": str(e), "itens": []}
    itens = [{"nome": x.get("name"), "status": (x.get("properties") or {}).get("status"),
              "inicio": (x.get("properties") or {}).get("startTime"), "fim": (x.get("properties") or {}).get("endTime")}
             for x in d.get("value") or []]
    itens.sort(key=lambda x: x["inicio"] or "", reverse=True)
    return {"nome": job().rsplit("/", 1)[-1], "itens": itens[:n]}


# ------------------------------------------------------------------ Grafana atrás do hub
def grafana_proxy():
    return os.environ.get("GRAFANA_PROXY") == "1"


CABECALHOS_REPASSADOS = ("Accept", "Accept-Language", "Content-Type", "X-Grafana-Org-Id", "X-Grafana-Device-Id",
                         "X-Dashboard-Uid", "X-Panel-Id", "X-Datasource-Uid", "X-Plugin-Id", "X-Query-Group-Id")


def repassar_grafana(handler, base):
    """Repassa o pedido para o Grafana interno, sem cookies nem o login do Entra (o Grafana só tem o acesso anônimo
    de leitura). Só GET, HEAD e POST (as consultas dos painéis são POST /api/ds/query)."""
    corpo = None
    if handler.command == "POST":
        n = int(handler.headers.get("Content-Length") or 0)
        if n > 5_000_000:
            return handler._envia(413, "Pedido grande demais", "text/plain; charset=utf-8")
        corpo = handler.rfile.read(n)
    h = {k: handler.headers[k] for k in CABECALHOS_REPASSADOS if handler.headers.get(k)}
    origem = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(base))  # GRAFANA_URL pode terminar em /grafana
    req = urllib.request.Request(origem + handler.path, data=corpo, headers=h, method=handler.command)
    try:
        r = urllib.request.urlopen(req, timeout=60)
        codigo = r.status
    except urllib.error.HTTPError as e:
        r, codigo = e, e.code
    except urllib.error.URLError as e:
        return handler._envia(502, f"Grafana indisponível: {e.reason}", "text/plain; charset=utf-8")
    dados = r.read()
    handler.send_response(codigo)
    for k in ("Content-Type", "Cache-Control", "Location"):
        if r.headers.get(k):
            handler.send_header(k, r.headers[k])
    handler.send_header("Content-Length", str(len(dados)))
    handler.end_headers()
    if handler.command != "HEAD":
        handler.wfile.write(dados)


# ------------------------------------------------------------------ conversa com os agentes (docker agent serve api)
def agentes_url():
    return (os.environ.get("AGENTES_URL") or "").rstrip("/") or None


def _agentes(metodo, caminho, corpo=None, timeout=30):
    h = {"Content-Type": "application/json", "Accept": "application/json"}
    if os.environ.get("AGENTES_TOKEN"):
        h["Authorization"] = f"Bearer {os.environ['AGENTES_TOKEN']}"
    req = urllib.request.Request(f"{agentes_url()}{caminho}", method=metodo, headers=h,
                                 data=json.dumps(corpo).encode() if corpo is not None else None)
    return urllib.request.urlopen(req, timeout=timeout)


_CACHE_AGENTES = {"ate": 0.0, "valor": None}


def agentes_disponiveis():
    """Lista as equipes da API dos agentes (guardada por 30 s: o hub consulta o estado a cada poucos segundos)."""
    if _CACHE_AGENTES["valor"] is not None and time.time() < _CACHE_AGENTES["ate"]:
        return _CACHE_AGENTES["valor"]
    _CACHE_AGENTES["valor"] = _agentes_disponiveis()
    _CACHE_AGENTES["ate"] = time.time() + 30
    return _CACHE_AGENTES["valor"]


def _agentes_disponiveis():
    if not agentes_url():
        return {"ligado": False, "agentes": []}
    try:
        with _agentes("GET", "/api/agents", timeout=5) as r:
            lista = json.loads(r.read())
        return {"ligado": True, "agentes": [{"id": a["name"], "descricao": a.get("description", "")}
                                           for a in lista if a.get("name") in AGENTES]}
    except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
        return {"ligado": False, "agentes": [], "erro": f"API dos agentes indisponível: {getattr(e, 'reason', e)}"}


def nova_sessao():
    with _agentes("POST", "/api/sessions", {"title": "Conversa pelo hub"}) as r:
        return json.loads(r.read())["id"]


def conversar(agente, sessao, mensagem, escrever):
    """Manda a mensagem e repassa os eventos ao navegador, simplificados (uma linha JSON por evento):
    {"tipo": "texto", "texto": ...}  pedaço da resposta (juntar na ordem)
    {"tipo": "ferramenta", "nome": ...}  o agente chamou uma ferramenta (só as liberadas rodam sem perguntar)
    {"tipo": "recusada", "nome": ...}  ferramenta fora da lista liberada: o hub recusa (ex.: sincronizar_azure)
    {"tipo": "erro", "texto": ...}  /  {"tipo": "fim"}"""
    if agente not in AGENTES:
        escrever({"tipo": "erro", "texto": "agente desconhecido"})
        return
    try:
        with _agentes("POST", f"/api/sessions/{urllib.parse.quote(sessao)}/agent/{agente}",
                      {"messages": [{"role": "user", "content": mensagem}]}, timeout=600) as r:
            for bruto in r:
                linha = bruto.decode("utf-8", errors="replace").strip()
                if not linha.startswith("data:"):
                    continue
                try:
                    ev = json.loads(linha[5:])
                except ValueError:
                    continue
                tipo = ev.get("type")
                if tipo == "agent_choice" and ev.get("content"):
                    escrever({"tipo": "texto", "texto": ev["content"], "agente": ev.get("agent_name")})
                elif tipo == "tool_call":
                    escrever({"tipo": "ferramenta", "nome": ((ev.get("tool_call") or {}).get("function") or {}).get("name")})
                elif tipo == "tool_call_confirmation":
                    nome = ((ev.get("tool_call") or {}).get("function") or {}).get("name")
                    escrever({"tipo": "recusada", "nome": nome})
                    with _agentes("POST", f"/api/sessions/{urllib.parse.quote(sessao)}/resume",
                                  {"confirmation": "reject",
                                   "reason": "Ferramenta não liberada para uso pelo hub. Responda sem ela."}):
                        pass
                elif tipo == "error":
                    escrever({"tipo": "erro", "texto": str(ev.get("error") or ev.get("message") or "erro do agente")[:500]})
                elif tipo == "stream_stopped":
                    break
    except urllib.error.HTTPError as e:
        escrever({"tipo": "erro", "texto": f"A API dos agentes respondeu HTTP {e.code}"})
    except (urllib.error.URLError, OSError) as e:
        escrever({"tipo": "erro", "texto": f"API dos agentes indisponível: {getattr(e, 'reason', e)}"})
    escrever({"tipo": "fim"})
