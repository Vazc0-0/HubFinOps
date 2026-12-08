"""Gera grafana/dashboards/subscricao.json: o painel da subscrição (custos, previsão × orçamento e alertas).

Os números vêm das tabelas finops_* e logicapps_situacao, calculadas em código por tools/grafana_finops.py e
carregadas por tools/carregar_grafana.py. Os alertas (grafana/provisioning/alerting/alertas.yaml) aparecem na
lista de alertas deste painel e não abrem chamado (chamados: etapa futura, no Jira).
Uso:  python grafana/build_dashboard_subscricao.py
"""
import json
from pathlib import Path

DS = {"type": "postgres", "uid": "focus-pg"}
OUT = Path(__file__).resolve().parent / "dashboards" / "subscricao.json"
SUB = "assinatura = '$assinatura'"
_id = 0


def panel(title, ptype, sql, x, y, w, h, fmt="table", unit="none", decimals=0, options=None, desc="",
          thresholds=None, overrides=None, mappings=None, custom=None, minmax=None, color=None):
    global _id
    _id += 1
    defaults = {"unit": unit, "decimals": decimals}
    if thresholds:
        defaults.update({"thresholds": {"mode": "absolute", "steps": thresholds}, "color": {"mode": "thresholds"}})
    if color:
        defaults["color"] = {"mode": "fixed", "fixedColor": color}
    if mappings:
        defaults["mappings"] = mappings
    if custom:
        defaults["custom"] = custom
    if minmax:
        defaults["min"], defaults["max"] = minmax
    p = {"id": _id, "title": title, "type": ptype, "description": desc, "datasource": DS,
         "gridPos": {"x": x, "y": y, "w": w, "h": h},
         "fieldConfig": {"defaults": defaults, "overrides": overrides or []}, "options": options or {}}
    if sql:
        p["targets"] = [{"refId": "A", "datasource": DS, "editorMode": "code", "format": fmt, "rawQuery": True, "rawSql": sql}]
    return p


def row(title, y):
    global _id
    _id += 1
    return {"id": _id, "type": "row", "title": title, "collapsed": False, "gridPos": {"x": 0, "y": y, "w": 24, "h": 1},
            "panels": []}


def por_nome(campo, *props):
    return {"matcher": {"id": "byName", "options": campo}, "properties": [{"id": k, "value": v} for k, v in props]}


STAT = {"colorMode": "value", "graphMode": "none", "textMode": "value", "reduceOptions": {"calcs": ["lastNotNull"]}}
BRL = {"unit": "prefix:R$ ", "decimals": 0}   # sem abreviar (R$ 2.393, não R$ 2K)
SITUACAO = [{"type": "value", "options": {"Crítico": {"text": "Crítico", "color": "red"},
                                         "Atenção": {"text": "Atenção", "color": "orange"},
                                         "OK": {"text": "OK", "color": "green"},
                                         "Sem dados": {"text": "Sem dados", "color": "text"}}}]
COR_TEXTO = ("custom.cellOptions", {"type": "color-text"})
TABELA = {"showHeader": True, "cellHeight": "sm", "footer": {"show": False}}

