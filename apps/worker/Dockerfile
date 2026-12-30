FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src:/app/apps/worker

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

COPY apps/worker ./apps/worker

CMD ["python", "-m", "app.main"]
