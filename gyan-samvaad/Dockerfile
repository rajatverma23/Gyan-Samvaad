# The website: the page, the API, and the question files it imports.
# Built from the repository root (see compose.yaml), because the question files are outside this folder.

FROM node:22-slim AS page
WORKDIR /build
COPY gyan-samvaad/frontend/package.json gyan-samvaad/frontend/package-lock.json ./
RUN npm ci
COPY gyan-samvaad/frontend/ ./
RUN npm run build

FROM python:3.12-slim
# The CPU build of PyTorch: the search model runs on the CPU
RUN pip install --no-cache-dir torch==2.14.1+cpu --extra-index-url https://download.pytorch.org/whl/cpu
# The same folders as in the repository: the code finds its files from where it is
WORKDIR /srv/gyan-samvaad/backend
COPY gyan-samvaad/backend/requirements.txt ./
RUN grep -v '^pytest' requirements.txt > /tmp/requirements.txt && pip install --no-cache-dir -r /tmp/requirements.txt

# The search model runs code of its own, so the site does not run as root
RUN useradd --create-home app && mkdir /hf && chown app /hf

COPY gyan-samvaad/backend/ ./
COPY --from=page /build/dist /srv/gyan-samvaad/frontend/dist
COPY yoga_models/yoga_rag_app_no_mongo_ii_eng_hin_latest/data /srv/yoga_models/yoga_rag_app_no_mongo_ii_eng_hin_latest/data
COPY docs/hatha_references_to_fix.csv /srv/docs/

USER app
ENV HF_HOME=/hf HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
# Only the web server reaches this port, so the visitor's address it passes on is trusted
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
