#!/bin/sh
# Cria o usuário SOMENTE LEITURA do Grafana com a senha do .env (GRAFANA_LEITOR_SENHA, gerada por
# tools/preparar_ambiente.py). Roda uma vez, na primeira subida do Postgres (docker-entrypoint-initdb.d).
set -e
psql -v ON_ERROR_STOP=1 -v senha="$GRAFANA_LEITOR_SENHA" --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
CREATE ROLE grafana_reader LOGIN PASSWORD :'senha';
SQL
