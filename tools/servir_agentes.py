"""Sobe as equipes de agentes como API (docker agent serve api), para o hub conversar com elas.

Usado no container dos agentes (docker/Dockerfile.agentes; perfil "agentes" do compose e app "agentes" na nuvem):
  python tools/servir_agentes.py                 escuta em 0.0.0.0:8080 (exige AGENTES_TOKEN, 24+ caracteres)
  python tools/servir_agentes.py --listen 127.0.0.1:8080

O que faz:
  1. copia agents/finops.yaml e agents/documentacao.yaml para uma pasta temporária, acrescentando a lista
     "permissions.allow" com as ferramentas de leitura e de relatório (a mesma da avaliação, evals/avaliar.py).
     Ferramenta fora da lista (ex.: sincronizar_azure) pede confirmação e o hub recusa. Os originais não mudam.
  2. roda: docker-agent serve api <pasta> --listen ... --auth-token $AGENTES_TOKEN --working-dir <raiz do projeto>
     (cada arquivo vira um agente com o nome do arquivo: "finops" e "documentacao").
Modelo: o mesmo first_available dos YAMLs (Foundry se AZURE_OPENAI_* existirem; senão o qwen3 local). Só as três
variáveis AZURE_OPENAI_* chegam ao Docker Agent (do ambiente ou do .env do projeto); as senhas do .env não.

Doc oficial: https://docs.docker.com/ai/docker-agent/features/api-server/  (fora do loopback, --auth-token é obrigatório)
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evals"))
import avaliar  # noqa: E402


def preparar(pasta):
    for equipe in avaliar.EQUIPES:
        avaliar.yaml_com_permissoes(equipe, pasta)
    return sorted(p.name for p in Path(pasta).glob("*.yaml"))


def main(argv):
    endereco = argv[argv.index("--listen") + 1] if "--listen" in argv else "0.0.0.0:8080"
    token = os.environ.get("AGENTES_TOKEN", "")
    loopback = endereco.split(":")[0] in ("127.0.0.1", "localhost")
    if not loopback and len(token) < 24:
        print("AGENTES_TOKEN ausente ou curto (mínimo 24 caracteres): a API não sobe fora do localhost sem token.\n"
              "Gere com: python tools/preparar_ambiente.py\n\nRESULTADO: ERRO")
        return 1
    avaliar.le_env_do_projeto()  # no PC: AZURE_OPENAI_* do .env (só essas três)
    for v in avaliar.FOUNDRY_VARS:  # vazia conta como "não configurada": o first_available cai para o modelo local
        if not os.environ.get(v):
            os.environ.pop(v, None)
    print("Modelo:", "GPT no Foundry (AZURE_OPENAI_*)" if avaliar.foundry_configurado() else "qwen3 local (Docker Model Runner)",
          flush=True)
    exe = shutil.which("docker-agent") or shutil.which("cagent")
    cmd = [exe] if exe else ["docker", "agent"]
    pasta = Path(tempfile.mkdtemp(prefix="agentes-api-"))
    print("Equipes servidas:", ", ".join(preparar(pasta)), flush=True)
    cmd += ["serve", "api", str(pasta), "--listen", endereco, "--working-dir", str(ROOT),
            "--session-db", os.environ.get("AGENTES_SESSOES", str(pasta / "sessoes.db"))]
    if token:
        cmd += ["--auth-token", token]
    print("Comando:", " ".join("***" if c == token else c for c in cmd), flush=True)
    os.chdir(ROOT)
    os.execvp(cmd[0], cmd)  # troca este processo pelo docker-agent (sinais e saída vão direto para ele)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
