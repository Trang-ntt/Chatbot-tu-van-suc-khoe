FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY personal_health_tracker/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py .
COPY personal_health_tracker ./personal_health_tracker
RUN useradd --create-home appuser && mkdir /data && chown appuser /data
USER appuser
ENV APP_ENV=production DATABASE_PATH=/data/health_tracker.db
VOLUME /data
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
