from __future__ import annotations

from pathlib import Path
from typing import Callable

from services.compliance_service import compliance_service
from services.document_service import document_service
from services.job_store import job_store
from services.layout_service import layout_service
from services.llm_service import llm_service
from services.ocr_service import ocr_service


ProgressCallback = Callable[[int, str], None]


class DocumentPipeline:
    def process(self, job_id: str, filename: str, file_path: Path, model_config: dict | None = None) -> dict:
        def progress(value: int, stage: str) -> None:
            job_store.update(job_id, status="running", progress=value, stage=stage)

        try:
            progress(8, "渲染页面与生成预览")
            page_images = document_service.render_pages(file_path, job_id)

            progress(24, "图像增强与 OCR 识别")
            raw_text, blocks = ocr_service.extract(file_path, page_images)

            progress(46, "版面分析与视觉要素检测")
            pages = layout_service.build_page_previews(job_id, page_images, blocks)
            visual_elements = layout_service.detect_visual_elements(page_images, blocks)
            visual_payload = [item.model_dump() for item in visual_elements]

            progress(68, "多模态语义抽取")
            analysis = llm_service.analyze_document(raw_text, visual_payload, model_config or {"mode": "none"}, blocks)

            progress(86, "合规规则审查与知识重塑")
            analysis["risks"] = compliance_service.review(analysis, visual_payload)

            public_model_config = {
                key: value
                for key, value in (model_config or {"mode": "none"}).items()
                if key != "api_key"
            }
            result = {
                "job_id": job_id,
                "filename": filename,
                "raw_text": raw_text,
                "pages": [page.model_dump() for page in pages],
                "visual_elements": visual_payload,
                "analysis": analysis,
                "model_config": public_model_config,
                "pipeline": [
                    {"name": "自适应预处理", "status": "completed"},
                    {"name": "OCR 与版面块提取", "status": "completed"},
                    {"name": "视觉要素检测", "status": "completed"},
                    {"name": "语义抽取与合规审查", "status": "completed"},
                    {"name": "人机协同校验", "status": "ready"},
                ],
            }
            job_store.attach_result(job_id, result)
            return result
        except Exception as exc:
            job_store.fail(job_id, str(exc))
            raise


document_pipeline = DocumentPipeline()
