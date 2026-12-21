from __future__ import annotations

from unittest.mock import patch

import pytest
from fastapi import HTTPException

from app.services.industry import service


def test_pdf_text_strips_markdown_but_keeps_the_numbers() -> None:
    markdown = "\n".join(
        [
            "# 决策简报",
            "",
            "> 这是**规则**记录，不是采购单。",
            "",
            "| 方案 | 到期可交 | 缺口 |",
            "| --- | ---: | ---: |",
            "| A | 960 | 240 |",
            "",
            "- 净可用资源：`600 − 120` · 成本 240 × ¥80",
            "- 路径 → 下一步",
        ]
    )

    plain = service._plain_text_for_pdf(markdown)

    assert plain.splitlines() == [
        "决策简报",
        "",
        "这是规则记录，不是采购单。",
        "",
        "方案   到期可交   缺口",
        "A   960   240",
        "",
        "- 净可用资源：600 - 120 | 成本 240 x ¥80",
        "- 路径 -> 下一步",
    ]
    assert "**" not in plain
    assert "| ---" not in plain


def test_render_report_pdf_without_reportlab_returns_clean_503() -> None:
    with patch("app.services.report_service._HAS_REPORTLAB", False):
        with pytest.raises(HTTPException) as raised:
            service.render_report_pdf("# 报告")

    assert raised.value.status_code == 503
    assert raised.value.detail == {
        "code": "pdf_dependency_missing",
        "message": "PDF 依赖未安装；Markdown 报告仍可下载",
    }


def test_render_report_pdf_does_not_leak_renderer_assertion() -> None:
    with (
        patch("app.services.report_service._HAS_REPORTLAB", True),
        patch("app.services.report_service._build_reportlab_pdf", side_effect=AssertionError("renderer missing")),
    ):
        with pytest.raises(HTTPException) as raised:
            service.render_report_pdf("# 报告")

    assert raised.value.status_code == 503
    assert raised.value.detail == {
        "code": "pdf_generation_failed",
        "message": "PDF 生成失败；Markdown 报告仍可下载",
    }


def test_pdf_availability_tracks_report_service() -> None:
    with patch("app.services.report_service._HAS_REPORTLAB", True):
        assert service._pdf_available() is True
    with patch("app.services.report_service._HAS_REPORTLAB", False):
        assert service._pdf_available() is False
