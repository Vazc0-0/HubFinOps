"""Confere, sem Azure, as regras de segurança da implantação na nuvem (azure/nuvem/ e docker/).

  1. main.bicep compila (Bicep CLI ou az bicep, se existirem) e:
     - nenhum parâmetro @secure tem valor padrão (senhas só chegam na hora, pelo implantar.py);
     - só o hub tem entrada pública; postgres, grafana e agentes são internos; postgres só em TCP;
     - registro (ACR) sem usuário admin; imagens puxadas pelas identidades gerenciadas;
     - a função do hub sobre o job não tem curinga nem listSecrets (doc: Container Apps jobs, Permissions);
     - login do Entra ID com redirecionamento para a página de login quando há client id;
  2. imagens: hub/job e agentes rodam com usuário sem privilégios; docker-agent em versão fixa com SHA-256;
     .dockerignore deixa de fora .env, config/ e o Git;
  3. implantar.py --simular: monta todos os passos e nenhuma senha aparece na tela.

Uso:  python tests/validar_nuvem.py      Termina com "RESULTADO: NUVEM SEGURA".
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NUVEM = ROOT / "azure" / "nuvem"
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


# 1. Bicep
bicep = (NUVEM / "main.bicep").read_text(encoding="utf-8")
seguros = re.findall(r"@secure\(\)\s*\nparam (\w+) string(.*)", bicep)
VAZIO = ("", "= ''")
com_padrao = [n for n, v in seguros if v.strip() not in VAZIO]
confere(len(seguros) >= 6 and not com_padrao, f"parâmetros @secure com valor padrão: {com_padrao} ({len(seguros)} @secure)")
arm = None
compilador = shutil.which("bicep")
with tempfile.TemporaryDirectory() as tmp:
    saida = Path(tmp) / "main.json"
    cmd = ([compilador, "build", str(NUVEM / "main.bicep"), "--outfile", str(saida)] if compilador else
           [shutil.which("az"), "bicep", "build", "--file", str(NUVEM / "main.bicep"), "--outfile", str(saida)]
           if shutil.which("az") else None)
    if cmd:
        r = subprocess.run(cmd, capture_output=True, text=True)
        confere(r.returncode == 0 and saida.exists(), f"main.bicep não compila: {r.stderr[-500:]}")
        if saida.exists():
            arm = json.loads(saida.read_text(encoding="utf-8"))
            confere(not re.search(r"(?i)warning", r.stderr), f"avisos do Bicep: {r.stderr[-500:]}")
    else:
        print("(sem Bicep CLI nem az: conferi só o texto do main.bicep)")

if arm:
    recursos = arm["resources"]
    recursos = recursos.values() if isinstance(recursos, dict) else recursos
    apps = {r["name"]: r for r in recursos if r["type"] == "Microsoft.App/containerApps"}
    confere(set(apps) == {"hub", "grafana", "agentes", "postgres"}, f"apps: {sorted(apps)}")
    for nome, r in apps.items():
        ing = r["properties"]["configuration"]["ingress"]
        confere(ing["external"] is (nome == "hub"), f"{nome}: entrada pública devia ser só do hub")
        reg = r["properties"]["configuration"]["registries"][0]
        confere("identity" in reg and "passwordSecretRef" not in reg, f"{nome}: imagem puxada sem identidade gerenciada")
    confere(apps["postgres"]["properties"]["configuration"]["ingress"]["transport"] == "tcp", "postgres devia ser TCP interno")
    acr = next(r for r in recursos if r["type"] == "Microsoft.ContainerRegistry/registries")
    confere(acr["properties"]["adminUserEnabled"] is False, "ACR com usuário admin")
    papel = next(r for r in recursos if r["type"] == "Microsoft.Authorization/roleDefinitions")
    acoes = papel["properties"]["permissions"][0]["actions"]
    confere(all("*" not in a and "listsecrets" not in a.lower() for a in acoes) and "Microsoft.App/jobs/start/action" in acoes,
            f"função do hub sobre o job: {acoes}")
    auth = next((r for r in recursos if r["type"] == "Microsoft.App/containerApps/authConfigs"), None)
    confere(auth and auth["properties"]["globalValidation"]["unauthenticatedClientAction"] == "RedirectToLoginPage",
            "login do Entra ID ausente ou sem redirecionar quem não entrou")
    job = next(r for r in recursos if r["type"] == "Microsoft.App/jobs")
    confere(job["properties"]["configuration"]["triggerType"] == "Schedule", "job de sincronização sem agenda")
    texto = json.dumps(arm)
    confere(not re.search(r'"value":\s*"[0-9a-f]{32,}"', texto), "valor com cara de segredo no template")
else:
    confere("adminUserEnabled: false" in bicep and bicep.count("external: true") == 1, "ACR admin / entrada pública (texto)")
    confere("listSecrets" not in bicep.split("papelIniciarJob")[1].split("hubIniciaJob")[0].replace("Sem listSecrets", ""),
            "função do hub com listSecrets (texto)")

# 2. imagens
for nome in ("Dockerfile", "Dockerfile.agentes"):
    d = (ROOT / "docker" / nome).read_text(encoding="utf-8")
    confere(re.search(r"(?m)^USER 10001$", d) is not None, f"{nome}: devia rodar com usuário sem privilégios")
ag = (ROOT / "docker" / "Dockerfile.agentes").read_text(encoding="utf-8")
confere(re.search(r"DOCKER_AGENT_VERSAO=v\d+\.\d+\.\d+", ag) and re.search(r"DOCKER_AGENT_SHA256=[0-9a-f]{64}", ag)
        and "hexdigest() !=" in ag, "docker-agent sem versão fixa ou sem conferência do SHA-256")
ign = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
confere({".env", "config/", ".git"} <= set(ign), f".dockerignore sem .env, config/ ou .git: {ign[:6]}")

# 3. simulação
r = subprocess.run([sys.executable, str(NUVEM / "implantar.py"), "--grupo", "rg-teste", "--assinaturas",
                    "11111111-0000-4000-8000-000000000000", "--simular"], capture_output=True, text=True, encoding="utf-8")
confere(r.returncode == 0 and "SIMULAÇÃO CONCLUÍDA" in r.stdout, f"simulação: {r.stdout[-300:]}{r.stderr[-300:]}")
confere(not re.search(r"\b[0-9a-f]{48}\b", r.stdout), "senha aparece na tela da implantação")
for passo in ("acr build", "ad app create", "deployment group create", "role assignment create", "--role Reader", "jobs/sincronizar/start"):
    confere(passo in r.stdout, f"simulação sem o passo: {passo}")
r = subprocess.run([sys.executable, str(NUVEM / "implantar.py"), "--grupo", "rg-teste", "--sem-login", "--simular"],
                   capture_output=True, text=True, encoding="utf-8")
confere(r.returncode != 0 and "--ips" in (r.stdout + r.stderr), "--sem-login sem --ips devia ser recusado")

total = ok + len(falhas)
print(f"Implantação na nuvem: {ok}/{total} verificações")
for f in falhas:
    print("  FALHOU:", f)
print("\nRESULTADO:", "NUVEM SEGURA" if not falhas else f"REPROVADO ({len(falhas)} problema(s))")
sys.exit(0 if not falhas else 1)
