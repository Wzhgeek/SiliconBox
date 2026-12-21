#!/usr/bin/env bash
# 一键启动：后端 API（apps/api）+ 前端工作台（apps/web）
# 用法：./start-dev.sh
# 依赖：Conda（环境 ss）; Node.js + npm；Docker（本地 PostgreSQL + Neo4j）
# 默认：docker compose up -d；跳过请设 SKIP_DOCKER=1
# 默认：pip 安装 apps/api/requirements.txt；跳过请设 SKIP_PIP_INSTALL=1

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

API_PORT="${API_PORT:-8000}"
WEB_PORT="${WEB_PORT:-3001}"
WEB_DIR="$ROOT/apps/web"

cleanup() {
  if [[ -n "${API_PID:-}" ]] && kill -0 "$API_PID" 2>/dev/null; then
    kill "$API_PID" 2>/dev/null || true
    wait "$API_PID" 2>/dev/null || true
  fi
  rm -f "${API_LOG:-}"
}
trap cleanup EXIT INT TERM

if [[ ! -f "$ROOT/.env" ]]; then
  echo "提示: 未找到根目录 .env，请先: cp .env.example .env 并补齐配置。" >&2
fi

if ! command -v conda >/dev/null 2>&1; then
  echo "错误: 未找到 conda，请先安装 Anaconda/Miniconda，并创建 ss 环境。" >&2
  exit 1
fi
if ! command -v npm >/dev/null 2>&1; then
  echo "错误: 未找到 npm，请先安装 Node.js。" >&2
  exit 1
fi

CONDA_BASE="$(conda info --base 2>/dev/null || true)"
if [[ -z "${CONDA_BASE}" || ! -f "${CONDA_BASE}/etc/profile.d/conda.sh" ]]; then
  echo "错误: 无法定位 conda 初始化脚本，请确认 conda 安装正常。" >&2
  exit 1
fi
# shellcheck disable=SC1090
source "${CONDA_BASE}/etc/profile.d/conda.sh"
if ! conda env list | awk '{print $1}' | grep -qx "ss"; then
  echo "错误: 未找到 conda 环境 'ss'，请先创建后再启动。" >&2
  exit 1
fi
conda activate ss

if ! command -v python >/dev/null 2>&1; then
  echo "错误: conda 环境 ss 中未找到 python。" >&2
  exit 1
fi

# API 已改为默认拒绝匿名访问。为了让一键本地开发继续可用，同时不把密钥
# 写进仓库：优先使用当前 shell / 根目录 .env 的 APP_API_KEY；都没有时只
# 为本次会话生成一个临时密钥，并同步给 Vite 注入 X-API-Key。
read_env_value() {
  local key="$1"
  [[ -f "$ROOT/.env" ]] || return 0
  grep -E "^[[:space:]]*${key}=" "$ROOT/.env" 2>/dev/null \
    | tail -1 \
    | cut -d= -f2- \
    | tr -d '\r' \
    | sed -E "s/^[[:space:]]+//; s/[[:space:]]+$//; s/^[\"']//; s/[\"']$//"
}

if [[ -z "${APP_API_KEY:-}" ]]; then
  APP_API_KEY="$(read_env_value APP_API_KEY)"
fi
if [[ -z "${APP_API_KEY:-}" ]]; then
  APP_API_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
  echo "提示: 未配置 APP_API_KEY，已为本次本地会话生成临时访问密钥（不会写入 .env）。"
fi
export APP_API_KEY
export VITE_API_KEY="${VITE_API_KEY:-$APP_API_KEY}"

