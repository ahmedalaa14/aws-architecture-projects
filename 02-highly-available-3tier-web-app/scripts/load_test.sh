#!/usr/bin/env bash
set -euo pipefail

ALB_URL="${1:?Usage: ./load_test.sh <ALB_URL> [REQUEST_COUNT]}"
COUNT="${2:-12}"

echo "Testing load balancing distribution across ${COUNT} requests to ${ALB_URL}/health"
for i in $(seq 1 "${COUNT}"); do
  resp="$(curl -sS --max-time 5 "${ALB_URL}/health" || echo '{"error":"failed"}')"
  printf "[%02d] %s\n" "${i}" "${resp}"
done

echo ""
echo "Sending a short concurrent burst (10 parallel requests)..."
for _ in $(seq 1 10); do
  curl -sS -o /dev/null -w "%{http_code}\n" "${ALB_URL}/health" &
done
wait
echo "Load check finished."
