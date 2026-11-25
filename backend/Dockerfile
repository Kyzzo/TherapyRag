# Backend API image. Built by docker-compose.yml (profile "app"); see docs/DEPLOYMENT.md.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/models/huggingface

WORKDIR /app

# CPU-only PyTorch first (the default build includes ~2 GB of GPU libraries we don't need),
# then everything else at the exact versions in requirements.txt.
COPY requirements.txt .
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 \
 && pip install --no-cache-dir -r requirements.txt

# Run as a normal user, not root. Created BEFORE the model download so nothing needs a chown later
# (a recursive chown copies every file it touches, e.g. the 180 MB of models, into a second image layer).
RUN useradd --create-home --uid 1000 app && mkdir -p /models && chown app /models /app
USER app

# Bake the embedding + reranker models into the image, so the first request doesn't download ~180 MB.
RUN python -c "from sentence_transformers import CrossEncoder, SentenceTransformer; \
SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2'); \
CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')"

COPY --chown=app . .
ENV HF_HUB_OFFLINE=1

EXPOSE 8000
# One worker: the rate limiter and the AI models live in memory per worker.
# Port: $PORT when the host sets one (Railway), else 8000. --forwarded-allow-ips: trust the host's proxy for https.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
