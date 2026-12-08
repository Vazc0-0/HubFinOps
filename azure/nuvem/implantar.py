"""Cria (ou atualiza) o Hub FinOps no Azure Container Apps com a Azure CLI. Não precisa de Docker no PC:
as imagens são construídas no próprio Azure Container Registry (az acr build).

Antes (uma vez): Azure CLI instalada e logada (az login), na assinatura de teste (az account set --subscription <id>).
Uso (na raiz do projeto):
  python azure/nuvem/implantar.py --grupo rg-hubfinops --local brazilsouth
  python azure/nuvem/implantar.py --grupo rg-hubfinops --local brazilsouth --ips 200.1.2.3/32
  python azure/nuvem/implantar.py ... --simular        mostra os comandos sem executar nada (segredos ocultos)

O que faz, em ordem:
  1. cria o grupo de recursos (se não existir) e a base: registro (ACR), identidades, armazenamento, ambiente;
  2. constrói as 4 imagens no ACR (hub/job, agentes, postgres, grafana) com a tag --tag;
  3. login do Microsoft Entra ID: cria (ou reaproveita) o registro de aplicativo do hub e gera um segredo novo
     (pule com --sem-login, e então use --ips para limitar quem abre o hub);
  4. implanta os apps e o job (azure/nuvem/main.bicep) com senhas novas e aleatórias (não ficam em arquivo);
  5. opcional: dá à identidade do job a leitura das assinaturas (--assinaturas) e da exportação FOCUS (--exportacao);
  6. opcional: copia o tenants.json dos dados reais para a pasta compartilhada (--tenants);
  7. roda a sincronização uma vez e mostra o endereço do hub.

Modelo dos agentes: AZURE_OPENAI_* do .env (veja docs/foundry.md). Dados reais: COLETA_* do .env ou --coleta-*.
O que fica guardado em config/nuvem.json (fora do Git): só o client id do registro de aplicativo do Entra ID.
Doc: docs/nuvem.md · https://learn.microsoft.com/azure/container-apps/  ·  https://learn.microsoft.com/cli/azure/
"""
import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BICEP = Path(__file__).resolve().parent / "main.bicep"
ESTADO = ROOT / "config" / "nuvem.json"
IMAGENS = [("hubfinops", "docker/Dockerfile"), ("hubfinops-agentes", "docker/Dockerfile.agentes"),
           ("hubfinops-postgres", "docker/Dockerfile.postgres"), ("hubfinops-grafana", "docker/Dockerfile.grafana")]
SIMULAR = False
OCULTOS = set()


def mostra(cmd):
    texto = " ".join(c if " " not in c else f'"{c}"' for c in cmd)
    for s in OCULTOS:
        texto = texto.replace(s, "***")
    print("  $", texto, flush=True)


def az(*args, json_saida=True, pode_falhar=False):
    cmd = [shutil.which("az") or "az", *args] + (["--output", "json"] if json_saida else [])
    mostra(["az", *args])
    if SIMULAR:
        return {} if json_saida else ""
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    if r.returncode != 0:
        if pode_falhar:
            return None
        msg = (r.stderr or r.stdout).strip().splitlines()
        raise SystemExit(f"\nFalhou: {msg[-1] if msg else r.returncode}\n\nRESULTADO: ERRO NA IMPLANTAÇÃO")
    if not json_saida:
        return r.stdout.strip()
    return json.loads(r.stdout) if r.stdout.strip() else {}


def env_do_projeto():
    """AZURE_OPENAI_* e COLETA_* do .env (só essas), sem sobrescrever o ambiente."""
    v = {}
    arq = ROOT / ".env"
    if arq.exists():
        for linha in arq.read_text(encoding="utf-8").splitlines():
            k, _, val = linha.strip().partition("=")
            if k.startswith(("AZURE_OPENAI_", "COLETA_")) and val.strip():
                v[k] = val.strip().strip('"').strip("'")
    return {**v, **{k: os.environ[k] for k in os.environ if k.startswith(("AZURE_OPENAI_", "COLETA_")) and os.environ[k]}}


