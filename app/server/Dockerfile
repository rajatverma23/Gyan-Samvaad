# The app server, for running it in public (see ../README.md, "Running the public server").
# Built from this folder, plus the shared data/ folder (see ../compose.yaml).
FROM python:3.12-slim
# The CPU build of PyTorch: the search model runs on the CPU
RUN pip install --no-cache-dir torch==2.14.1+cpu --extra-index-url https://download.pytorch.org/whl/cpu
# The same folders as in the repository: the code finds data/ from where it is
WORKDIR /srv/app/server
COPY requirements.txt ./
RUN grep -v '^pytest' requirements.txt > /tmp/requirements.txt && pip install --no-cache-dir -r /tmp/requirements.txt

# The search model runs code of its own, so the server does not run as root
RUN useradd --create-home app && mkdir /hf && chown app /hf

COPY alembic.ini ./
COPY migrations/ ./migrations/
COPY gyan_app/ ./gyan_app/
COPY --from=data . /srv/data/

USER app
ENV HF_HOME=/hf HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
# The visitor's address is taken from X-Forwarded-For only when Tailscale (FUNNEL_ADDRESS) sends it
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn gyan_app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=\"$FUNNEL_ADDRESS\""]
