# Imagem do hub, do job de sincronização e do receptor de alertas: Python (só biblioteca padrão) + cliente do
# Postgres (psql), usado pela tarefa "Carregar dados no Grafana", + fusos horários (TZ).
# No PC (docker compose) a pasta do projeto é montada por cima de /app; na nuvem (Azure Container Apps) o código vai
# dentro da imagem e o processo roda com um usuário sem privilégios (10001).
FROM python:3.15-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-client tzdata \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --create-home --shell /usr/sbin/nologin piloto
WORKDIR /app
COPY --chown=10001:10001 . /app
ENV PYTHONIOENCODING=utf-8 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER 10001
EXPOSE 8090
CMD ["python", "tools/hub.py", "--sem-abrir"]
