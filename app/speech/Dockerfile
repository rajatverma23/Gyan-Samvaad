# The app's speech service: Shrutam-2 and Whisper (speech to text), Sooktam 2 (text to speech).
# The models are not in the image: compose.yaml mounts them from HF_HOME.
FROM python:3.10-slim

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*

# PyTorch built for CUDA 12.4, which a 550 driver runs
RUN pip install --no-cache-dir torch==2.6.0+cu124 torchaudio==2.6.0+cu124 --extra-index-url https://download.pytorch.org/whl/cu124
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r /app/requirements.txt

# The model code must not run as root
RUN useradd --create-home speech && mkdir /hf && chown speech /hf
COPY *.py /app/
WORKDIR /app
USER speech

ENV HF_HOME=/hf HF_HUB_OFFLINE=1 NUMBA_CACHE_DIR=/tmp PYTHONDONTWRITEBYTECODE=1
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
