FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN groupadd --system lexidia && useradd --system --gid lexidia --home /app lexidia

COPY requirements.txt ./
RUN python -m pip install --no-input -r requirements.txt \
    && python -m spacy download en_core_web_md \
    && mkdir -p /app/data/cache/nltk_data \
    && python -c "import nltk; nltk.download('wordnet', download_dir='/app/data/cache/nltk_data', quiet=True, raise_on_error=True)"

COPY --chown=lexidia:lexidia . .
RUN mkdir -p /app/frontend/static /app/frontend/templates /app/data \
    && chown -R lexidia:lexidia /app/data /app/frontend

USER lexidia
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/api/health', timeout=3)" || exit 1

CMD ["python", "scripts/run_dev.py", "--no-reload"]