panels = [
    row("Resumo do mês", 0),
    panel("Gasto até hoje", "stat", f"SELECT gasto_mes AS \"Gasto\" FROM finops_assinatura WHERE {SUB}",
          0, 1, 4, 5, options=STAT, color="#5794F2", **BRL, desc="Do dia 1 até a data de corte dos dados."),
    panel("Previsão do mês", "stat", f"SELECT previsao AS \"Previsão\" FROM finops_assinatura WHERE {SUB}",
          4, 1, 4, 5, options=STAT, color="#F2495C", **BRL,
          desc="Calculada em código: gasto até hoje + média dos últimos 7 dias × dias restantes do mês."),
    panel("Orçamento", "stat", f"SELECT orcamento AS \"Orçamento\" FROM finops_assinatura WHERE {SUB}",
          8, 1, 4, 5, options=STAT, color="#FADE2A", **BRL, desc="Definido para a subscrição (dados de demonstração)."),
    panel("Economia possível", "stat",
          f"SELECT economia_potencial AS \"Economia/mês\" FROM finops_assinatura WHERE {SUB}",
          12, 1, 4, 5, options=STAT, color="#73BF69", **BRL,
          desc="Soma das oportunidades com evidência, ação e dono (tabela Onde economizar)."),
    panel("Oportunidades", "stat", f"SELECT oportunidades AS \"Ações\" FROM finops_assinatura WHERE {SUB}",
          16, 1, 3, 5, options=STAT, color="#73BF69"),
    panel("Previsão × orçamento", "gauge", f"SELECT pct_orcamento AS \"% do orçamento\" FROM finops_assinatura WHERE {SUB}",
          19, 1, 5, 5, unit="percent", decimals=0, minmax=(0, 150),
          thresholds=[{"color": "green", "value": None}, {"color": "yellow", "value": 80}, {"color": "red", "value": 100}],
          options={"reduceOptions": {"calcs": ["lastNotNull"]}, "showThresholdMarkers": True, "showThresholdLabels": False}),

    row("Gastos", 6),
    panel("Custo por dia (vermelho = acima do limite diário do orçamento)", "barchart",
          f"SELECT to_char(dia, 'DD/MM') AS \"Dia\", custo AS \"Custo do dia\", "
          f"(CASE WHEN acima THEN 1 ELSE 0 END) AS \"acima\" FROM finops_diario WHERE {SUB} ORDER BY dia",
          0, 7, 15, 9, unit="currencyBRL", decimals=0,
          thresholds=[{"color": "green", "value": None}, {"color": "red", "value": 1}],
          options={"xField": "Dia", "colorByField": "acima", "legend": {"showLegend": False}, "barWidth": 0.7,
                   "xTickLabelSpacing": 60, "tooltip": {"mode": "single"}},
          overrides=[por_nome("acima", ("custom.hideFrom", {"legend": True, "tooltip": True, "viz": True}))],
          desc="Limite diário = orçamento do mês ÷ dias do mês."),
    panel("Acumulado no mês × orçamento", "trend",
          f"SELECT EXTRACT(DAY FROM dia)::int AS \"Dia do mês\", real AS \"Real\", previsao AS \"Previsão\", "
          f"orcamento AS \"Orçamento\" FROM finops_acumulado WHERE {SUB} ORDER BY dia",
          15, 7, 9, 9, unit="currencyBRL", decimals=0,
          custom={"drawStyle": "line", "lineWidth": 2, "fillOpacity": 0, "showPoints": "never", "spanNulls": False},
          options={"xField": "Dia do mês", "legend": {"showLegend": True, "placement": "bottom", "displayMode": "list"}},
          overrides=[por_nome("Dia do mês", ("unit", "none"), ("decimals", 0)),
                     por_nome("Real", ("color", {"mode": "fixed", "fixedColor": "#5794F2"})),
                     por_nome("Previsão", ("color", {"mode": "fixed", "fixedColor": "#5794F2"}),
                              ("custom.lineStyle", {"fill": "dash", "dash": [8, 6]})),
                     por_nome("Orçamento", ("color", {"mode": "fixed", "fixedColor": "#FADE2A"}))],
          desc="Linha cheia: real até a data de corte. Tracejada: previsão até o fim do mês. Amarela: orçamento."),

    panel("Custo por resource group (30 dias)", "barchart",
          f"SELECT grupo AS \"Resource group\", custo_30d AS \"Custo\" FROM finops_rg WHERE {SUB} ORDER BY custo_30d DESC",
          0, 16, 7, 9, unit="prefix:R$ ", decimals=0, color="#5794F2",
          options={"orientation": "horizontal", "xField": "Resource group", "legend": {"showLegend": False},
                   "barWidth": 0.6, "showValue": "always", "tooltip": {"mode": "single"}}),
    panel("Top 5 recursos (30 dias)", "table",
          f"SELECT recurso AS \"Recurso\", split_part(tipo, '/', 2) AS \"Tipo\", grupo AS \"Resource group\", custo_30d AS \"Custo\", "
          f"variacao_pct AS \"vs. 30 dias antes\" FROM finops_top WHERE {SUB} ORDER BY posicao",
          7, 16, 9, 9, options=TABELA,
          overrides=[por_nome("Recurso", ("custom.width", 145)), por_nome("Tipo", ("custom.width", 120)),
                     por_nome("Resource group", ("custom.width", 125)),
                     por_nome("Custo", ("unit", "prefix:R$ "), ("decimals", 2)),
                     por_nome("vs. 30 dias antes", ("unit", "percent"), ("decimals", 1), COR_TEXTO,
                              ("thresholds", {"mode": "absolute", "steps": [{"color": "text", "value": None},
                                                                             {"color": "red", "value": 10}]}),
                              ("color", {"mode": "thresholds"}))]),
    panel("Alertas disparando (todas as subscrições · sem chamado e sem e-mail)", "alertlist", None, 16, 16, 8, 9,
          options={"viewMode": "list", "groupMode": "default", "groupBy": [], "maxItems": 20, "sortOrder": 3,
                   "dashboardAlerts": False, "alertName": "", "alertInstanceLabelFilter": "", "folder": None,
                   "stateFilter": {"firing": True, "pending": True, "noData": False, "normal": False, "error": True},
                   "showInstances": False},
          desc="Regras em grafana/provisioning/alerting/alertas.yaml. Chamados: etapa futura (Jira)."),

    row("Automações e economia", 25),
    panel("Situação das Logic Apps (30 dias)", "table",
          "SELECT logic_app AS \"Logic App\", situacao AS \"Situação\", dono AS \"Dono\", falhas_30d AS \"Falhas\", "
          "taxa_falha_pct AS \"% falhas\", causa AS \"Causa provável\" FROM logicapps_situacao ORDER BY ordem, logic_app",
          0, 26, 13, 9, options=TABELA, mappings=SITUACAO,
          overrides=[por_nome("Situação", COR_TEXTO), por_nome("% falhas", ("unit", "percent"), ("decimals", 1)),
                     por_nome("Logic App", ("custom.width", 230)), por_nome("Situação", ("custom.width", 90)),
                     por_nome("Dono", ("custom.width", 120)), por_nome("Falhas", ("custom.width", 70)),
                     por_nome("% falhas", ("custom.width", 80))],
          desc="Catálogo de automações (tools/catalogo_logicapps.py). Dados de operação dos exemplos são fictícios."),
    panel("Onde economizar", "table",
          f"SELECT acao AS \"Ação\", recurso AS \"Recurso\", dono AS \"Dono\", economia_mensal AS \"Economia/mês\", "
          f"evidencia AS \"Evidência\" FROM finops_economia WHERE {SUB} ORDER BY economia_mensal DESC",
          13, 26, 11, 9, options=TABELA,
          overrides=[por_nome("Economia/mês", ("unit", "prefix:R$ "), ("decimals", 2), COR_TEXTO,
                              ("color", {"mode": "fixed", "fixedColor": "green"})),
                     por_nome("Ação", ("custom.width", 250)), por_nome("Dono", ("custom.width", 110))]),
    panel("Picos de custo no mês", "table",
          f"SELECT recurso AS \"Recurso\", to_char(desde, 'DD/MM/YYYY') AS \"Desde\", media_diaria_antes AS \"Média/dia antes\", "
          f"media_diaria_agora AS \"Média/dia agora\", impacto_mensal AS \"Impacto/mês\", "
          f"(CASE WHEN recurso_novo THEN 'recurso novo' ELSE aumento_pct::text || '%' END) AS \"Aumento\" "
          f"FROM finops_picos WHERE {SUB} ORDER BY impacto_mensal DESC",
          0, 35, 13, 6, options=TABELA,
          overrides=[por_nome(c, ("unit", "prefix:R$ "), ("decimals", 2))
                     for c in ("Média/dia antes", "Média/dia agora", "Impacto/mês")]),
    panel("Recursos sem dono", "table",
          f"SELECT recurso AS \"Recurso\", custo_30d AS \"Custo 30 dias\" FROM finops_sem_dono WHERE {SUB} ORDER BY custo_30d DESC",
          13, 35, 11, 6, options=TABELA, overrides=[por_nome("Custo 30 dias", ("unit", "prefix:R$ "), ("decimals", 2))]),
]

dashboard = {
    "uid": "subscricao-custos-alertas", "title": "Subscrição: custos e alertas", "tags": ["finops", "hub-finops"],
    "timezone": "browser", "schemaVersion": 39, "version": 1, "editable": True, "refresh": "1m",
    "time": {"from": "now-30d", "to": "now"},
    "description": "Gastos da subscrição observada, previsão × orçamento e alertas que ficam só no Grafana. "
                   "Números calculados em código (tools/grafana_finops.py).",
    "templating": {"list": [{
        "name": "assinatura", "label": "Subscrição", "type": "query", "datasource": DS, "refresh": 1,
        "query": "SELECT assinatura FROM finops_assinatura ORDER BY (estoura IS TRUE) DESC, assinatura",
        "definition": "SELECT assinatura FROM finops_assinatura ORDER BY (estoura IS TRUE) DESC, assinatura",
        "includeAll": False, "multi": False, "sort": 0}]},
    "panels": panels,
}

if __name__ == "__main__":
    OUT.write_text(json.dumps(dashboard, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"gerado {OUT.relative_to(OUT.parents[2])} ({len(panels)} painéis)")
