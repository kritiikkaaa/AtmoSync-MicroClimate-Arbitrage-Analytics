FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY src /app/src
COPY dbt_atmosync /app/dbt_atmosync
ENV PYTHONPATH=/app/src

CMD ["python", "-m", "atmosync.orchestration.scheduler", "--once", "--dry-run"]
