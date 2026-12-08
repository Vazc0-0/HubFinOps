"""Cria (ou completa) o arquivo .env com senhas e segredos aleatórios. Nunca troca um valor que já existe.

O docker compose lê o .env sozinho. O .env fica fora do Git (.gitignore) e o gitleaks do CI barra segredo no repositório.

  POSTGRES_SENHA          senha do dono do banco (finops_admin), usada pelo hub para carregar os dados
  GRAFANA_LEITOR_SENHA    senha do usuário SOMENTE LEITURA que o Grafana usa para ler o banco
  GRAFANA_ADMIN_SENHA     senha do usuário admin do Grafana (http://localhost:3000)
  PILOTO_WEBHOOK_SEGREDO  assina os alertas para o receptor de chamados (só com --profile chamados)
  AGENTES_TOKEN           token da API dos agentes (docker agent serve api), usado só pelo hub (--profile agentes)

As variáveis do modelo no Foundry (AZURE_OPENAI_*) não são criadas aqui: veja docs/foundry.md.

Uso:  python tools/preparar_ambiente.py      e depois   docker compose up -d --build
Se o Postgres já tinha dados de antes destas senhas: docker compose down -v && docker compose up -d --build
"""
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
CHAVES = {
    "POSTGRES_SENHA": "senha do dono do banco (finops_admin)",
    "GRAFANA_LEITOR_SENHA": "senha do usuário somente leitura do Grafana",
    "GRAFANA_ADMIN_SENHA": "senha do admin do Grafana",
    "PILOTO_WEBHOOK_SEGREDO": "segredo que assina os alertas (chamados, desligados até o Jira)",
    "AGENTES_TOKEN": "token da API dos agentes (só o hub usa)",
}


def valido(v):
    return len(v) >= 16 and "troque" not in v and "demo" not in v


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    linhas = ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else []
    atuais = {l.split("=", 1)[0].strip(): l.split("=", 1)[1].strip() for l in linhas if "=" in l and not l.lstrip().startswith("#")}
    novas = []
    for chave, descricao in CHAVES.items():
        if valido(atuais.get(chave, "")):
            continue
        linhas = [l for l in linhas if not l.startswith(chave + "=")] + [f"{chave}={secrets.token_hex(24)}"]
        novas.append((chave, descricao))
    if novas:
        ENV.write_text("\n".join(linhas) + "\n", encoding="utf-8")
        for chave, descricao in novas:
            print(f".env: {chave} criado ({descricao}, 48 caracteres aleatórios).")
        if any(c in ("POSTGRES_SENHA", "GRAFANA_LEITOR_SENHA") for c, _ in novas):
            print("Se o Postgres já tinha dados de antes destas senhas, recrie o volume: "
                  "docker compose down -v && docker compose up -d --build")
    else:
        print(".env já tem todas as senhas (nada mudou).")
    print("RESULTADO: AMBIENTE PREPARADO")
    return 0


if __name__ == "__main__":
    sys.exit(main())
