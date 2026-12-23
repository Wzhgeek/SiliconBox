#!/usr/bin/env python3
"""Seed two four-round evolution demo runs for the HB-01 delivery project.

Usage (from apps/api):

    PYTHONPATH=. python scripts/seed_hb01_evolution.py
    PYTHONPATH=. python scripts/seed_hb01_evolution.py --project-id <uuid>

The script reuses the project's existing entities and relationships.  Existing
non-demo runs are preserved; earlier demo rows owned by this seeder are replaced.
"""

from __future__ import annotations

import argparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.extraction import Entity, Relationship
from app.models.project import Project
from app.services.showcase_evolution import build_hb01_evolution, seed_evolution_rows


def _find_hb01_project(db: Session, project_id: str | None = None) -> Project | None:
    statement = select(Project)
    if project_id:
        statement = statement.where(Project.id == project_id)
    else:
        statement = statement.where(
            Project.code.like("%HB-01%") | Project.name.like("%HB-01%")
        )
    return db.scalars(statement.order_by(Project.created_at.desc())).first()


def seed_hb01_evolution(db: Session, project_id: str | None = None) -> Project:
    project = _find_hb01_project(db, project_id)
    if project is None:
        raise SystemExit("No HB-01 project found.")
    entities = db.scalars(select(Entity).where(Entity.project_id == project.id)).all()
    relationships = db.scalars(
        select(Relationship).where(Relationship.project_id == project.id)
    ).all()
    rows = build_hb01_evolution(project, entities, relationships)
    seed_evolution_rows(db, project, rows)
    db.commit()
    print(
        f"[seed] {project.code} {project.name}: "
        f"{len(rows['agents'])} agents, {len(rows['runs'])} runs, "
        f"{len(rows['states'])} states, {len(rows['events'])} events"
    )
    return project


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-id", help="Specific HB-01 project UUID (defaults to latest match)")
    args = parser.parse_args()
    with SessionLocal() as db:
        seed_hb01_evolution(db, args.project_id)


if __name__ == "__main__":
    main()
