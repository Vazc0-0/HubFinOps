"""Testa a coleta de dados reais (tools/coletar_azure.py) contra um Azure FALSO, sem conta e sem rede.

Um servidor local faz o papel de quatro serviços, com as mesmas URLs, cabeçalhos e formatos da doc oficial:
  - endpoint da identidade gerenciada do Container Apps (IDENTITY_ENDPOINT + X-IDENTITY-HEADER);
  - Blob Storage com a exportação FOCUS (List Blobs em XML com NextMarker, manifest.json, partes CSV e CSV.gz);
  - Azure Resource Graph (POST com $skipToken);
  - Azure Monitor (métrica Percentage CPU, médias horárias).
A exportação falsa é feita a partir dos dados de demonstração (data/tenants), sem a coluna x_TenantId e com o formato
de cada serviço. O teste confere que:
  1. o token sai da identidade gerenciada, um para cada recurso (ARM e Storage), e nunca aparece na saída;
  2. por mês vale o manifest mais recente (uma execução antiga com dados errados é ignorada), só os N meses mais novos,
     partes .csv.gz descompactadas, assinatura fora do tenants.json ignorada;
  3. o inventário traz o ambiente certo em cada recurso, disco/IP/snapshot/VM no formato que as regras usam e a
     CPU P95 calculada das médias horárias;
  4. o FinOps por ambiente com os dados coletados dá EXATAMENTE o mesmo resultado que com os dados de demonstração
     (custos, previsão, orçamento, oportunidades e economia), ou seja, as regras funcionam igual com dado real;
  5. sem PILOTO_TENANTS_DIR, ou apontando para os dados de demonstração, a coleta se recusa a gravar.

Uso:  python tests/testar_coleta_azure.py      Termina com "RESULTADO: COLETA CORRETA".
"""
import csv
import gzip
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.parse
from datetime import datetime, timezone
from email.utils import format_datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "data" / "tenants"
TMP = Path(tempfile.mkdtemp(prefix="coleta-"))
SEGREDO_MI = "cabecalho-identidade-falso"
SUBS = {"sub-integracao-prd": "a1a1a1a1-0000-4000-8000-000000000001", "sub-integracao-dev": "b2b2b2b2-0000-4000-8000-000000000002",
        "sub-integracao-hml": "c3c3c3c3-0000-4000-8000-000000000003"}
ENTRA = "99999999-9999-4999-8999-999999999999"  # o tenant do Entra ID é o mesmo para todas as assinaturas
CONTAINER, PREFIXO = "custos", "focus/export-focus"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
ok, falhas = 0, []


def confere(cond, msg):
    global ok
    if cond:
        ok += 1
    else:
        falhas.append(msg)
    return cond


