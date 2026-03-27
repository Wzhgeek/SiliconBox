from __future__ import annotations

import sys
import traceback
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal
from app.services.simulation_service import SimulationService


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("usage: debug_simulation_run.py <project_id>")

    project_id = uuid.UUID(sys.argv[1])
    db = SessionLocal()
    try:
        result = SimulationService(db).run(
            project_id=project_id,
            run_name="debug_simulation_run",
            max_rounds=1,
            provider="llm",
        )
        print(result)
    except Exception:
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    main()
