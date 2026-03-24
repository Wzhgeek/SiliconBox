#!/usr/bin/env bash
set -euo pipefail

API_BASE_URL="${API_BASE_URL:-http://127.0.0.1:8000/api/v1}"
PROJECT_ID="${PROJECT_ID:-}"
PROJECT_NAME="${PROJECT_NAME:-Demo Showcase Project}"
SCENARIO_TYPE="${SCENARIO_TYPE:-case_reasoning}"
DEMO_DATASET_CODE="${DEMO_DATASET_CODE:-case_demo_001}"
RUN_NAME="${RUN_NAME:-demo_showcase_run}"
MAX_ROUNDS="${MAX_ROUNDS:-2}"
REPORT_TYPE="${REPORT_TYPE:-summary}"
REPORT_QUESTION="${REPORT_QUESTION:-请总结这次演化的关键转折和最重要的角色。}"

if ! command -v jq >/dev/null 2>&1; then
  echo "jq is required"
  exit 1
fi

echo "[1/9] health"
curl -s "$API_BASE_URL/health" | jq .

if [[ -z "$PROJECT_ID" ]]; then
  echo "[2/9] create project"
  PROJECT_ID="$(
    curl -s -X POST "$API_BASE_URL/projects" \
      -H 'Content-Type: application/json' \
      -d "{\"name\":\"$PROJECT_NAME\",\"scenario_type\":\"$SCENARIO_TYPE\",\"description\":\"demo showcase\",\"demo_dataset_code\":\"$DEMO_DATASET_CODE\"}" \
      | jq -r '.data.id'
  )"
else
  echo "[2/9] reuse project $PROJECT_ID"
fi

if [[ -z "$PROJECT_ID" || "$PROJECT_ID" == "null" ]]; then
  echo "failed to resolve project id"
  exit 1
fi

echo "project_id=$PROJECT_ID"

echo "[3/9] import demo"
curl -s -X POST "$API_BASE_URL/projects/$PROJECT_ID/documents/import-demo" \
  -H 'Content-Type: application/json' \
  -d "{\"demo_dataset_code\":\"$DEMO_DATASET_CODE\"}" \
  | jq .

echo "[4/9] extract"
curl -s -X POST "$API_BASE_URL/projects/$PROJECT_ID/extract" \
  -H 'Content-Type: application/json' \
  -d '{"provider":"rule"}' \
  | jq .

echo "[5/9] init agents"
curl -s -X POST "$API_BASE_URL/projects/$PROJECT_ID/agents/init" \
  -H 'Content-Type: application/json' \
  -d '{"provider":"rule"}' \
  | jq .

echo "[6/9] create simulation"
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

echo "[7/9] fetch dashboard and dynamic graph"
curl -s "$API_BASE_URL/projects/$PROJECT_ID/dashboard" | jq '.data | {counts, latest_round_summary, scenario_template}'
curl -s "$API_BASE_URL/projects/$PROJECT_ID/simulations/$RUN_ID/graph" | jq '.data.metadata'

echo "[8/9] build report"
REPORT_ID="$(
  curl -s -X POST "$API_BASE_URL/projects/$PROJECT_ID/reports" \
    -H 'Content-Type: application/json' \
    -d "{\"run_id\":\"$RUN_ID\",\"report_type\":\"$REPORT_TYPE\"}" \
    | jq -r '.data.report_id'
)"

if [[ -z "$REPORT_ID" || "$REPORT_ID" == "null" ]]; then
  echo "failed to create report"
  exit 1
fi
echo "report_id=$REPORT_ID"
curl -s "$API_BASE_URL/projects/$PROJECT_ID/reports/$REPORT_ID" | jq '.data.report_json.executive_summary'

echo "[9/9] ask report chat"
curl -s -X POST "$API_BASE_URL/projects/$PROJECT_ID/reports/$REPORT_ID/chat" \
  -H 'Content-Type: application/json' \
  -d "$(jq -nc --arg q "$REPORT_QUESTION" '{message:$q}')" \
  | jq '.data'

echo "demo showcase passed"
