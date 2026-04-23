from __future__ import annotations

import unittest
import uuid
from datetime import datetime, timezone

from app.schemas.report import ReportCreateRequest
from app.schemas.report import ReportItem
from app.services.report_service import ReportService


class ReportTypeCompatTest(unittest.TestCase):
    def test_create_request_accepts_legacy_values(self) -> None:
        req = ReportCreateRequest(run_id=uuid.uuid4(), report_type="summary")
        self.assertEqual(req.report_type, "simple")

        req2 = ReportCreateRequest(run_id=uuid.uuid4(), report_type="causal")
        self.assertEqual(req2.report_type, "detailed")

    def test_report_item_maps_legacy_to_public_type(self) -> None:
        now = datetime.now(timezone.utc)
        item = ReportItem.model_validate(
            {
                "id": str(uuid.uuid4()),
                "project_id": str(uuid.uuid4()),
                "run_id": str(uuid.uuid4()),
                "branch_id": None,
                "report_type": "summary",
                "title": "t",
                "status": "ready",
                "report_json": {},
                "markdown_content": "# r",
                "created_at": now,
                "updated_at": now,
            }
        )
        self.assertEqual(item.report_type, "simple")

        item2 = ReportItem.model_validate(
            {
                "id": str(uuid.uuid4()),
                "project_id": str(uuid.uuid4()),
                "run_id": str(uuid.uuid4()),
                "branch_id": None,
                "report_type": "causal",
                "title": "t2",
                "status": "ready",
                "report_json": {},
                "markdown_content": "# r2",
                "created_at": now,
                "updated_at": now,
            }
        )
        self.assertEqual(item2.report_type, "detailed")

    def test_service_maps_public_type_to_storage_type(self) -> None:
        self.assertEqual(ReportService._to_storage_report_type("simple"), "simple")
        self.assertEqual(ReportService._to_storage_report_type("detailed"), "detailed")


if __name__ == "__main__":
    unittest.main()
