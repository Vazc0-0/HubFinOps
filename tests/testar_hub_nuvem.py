"""Testa o hub no modo nuvem (tools/hub_nuvem.py) sem Azure, sem Grafana e sem modelo: tudo falso e local.

Servidores falsos, com os formatos da doc oficial (e os eventos SSE reais do docker agent serve api):
  - identidade gerenciada do Container Apps + Azure Resource Manager (Jobs - Start e lista de execuções);
  - Grafana interno (o hub repassa /grafana/...);
  - API dos agentes (docker agent serve api): sessões, agentes, SSE com texto, ferramenta e pedido de confirmação.
Confere que:
  1. o hub aceita o endereço do app (HUB_HOSTS_PERMITIDOS) e continua recusando qualquer outro Host;
  2. os botões das tarefas do Azure iniciam o job (POST start SEM corpo, com o token da identidade) em vez de rodar
     no container, registram "disparada" no histórico e o hub mostra as execuções do job;
  3. o Grafana é repassado sem cookies nem o login do Entra (o Grafana nunca recebe a sessão do usuário);
  4. a conversa: só com o cabeçalho da página, token Bearer na API dos agentes, texto em pedaços, ferramenta
     liberada aparece, ferramenta não liberada é RECUSADA (resume com "reject"), agente fora da lista é negado;
  5. sem as variáveis, nada muda (hub local).
Se o programa docker-agent existir na máquina, sobe a API de verdade (tools/servir_agentes.py) com um modelo falso
e confere que a conversa passa pelo hub de ponta a ponta.

Uso:  python tests/testar_hub_nuvem.py      Termina com "RESULTADO: HUB NA NUVEM CORRETO".
"""
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="hub-nuvem-"))
JOB = "/subscriptions/00000000-0000-4000-8000-000000000000/resourceGroups/rg-hubfinops/providers/Microsoft.App/jobs/job-sync"
TOKEN_AGENTES = secrets.token_hex(16)
HOST_APP = "hub.exemplo-123.brazilsouth.azurecontainerapps.io"
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
ok, falhas = 0, []
VISTO = {"arm": [], "grafana": [], "agentes": []}


def confere(cond, msg):
    global ok
    if cond:
        ok += 1
    else:
        falhas.append(msg)
    return cond


def servidor(classe):
    s = ThreadingHTTPServer(("127.0.0.1", 0), classe)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, f"http://127.0.0.1:{s.server_address[1]}"


