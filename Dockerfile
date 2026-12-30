FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 API_HOST=0.0.0.0 AGENTGUARD_DB=/app/data/agentguard.db
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agentguard agentguard
COPY run.py .
EXPOSE 8000
CMD ["python","run.py","--no-browser"]
