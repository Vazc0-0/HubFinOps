"""Tabelas do painel da subscrição no Grafana, calculadas em código (o Grafana só mostra).

Os números vêm das mesmas funções do hub e dos agentes:
  tools/finops_tenants.py      -> custo, previsão × orçamento, picos, recursos sem dono, economia (por subscrição)
  tools/catalogo_logicapps.py  -> situação de cada Logic App, falhas e causa provável

Tabelas (recriadas a cada carga, junto com tools/carregar_grafana.py):
  finops_assinatura   uma linha por subscrição: gasto do mês, previsão, orçamento, % do orçamento, economia
  finops_diario       custo por dia do mês corrente e o limite diário do orçamento
  finops_acumulado    acumulado real até o corte e a previsão até o fim do mês (linha tracejada no painel)
  finops_rg           custo dos últimos 30 dias por resource group
  finops_top          recursos mais caros, com a variação em relação aos 30 dias anteriores
  finops_economia     oportunidades de economia (ação, evidência, dono, valor)
  finops_picos        recursos cujo custo subiu mais de 50% (ou que surgiram) no mês
  finops_sem_dono     recursos com custo e sem as tags de dono/centro de custo
  logicapps_situacao  catálogo das Logic Apps (situação, falhas de 30 dias, causa provável, dono)

Os alertas do painel (grafana/provisioning/alerting) leem estas tabelas.

Uso direto (só imprime o resumo, sem gravar):  python tools/grafana_finops.py
"""
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import finops_tenants as ft  # noqa: E402

DDL = """
CREATE TABLE IF NOT EXISTS finops_assinatura (assinatura text PRIMARY KEY, tenant text, ambiente text, corte date,
  gasto_mes numeric, previsao numeric, orcamento numeric, pct_orcamento numeric, estoura boolean,
  economia_potencial numeric, economia_realizada numeric, oportunidades int);
CREATE TABLE IF NOT EXISTS finops_diario (assinatura text, dia date, custo numeric, limite_diario numeric, acima boolean);
CREATE TABLE IF NOT EXISTS finops_acumulado (assinatura text, dia date, real numeric, previsao numeric, orcamento numeric);
CREATE TABLE IF NOT EXISTS finops_rg (assinatura text, grupo text, custo_30d numeric);
CREATE TABLE IF NOT EXISTS finops_top (assinatura text, posicao int, recurso text, tipo text, grupo text,
  custo_30d numeric, variacao_pct numeric);
CREATE TABLE IF NOT EXISTS finops_economia (assinatura text, recurso text, regra text, acao text, evidencia text,
  dono text, economia_mensal numeric);
CREATE TABLE IF NOT EXISTS finops_picos (assinatura text, recurso text, desde date, media_diaria_antes numeric,
  media_diaria_agora numeric, aumento_pct numeric, recurso_novo boolean, impacto_mensal numeric);
CREATE TABLE IF NOT EXISTS finops_sem_dono (assinatura text, recurso text, custo_30d numeric);
CREATE TABLE IF NOT EXISTS logicapps_situacao (logic_app text PRIMARY KEY, situacao text, ordem int, dono text,
  execucoes_30d int, falhas_30d int, taxa_falha_pct numeric, causa text, ficticio boolean);
"""
TABELAS = ["finops_assinatura", "finops_diario", "finops_acumulado", "finops_rg", "finops_top", "finops_economia",
           "finops_picos", "finops_sem_dono", "logicapps_situacao"]
ORDEM_SITUACAO = {"Crítico": 1, "Atenção": 2, "Sem dados": 3, "OK": 4}


def _assinatura(dados, tid):
    nomes = sorted({m["assinatura"] for (t, _), m in dados["meta"].items() if t == tid and m.get("assinatura")})
    return nomes[0] if nomes else tid


