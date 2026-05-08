from __future__ import annotations

from pathlib import Path

import fitz

from core.config import settings
from models.schemas import BoundingBox, TextBlock
from services.preprocess_service import preprocess_service


class OCRService:
    def __init__(self) -> None:
        self._engine = None
        self._engine_error: str | None = None

    def extract(self, file_path: Path, page_images: list[Path]) -> tuple[str, list[TextBlock]]:
        if file_path.suffix.lower() == ".txt":
            return self._extract_text_file(file_path)

        blocks: list[TextBlock] = []
        for page_number, image_path in enumerate(page_images, start=1):
            enhanced_path = preprocess_service.enhance_image(image_path)
            blocks.extend(self._ocr_image(enhanced_path, page_number))

        if not blocks and file_path.suffix.lower() == ".pdf":
            blocks = self._extract_pdf_text(file_path)

        raw_text = self._attach_offsets(blocks)
        return raw_text, blocks

    def _load_engine(self):
        if self._engine or self._engine_error:
            return self._engine
        try:
            from paddleocr import PaddleOCR

            self._engine = PaddleOCR(use_textline_orientation=True, lang=settings.OCR_LANG)
        except Exception as exc:
            self._engine_error = str(exc)
        return self._engine

    def _ocr_image(self, image_path: Path, page_number: int) -> list[TextBlock]:
        engine = self._load_engine()
        if not engine:
            return []

        try:
            result = engine.ocr(str(image_path))
        except Exception:
            return []

        lines = result[0] if result and result[0] else []
        blocks: list[TextBlock] = []
        for index, line in enumerate(lines):
            points, payload = line
            text, confidence = payload
            xs = [point[0] for point in points]
            ys = [point[1] for point in points]
            x, y = min(xs), min(ys)
            w, h = max(xs) - x, max(ys) - y
            blocks.append(
                TextBlock(
                    id=f"p{page_number}_b{index + 1}",
                    page=page_number,
                    text=text,
                    confidence=float(confidence),
                    bbox=BoundingBox(x=x, y=y, w=w, h=h),
                    block_type=self._guess_block_type(text),
                )
            )
        return blocks

    def _extract_pdf_text(self, file_path: Path) -> list[TextBlock]:
        document = fitz.open(file_path)
        blocks: list[TextBlock] = []
        for index in range(min(len(document), settings.MAX_RENDER_PAGES)):
            page_index = index + 1
            page = document[index]
            for block_index, block in enumerate(page.get_text("blocks"), start=1):
                x0, y0, x1, y1, text, *_ = block
                clean = " ".join(str(text).split())
                if not clean:
                    continue
                scale = settings.PDF_RENDER_ZOOM
                blocks.append(
                    TextBlock(
                        id=f"p{page_index}_b{block_index}",
                        page=page_index,
                        text=clean,
                        confidence=0.88,
                        bbox=BoundingBox(x=x0 * scale, y=y0 * scale, w=(x1 - x0) * scale, h=(y1 - y0) * scale),
                        block_type=self._guess_block_type(clean),
                    )
                )
        document.close()
        return blocks

    def _extract_text_file(self, file_path: Path) -> tuple[str, list[TextBlock]]:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        blocks: list[TextBlock] = []
        y = 72
        cursor = 0
        for index, line in enumerate([line for line in text.splitlines() if line.strip()], start=1):
            clean = line.strip()
            start = text.find(clean, cursor)
            if start < 0:
                start = cursor
            end = start + len(clean)
            blocks.append(
                TextBlock(
                    id=f"p1_b{index}",
                    page=1,
                    text=clean,
                    confidence=1.0,
                    bbox=BoundingBox(x=72, y=y, w=min(980, max(120, len(line) * 14)), h=28),
                    block_type=self._guess_block_type(line),
                    char_start=start,
                    char_end=end,
                )
            )
            cursor = end
            y += 34
        return text, blocks

    @staticmethod
    def _attach_offsets(blocks: list[TextBlock]) -> str:
        cursor = 0
        lines: list[str] = []
        for block in blocks:
            block.char_start = cursor
            lines.append(block.text)
            cursor += len(block.text)
            block.char_end = cursor
            cursor += 1
        return "\n".join(lines)

    @staticmethod
    def _guess_block_type(text: str) -> str:
        if any(keyword in text for keyword in ("应当", "必须", "不得", "严禁", "条款")):
            return "clause"
        if any(keyword in text for keyword in ("合同", "协议", "规范", "办法")) and len(text) < 40:
            return "title"
        if any(keyword in text for keyword in ("金额", "日期", "甲方", "乙方", "签署方", "合同编号")):
            return "key_value"
        if "|" in text or "\t" in text:
            return "table"
        return "paragraph"


ocr_service = OCRService()
