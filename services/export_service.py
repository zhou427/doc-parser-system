from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import fitz
from docx import Document

from core.config import settings


class ExportService:
    def export(self, job_id: str, result: dict[str, Any], file_format: str) -> Path:
        if file_format == "json":
            return self._export_json(job_id, result)
        if file_format == "docx":
            return self._export_docx(job_id, result)
        if file_format == "pdf":
            return self._export_pdf(job_id, result)
        raise ValueError("不支持的导出格式")

    def _export_json(self, job_id: str, result: dict[str, Any]) -> Path:
        path = settings.EXPORT_DIR / f"{job_id}.json"
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def _export_docx(self, job_id: str, result: dict[str, Any]) -> Path:
        path = settings.EXPORT_DIR / f"{job_id}.docx"
        analysis = result.get("analysis") or {}
        document = Document()
        document.add_heading("复杂文档智能解析与合规审查报告", level=1)
        document.add_paragraph(f"文件名：{result.get('filename', '')}")
        document.add_paragraph(f"文档类型：{analysis.get('document_type', '')}")
        document.add_heading("一、摘要", level=2)
        document.add_paragraph(analysis.get("summary", ""))
        document.add_heading("二、核心要素", level=2)
        table = document.add_table(rows=1, cols=2)
        table.rows[0].cells[0].text = "字段"
        table.rows[0].cells[1].text = "识别结果"
        for key, value in (analysis.get("entities") or {}).items():
            row = table.add_row().cells
            row[0].text = key
            row[1].text = str(value)
        document.add_heading("三、合规风险", level=2)
        for risk in analysis.get("risks") or []:
            document.add_paragraph(f"[{risk.get('level', '')}] {risk.get('title', '')}", style="List Bullet")
            document.add_paragraph(risk.get("detail", ""))
            document.add_paragraph(f"建议：{risk.get('suggestion', '')}")
        document.save(path)
        return path

    def _export_pdf(self, job_id: str, result: dict[str, Any]) -> Path:
        path = settings.EXPORT_DIR / f"{job_id}.pdf"
        analysis = result.get("analysis") or {}
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        lines = [
            "复杂文档智能解析与合规审查报告",
            f"文件名: {result.get('filename', '')}",
            f"文档类型: {analysis.get('document_type', '')}",
            f"摘要: {analysis.get('summary', '')}",
            "",
            "核心要素:",
        ]
        for key, value in (analysis.get("entities") or {}).items():
            lines.append(f"- {key}: {value}")
        lines.append("")
        lines.append("合规风险:")
        for risk in analysis.get("risks") or []:
            lines.append(f"- [{risk.get('level', '')}] {risk.get('title', '')}: {risk.get('detail', '')}")
        page.insert_textbox(fitz.Rect(48, 48, 548, 792), "\n".join(lines), fontsize=10, fontname="china-s", encoding=fitz.TEXT_ENCODING_GREEK)
        doc.save(path)
        doc.close()
        return path

export_service = ExportService()