def linhas_finops(dados=None):
    """Todas as linhas das tabelas finops_*, por subscrição, a partir de finops_tenants.analisar()."""
    dados = dados or ft.carregar()
    corte = dados["corte"]
    inicio_mes = corte.replace(day=1)
    fim_mes = (inicio_mes + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    dias_mes = fim_mes.day
    out = {t: [] for t in TABELAS if t != "logicapps_situacao"}
    for t in dados["tenants"]:
        a = ft.analisar(dados, t)
        sub = _assinatura(dados, t["id"])
        orc = a["orcamento_mensal"] or None
        out["finops_assinatura"].append({
            "assinatura": sub, "tenant": a["nome"], "ambiente": a["ambiente"], "corte": a["corte"],
            "gasto_mes": a["custo_mes_ate_corte"], "previsao": a["previsao_mes"], "orcamento": orc,
            "pct_orcamento": a["pct_orcamento"], "estoura": a["estoura_orcamento"],
            "economia_potencial": a["economia_potencial_mensal"], "economia_realizada": a["economia_realizada_mensal"],
            "oportunidades": len(a["oportunidades"])})

        recursos = {n: s for (tid, n), s in dados["custos"].items() if tid == t["id"]}
        meta = {n: m for (tid, n), m in dados["meta"].items() if tid == t["id"]}
        limite = round(orc / dias_mes, 2) if orc else None
        acum, d = 0.0, inicio_mes
        while d <= corte:
            custo = round(sum(s.get(d, 0.0) for s in recursos.values()), 2)
            acum += custo
            out["finops_diario"].append({"assinatura": sub, "dia": str(d), "custo": custo, "limite_diario": limite,
                                         "acima": bool(limite) and custo > limite})
            out["finops_acumulado"].append({"assinatura": sub, "dia": str(d), "real": round(acum, 2),
                                            "previsao": round(acum, 2) if d == corte else None, "orcamento": orc})
            d += timedelta(days=1)
        restante = (fim_mes - corte).days
        passo = (a["previsao_mes"] - a["custo_mes_ate_corte"]) / restante if restante else 0.0
        for i in range(1, restante + 1):
            out["finops_acumulado"].append({"assinatura": sub, "dia": str(corte + timedelta(days=i)), "real": None,
                                            "previsao": round(a["custo_mes_ate_corte"] + passo * i, 2), "orcamento": orc})

        ult30 = {corte - timedelta(days=i) for i in range(30)}
        ant30 = {corte - timedelta(days=i) for i in range(30, 60)}
        por_rg = {}
        for n, c in a["custo_por_recurso"].items():
            rg = meta[n]["rg"] or "(sem resource group)"
            por_rg[rg] = por_rg.get(rg, 0.0) + c
        out["finops_rg"] += [{"assinatura": sub, "grupo": g, "custo_30d": round(c, 2)}
                             for g, c in sorted(por_rg.items(), key=lambda x: -x[1])]
        for pos, (n, c) in enumerate(a["top_recursos"], 1):
            antes = sum(v for dd, v in recursos.get(n, {}).items() if dd in ant30)
            agora = sum(v for dd, v in recursos.get(n, {}).items() if dd in ult30)
            out["finops_top"].append({"assinatura": sub, "posicao": pos, "recurso": n, "tipo": meta[n]["tipo"],
                                      "grupo": meta[n]["rg"], "custo_30d": c,
                                      "variacao_pct": round(100 * (agora / antes - 1), 1) if antes else None})
        out["finops_economia"] += [{"assinatura": sub, "recurso": o["recurso"], "regra": o["tipo"], "acao": o["acao"],
                                    "evidencia": o["evidencia"], "dono": o["dono"], "economia_mensal": o["economia_mensal"]}
                                   for o in a["oportunidades"]]
        out["finops_picos"] += [{"assinatura": sub, "recurso": x["recurso"], "desde": x["desde"],
                                 "media_diaria_antes": x["media_diaria_antes"], "media_diaria_agora": x["media_diaria_agora"],
                                 "aumento_pct": x["aumento_pct"], "recurso_novo": x["recurso_novo"],
                                 "impacto_mensal": x["impacto_mensal"]} for x in a["aumentos"]]
        out["finops_sem_dono"] += [{"assinatura": sub, "recurso": n, "custo_30d": a["custo_por_recurso"].get(n, 0.0)}
                                   for n in a["sem_tags"]]
    return out


def linhas_logicapps():
    import catalogo_logicapps as cl
    out = []
    for it in cl.montar()["logicapps"]:
        op = it.get("operacao") or {}
        falhando = next((s for s in it.get("sinais", []) if s["sinal"] in ("FALHANDO", "CONEXAO_COM_ERRO", "PARADA")), None)
        out.append({"logic_app": it["nome"], "situacao": it["situacao"], "ordem": ORDEM_SITUACAO.get(it["situacao"], 9),
                    "dono": it.get("dono") or "(sem dono)", "execucoes_30d": op.get("execucoes_30d"),
                    "falhas_30d": op.get("falhas_30d"), "taxa_falha_pct": op.get("taxa_falha_pct"),
                    "causa": falhando["detalhe"] if falhando else ("; ".join(s["detalhe"] for s in it.get("sinais", [])) or "-"),
                    "ficticio": bool(it.get("ficticio"))})
    return out


def montar_sql(insert):
    """SQL que recria as tabelas do painel. 'insert' é o gerador de INSERT de carregar_grafana (mesma forma de aspas)."""
    linhas = linhas_finops()
    linhas["logicapps_situacao"] = linhas_logicapps()
    sql = [DDL, "TRUNCATE " + ", ".join(TABELAS) + ";"]
    sql += [insert(t, linhas[t]) for t in TABELAS]
    sql.append("GRANT SELECT ON " + ", ".join(TABELAS) + " TO grafana_reader;")
    resumo = {"subscrições no painel": len(linhas["finops_assinatura"]),
              "Logic Apps no painel": len(linhas["logicapps_situacao"])}
    return "\n".join(s for s in sql if s), resumo


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ls = linhas_finops()
    for a in ls["finops_assinatura"]:
        print(f"{a['assinatura']}: gasto {a['gasto_mes']} · previsão {a['previsao']} · orçamento {a['orcamento']} "
              f"({a['pct_orcamento']}%) · economia {a['economia_potencial']}")
    print(f"Logic Apps: {len(linhas_logicapps())}")
