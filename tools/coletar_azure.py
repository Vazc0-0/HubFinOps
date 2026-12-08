"""Coleta dados REAIS do Azure (somente leitura) para o FinOps por ambiente (tools/finops_tenants.py).

Comandos (na raiz do projeto):
  python tools/coletar_azure.py focus        exportação FOCUS do Cost Management (blob) -> <pasta>/focus_tenants.csv
  python tools/coletar_azure.py inventario   Azure Resource Graph + CPU das VMs (Azure Monitor) -> <pasta>/inventario.json
  python tools/coletar_azure.py tudo         os dois, nessa ordem
  python tools/coletar_azure.py status       mostra a configuração (sem token, sem rede)

Pasta de saída: PILOTO_TENANTS_DIR (obrigatória). A coleta nunca grava em data/tenants (dados de demonstração).
Nessa pasta tem que existir o tenants.json escrito por você: ambientes, orçamento mensal e as assinaturas de
cada ambiente (nome em "assinaturas" e, de preferência, o id em "ids_assinatura"). Modelo: azure/nuvem/tenants.exemplo.json.
Cada linha de custo e cada recurso recebem o "id" do ambiente dono da assinatura (x_TenantId / tenantId): é isso
que mantém os ambientes separados nos relatórios. Assinatura que não está no tenants.json fica de fora.

Configuração (variáveis de ambiente; no PC também pode ser config/coleta.json, fora do Git):
  COLETA_CONTA       conta de armazenamento que recebe a exportação FOCUS
  COLETA_CONTAINER   container da exportação
  COLETA_PREFIXO     StorageDirectory/ExportName da exportação (o caminho antes de [AAAAMMDD-AAAAMMDD])
  COLETA_MESES       quantos meses mais recentes ler (padrão 3: mês atual + 2, para comparar com o mês anterior)

Autenticação: tools/azure_token.py (identidade gerenciada na nuvem; az login no PC). Permissões, todas de leitura:
  Storage Blob Data Reader no container da exportação; Reader nas assinaturas (Resource Graph e métricas).
Criar a exportação FOCUS é feito uma vez por quem administra o Cost Management (fora deste projeto).

Como a exportação é lida (doc oficial): cada execução grava StorageDirectory/ExportName/[AAAAMMDD-AAAAMMDD]/[RunID]/
com as partes e um manifest.json que lista todas elas ("blobs"[].blobName). Por mês, vale o manifest mais recente;
as partes são juntadas (CSV ou CSV com Gzip; Parquet não é lido, escolha CSV ao criar a exportação).

Referências oficiais:
  https://learn.microsoft.com/azure/cost-management-billing/costs/tutorial-improved-exports
  https://learn.microsoft.com/rest/api/storageservices/list-blobs
  https://learn.microsoft.com/rest/api/storageservices/authorize-with-azure-active-directory
  https://learn.microsoft.com/azure/governance/resource-graph/concepts/work-with-data
  https://learn.microsoft.com/rest/api/monitor/metrics/list
Termina com "RESULTADO: ..." (COLETA OK, COLETA SEM CONFIGURAÇÃO ou ERRO NA COLETA).
"""
import csv
import gzip
import io
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import azure_token  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEMO = (ROOT / "data" / "tenants").resolve()
CONFIG = ROOT / "config" / "coleta.json"
ARM = os.environ.get("AZURE_ARM_URL", "https://management.azure.com")       # trocado só nos testes
BLOB = os.environ.get("COLETA_BLOB_URL", "https://{conta}.blob.core.windows.net")  # trocado só nos testes
VERSAO_STORAGE = "2021-08-06"   # Microsoft Entra ID exige 2017-11-09 ou mais nova
API_GRAPH = "2021-03-01"
API_METRICAS = "2018-01-01"
DIAS_CPU = 14
MAX_VMS = int(os.environ.get("COLETA_MAX_VMS", "300"))
COLUNAS = ["BilledCost", "EffectiveCost", "ListCost", "BillingCurrency", "BillingPeriodStart", "BillingPeriodEnd",
           "ChargeCategory", "ChargeDescription", "ChargePeriodStart", "ChargePeriodEnd", "ConsumedQuantity",
           "ConsumedUnit", "PricingCategory", "ProviderName", "PublisherName", "RegionId", "RegionName", "ResourceId",
           "ResourceName", "ResourceType", "ServiceCategory", "ServiceName", "SubAccountId", "SubAccountName", "Tags",
           "x_BilledCostInUsd", "x_ResourceGroupName", "x_ResourceType", "x_SkuMeterCategory", "x_TenantId",
           "x_TenantNome"]
CONSULTA = ("resources | project id, name, type, tenantId, subscriptionId, resourceGroup, tags, managedBy, "
            "properties | order by id asc")


class ErroColeta(Exception):
    pass


