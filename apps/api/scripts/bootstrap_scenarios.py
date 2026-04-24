#!/usr/bin/env python3
"""将内置场景模板写入数据库（与 uvicorn 启动时相同逻辑）。

用法（在 apps/api 目录或仓库根目录均可，需已配置 DATABASE_URL / .env）:
  cd apps/api && python scripts/bootstrap_scenarios.py

用于 docker compose up 后、首次启动 API 前预置场景；重复执行安全（幂等）。"""
from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    api_root = Path(__file__).resolve().parents[1]
    if str(api_root) not in sys.path:
        sys.path.insert(0, str(api_root))

    from app.main import run_app_startup_bootstrap
    from app.repositories.scenario import list_scenarios
    from app.db.session import SessionLocal

    run_app_startup_bootstrap()
    db = SessionLocal()
    try:
        rows = list_scenarios(db)
    finally:
        db.close()

    print(f"OK: {len(rows)} scenario(s) in database:")
    for r in rows:
        pub = "published" if r.published_at else "draft"
        print(f"  - {r.scenario_type}: {r.display_name} ({pub}, enabled={r.enabled})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
