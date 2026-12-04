# MicroJudge CPU service (fast mode = HHEM-2.1-Open).
#   docker build -t microjudge .
#   docker run -p 8000:8000 -e HF_TOKEN=... -v hf-cache:/root/.cache/huggingface microjudge
# HHEM is gated on Hugging Face: accept its terms once and pass HF_TOKEN at run time (never bake it into the image).
# Accurate mode (cascade) also needs MiniCheck: build with --build-arg WITH_MINICHECK=1 and run with --mode accurate.
FROM python:3.11-slim

ARG WITH_MINICHECK=0
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY configs ./configs
RUN pip install ".[serve]" && \
    if [ "$WITH_MINICHECK" = "1" ]; then pip install "minicheck @ git+https://github.com/Liyan06/MiniCheck.git@main"; fi

EXPOSE 8000
ENTRYPOINT ["python", "-m", "microjudge.api", "--policy", "configs/policy.json", "--host", "0.0.0.0", "--port", "8000"]
CMD ["--mode", "fast"]
