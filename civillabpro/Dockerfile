# CivilLabPro OS: one image that serves the API and the built web client.
#   docker build -t civillabpro -f civillabpro/Dockerfile civillabpro
# Built and run for 0.13.0 (1 January 2027; PLAT-025, docs/BACKLOG.md): against the compose file's PostGIS database,
# migrated on start, with the browser walkthrough through it. .dockerignore keeps a working tree's node_modules, .venv
# and secrets out of the context.

FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim AS app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY backend/pyproject.toml ./
COPY backend/app ./app
COPY backend/alembic ./alembic
COPY backend/alembic.ini ./
RUN pip install .
COPY --from=web /web/dist ./static
ENV CLP_ENV=production CLP_STATIC_DIR=/app/static
# Project files (PLAT-012) are kept in this folder unless CLP_STORAGE=s3; mount a volume on it (deploy/docker-compose.yml).
ENV CLP_STORAGE_DIR=/data/files
# Whose X-Forwarded-For and X-Forwarded-Proto to believe: "*" believes any peer, which is safe only when the proxy
# overwrites the header and nothing reaches port 8000 but the proxy. Set it to the proxy's address otherwise
# (OPERATIONS.md, "Sign-in limits"): the per-address sign-in limits count the address it yields.
ENV FORWARDED_ALLOW_IPS=*
# A home for the user, where ezdxf keeps its font cache.
RUN useradd --system --uid 10001 --create-home clp && mkdir -p /data/files && chown -R clp /app /data
USER clp
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4).status == 200 else 1)"
# Migrations run on start so a new release upgrades its own schema.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --no-access-log"]