def implantar(grupo, params, nome):
    """az deployment group create com um arquivo de parâmetros temporário (as senhas não vão na linha de comando)."""
    with tempfile.TemporaryDirectory() as tmp:
        arq = Path(tmp) / "parametros.json"
        arq.write_text(json.dumps({"$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
                                   "contentVersion": "1.0.0.0", "parameters": {k: {"value": v} for k, v in params.items()}}),
                       encoding="utf-8")
        d = az("deployment", "group", "create", "--resource-group", grupo, "--name", nome,
               "--template-file", str(BICEP), "--parameters", f"@{arq}")
    return {k: v["value"] for k, v in ((d or {}).get("properties", {}).get("outputs") or {}).items()}


def login_entra(estado, hub_url, grupo):
    callback = f"{hub_url}/.auth/login/aad/callback"
    app_id = estado.get("entraClientId")
    if app_id and not SIMULAR and az("ad", "app", "show", "--id", app_id, pode_falhar=True) is None:
        app_id = None  # foi apagado: cria de novo
    if not app_id:
        app = az("ad", "app", "create", "--display-name", f"Hub FinOps ({grupo})", "--sign-in-audience", "AzureADMyOrg",
                 "--web-redirect-uris", callback, "--enable-id-token-issuance", "true")
        app_id = app.get("appId", "<client-id>")
        az("ad", "app", "update", "--id", app_id, "--identifier-uris", f"api://{app_id}", json_saida=False)
        az("ad", "sp", "create", "--id", app_id, pode_falhar=True)
    else:
        az("ad", "app", "update", "--id", app_id, "--web-redirect-uris", callback, json_saida=False)
    segredo = az("ad", "app", "credential", "reset", "--id", app_id, "--display-name", "hub-finops-easyauth",
                 "--years", "1", "--query", "password", "--output", "tsv", json_saida=False) or "<segredo>"
    OCULTOS.add(segredo)
    estado["entraClientId"] = app_id
    return app_id, segredo


