FROM python:3.12-slim@sha256:4a68d3169325c47e1bafbb86425220f03fbdff6f079a419e8d39407183288217

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends \
    ffmpeg espeak-ng fonts-dejavu-core curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md ./
COPY app ./app
COPY scripts ./scripts
RUN pip install --upgrade --force-reinstall pip "setuptools>=78.1.1" && pip install .
RUN pip install --upgrade --force-reinstall pip "setuptools>=78.1.1" \
    && pip install . \
    && pip uninstall -y setuptools \
    && rm -rf /usr/local/lib/python3.12/ensurepip \
    && find /usr -name "*setuptools*70.3.0*" -exec rm -rf {} + \
    && python -c "import importlib.util, pathlib; assert importlib.util.find_spec('setuptools') is None, 'setuptools still importable'; assert not list(pathlib.Path('/usr').rglob('*setuptools*70.3.0*')), 'setuptools 70.3.0 files still present'"
COPY alembic.ini ./
COPY migrations ./migrations

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /workspace /data/credentials \
    && chown -R appuser:appuser /app /workspace /data
USER appuser

EXPOSE 8000 8765
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
