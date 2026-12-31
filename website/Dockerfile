# The website: the page, the API, and the question files it imports.
# Built from this folder, plus the shared data/ folder (see compose.yaml).

FROM node:22-slim AS page
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
# The CPU build of PyTorch: the search model runs on the CPU
RUN pip install --no-cache-dir torch==2.14.1+cpu --extra-index-url https://download.pytorch.org/whl/cpu
# The same folders as in the repository: the code finds its files from where it is
WORKDIR /srv/website/backend
COPY backend/requirements.txt ./
RUN grep -v '^pytest' requirements.txt > /tmp/requirements.txt && pip install --no-cache-dir -r /tmp/requirements.txt

# The search model runs code of its own, so the site does not run as root
RUN useradd --create-home app && mkdir /hf && chown app /hf

COPY backend/ ./
COPY --from=page /build/dist /srv/website/frontend/dist
COPY --from=data . /srv/data/

USER app
ENV HF_HOME=/hf HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
# Only the web server reaches this port, so the visitor's address it passes on is trusted
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
