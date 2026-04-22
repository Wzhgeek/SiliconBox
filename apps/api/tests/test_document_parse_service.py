from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services.document_parse_service import DocumentParseService


class DocumentParseServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.service = DocumentParseService()

    def test_parse_markdown_text_file(self) -> None:
        with tempfile.NamedTemporaryFile("w+", suffix=".md", delete=False, encoding="utf-8") as handle:
            handle.write("# title\n\nhello")
            file_path = Path(handle.name)
        try:
            result = self.service.parse_file(file_path, "md")
        finally:
            file_path.unlink(missing_ok=True)

        self.assertEqual(result.parse_status, "success")
        self.assertEqual(result.parser, "plain_text")
        self.assertIn("# title", result.content_text or "")

    def test_parse_pdf_prefers_docling(self) -> None:
        with (
            patch.object(DocumentParseService, "_parse_pdf_fast", return_value=(None, "pymupdf_fast_empty")),
            patch.object(DocumentParseService, "_parse_with_docling", return_value=("# parsed by docling", None)),
            patch.object(DocumentParseService, "_parse_with_unstructured", return_value=("# parsed by unstructured", None)),
        ):
            result = self.service.parse_file(Path("/tmp/demo.pdf"), "pdf")

        self.assertEqual(result.parse_status, "success")
        self.assertEqual(result.parser, "docling")
        self.assertIn("docling", result.content_text or "")

    def test_parse_pdf_falls_back_to_unstructured(self) -> None:
        with (
            patch.object(DocumentParseService, "_parse_pdf_fast", return_value=(None, "pymupdf_fast_empty")),
            patch.object(DocumentParseService, "_parse_with_docling", return_value=(None, "docling_unavailable")),
            patch.object(DocumentParseService, "_parse_with_unstructured", return_value=("# parsed by unstructured", None)),
        ):
            result = self.service.parse_file(Path("/tmp/demo.pdf"), "pdf")

        self.assertEqual(result.parse_status, "success")
        self.assertEqual(result.parser, "unstructured")
        self.assertIn("unstructured", result.content_text or "")

    def test_parse_pdf_failed_when_all_parsers_failed(self) -> None:
        with (
            patch.object(DocumentParseService, "_parse_pdf_fast", return_value=(None, "pymupdf_fast_empty")),
            patch.object(DocumentParseService, "_parse_with_docling", return_value=(None, "docling_unavailable")),
            patch.object(DocumentParseService, "_parse_with_unstructured", return_value=(None, "unstructured_unavailable")),
        ):
            result = self.service.parse_file(Path("/tmp/demo.pdf"), "pdf")

        self.assertEqual(result.parse_status, "failed")
        self.assertIsNone(result.content_text)
        self.assertIn("docling_unavailable", result.parse_error or "")

    def test_parse_pdf_uses_fast_path_when_text_is_available(self) -> None:
        with (
            patch.object(DocumentParseService, "_parse_pdf_fast", return_value=("# " + ("x" * 260), None)),
            patch.object(DocumentParseService, "_parse_with_docling") as docling_mock,
            patch.object(DocumentParseService, "_parse_with_unstructured") as unstructured_mock,
        ):
            result = self.service.parse_file(Path("/tmp/demo.pdf"), "pdf")

        self.assertEqual(result.parse_status, "success")
        self.assertEqual(result.parser, "pymupdf_fast")
        docling_mock.assert_not_called()
        unstructured_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