if [[ "${SKIP_DOCKER:-0}" != "1" ]]; then
  if ! command -v docker >/dev/null 2>&1; then
    echo "提示: 未找到 docker 命令，跳过本地数据库。若 API 无法连接数据库，请安装 Docker 并启动守护进程，或设置远程库连接。" >&2
  else
    echo "启动 Docker 服务（PostgreSQL、Neo4j）..."
    cd "$ROOT"
    if docker compose up -d 2>/dev/null; then
      :
    elif docker-compose up -d 2>/dev/null; then
      :
    else
      echo "错误: 无法执行 docker compose。请确认 Docker Desktop 或 docker 服务已启动，且当前目录可访问 ${ROOT}/docker-compose.yml。" >&2
      exit 1
    fi
  fi
fi

# 在 API 启动前把内置场景（含案件/舆情/世界杯/审稿/三国）写入 PostgreSQL，首次 clone + compose 后即可在 UI 看到
if [[ "${SKIP_SCENARIO_BOOTSTRAP:-0}" != "1" ]] && [[ "${SKIP_DOCKER:-0}" != "1" ]]; then
  echo "预置内置场景模板（连接数据库）..."
  _bs_ok=0
  for _i in $(seq 1 45); do
    if (cd "$ROOT/apps/api" && python scripts/bootstrap_scenarios.py); then
      _bs_ok=1
      break
    fi
    sleep 1
  done
  if [[ "$_bs_ok" != "1" ]]; then
    echo "提示: 场景预置未成功（数据库未就绪或未配置 .env）；uvicorn 启动时仍会重试写入。" >&2
  fi
fi

if [[ ! -d "$WEB_DIR/node_modules" ]]; then
  echo "首次运行：安装前端依赖..."
  (cd "$WEB_DIR" && npm install)
fi

if [[ "${SKIP_PIP_INSTALL:-0}" != "1" ]]; then
  echo "安装后端 Python 依赖（conda env: ss）..."
  python -m pip install -r "$ROOT/apps/api/requirements.txt"
fi

API_LOG="$ROOT/.api_dev.log"
echo "启动后端: http://127.0.0.1:${API_PORT}  (日志: ${API_LOG})"

# Kill any process already listening on the API port so we get a clean start.
_already=$(lsof -ti "tcp:${API_PORT}" -s tcp:LISTEN 2>/dev/null || true)
if [[ -n "${_already}" ]]; then
  echo "端口 ${API_PORT} 已被占用，终止旧进程: ${_already}"
  kill ${_already} 2>/dev/null || true
  sleep 1
fi
# Redirect uvicorn output to a log file so startup errors are captured
# and normal request logs don't interleave with frontend output.
: > "$API_LOG"
(
  cd "$ROOT/apps/api"
  exec python -m uvicorn app.main:app --reload --host 0.0.0.0 --port "$API_PORT" 2>&1 | tee -a "$API_LOG"
) &
API_PID=$!

# Wait for the backend to become healthy, up to 30 seconds.
echo -n "等待后端就绪"
_health_ok=0
for _i in $(seq 1 30); do
  if kill -0 "$API_PID" 2>/dev/null && curl -s -o /dev/null "http://127.0.0.1:${API_PORT}/api/v1/health" 2>/dev/null; then
    _health_ok=1
    break
  fi
  # If the backend process died, show the last few lines of the log.
  if ! kill -0 "$API_PID" 2>/dev/null; then
    echo ""
    echo "错误: 后端进程已退出。最近日志："
    tail -20 "$API_LOG" 2>/dev/null || true
    exit 1
  fi
  echo -n "."
  sleep 1
done
echo ""

if [[ "$_health_ok" != "1" ]]; then
  echo "错误: 后端在 30 秒内未就绪。最近日志："
  tail -20 "$API_LOG" 2>/dev/null || true
  exit 1
fi
echo "后端已就绪 ✓"

echo "启动前端 apps/web: http://localhost:${WEB_PORT}（/api/v1 代理到本机 ${API_PORT}）"
echo "按 Ctrl+C 可同时结束前后端。"
cd "$WEB_DIR"
VITE_API_PROXY_TARGET="http://127.0.0.1:${API_PORT}" npm run dev -- --host 0.0.0.0 --port "$WEB_PORT"
