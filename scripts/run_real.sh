#!/usr/bin/env bash
# One command to run the REAL Argus demo on the AMD MI300X.
# Serves a local Gemma model with vLLM, then launches the dashboard on real
# PaySim with Fireworks as the escalation tier.
#
# Run this ON the AMD Developer Cloud notebook (ROCm 7.2 + vLLM image):
#     FIREWORKS_API_KEY=fw_xxx bash scripts/run_real.sh
#
# Then open the forwarded port 8080 in your browser and screen-record it.
set -e

: "${FIREWORKS_API_KEY:?Set FIREWORKS_API_KEY to your Fireworks key first}"
LOCAL_MODEL="${ARGUS_LOCAL_MODEL:-google/gemma-3-4b-it}"
PAYSIM="${ARGUS_PAYSIM:-data/paysim.csv}"
FW_MODEL="${FIREWORKS_MODEL:-accounts/fireworks/models/gpt-oss-120b}"

if [ ! -f "$PAYSIM" ]; then
  echo "PaySim not found at $PAYSIM."
  echo "Run:  python scripts/get_paysim.py   (or download ealaxi/paysim1 and save as $PAYSIM)"
  exit 1
fi

pip install -q -r requirements.txt

echo "[1/3] Serving local Gemma ($LOCAL_MODEL) with vLLM on :8000 ..."
vllm serve "$LOCAL_MODEL" --host 0.0.0.0 --port 8000 \
  --gpu-memory-utilization 0.9 --max-model-len 4096 --dtype auto > vllm.log 2>&1 &
VLLM_PID=$!
trap 'kill $VLLM_PID 2>/dev/null' EXIT

echo "[2/3] Waiting for vLLM to load (this is the model download + warmup) ..."
for i in $(seq 1 180); do
  if curl -sf http://localhost:8000/v1/models >/dev/null 2>&1; then echo "     vLLM ready."; break; fi
  sleep 5
done

echo "[3/3] Launching Argus on REAL PaySim at :8080 ..."
export ARGUS_MODE=hybrid
export ARGUS_LOCAL_BASE_URL=http://localhost:8000/v1
export ARGUS_LOCAL_MODEL="$LOCAL_MODEL"
export ARGUS_PAYSIM="$PAYSIM"
export FIREWORKS_MODEL="$FW_MODEL"
export ARGUS_DEMO_EPS="${ARGUS_DEMO_EPS:-8}"
echo "     Local Gemma handles the stream; only hard cases hit $FW_MODEL."
echo "     Open http://localhost:8080  (forward the port), then screen-record."
python -m uvicorn dashboard.server:app --host 0.0.0.0 --port 8080
