FROM nvidia/cuda:12.2.0-runtime-ubuntu22.04

WORKDIR /workspace

# Set timezone
# ENV DEBIAN_FRONTEND=noninteractive
# ENV TZ=UTC

# Install system dependencies
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-dev \
    build-essential \
    git \
    wget \
    curl \
    netcat \
    && rm -rf /var/lib/apt/lists/*

# Upgrade pip
RUN pip3 install --upgrade pip

# Copy application files
COPY . /workspace/yoga_rag_app
WORKDIR /workspace/yoga_rag_app

# PyTorch built for CUDA 12. The default build needs CUDA 13, so with an older
# driver (550, CUDA 12.4) it sees no GPU.
RUN pip install --no-cache-dir torch==2.14.1 --index-url https://download.pytorch.org/whl/cu126

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Create necessary directories
RUN mkdir -p logs data

# Set proper permissions
RUN chmod -R 755 /workspace/yoga_rag_app

# Expose API port
EXPOSE 8006

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8006/health || exit 1

# Run the application
CMD ["uvicorn", "main_yoga_sutras:app", "--host", "0.0.0.0", "--port", "8006"]
