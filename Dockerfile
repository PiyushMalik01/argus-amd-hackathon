# Argus app container — the dashboard + cascade engine.
# (Model serving runs separately via vLLM on the MI300X; this container connects
#  to it over the network, plus Fireworks for escalation.)
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY argus ./argus
COPY dashboard ./dashboard
COPY scripts ./scripts
COPY run_demo.py .

# Defaults; override at runtime for real Gemma:
#   -e ARGUS_MODE=hybrid -e ARGUS_LOCAL_BASE_URL=http://host:8000/v1
#   -e FIREWORKS_API_KEY=... -e ARGUS_PAYSIM=/data/paysim.csv
ENV ARGUS_MODE=mock \
    ARGUS_DEMO_EPS=25 \
    PYTHONUNBUFFERED=1

EXPOSE 8080

CMD ["python", "-m", "uvicorn", "dashboard.server:app", "--host", "0.0.0.0", "--port", "8080"]
