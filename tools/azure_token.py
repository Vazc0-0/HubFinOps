"""Token de acesso do Azure para as ferramentas do projeto (somente leitura), sem guardar senha em lugar nenhum.

Ordem de escolha, a primeira que existir:
  1. Identidade gerenciada do Azure Container Apps (na nuvem): variáveis IDENTITY_ENDPOINT e IDENTITY_HEADER,
     que a própria plataforma cria dentro do container. Com AZURE_CLIENT_ID, usa a identidade atribuída pelo
     usuário com esse client id; sem ele, a identidade atribuída pelo sistema.
  2. Azure CLI já logada (no PC): az account get-access-token --resource <recurso>.

Os tokens ficam só na memória do processo (nunca em arquivo nem no log) e são renovados 5 min antes de vencer.

Referências oficiais:
  https://learn.microsoft.com/azure/container-apps/managed-identity#rest-endpoint-reference
  https://learn.microsoft.com/cli/azure/account#az-account-get-access-token
"""
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

ARM = "https://management.azure.com/"
STORAGE = "https://storage.azure.com/"
_cache = {}  # recurso -> (token, expira_em_epoch)


class ErroToken(Exception):
    pass


def identidade_gerenciada():
    """True quando o código roda com identidade gerenciada (Container Apps define essas duas variáveis)."""
    return bool(os.environ.get("IDENTITY_ENDPOINT") and os.environ.get("IDENTITY_HEADER"))


def disponivel():
    """Há como pedir token aqui? (identidade gerenciada ou Azure CLI instalada)."""
    return identidade_gerenciada() or bool(shutil.which("az"))


def origem():
    return "identidade gerenciada" if identidade_gerenciada() else "Azure CLI (az login)"


def _texto(b):
    if not b:
        return ""
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp1252", errors="replace")


def _por_identidade(recurso):
    q = {"resource": recurso, "api-version": "2019-08-01"}
    if os.environ.get("AZURE_CLIENT_ID"):
        q["client_id"] = os.environ["AZURE_CLIENT_ID"]
    url = os.environ["IDENTITY_ENDPOINT"] + "?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"X-IDENTITY-HEADER": os.environ["IDENTITY_HEADER"]})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise ErroToken(f"A identidade gerenciada recusou o token para {recurso} (HTTP {e.code}). "
                        "Confira se a identidade está ligada ao app/job e, se for atribuída pelo usuário, "
                        "o AZURE_CLIENT_ID.") from None
    except urllib.error.URLError as e:
        raise ErroToken(f"Endpoint da identidade gerenciada indisponível: {e.reason}") from None
    return d["access_token"], float(d.get("expires_on") or time.time() + 3000)


def _por_cli(recurso):
    exe = shutil.which("az")  # no Windows encontra o az.cmd
    if not exe:
        raise ErroToken("Sem identidade gerenciada e sem Azure CLI. No PC: instale a Azure CLI "
                        "(winget install --exact --id Microsoft.AzureCLI) e rode az login.")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    r = subprocess.run([exe, "account", "get-access-token", "--resource", recurso, "--output", "json"],
                       capture_output=True, env=env)
    out, err = _texto(r.stdout), _texto(r.stderr)
    if r.returncode != 0:
        msg = (err or out).strip()
        if "az login" in msg or "AADSTS" in msg or "No subscription found" in msg:
            raise ErroToken("Azure CLI sem login válido. Rode: az login   (detalhe: " + msg.splitlines()[-1] + ")")
        raise ErroToken(msg.splitlines()[-1] if msg else f"az terminou com código {r.returncode}")
    d = json.loads(out)
    return d["accessToken"], float(d.get("expires_on") or time.time() + 3000)


def token(recurso=ARM):
    """Token para o recurso (ARM por padrão; STORAGE para ler blobs)."""
    t = _cache.get(recurso)
    if t and t[1] - time.time() > 300:
        return t[0]
    t = _por_identidade(recurso) if identidade_gerenciada() else _por_cli(recurso)
    _cache[recurso] = t
    return t[0]
