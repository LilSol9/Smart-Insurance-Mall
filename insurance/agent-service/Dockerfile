# 知识库 worker / beat（以及 API）共用的运行镜像
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# 先装依赖，利用 Docker 层缓存；依赖列表直接取自 pyproject.toml
COPY pyproject.toml ./
RUN python -c "import tomllib; print('\n'.join(tomllib.load(open('pyproject.toml', 'rb'))['project']['dependencies']))" > /tmp/requirements.txt \
    && pip install --no-cache-dir -r /tmp/requirements.txt

COPY . .

# API:    python -m app.main
# Worker: celery -A app.worker.celery_app worker -Q kb.ingest,kb.ingest.dead,kb.schedule -l info
# Beat:   celery -A app.worker.celery_app beat -l info
CMD ["python", "-m", "app.main"]
