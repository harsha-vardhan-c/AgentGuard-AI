FROM node:22-slim AS frontend
WORKDIR /app/ui
COPY ui/package*.json ./
RUN npm ci
COPY ui/main.tsx ./
RUN mkdir -p /app/agentguard/static && npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 API_HOST=0.0.0.0 MCP_HOST=127.0.0.1 AGENTGUARD_DB=/app/data/agentguard.db
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agentguard agentguard
COPY --from=frontend /app/agentguard/static/app.js agentguard/static/app.js
COPY run.py .
RUN mkdir -p /app/data
EXPOSE 8000
CMD ["sh","-c","export API_PORT=${PORT:-8000}; exec python run.py --no-browser"]