class Base(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def envia(self, codigo, corpo, tipo="application/json"):
        b = corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def corpo(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""


class Arm(Base):
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == "/identidade":
            ok_h = self.headers.get("X-IDENTITY-HEADER") == "cab-mi" and q.get("resource") == "https://management.azure.com/"
            return self.envia(200 if ok_h else 401, {"access_token": "token-arm", "expires_on": "9999999999"})
        VISTO["arm"].append(("GET", u.path, self.headers.get("Authorization"), None))
        if u.path == f"{JOB}/executions" and self.headers.get("Authorization") == "Bearer token-arm":
            return self.envia(200, {"value": [
                {"name": "job-sync-aaa", "properties": {"status": "Succeeded", "startTime": "2026-12-01T06:00:00Z",
                                                        "endTime": "2026-12-01T06:03:00Z"}},
                {"name": "job-sync-bbb", "properties": {"status": "Running", "startTime": "2026-12-01T12:00:00Z"}}]})
        return self.envia(404, {"error": {"message": "não existe"}})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        corpo = self.corpo()
        VISTO["arm"].append(("POST", u.path, self.headers.get("Authorization"), corpo))
        if u.path == f"{JOB}/start" and self.headers.get("Authorization") == "Bearer token-arm":
            return self.envia(200, {"name": "job-sync-novo", "id": f"{JOB}/executions/job-sync-novo"})
        return self.envia(403, {"error": {"message": "sem permissão"}})


class Grafana(Base):
    def do_GET(self):
        VISTO["grafana"].append(("GET", self.path, dict(self.headers), b""))
        if self.path.startswith("/grafana/api/health"):
            return self.envia(200, {"database": "ok"})
        return self.envia(404, b"nao", "text/plain")

    def do_POST(self):
        corpo = self.corpo()
        VISTO["grafana"].append(("POST", self.path, dict(self.headers), corpo))
        return self.envia(200, {"results": {"A": {"eco": json.loads(corpo or b"{}")}}})


class Agentes(Base):
    """Imita o docker agent serve api: eventos copiados do servidor real (data: {json} por linha)."""

    def autorizado(self):
        return self.headers.get("Authorization") == f"Bearer {TOKEN_AGENTES}"

    def do_GET(self):
        VISTO["agentes"].append(("GET", self.path, self.headers.get("Authorization"), b""))
        if not self.autorizado():
            return self.envia(401, {"error": "unauthorized"})
        if self.path == "/api/agents":
            return self.envia(200, [{"name": "documentacao", "description": "Doc", "multi": True},
                                    {"name": "finops", "description": "FinOps", "multi": True},
                                    {"name": "teste_foundry", "description": "x", "multi": False}])
        return self.envia(404, {})

    def do_POST(self):
        corpo = self.corpo()
        VISTO["agentes"].append(("POST", self.path, self.headers.get("Authorization"), corpo))
        if not self.autorizado():
            return self.envia(401, {"error": "unauthorized"})
        if self.headers.get("Content-Type") != "application/json":
            return self.envia(415, {})
        if self.path == "/api/sessions":
            return self.envia(200, {"id": "sess-123", "title": json.loads(corpo).get("title")})
        if self.path.endswith("/resume"):
            return self.envia(200, {"message": "session resumed"})
        if self.path.startswith("/api/sessions/sess-123/agent/"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            evs = [{"type": "stream_started"},
                   {"type": "tool_call", "tool_call": {"id": "c1", "function": {"name": "ambientes_resumo"}}},
                   {"type": "tool_call_confirmation", "tool_call": {"id": "c2", "function": {"name": "sincronizar_azure"}}},
                   {"type": "agent_choice", "content": "Desenvolvimento vai ", "agent_name": "analista_ambientes"},
                   {"type": "agent_choice", "content": "estourar: 118,6% do orçamento.", "agent_name": "analista_ambientes"},
                   {"type": "stream_stopped", "reason": "normal"}]
            for ev in evs:
                self.wfile.write(f"data: {json.dumps(ev, ensure_ascii=False)}\n\n".encode())
                self.wfile.flush()
            return None
        return self.envia(404, {})


s_arm, ARM = servidor(Arm)
s_graf, GRAF = servidor(Grafana)
s_ag, AG = servidor(Agentes)
os.environ.update({"HUB_HOSTS_PERMITIDOS": HOST_APP, "HUB_JOB_SINCRONIZAR": JOB, "AZURE_ARM_URL": ARM,
                   "IDENTITY_ENDPOINT": f"{ARM}/identidade", "IDENTITY_HEADER": "cab-mi", "GRAFANA_URL": GRAF,
                   "GRAFANA_PROXY": "1", "GRAFANA_URL_NAVEGADOR": "/grafana", "AGENTES_URL": AG, "AGENTES_TOKEN": TOKEN_AGENTES,
                   "PILOTO_HISTORICO": str(TMP / "historico.jsonl")})
os.environ.pop("AZURE_CLIENT_ID", None)
sys.path.insert(0, str(ROOT / "tools"))
import historico  # noqa: E402
import hub  # noqa: E402
import hub_nuvem  # noqa: E402

historico.LOGS = TMP / "execucoes"
s_hub = ThreadingHTTPServer(("127.0.0.1", 0), hub.Hub)
threading.Thread(target=s_hub.serve_forever, daemon=True).start()
HUB = f"http://127.0.0.1:{s_hub.server_address[1]}"


def pede(caminho, metodo="GET", host=HOST_APP, corpo=None, cab=None):
    h = {"Host": host, **(cab or {})}
    dados = None
    if corpo is not None:
        dados = corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode()
        h.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(HUB + caminho, data=dados, method=metodo, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


# 1. endereços
confere(pede("/api/estado")[0] == 200, "endereço do app (HUB_HOSTS_PERMITIDOS) recusado")
confere(pede("/api/estado", host="localhost:8090")[0] == 200, "localhost deixou de funcionar")
confere(pede("/api/estado", host="site-de-fora.com")[0] == 403, "Host de fora aceito (DNS rebinding)")
confere(pede("/api/executar/testes", "POST", host="site-de-fora.com", cab={"X-Piloto-Hub": "1"})[0] == 403,
        "execução com Host de fora aceita")

# 2. job
est = json.loads(pede("/api/estado")[1])
por_id = {t["id"]: t for t in est["tarefas"]}
confere(all(por_id[t]["no_job"] and por_id[t]["indisponivel"] is None for t in ("coleta", "azure", "agendador")),
        "tarefas do Azure deviam ir para o job (e não aparecer como 'só no PC')")
confere(not por_id["testes"]["no_job"], "tarefa local foi mandada para o job")
J = est["nuvem"]["job"]
confere(J and J["nome"] == "job-sync" and [x["nome"] for x in J["itens"]] == ["job-sync-bbb", "job-sync-aaa"],
        f"execuções do job (mais recente primeiro): {J}")
confere(pede("/api/executar/azure", "POST")[0] == 403, "iniciar o job sem o cabeçalho da página foi aceito")
VISTO["arm"].clear()
codigo, corpo, _ = pede("/api/executar/azure", "POST", cab={"X-Piloto-Hub": "1"})
confere(codigo == 200 and json.loads(corpo)["iniciou"], f"executar azure: {codigo} {corpo}")
for _ in range(50):
    if any(h.get("status") == "disparada" for h in historico.ler()):
        break
    time.sleep(0.1)
starts = [v for v in VISTO["arm"] if v[0] == "POST"]
confere(len(starts) == 1 and starts[0][1] == f"{JOB}/start" and starts[0][3] == b"" and starts[0][2] == "Bearer token-arm",
        f"Jobs - Start sem corpo e com o token da identidade: {starts}")
disp = [h for h in historico.ler() if h.get("status") == "disparada"]
confere(disp and "job-sync-novo" in disp[0].get("resumo", "") and disp[0].get("origem") == "hub",
        f"histórico devia registrar o job disparado: {disp}")
confere(not (TMP / "execucoes").exists() or not any((TMP / "execucoes").iterdir()), "a tarefa do Azure rodou no container")
os.environ["HUB_JOB_SINCRONIZAR"] = JOB.replace("job-sync", "job-sem-permissao")
pede("/api/executar/coleta", "POST", cab={"X-Piloto-Hub": "1"})
for _ in range(50):
    if any(h.get("status") == "falhou" and "job" in h.get("resumo", "") for h in historico.ler()):
        break
    time.sleep(0.1)
confere(any(h.get("status") == "falhou" and "HTTP 403" in h.get("resumo", "") for h in historico.ler()),
        "erro ao iniciar o job (sem permissão) devia ir para o histórico")
os.environ["HUB_JOB_SINCRONIZAR"] = JOB

# 3. Grafana
codigo, corpo, _ = pede("/grafana/api/health", cab={"Cookie": "AppServiceAuthSession=segredo", "Authorization": "Bearer x"})
confere(codigo == 200 and json.loads(corpo)["database"] == "ok", f"GET /grafana repassado: {codigo}")
codigo, corpo, _ = pede("/grafana/api/ds/query", "POST", corpo={"queries": [1]},
                        cab={"Cookie": "AppServiceAuthSession=segredo", "X-Ms-Token-Aad-Id-Token": "tok"})
confere(codigo == 200 and json.loads(corpo)["results"]["A"]["eco"] == {"queries": [1]}, "POST /grafana/api/ds/query repassado")
vazou = [v for v in VISTO["grafana"] if {k.lower() for k in v[2]} & {"cookie", "authorization", "x-ms-token-aad-id-token"}]
confere(not vazou, f"sessão do usuário chegou ao Grafana: {vazou}")
confere(pede("/grafana/api/health", host="site-de-fora.com")[0] == 403, "/grafana com Host de fora aceito")
confere(est["grafana"]["url"] == "/grafana", "a página devia montar os painéis em /grafana")

# 4. conversa
d = json.loads(pede("/api/chat/agentes")[1])
confere(d["ligado"] and [a["id"] for a in d["agentes"]] == ["documentacao", "finops"], f"agentes oferecidos: {d}")
confere(pede("/api/chat/sessao", "POST")[0] == 403, "sessão sem o cabeçalho da página aceita")
codigo, corpo, _ = pede("/api/chat/sessao", "POST", cab={"X-Piloto-Hub": "1"})
sessao = json.loads(corpo).get("sessao") if codigo == 200 else None
confere(sessao == "sess-123", f"sessão: {codigo} {corpo}")
codigo, corpo, cab = pede("/api/chat/mensagem", "POST", corpo={"agente": "finops", "sessao": sessao, "mensagem": "Qual ambiente estoura?"},
                          cab={"X-Piloto-Hub": "1"})
evs = [json.loads(linha) for linha in corpo.decode().splitlines() if linha.strip()]
texto = "".join(e["texto"] for e in evs if e["tipo"] == "texto")
confere(codigo == 200 and "ndjson" in cab.get("Content-Type", ""), f"resposta da conversa: {codigo} {cab.get('Content-Type')}")
confere(texto == "Desenvolvimento vai estourar: 118,6% do orçamento.", f"texto juntado: {texto!r}")
confere({"tipo": "ferramenta", "nome": "ambientes_resumo"} in evs and {"tipo": "recusada", "nome": "sincronizar_azure"} in evs
        and evs[-1] == {"tipo": "fim"}, f"eventos: {evs}")
resume = [v for v in VISTO["agentes"] if v[1].endswith("/resume")]
confere(resume and json.loads(resume[0][3])["confirmation"] == "reject", f"ferramenta não liberada devia ser recusada: {resume}")
confere(all(v[2] == f"Bearer {TOKEN_AGENTES}" for v in VISTO["agentes"]), "pedido à API dos agentes sem o token")
envio = [v for v in VISTO["agentes"] if "/agent/" in v[1]][0]
confere(json.loads(envio[3]) == {"messages": [{"role": "user", "content": "Qual ambiente estoura?"}]}, f"corpo enviado: {envio[3]}")
codigo, corpo, _ = pede("/api/chat/mensagem", "POST", corpo={"agente": "teste_foundry", "sessao": sessao, "mensagem": "oi"},
                        cab={"X-Piloto-Hub": "1"})
confere(b"agente desconhecido" in corpo, "agente fora da lista devia ser negado")
confere(pede("/api/chat/mensagem", "POST", corpo={"agente": "finops", "sessao": "../x", "mensagem": "oi"},
             cab={"X-Piloto-Hub": "1"})[0] == 400, "sessão com caracteres estranhos aceita")
confere(pede("/api/chat/mensagem", "POST", corpo={"agente": "finops", "sessao": sessao, "mensagem": "oi"})[0] == 403,
        "mensagem sem o cabeçalho da página aceita")

# 5. sem as variáveis nada muda
for v in ("HUB_JOB_SINCRONIZAR", "AGENTES_URL", "GRAFANA_PROXY"):
    os.environ.pop(v)
confere(not hub_nuvem.vai_para_o_job("azure") and hub_nuvem.execucoes_job() is None, "sem HUB_JOB_SINCRONIZAR ainda vai para o job")
confere(pede("/api/chat/sessao", "POST", cab={"X-Piloto-Hub": "1"})[0] == 409, "sem AGENTES_URL a conversa devia estar desligada")
confere(pede("/grafana/api/health")[0] == 404, "sem GRAFANA_PROXY o hub não devia repassar o Grafana")
for p in ("hub_pagina.html",):
    html = (ROOT / "tools" / p).read_text(encoding="utf-8")
    confere('id="s-conversar"' in html and "/api/chat/mensagem" in html and "'X-Piloto-Hub':'1'" in html,
            "página de operação sem a tela de conversa")

# 6. opcional: API de verdade (docker-agent) com modelo falso
exe = shutil.which("docker-agent")
if exe:
    class Modelo(Base):
        def do_POST(self):
            self.corpo()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            t = "Resposta do modelo falso."
            for ev in ({"type": "response.created", "response": {"id": "r", "status": "in_progress", "output": []}},
                       {"type": "response.output_text.delta", "delta": t, "item_id": "m", "output_index": 0, "content_index": 0},
                       {"type": "response.completed", "response": {"id": "r", "status": "completed", "output": [
                           {"type": "message", "id": "m", "role": "assistant", "content": [{"type": "output_text", "text": t}]}],
                           "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}}}):
                self.wfile.write(f"event: {ev['type']}\ndata: {json.dumps(ev)}\n\n".encode())
    s_mod, MOD = servidor(Modelo)
    with socket.socket() as so:
        so.bind(("127.0.0.1", 0))
        porta = so.getsockname()[1]
    env = {**os.environ, "AGENTES_TOKEN": TOKEN_AGENTES, "AZURE_OPENAI_BASE_URL": MOD + "/openai/v1/",
           "AZURE_OPENAI_DEPLOYMENT": "gpt-5.4-mini", "AZURE_OPENAI_API_KEY": "chave-falsa", "AGENTES_SESSOES": str(TMP / "s.db")}
    proc = subprocess.Popen([sys.executable, str(ROOT / "tools" / "servir_agentes.py"), "--listen", f"0.0.0.0:{porta}"],
                            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    os.environ["AGENTES_URL"] = f"http://127.0.0.1:{porta}"
    hub_nuvem._CACHE_AGENTES["valor"] = None
    for _ in range(60):
        if hub_nuvem.agentes_disponiveis()["ligado"]:
            break
        hub_nuvem._CACHE_AGENTES["valor"] = None
        time.sleep(0.5)
    d = hub_nuvem.agentes_disponiveis()
    confere(d["ligado"] and {a["id"] for a in d["agentes"]} == {"finops", "documentacao"}, f"docker-agent de verdade: {d}")
    codigo, corpo, _ = pede("/api/chat/sessao", "POST", cab={"X-Piloto-Hub": "1"})
    sessao = json.loads(corpo).get("sessao")
    codigo, corpo, _ = pede("/api/chat/mensagem", "POST", corpo={"agente": "finops", "sessao": sessao, "mensagem": "oi"},
                            cab={"X-Piloto-Hub": "1"})
    evs = [json.loads(linha) for linha in corpo.decode().splitlines() if linha.strip()]
    confere("Resposta do modelo falso." in "".join(e.get("texto", "") for e in evs if e["tipo"] == "texto"),
            f"conversa de ponta a ponta com o docker-agent: {evs}")
    sem_token = urllib.request.Request(f"http://127.0.0.1:{porta}/api/agents")
    try:
        urllib.request.urlopen(sem_token, timeout=5)
        confere(False, "API dos agentes respondeu sem token")
    except urllib.error.HTTPError as e:
        confere(e.code == 401, f"API dos agentes sem token: {e.code}")
    proc.terminate()
    proc.wait(timeout=10)
    s_mod.shutdown()
else:
    print("(docker-agent não encontrado: pulei a parte com a API de verdade)")

for s in (s_hub, s_arm, s_graf, s_ag):
    s.shutdown()
shutil.rmtree(TMP, ignore_errors=True)
total = ok + len(falhas)
print(f"Hub no modo nuvem: {ok}/{total} verificações")
for f in falhas:
    print("  FALHOU:", f)
print("\nRESULTADO:", "HUB NA NUVEM CORRETO" if not falhas else f"REPROVADO ({len(falhas)} problema(s))")
sys.exit(0 if not falhas else 1)
