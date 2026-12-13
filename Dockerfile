FROM python:3.12-slim AS api
COPY --from=ghcr.io/astral-sh/uv:0.9.30 /uv /usr/local/bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && apt-get clean
WORKDIR /srv/backend
COPY Fraud_Detection_System-dev/backend/ ./
COPY Fraud_Detection_System-dev/configs/ /srv/configs/
RUN --mount=type=secret,id=ca_bundle \
    if [ -f /run/secrets/ca_bundle ]; then export SSL_CERT_FILE=/run/secrets/ca_bundle; fi && \
    uv sync --locked --no-dev
ENV PATH="/srv/backend/.venv/bin:$PATH"
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM node:24-bookworm-slim AS ui
WORKDIR /web
COPY Fraud_Detection_System-dev/frontend/ ./
RUN --mount=type=secret,id=ca_bundle \
    if [ -f /run/secrets/ca_bundle ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/ca_bundle; fi && \
    npm ci && npm run build

FROM nginx:alpine AS web
COPY --from=ui /web/dist/ /usr/share/nginx/html/
COPY Fraud_Detection_System-dev/frontend/nginx.conf /etc/nginx/conf.d/default.conf
