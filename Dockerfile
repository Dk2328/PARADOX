FROM node:22-bookworm-slim AS editor
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.14-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=10000 PARADOX_DEMO_SESSIONS=2
WORKDIR /srv/paradox/backend
COPY backend/requirements-production.txt ./
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libstdc++6 \
    && python -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: -r requirements-production.txt \
    && python -m pip check \
    && python -c "import z3; print(z3.get_version_string())"
COPY backend/app/ ./app/
COPY --from=editor /build/dist/ /srv/paradox/frontend/dist/
USER 10001:10001
EXPOSE 10000
HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/api/health',timeout=3).close()"
CMD ["sh","-c","exec python -m uvicorn app.public_demo:app --host 0.0.0.0 --port \"$PORT\" --workers 1 --limit-concurrency 24 --timeout-keep-alive 5 --no-proxy-headers --no-access-log"]