def main(argv):
    global SIMULAR
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Implanta o Hub FinOps no Azure Container Apps.")
    p.add_argument("--grupo", required=True, help="grupo de recursos (criado se não existir)")
    p.add_argument("--local", default="brazilsouth", help="região do Azure")
    p.add_argument("--prefixo", default="hubfinops")
    p.add_argument("--tag", default="v1", help="tag das imagens")
    p.add_argument("--ips", default="", help="CIDRs que podem abrir o hub, separados por vírgula (ex.: 200.1.2.3/32)")
    p.add_argument("--sem-login", action="store_true", help="não configura o login do Entra ID (exige --ips)")
    p.add_argument("--assinaturas", default="", help="ids de assinatura que o job pode LER (função Reader)")
    p.add_argument("--exportacao", default="", help="id da conta de armazenamento da exportação FOCUS (Storage Blob Data Reader)")
    p.add_argument("--tenants", default="", help="tenants.json dos dados reais (copiado para /dados/reais)")
    p.add_argument("--logicapp", default="", help="assinatura/grupo/nome da Logic App real (opcional)")
    p.add_argument("--sem-imagens", action="store_true", help="não reconstrói as imagens (usa a --tag existente)")
    p.add_argument("--simular", action="store_true", help="mostra os comandos sem executar")
    a = p.parse_args(argv[1:])
    SIMULAR = a.simular
    ips = [x.strip() for x in a.ips.split(",") if x.strip()]
    if a.sem_login and not ips:
        raise SystemExit("--sem-login sem --ips deixaria o hub aberto para a internet. Informe --ips.\n\nRESULTADO: ERRO")
    estado = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {}
    if not SIMULAR and not shutil.which("az"):
        raise SystemExit("Azure CLI não encontrada (winget install --exact --id Microsoft.AzureCLI).\n\nRESULTADO: ERRO")

    print("0. Conta do Azure")
    conta = az("account", "show")
    print(f"   assinatura: {conta.get('name', '?')}")

    print("1. Grupo de recursos e base (registro, identidades, armazenamento, ambiente)")
    az("group", "create", "--name", a.grupo, "--location", a.local)
    base = implantar(a.grupo, {"prefixo": a.prefixo, "implantarApps": False}, "hubfinops-base")
    acr = base.get("acrNome", "<acr>")
    hub_url = base.get("hubUrl", "https://hub.<ambiente>")

    if not a.sem_imagens:
        print("2. Imagens (construídas no ACR, sem Docker no PC)")
        for nome, dockerfile in IMAGENS:
            az("acr", "build", "--registry", acr, "--image", f"{nome}:{a.tag}", "--file", dockerfile, str(ROOT), json_saida=False)

    entra_id, entra_segredo = "", ""
    if not a.sem_login:
        print("3. Login do Microsoft Entra ID no hub")
        entra_id, entra_segredo = login_entra(estado, hub_url, a.grupo)
        if not SIMULAR:
            ESTADO.parent.mkdir(parents=True, exist_ok=True)
            ESTADO.write_text(json.dumps({"entraClientId": entra_id}, indent=1), encoding="utf-8")

    print("4. Apps e job (senhas novas, aleatórias, só nos segredos dos apps)")
    senhas = {k: secrets.token_hex(24) for k in ("senhaPostgres", "senhaLeitorGrafana", "senhaAdminGrafana", "tokenAgentes")}
    OCULTOS.update(senhas.values())
    v = env_do_projeto()
    if v.get("AZURE_OPENAI_API_KEY"):
        OCULTOS.add(v["AZURE_OPENAI_API_KEY"])
    la = (a.logicapp.split("/") + ["", "", ""])[:3]
    saida = implantar(a.grupo, {
        "prefixo": a.prefixo, "implantarApps": True, "tagImagem": a.tag, **senhas, "ipsPermitidos": ips,
        "foundryBaseUrl": v.get("AZURE_OPENAI_BASE_URL", ""), "foundryDeployment": v.get("AZURE_OPENAI_DEPLOYMENT", ""),
        "foundryApiKey": v.get("AZURE_OPENAI_API_KEY", ""), "entraClientId": entra_id, "entraClientSecret": entra_segredo,
        "coletaConta": v.get("COLETA_CONTA", ""), "coletaContainer": v.get("COLETA_CONTAINER", ""),
        "coletaPrefixo": v.get("COLETA_PREFIXO", ""), "logicAppAssinatura": la[0], "logicAppGrupo": la[1], "logicAppNome": la[2],
    }, "hubfinops-apps")
    principal = saida.get("identidadeJobPrincipalId", "<principal-id-do-job>")

    print("5. Leitura para a identidade do job (só leitura)")
    for sub in [s.strip() for s in a.assinaturas.split(",") if s.strip()]:
        az("role", "assignment", "create", "--assignee-object-id", principal, "--assignee-principal-type", "ServicePrincipal",
           "--role", "Reader", "--scope", f"/subscriptions/{sub}")
    if a.exportacao:
        az("role", "assignment", "create", "--assignee-object-id", principal, "--assignee-principal-type", "ServicePrincipal",
           "--role", "Storage Blob Data Reader", "--scope", a.exportacao)
    if not a.assinaturas and not a.exportacao:
        print("   (pulado: sem --assinaturas/--exportacao. Os painéis usam os dados de demonstração.)")

    if a.tenants:
        print("6. tenants.json dos dados reais -> pasta compartilhada")
        st = base.get("storageNome", "<storage>")
        az("storage", "directory", "create", "--account-name", st, "--share-name", "dados", "--name", "reais")
        az("storage", "file", "upload", "--account-name", st, "--share-name", "dados", "--source", a.tenants,
           "--path", "reais/tenants.json")

    print("7. Primeira sincronização")
    sub_id = conta.get("id", "<assinatura>")
    az("rest", "--method", "post", "--url",
       f"https://management.azure.com/subscriptions/{sub_id}/resourceGroups/{a.grupo}/providers/Microsoft.App/jobs/"
       "sincronizar/start?api-version=2025-07-01", json_saida=False)
    print(f"\nHub: {saida.get('hubUrl', hub_url)}")
    print("Login: " + ("Microsoft Entra ID (contas da organização)" if entra_id else f"sem login; só os IPs {', '.join(ips)}"))
    print("\nRESULTADO: " + ("SIMULAÇÃO CONCLUÍDA (nada foi criado)" if SIMULAR else "HUB IMPLANTADO"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
