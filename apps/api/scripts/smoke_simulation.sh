#!/usr/bin/env bash
set -euo pipefail

API_BASE_URL="${API_BASE_URL:-http://127.0.0.1:8000/api/v1}"
PROJECT_ID="${PROJECT_ID:-}"
PROJECT_NAME="${PROJECT_NAME:-Smoke Simulation Project}"
SCENARIO_TYPE="${SCENARIO_TYPE:-case_reasoning}"
DEMO_DATASET_CODE="${DEMO_DATASET_CODE:-case_demo_001}"
RUN_NAME="${RUN_NAME:-smoke_simulation}"
MAX_ROUNDS="${MAX_ROUNDS:-2}"

if ! command -v jq >/dev/null 2>&1; then
  echo "jq is required"
  exit 1
fi

echo "[1/3] health"
curl -s "$API_BASE_URL/health" | jq .

if [[ -z "$PROJECT_ID" ]]; then
  echo "[2/6] create project"
  PROJECT_ID="$(
    curl -s -X POST "$API_BASE_URL/projects" \
      -H 'Content-Type: application/json' \
      -d "{\"name\":\"$PROJECT_NAME\",\"scenario_type\":\"$SCENARIO_TYPE\",\"description\":\"smoke regression\",\"demo_dataset_code\":\"$DEMO_DATASET_CODE\"}" \
    | jq -r '.data.id'
  )"
else
  echo "[2/6] reuse project $PROJECT_ID"
fi

if [[ -z "$PROJECT_ID" || "$PROJECT_ID" == "null" ]]; then
  echo "failed to resolve project id"
  exit 1
fi

echo "project_id=$PROJECT_ID"

echo "[3/6] import demo"
curl -s -X POST "$API_BASE_URL/projects/$PROJECT_ID/documents/import-demo" \
  -H 'Content-Type: application/json' \
  -d "{\"demo_dataset_code\":\"$DEMO_DATASET_CODE\"}" \
  | jq .

echo "[4/6] extract"
curl -s -X POST "$API_BASE_URL/projects/$PROJECT_ID/extract" \
  -H 'Content-Type: application/json' \
  -d '{"provider":"rule"}' \
  | jq .

echo "[5/6] init agents"
curl -s -X POST "$API_BASE_URL/projects/$PROJECT_ID/agents/init" \
  -H 'Content-Type: application/json' \
  -d '{"provider":"rule"}' \
  | jq .

echo "[6/6] create simulation"
RUN_ID="$(
  curl -s -X POST "$API_BASE_URL/projects/$PROJECT_ID/simulations" \
    -H 'Content-Type: application/json' \
    -d "{\"run_name\":\"$RUN_NAME\",\"max_rounds\":$MAX_ROUNDS,\"provider\":\"rule\"}" \
  | jq -r '.data.run_id'
)"

if [[ -z "$RUN_ID" || "$RUN_ID" == "null" ]]; then
  echo "failed to create simulation run"
  exit 1
fi

echo "run_id=$RUN_ID"

echo "[verify] llm decisions"
DETAIL_JSON="$(curl -s "$API_BASE_URL/projects/$PROJECT_ID/simulations/$RUN_ID")"

echo "$DETAIL_JSON" | jq '.data.run.summary_json'
echo "$DETAIL_JSON" | jq '.data.events[] | {event_code, decision_source: .payload_json.decision_source, llm_error: .payload_json.llm_error, summary: .payload_json.decision_summary, rationale: .payload_json.decision_rationale}'

LLM_COUNT="$(echo "$DETAIL_JSON" | jq '[.data.events[] | select(.payload_json.decision_source == "llm_deepseek")] | length')"
FALLBACK_COUNT="$(echo "$DETAIL_JSON" | jq '[.data.events[] | select(.payload_json.decision_source == "fallback_rule")] | length')"

echo "llm_deepseek_count=$LLM_COUNT"
echo "fallback_rule_count=$FALLBACK_COUNT"

if [[ "$LLM_COUNT" -eq 0 ]]; then
  echo "smoke check failed: no llm_deepseek decisions detected"
  exit 1
fi

echo "smoke check passed"