# ------------------------------------------------------------------ configuração
def config():
    c = json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}
    for chave, var in (("conta", "COLETA_CONTA"), ("container", "COLETA_CONTAINER"), ("prefixo", "COLETA_PREFIXO"),
                       ("meses", "COLETA_MESES")):
        if os.environ.get(var):
            c[chave] = os.environ[var]
    c["meses"] = int(c.get("meses") or 3)
    c["prefixo"] = (c.get("prefixo") or "").strip("/")
    return c


def pasta():
    if not os.environ.get("PILOTO_TENANTS_DIR"):
        raise ErroColeta("Defina PILOTO_TENANTS_DIR (pasta dos dados reais, fora do Git). "
                         "A coleta não grava por cima dos dados de demonstração.")
    p = Path(os.environ["PILOTO_TENANTS_DIR"]).resolve()
    if p == DEMO:
        raise ErroColeta("PILOTO_TENANTS_DIR aponta para data/tenants (demonstração): use outra pasta.")
    if not (p / "tenants.json").exists():
        raise ErroColeta(f"Falta {p / 'tenants.json'} (ambientes, orçamento e assinaturas). "
                         "Copie azure/nuvem/tenants.exemplo.json e preencha.")
    return p


def mapa_assinaturas(tenants):
    """(id ou nome da assinatura, em minúsculas) -> tenant do tenants.json."""
    m = {}
    for t in tenants:
        for nome in (t.get("assinaturas") or {}).values():
            m[str(nome).lower()] = t
        for sid in t.get("ids_assinatura") or []:
            m[str(sid).lower()] = t
    return m


def _id_assinatura(texto):
    r = re.search(r"/subscriptions/([^/]+)", texto or "", re.I)
    return (r.group(1) if r else (texto or "")).lower()


# ------------------------------------------------------------------ HTTP
def _pedido(url, recurso, metodo="GET", corpo=None, cabecalhos=None):
    h = {"Authorization": f"Bearer {azure_token.token(recurso)}", **(cabecalhos or {})}
    dados = None
    if corpo is not None:
        dados = json.dumps(corpo).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=dados, headers=h, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        corpo_erro = e.read().decode("utf-8", errors="replace")[:300]
        dica = {401: "token recusado", 403: "sem permissão de leitura (veja as funções no cabeçalho do arquivo)",
                404: "não encontrado (confira conta, container, prefixo ou assinatura)"}.get(e.code, "")
        raise ErroColeta(f"HTTP {e.code} em {url.split('?')[0]} {('- ' + dica) if dica else ''}: {corpo_erro}") from None
    except urllib.error.URLError as e:
        raise ErroColeta(f"Sem conexão com {url.split('?')[0]}: {e.reason}") from None


def _blob_url(c, nome=""):
    base = BLOB.format(conta=c["conta"]).rstrip("/")
    return f"{base}/{c['container']}" + (f"/{urllib.parse.quote(nome)}" if nome else "")


def listar_blobs(c, prefixo):
    """List Blobs com paginação (NextMarker): [(nome, última modificação)]."""
    itens, marcador = [], ""
    while True:
        q = {"restype": "container", "comp": "list", "prefix": prefixo}
        if marcador:
            q["marker"] = marcador
        xml = _pedido(_blob_url(c) + "?" + urllib.parse.urlencode(q), azure_token.STORAGE,
                      cabecalhos={"x-ms-version": VERSAO_STORAGE})
        raiz = ET.fromstring(xml)
        for b in raiz.iter("Blob"):
            itens.append((b.findtext("Name"), b.findtext("Properties/Last-Modified") or ""))
        marcador = raiz.findtext("NextMarker") or ""
        if not marcador:
            return itens


def baixar_blob(c, nome):
    return _pedido(_blob_url(c, nome), azure_token.STORAGE, cabecalhos={"x-ms-version": VERSAO_STORAGE})


# ------------------------------------------------------------------ FOCUS
def _quando(texto):
    try:
        return datetime.strptime(texto, "%a, %d %b %Y %H:%M:%S GMT")
    except ValueError:
        return datetime.min


def manifests_por_mes(c):
    """Para cada pasta de mês [AAAAMMDD-AAAAMMDD], o manifest.json mais recente; só os N meses mais novos."""
    prefixo = (c["prefixo"] + "/") if c["prefixo"] else ""
    por_mes = {}
    for nome, modificado in listar_blobs(c, prefixo):
        if not nome.endswith("manifest.json"):
            continue
        m = re.search(r"(\d{8}-\d{8})", nome[len(prefixo):])
        if not m:
            continue
        atual = por_mes.get(m.group(1))
        if not atual or _quando(modificado) > _quando(atual[1]):
            por_mes[m.group(1)] = (nome, modificado)
    meses = sorted(por_mes)[-c["meses"]:]
    return [(mes, por_mes[mes][0]) for mes in meses]


