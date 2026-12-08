# RegTime API and app image (CPU only). The language model runs in Ollama on the host.
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/models

COPY requirements.txt .
# The CPU build of torch keeps the image small (no CUDA libraries).
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt

COPY src ./src
COPY sql ./sql
COPY app ./app
COPY tests/fixtures ./tests/fixtures

EXPOSE 8000 8501
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
