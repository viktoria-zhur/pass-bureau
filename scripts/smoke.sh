#!/usr/bin/env bash
# Smoke-тест: /health -> создать заявку -> выполнить действие.
set -euo pipefail
BASE="${BASE_URL:-http://localhost:8000}"

for _ in $(seq 1 30); do
  if curl -fsS "$BASE/health" >/dev/null 2>&1; then break; fi
  sleep 2
done
curl -fsS "$BASE/health"; echo

today=$(date +%F)
id=$(curl -fsS -X POST "$BASE/api/v1/pass-requests" \
  -H 'Content-Type: application/json' -H 'X-Role: host' -H 'X-Actor: smoke' \
  -d "{\"visitor_name\":\"Smoke Test\",\"visitor_document\":\"0000 000000\",\"purpose\":\"smoke\",\"visit_date_from\":\"$today\",\"visit_date_to\":\"$today\"}" \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')

curl -fsS -X POST "$BASE/api/v1/pass-requests/$id/actions/submit" \
  -H 'X-Role: host' -H 'X-Actor: smoke' | grep -q '"status":"on_review"'
echo "Smoke-тест пройден"
