# ─── Havells Insight OS — Backend (CUDA / RTX 4060) ─────────────
# Base image: PyTorch 2.3.1 + CUDA 12.1 pre-installed
FROM pytorch/pytorch:2.3.1-cuda12.1-cudnn8-runtime

# System deps
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps (torch already in base image — skip it in requirements)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Pre-download sentence transformer model into the image
# Runs at build time so containers start instantly
ENV SENTENCE_TRANSFORMERS_HOME=/root/.cache/sentence_transformers
ENV TRANSFORMERS_CACHE=/root/.cache/huggingface
RUN python -c "from sentence_transformers import SentenceTransformer; \
               SentenceTransformer('all-MiniLM-L6-v2')"

COPY . .

EXPOSE 8000

# 1 worker per GPU is correct — model lives in GPU VRAM
CMD ["uvicorn", "app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "1", \
     "--loop", "uvloop"]