def _linhas_da_parte(nome, conteudo):
    if nome.lower().endswith(".parquet"):
        raise ErroColeta("A exportação está em Parquet: este projeto lê CSV (sem compressão ou Gzip). "
                         "Crie a exportação FOCUS com formato CSV.")
    if nome.lower().endswith(".gz") or conteudo[:2] == b"\x1f\x8b":
        conteudo = gzip.decompress(conteudo)
    return csv.DictReader(io.StringIO(conteudo.decode("utf-8-sig")))


def coletar_focus(c, destino, tenants):
    if not all(c.get(k) for k in ("conta", "container")):
        raise ErroColeta("Falta COLETA_CONTA e COLETA_CONTAINER (e normalmente COLETA_PREFIXO).")
    mapa = mapa_assinaturas(tenants)
    manifests = manifests_por_mes(c)
    if not manifests:
        raise ErroColeta(f"Nenhum manifest.json em {c['container']}/{c['prefixo']}: a exportação já rodou? "
                         "(a primeira execução pode levar até 24 h)")
    saida, ignoradas, por_tenant = [], defaultdict(float), defaultdict(float)
    for mes, nome_manifest in manifests:
        manifest = json.loads(baixar_blob(c, nome_manifest))
        partes = [b["blobName"].strip() for b in manifest.get("blobs") or []]
        print(f"  {mes}: {len(partes)} parte(s) ({manifest.get('dataRowCount', '?')} linhas no manifest)")
        for parte in partes:
            for r in _linhas_da_parte(parte, baixar_blob(c, parte)):
                t = mapa.get(_id_assinatura(r.get("SubAccountId"))) or mapa.get((r.get("SubAccountName") or "").lower())
                custo = float(r.get("EffectiveCost") or 0)
                if not t:
                    ignoradas[r.get("SubAccountName") or r.get("SubAccountId") or "(sem assinatura)"] += custo
                    continue
                r = {k: r.get(k, "") for k in COLUNAS}
                r["EffectiveCost"] = r["EffectiveCost"] or "0"
                r["Tags"] = r["Tags"] or "{}"
                r["x_ResourceType"] = (r["x_ResourceType"] or r["ResourceType"] or "").lower()
                r["x_ResourceGroupName"] = r["x_ResourceGroupName"] or _rg(r["ResourceId"])
                r["ResourceName"] = r["ResourceName"] or (r["ResourceId"].rsplit("/", 1)[-1] if r["ResourceId"] else "")
                r["x_TenantId"], r["x_TenantNome"] = t["id"], t["nome"]
                if not r["ResourceName"] or not r["ChargePeriodStart"]:
                    continue
                saida.append(r)
                por_tenant[t["nome"]] += custo
    if not saida:
        raise ErroColeta("A exportação não tem linhas das assinaturas do tenants.json "
                         f"(assinaturas vistas: {', '.join(sorted(ignoradas)) or 'nenhuma'}).")
    tmp = destino / "focus_tenants.csv.tmp"
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS)
        w.writeheader()
        w.writerows(saida)
    tmp.replace(destino / "focus_tenants.csv")  # troca de uma vez: o hub nunca lê um arquivo pela metade
    for nome, v in sorted(por_tenant.items()):
        print(f"  {nome}: {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
    if ignoradas:
        print(f"  fora do tenants.json (ignoradas): {', '.join(sorted(ignoradas))}")
    return len(saida)


def _rg(resource_id):
    r = re.search(r"/resourcegroups/([^/]+)", resource_id or "", re.I)
    return r.group(1).lower() if r else ""


# ------------------------------------------------------------------ inventário
def consultar_graph(assinaturas):
    itens, pular = [], None
    while True:
        opcoes = {"resultFormat": "objectArray", "$top": 1000}
        if pular:
            opcoes["$skipToken"] = pular
        d = json.loads(_pedido(f"{ARM}/providers/Microsoft.ResourceGraph/resources?api-version={API_GRAPH}",
                               azure_token.ARM, "POST", {"subscriptions": assinaturas, "query": CONSULTA,
                                                         "options": opcoes}))
        itens += d.get("data") or []
        pular = d.get("$skipToken")
        if not pular:
            return itens


def cpu_p95(vm_id, fim):
    """P95 das médias horárias de 'Percentage CPU' nos últimos 14 dias (Azure Monitor só agrega média/máx/mín)."""
    inicio = fim - timedelta(days=DIAS_CPU)
    q = urllib.parse.urlencode({"api-version": API_METRICAS, "metricnames": "Percentage CPU", "aggregation": "Average",
                                "interval": "PT1H", "timespan": f"{inicio:%Y-%m-%dT%H:%M:%SZ}/{fim:%Y-%m-%dT%H:%M:%SZ}"})
    d = json.loads(_pedido(f"{ARM}{vm_id}/providers/Microsoft.Insights/metrics?{q}", azure_token.ARM))
    valores = sorted(p["average"] for m in d.get("value") or [] for s in m.get("timeseries") or []
                     for p in s.get("data") or [] if p.get("average") is not None)
    if not valores:
        return None
    return round(valores[min(len(valores) - 1, max(0, -(-95 * len(valores) // 100) - 1))], 1)  # posição mais próxima


def _propriedades(tipo, item):
    p = item.get("properties") or {}
    if tipo == "microsoft.compute/disks":
        dono = item.get("managedBy") or ""
        return {"diskState": p.get("diskState"), "managedBy": dono.rsplit("/", 1)[-1] if dono else None}
    if tipo == "microsoft.network/publicipaddresses":
        return {"ipConfiguration": p.get("ipConfiguration")}  # sem a chave = não associado (regra ip_orfao)
    if tipo == "microsoft.compute/snapshots":
        return {"timeCreated": p.get("timeCreated")}
    if tipo == "microsoft.compute/virtualmachines":
        return {"hardwareProfile": {"vmSize": (p.get("hardwareProfile") or {}).get("vmSize")}}
    return {}


def coletar_inventario(destino, tenants, agora=None):
    mapa = mapa_assinaturas(tenants)
    ids = {str(s).lower() for t in tenants for s in t.get("ids_assinatura") or []}
    csv_focus = destino / "focus_tenants.csv"
    if csv_focus.exists():  # assinaturas que apareceram nos custos também entram
        with csv_focus.open(encoding="utf-8") as f:
            ids |= {_id_assinatura(r["SubAccountId"]) for r in csv.DictReader(f) if r.get("SubAccountId")}
    ids = sorted(i for i in ids if re.fullmatch(r"[0-9a-f-]{36}", i))
    if not ids:
        raise ErroColeta("Nenhum id de assinatura: preencha ids_assinatura no tenants.json ou rode antes a coleta focus.")
    agora = agora or datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    saida, vms = [], 0
    for item in consultar_graph(ids):
        t = mapa.get(str(item.get("subscriptionId")).lower())
        if not t:
            continue
        tipo = (item.get("type") or "").lower()
        r = {"id": (item.get("id") or "").lower(), "name": item.get("name"), "type": tipo, "tenantId": t["id"],
             "subscriptionId": item.get("subscriptionId"), "resourceGroup": (item.get("resourceGroup") or "").lower(),
             "tags": item.get("tags") or {}, "properties": _propriedades(tipo, item)}
        if tipo == "microsoft.compute/virtualmachines" and vms < MAX_VMS:
            vms += 1
            valor = cpu_p95(item["id"], agora)
            if valor is not None:
                r["metricas"] = {"Percentage CPU": {"agregacao": "P95", "janela_dias": DIAS_CPU, "valor": valor}}
        saida.append(r)
    tmp = destino / "inventario.json.tmp"
    tmp.write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(destino / "inventario.json")
    print(f"  {len(saida)} recursos em {len(ids)} assinatura(s); CPU P95 de {vms} VM(s)")
    return len(saida)


# ------------------------------------------------------------------ comandos
def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cmd = argv[1] if len(argv) > 1 else "status"
    c = config()
    if cmd == "status":
        print(f"Pasta (PILOTO_TENANTS_DIR): {os.environ.get('PILOTO_TENANTS_DIR') or '(não definida)'}")
        print(f"Exportação FOCUS: conta={c.get('conta') or '-'} container={c.get('container') or '-'} "
              f"prefixo={c['prefixo'] or '-'} meses={c['meses']}")
        print(f"Autenticação: {azure_token.origem() if azure_token.disponivel() else 'nenhuma (sem az nem identidade)'}")
        pronto = bool(os.environ.get("PILOTO_TENANTS_DIR") and c.get("conta") and c.get("container"))
        print("\nRESULTADO:", "COLETA CONFIGURADA" if pronto else "COLETA SEM CONFIGURAÇÃO")
        return 0
    if cmd not in ("focus", "inventario", "tudo"):
        print(__doc__)
        return 2
    try:
        destino = pasta()
        tenants = json.loads((destino / "tenants.json").read_text(encoding="utf-8"))
        if cmd in ("focus", "tudo"):
            print("Exportação FOCUS (Cost Management):")
            n = coletar_focus(c, destino, tenants)
            print(f"  {n} linhas de custo gravadas em {destino / 'focus_tenants.csv'}")
        if cmd in ("inventario", "tudo"):
            print("Inventário (Resource Graph + Azure Monitor):")
            coletar_inventario(destino, tenants)
    except (ErroColeta, azure_token.ErroToken) as e:
        print(f"\n{e}\n\nRESULTADO: ERRO NA COLETA")
        return 1
    print("\nRESULTADO: COLETA OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
