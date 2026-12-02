# Imagem de produção da Criattiva.sb (API FastAPI + loja + painel).
# Construir:  docker build -t criattiva-sb:$(git rev-parse --short HEAD) .
# Detalhes de execução, HTTPS, migrações e rollback: docs/DEPLOY.md
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_ENV=production \
    PORT=3000

WORKDIR /app

# Dependências primeiro, para o cache do Docker reaproveitar esta camada quando só o código muda.
COPY requirements.txt .
RUN pip install -r requirements.txt

# Usuário sem privilégios: o processo não roda como root.
RUN useradd --create-home --uid 10001 criattiva

# O código fica com o root e só pode ser lido pelo processo; a única pasta gravável é uploads/.
COPY app ./app
COPY db ./db
COPY public ./public
COPY scripts ./scripts
RUN mkdir -p uploads && chown criattiva:criattiva uploads

USER criattiva

# Imagens enviadas pelo painel. Monte um volume aqui para não perdê-las ao trocar de versão.
VOLUME ["/app/uploads"]
EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"3000\")}/api/v1/health', timeout=4)"

# --proxy-headers só confia nos IPs de FORWARDED_ALLOW_IPS (padrão: 127.0.0.1). Veja docs/DEPLOY.md.
# Um único processo: o limite de tentativas fica na memória e o pool já atende requisições em paralelo.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --proxy-headers --no-access-log"]
