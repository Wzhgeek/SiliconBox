from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Any


_TEXT_FILE_TYPES = frozenset({"txt", "md", "json", "csv"})
_MARKDOWN_PARSE_FILE_TYPES = frozenset({"pdf", "docx"})
_PDF_FAST_MIN_CHARS = 240


@dataclass(slots=True)
class DocumentParseResult:
    content_text: str | None
    parse_status: str
    parser: str | None = None
    parse_error: str | None = None


class DocumentParseService:
    """Parse uploaded files into text/markdown for downstream extraction."""

    _docling_converter: Any | None = None
    _docling_lock: Lock = Lock()

    def parse_file(self, file_path: Path, file_type: str) -> DocumentParseResult:
        normalized_type = file_type.lower().strip(".")

        if normalized_type in _TEXT_FILE_TYPES:
            return self._parse_text_file(file_path, normalized_type)
        if normalized_type in _MARKDOWN_PARSE_FILE_TYPES:
            return self._parse_markdown_file(file_path, normalized_type)
        return DocumentParseResult(
            content_text=None,
            parse_status="failed",
            parser=None,
            parse_error=f"unsupported_file_type:{normalized_type}",
        )

    def _parse_text_file(self, file_path: Path, normalized_type: str) -> DocumentParseResult:
        try:
            content = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            content = file_path.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            return DocumentParseResult(
                content_text=None,
                parse_status="failed",
                parser="plain_text",
                parse_error=self._fmt_error(f"read_{normalized_type}_failed", exc),
            )
        return DocumentParseResult(content_text=content, parse_status="success", parser="plain_text")

    def _parse_markdown_file(self, file_path: Path, normalized_type: str) -> DocumentParseResult:
        errors: list[str] = []

        if normalized_type == "pdf":
            md_fast, err_fast = self._parse_pdf_fast(file_path)
            if md_fast and len(md_fast.strip()) >= _PDF_FAST_MIN_CHARS:
                return DocumentParseResult(content_text=md_fast, parse_status="success", parser="pymupdf_fast")
            if err_fast:
                errors.append(err_fast)

        md_docling, err_docling = self._parse_with_docling(file_path)
        if md_docling and md_docling.strip():
            return DocumentParseResult(content_text=md_docling, parse_status="success", parser="docling")
        if err_docling:
            errors.append(err_docling)

        md_unstructured, err_unstructured = self._parse_with_unstructured(file_path)
        if md_unstructured and md_unstructured.strip():
            return DocumentParseResult(content_text=md_unstructured, parse_status="success", parser="unstructured")
        if err_unstructured:
            errors.append(err_unstructured)

        detail = "; ".join(errors[:3]) if errors else f"{normalized_type}_parse_empty"
        return DocumentParseResult(content_text=None, parse_status="failed", parser=None, parse_error=detail)

    @staticmethod
    def _parse_pdf_fast(file_path: Path) -> tuple[str | None, str | None]:
        """Fast path for text-based PDFs; avoids heavy model loading."""
        try:
            import fitz
        except Exception as exc:
            return None, DocumentParseService._fmt_error("pymupdf_unavailable", exc)

        try:
            pages: list[str] = []
            with fitz.open(str(file_path)) as pdf:
                for idx, page in enumerate(pdf, start=1):
                    text = (page.get_text("text") or "").strip()
                    if not text:
                        continue
                    pages.append(f"## Page {idx}\n\n{text}")
            markdown = DocumentParseService._normalize_markdown("\n\n".join(pages))
            if not markdown:
                return None, "pymupdf_fast_empty"
            return markdown, None
        except Exception as exc:
            return None, DocumentParseService._fmt_error("pymupdf_parse_failed", exc)

    @classmethod
    def _parse_with_docling(cls, file_path: Path) -> tuple[str | None, str | None]:
        converter, converter_error = cls._get_docling_converter()
        if converter is None:
            return None, converter_error

        try:
            result = converter.convert(str(file_path))
            document = getattr(result, "document", None)
            if document is None and hasattr(result, "export_to_markdown"):
                markdown = str(result.export_to_markdown() or "")
            elif document is not None and hasattr(document, "export_to_markdown"):
                markdown = str(document.export_to_markdown() or "")
            elif document is not None and hasattr(document, "to_markdown"):
                markdown = str(document.to_markdown() or "")
            else:
                return None, "docling_markdown_not_supported"
            markdown = cls._normalize_markdown(markdown)
            if not markdown.strip():
                return None, "docling_empty_output"
            return markdown, None
        except Exception as exc:
            return None, cls._fmt_error("docling_parse_failed", exc)

    @classmethod
    def _parse_with_unstructured(cls, file_path: Path) -> tuple[str | None, str | None]:
        try:
            from unstructured.partition.auto import partition
        except Exception as exc:
            return None, cls._fmt_error("unstructured_unavailable", exc)

        try:
            elements = partition(filename=str(file_path))
            markdown = cls._elements_to_markdown(elements)
            if not markdown.strip():
                return None, "unstructured_empty_output"
            return markdown, None
        except Exception as exc:
            return None, cls._fmt_error("unstructured_parse_failed", exc)

    @classmethod
    def _get_docling_converter(cls) -> tuple[Any | None, str | None]:
        if cls._docling_converter is not None:
            return cls._docling_converter, None
        with cls._docling_lock:
            if cls._docling_converter is not None:
                return cls._docling_converter, None
            try:
                from docling.document_converter import DocumentConverter
            except Exception as exc:
                return None, cls._fmt_error("docling_unavailable", exc)
            cls._docling_converter = DocumentConverter()
            return cls._docling_converter, None

    @staticmethod
    def _elements_to_markdown(elements: list[Any]) -> str:
        blocks: list[str] = []
        for item in elements:
            text = str(getattr(item, "text", "") or "").strip()
            if not text:
                continue
            category = str(getattr(item, "category", "") or "").strip().lower()
            if category in {"title", "header"}:
                blocks.append(f"# {text}")
            elif category in {"listitem", "list-item"}:
                blocks.append(f"- {text}")
            elif category in {"figurecaption", "caption"}:
                blocks.append(f"*{text}*")
            else:
                blocks.append(text)
        return DocumentParseService._normalize_markdown("\n\n".join(blocks))

    @staticmethod
    def _normalize_markdown(text: str) -> str:
        lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
        cleaned: list[str] = []
        blank_run = 0
        for line in lines:
            if line.strip():
                cleaned.append(line)
                blank_run = 0
            else:
                blank_run += 1
                if blank_run <= 1:
                    cleaned.append("")
        return "\n".join(cleaned).strip()

    @staticmethod
    def _fmt_error(prefix: str, exc: Exception) -> str:
        message = str(exc).strip().replace("\n", " ")
        if len(message) > 180:
            message = message[:180]
        return f"{prefix}:{type(exc).__name__}:{message}" if message else f"{prefix}:{type(exc).__name__}"
