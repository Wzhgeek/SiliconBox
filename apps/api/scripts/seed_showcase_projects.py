#!/usr/bin/env python3
"""Seed the cross-industry graph showcase projects.

Usage (from apps/api):

    PYTHONPATH=. python scripts/seed_showcase_projects.py
    PYTHONPATH=. python scripts/seed_showcase_projects.py --only L08,L12

The seed is idempotent by project code: existing rows owned by this seed are
replaced together with their documents/entities/relationships.
"""

from __future__ import annotations

import argparse

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.project import Project
from app.services.showcase_catalog import (
    SHOWCASE_CASES,
    SHOWCASE_CREATED_BY,
    build_showcase_case,
)
from app.services.showcase_evolution import (
    build_showcase_evolution,
    seed_evolution_rows,
)


def seed_showcase_projects(db: Session, levels: set[str] | None = None) -> list[tuple[str, str, int, int, str]]:
    selected = [case for case in SHOWCASE_CASES if not levels or case.level in levels]
    if levels and {case.level for case in selected} != levels:
        missing = sorted(levels - {case.level for case in selected})
        raise ValueError(f"unknown showcase levels: {missing}")

    results: list[tuple[str, str, int, int, str]] = []
    for case in selected:
        rowset = build_showcase_case(case)
        project: Project = rowset["project"]
        existing = db.scalar(select(Project).where(Project.code == project.code))
        if existing is not None:
            if existing.created_by != SHOWCASE_CREATED_BY:
                raise RuntimeError(
                    f"project {project.code} already exists and is not owned by {SHOWCASE_CREATED_BY}"
                )
            # Database foreign keys cascade to documents, entities, relationships,
            # and all other project-scoped rows.
            db.execute(delete(Project).where(Project.id == existing.id))
            db.flush()

        db.add(project)
        db.flush()
        db.add_all(rowset["documents"])
        db.flush()
        db.add_all(rowset["entities"])
        db.flush()
        db.add_all(rowset["relationships"])
        db.flush()
        evolution_rows = build_showcase_evolution(case, rowset)
        seed_evolution_rows(db, project, evolution_rows)
        counts = rowset["counts"]
        results.append((case.level, project.name, counts["nodes"], counts["edges"], "seeded"))
        print(
            f"[seed] {case.level} {project.name}: {counts['nodes']} nodes / {counts['edges']} edges"
            f" / {len(evolution_rows['runs'])} evolution runs"
        )

    db.commit()
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", help="comma-separated showcase levels, e.g. L08,L12")
    args = parser.parse_args()
    levels = {item.strip().upper() for item in args.only.split(",") if item.strip()} if args.only else None
    with SessionLocal() as db:
        results = seed_showcase_projects(db, levels)
    total_nodes = sum(row[2] for row in results)
    total_edges = sum(row[3] for row in results)
    print(f"[seed] complete: {len(results)} projects, {total_nodes} nodes, {total_edges} edges")


if __name__ == "__main__":
    main()