# ------------------------------------------------------------------ dados da exportação falsa
def montar_exportacao():
    """{nome do blob: (bytes, última modificação)} a partir de data/tenants/focus_tenants.csv."""
    with (DEMO / "focus_tenants.csv").open(encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    colunas = [c for c in linhas[0] if c not in ("x_TenantId", "x_TenantNome")]
    por_mes = {}
    for r in linhas:
        r = {c: r[c] for c in colunas}
        r["SubAccountId"] = "/subscriptions/" + SUBS[r["SubAccountName"]]
        r["ResourceId"] = r["ResourceId"].replace(r["ResourceId"].split("/")[2], SUBS[r["SubAccountName"]])
        por_mes.setdefault(r["ChargePeriodStart"][:7], []).append(r)
    # assinatura que não é de nenhum ambiente do tenants.json: tem que ficar de fora
    intrusa = dict(por_mes["2026-10"][0], SubAccountId="/subscriptions/d4d4d4d4-0000-4000-8000-000000000004",
                   SubAccountName="sub-outra-area", ResourceName="vm-de-outra-area", EffectiveCost="999")
    por_mes["2026-10"].append(intrusa)

    def csv_de(rs):
        b = io.StringIO()
        w = csv.DictWriter(b, fieldnames=colunas)
        w.writeheader()
        w.writerows(rs)
        return b.getvalue().encode("utf-8")

    blobs, hora = {}, datetime(2026, 11, 20, 6, tzinfo=timezone.utc)
    meses = {"2026-07": "20260701-20260731", "2026-08": "20260801-20260831", "2026-09": "20260901-20260930",
             "2026-10": "20261001-20261031", "2026-11": "20261101-20261130"}
    por_mes["2026-07"] = [dict(por_mes["2026-08"][0], ChargePeriodStart="2026-07-15T00:00:00Z", EffectiveCost="5000")]
    for mes, pasta in meses.items():
        rs = por_mes[mes]
        base = f"{PREFIXO}/{pasta}/run-novo"
        partes = []
        for i, pedaco in enumerate((rs[: len(rs) // 2], rs[len(rs) // 2:])):  # duas partes por mês, como o particionamento
            gz = mes == "2026-09" and i == 1  # uma parte compactada (Gzip)
            nome = f"{base}/part_{i}_0001.csv" + (".gz" if gz else "")
            blobs[nome] = (gzip.compress(csv_de(pedaco)) if gz else csv_de(pedaco), hora)
            partes.append({"blobName": " " + nome, "byteCount": 1, "dataRowCount": len(pedaco)})  # espaço como no exemplo da doc
        blobs[f"{base}/manifest.json"] = (json.dumps({"manifestVersion": "2024-04-01", "dataRowCount": len(rs),
                                                      "blobs": partes}).encode(), hora)
        # execução mais antiga do mesmo mês (sem "overwrite"): dados errados, não podem ser usados
        velho = f"{PREFIXO}/{pasta}/run-velho"
        blobs[f"{velho}/part_0_0001.csv"] = (csv_de([dict(rs[0], EffectiveCost="77777")]), hora.replace(day=1))
        blobs[f"{velho}/manifest.json"] = (json.dumps({"blobs": [{"blobName": f"{velho}/part_0_0001.csv"}]}).encode(),
                                          hora.replace(day=1))
    blobs["outra-coisa/20261101-20261130/x/manifest.json"] = (b"{}", hora)  # fora do prefixo
    return blobs


def montar_inventario():
    """Itens no formato do Resource Graph (properties completas, managedBy no topo, tenant do Entra)."""
    demo = json.loads((DEMO / "inventario.json").read_text(encoding="utf-8"))
    nome_sub = {t["assinaturas"][k]: t for t in json.loads((DEMO / "tenants.json").read_text(encoding="utf-8"))
                for k in t["assinaturas"]}
    por_tenant = {t["id"]: SUBS[n] for n, t in nome_sub.items()}
    itens, cpu = [], {}
    for x in demo:
        sub = por_tenant[x["tenantId"]]
        p = dict(x.get("properties") or {})
        item = {"id": x["id"].replace(x["id"].split("/")[2], sub).upper(), "name": x["name"], "type": x["type"].upper(),
                "tenantId": ENTRA, "subscriptionId": sub, "resourceGroup": x["resourceGroup"].upper(), "tags": x["tags"],
                "managedBy": None, "properties": {"provisioningState": "Succeeded"}}
        if "managedBy" in p and p["managedBy"]:
            item["managedBy"] = f"/subscriptions/{sub}/resourceGroups/rg/providers/Microsoft.Compute/virtualMachines/{p['managedBy']}"
        if "diskState" in p:
            item["properties"]["diskState"] = p["diskState"]
        if "ipConfiguration" in p and p["ipConfiguration"]:
            item["properties"]["ipConfiguration"] = p["ipConfiguration"]
        if "timeCreated" in p:
            item["properties"]["timeCreated"] = p["timeCreated"]
        if "hardwareProfile" in p:
            item["properties"]["hardwareProfile"] = p["hardwareProfile"]
        if x.get("metricas"):
            cpu[item["id"].lower()] = x["metricas"]["Percentage CPU"]["valor"]
        itens.append(item)
    itens.append({**itens[0], "id": "/subscriptions/d4d4d4d4-0000-4000-8000-000000000004/x", "name": "de-outra-area",
                  "subscriptionId": "d4d4d4d4-0000-4000-8000-000000000004"})
    return itens, cpu


BLOBS = montar_exportacao()
GRAPH, CPU = montar_inventario()
PEDIDOS = []


class AzureFalso(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _envia(self, codigo, corpo, tipo="application/json"):
        b = corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _token_ok(self, recurso):
        return self.headers.get("Authorization") == f"Bearer token-{recurso}"

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        PEDIDOS.append(("GET", u.path, q, dict(self.headers)))
        if u.path == "/identidade":
            if self.headers.get("X-IDENTITY-HEADER") != SEGREDO_MI or q.get("api-version") != "2019-08-01":
                return self._envia(401, {"erro": "cabeçalho"})
            nome = {"https://management.azure.com/": "arm", "https://storage.azure.com/": "storage"}[q["resource"]]
            return self._envia(200, {"access_token": f"token-{nome}", "expires_on": "9999999999", "token_type": "Bearer"})
        if u.path.startswith("/blob/"):
            if not self._token_ok("storage") or not self.headers.get("x-ms-version"):
                return self._envia(403, b"AuthorizationFailure", "application/xml")
            resto = urllib.parse.unquote(u.path[len("/blob/"):])
            if resto == CONTAINER and q.get("comp") == "list":
                nomes = sorted(n for n in BLOBS if n.startswith(q.get("prefix", "")))
                ini = int(q.get("marker") or 0)
                pagina = nomes[ini:ini + 7]
                prox = str(ini + 7) if ini + 7 < len(nomes) else ""
                xml = "<?xml version='1.0' encoding='utf-8'?><EnumerationResults><Blobs>" + "".join(
                    f"<Blob><Name>{n}</Name><Properties><Last-Modified>{format_datetime(BLOBS[n][1], usegmt=True)}"
                    "</Last-Modified></Properties></Blob>" for n in pagina)
                xml += f"</Blobs><NextMarker>{prox}</NextMarker></EnumerationResults>"
                return self._envia(200, xml.encode(), "application/xml")
            nome = resto[len(CONTAINER) + 1:]
            if nome in BLOBS:
                return self._envia(200, BLOBS[nome][0], "application/octet-stream")
            return self._envia(404, b"BlobNotFound", "application/xml")
        if u.path.endswith("/providers/Microsoft.Insights/metrics"):
            if not self._token_ok("arm"):
                return self._envia(401, {})
            vm = u.path[: -len("/providers/Microsoft.Insights/metrics")].lower()
            if q.get("metricnames") != "Percentage CPU" or q.get("aggregation") != "Average" or q.get("interval") != "PT1H":
                return self._envia(400, {"erro": "consulta"})
            v = CPU.get(vm, 50.0)
            dados = [{"timeStamp": f"t{i}", "average": (v if i % 20 else v * 0.5)} for i in range(336)]  # P95 = v
            dados.append({"timeStamp": "sem-dado"})
            return self._envia(200, {"value": [{"name": {"value": "Percentage CPU"}, "timeseries": [{"data": dados}]}]})
        return self._envia(404, {"erro": u.path})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        corpo = json.loads(self.rfile.read(n) or b"{}")
        PEDIDOS.append(("POST", u.path, corpo, dict(self.headers)))
        if u.path == "/providers/Microsoft.ResourceGraph/resources" and self._token_ok("arm"):
            if corpo.get("options", {}).get("resultFormat") != "objectArray":
                return self._envia(400, {"erro": "formato"})
            pedidas = set(corpo["subscriptions"])
            todos = [i for i in GRAPH if i["subscriptionId"] in pedidas]
            ini = int(corpo["options"].get("$skipToken") or 0)
            resp = {"totalRecords": len(todos), "count": len(todos[ini:ini + 7]), "data": todos[ini:ini + 7]}
            if ini + 7 < len(todos):
                resp["$skipToken"] = str(ini + 7)
            return self._envia(200, resp)
        return self._envia(404, {"erro": u.path})


srv = ThreadingHTTPServer(("127.0.0.1", 0), AzureFalso)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
REAIS = TMP / "reais"
REAIS.mkdir()
tenants = json.loads((DEMO / "tenants.json").read_text(encoding="utf-8"))
for t in tenants:
    t["ids_assinatura"] = [SUBS[n] for n in t["assinaturas"].values()]
(REAIS / "tenants.json").write_text(json.dumps(tenants, ensure_ascii=False), encoding="utf-8")
shutil.copy(DEMO / "acoes.json", REAIS / "acoes.json")
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "IDENTITY_ENDPOINT": f"{BASE}/identidade", "IDENTITY_HEADER": SEGREDO_MI,
       "AZURE_ARM_URL": BASE, "COLETA_BLOB_URL": BASE + "/blob", "COLETA_CONTA": "stfinops", "COLETA_CONTAINER": CONTAINER,
       "COLETA_PREFIXO": PREFIXO, "COLETA_MESES": "4", "PILOTO_TENANTS_DIR": str(REAIS)}
ENV.pop("AZURE_CLIENT_ID", None)


def coleta(*args, **extra):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "coletar_azure.py"), *args], capture_output=True, text=True,
                       encoding="utf-8", env={**ENV, **extra}, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr


# 1-2. FOCUS
codigo, saida = coleta("tudo")
confere(codigo == 0 and "RESULTADO: COLETA OK" in saida, f"coleta tudo: {saida[-600:]}")
confere("token-" not in saida and SEGREDO_MI not in saida, "token ou cabeçalho da identidade apareceu na saída")
identidade = [p for p in PEDIDOS if p[1] == "/identidade"]
confere({p[2]["resource"] for p in identidade} == {"https://management.azure.com/", "https://storage.azure.com/"}
        and len(identidade) == 2, f"um token por recurso, reaproveitado: {[p[2]['resource'] for p in identidade]}")
confere(all({k.lower() for k in p[3]} >= {"x-ms-version"} for p in PEDIDOS if p[1].startswith("/blob/")), "pedido ao Blob sem x-ms-version")
baixados = {urllib.parse.unquote(p[1]) for p in PEDIDOS if p[1].startswith("/blob/") and "comp" not in p[2]}
confere(not any("run-velho" in b for b in baixados), f"leu a execução antiga do mês: {sorted(b for b in baixados if 'velho' in b)}")
confere(not any("20260701" in b for b in baixados), "leu um mês além de COLETA_MESES")
with (REAIS / "focus_tenants.csv").open(encoding="utf-8") as f:
    coletado = list(csv.DictReader(f))
with (DEMO / "focus_tenants.csv").open(encoding="utf-8") as f:
    demo = list(csv.DictReader(f))
confere(len(coletado) == len(demo), f"linhas: coletadas {len(coletado)}, demonstração {len(demo)}")
confere(not any(r["SubAccountName"] == "sub-outra-area" for r in coletado), "assinatura fora do tenants.json entrou")
confere({(r["x_TenantId"], r["SubAccountName"]) for r in coletado} == {(r["x_TenantId"], r["SubAccountName"]) for r in demo},
        "ambiente (x_TenantId) de cada assinatura diferente da demonstração")
confere(abs(sum(float(r["EffectiveCost"]) for r in coletado) - sum(float(r["EffectiveCost"]) for r in demo)) < 0.01,
        "soma do custo diferente da demonstração")
confere("sub-outra-area" in saida, "a saída devia avisar da assinatura ignorada")

# 3. inventário
inv = json.loads((REAIS / "inventario.json").read_text(encoding="utf-8"))
lista_demo = json.loads((DEMO / "inventario.json").read_text(encoding="utf-8"))
inv_demo = {x["name"]: x for x in lista_demo}
confere(len(inv) == len(lista_demo) and {x["name"] for x in inv} == set(inv_demo), f"recursos: {len(inv)} × {len(lista_demo)}")
por_nome = {x["name"]: x for x in inv}
confere(all(por_nome[n]["tenantId"] == inv_demo[n]["tenantId"] for n in inv_demo), "tenantId não virou o ambiente do tenants.json")
for n, d in inv_demo.items():
    p, pd = por_nome[n]["properties"], d.get("properties") or {}
    if "diskState" in pd:
        confere(p.get("diskState") == pd["diskState"] and p.get("managedBy") == pd.get("managedBy"), f"disco {n}: {p}")
    if "ipConfiguration" in pd:
        confere("ipConfiguration" in p and bool(p["ipConfiguration"]) == bool(pd["ipConfiguration"]), f"IP {n}: {p}")
    if d.get("metricas"):
        confere(por_nome[n].get("metricas") == d["metricas"], f"CPU P95 de {n}: {por_nome[n].get('metricas')} × {d['metricas']}")
graph = [p for p in PEDIDOS if p[1] == "/providers/Microsoft.ResourceGraph/resources"]
confere(len(graph) >= 2 and sorted(graph[0][2]["subscriptions"]) == sorted(SUBS.values()),
        f"Resource Graph: paginação ($skipToken) e só as assinaturas dos ambientes ({len(graph)} pedidos)")

# 4. FinOps igual com os dados coletados
sys.path.insert(0, str(ROOT / "tools"))
import finops_tenants as ft  # noqa: E402


def resultado(pasta):
    ft.PASTA = pasta
    return {a["nome"]: {k: a[k] for k in ("custo_ultimos_30_dias", "previsao_mes", "pct_orcamento", "estoura_orcamento",
                                          "economia_potencial_mensal", "economia_realizada_mensal", "cobertura_tags_pct")}
            | {"oportunidades": [(o["recurso"], o["tipo"], o["economia_mensal"]) for o in a["oportunidades"]]}
            for a in ft.analisar_todos(ft.carregar())}


a_demo, a_real = resultado(DEMO), resultado(REAIS)
confere(a_demo == a_real, "FinOps com os dados coletados diferente da demonstração:\n"
        + "\n".join(f"   {k}: {a_demo[k]} × {a_real.get(k)}" for k in a_demo if a_demo[k] != a_real.get(k)))
confere(any(o for v in a_real.values() for o in v["oportunidades"]), "nenhuma oportunidade encontrada com os dados coletados")

# 5. proteções
codigo, saida = coleta("focus", PILOTO_TENANTS_DIR="")
confere(codigo == 1 and "PILOTO_TENANTS_DIR" in saida, "sem PILOTO_TENANTS_DIR devia recusar")
codigo, saida = coleta("focus", PILOTO_TENANTS_DIR=str(DEMO))
confere(codigo == 1 and "demonstração" in saida, "apontando para data/tenants devia recusar")
codigo, saida = coleta("focus", IDENTITY_HEADER="errado")
confere(codigo == 1 and "identidade gerenciada recusou" in saida, f"identidade recusada: {saida[-300:]}")
codigo, saida = coleta("status")
confere(codigo == 0 and "COLETA CONFIGURADA" in saida and "identidade gerenciada" in saida, f"status: {saida}")

srv.shutdown()
shutil.rmtree(TMP, ignore_errors=True)
total = ok + len(falhas)
print(f"Teste da coleta de dados reais (Azure falso): {ok}/{total} verificações")
for f in falhas:
    print("  FALHOU:", f)
print("\nRESULTADO:", "COLETA CORRETA" if not falhas else f"REPROVADO ({len(falhas)} problema(s))")
sys.exit(0 if not falhas else 1)
