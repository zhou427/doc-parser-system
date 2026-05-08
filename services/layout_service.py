from __future__ import annotations

import re
from pathlib import Path

import cv2
import numpy as np

from models.schemas import BoundingBox, PagePreview, TextBlock, VisualElement
from services.preprocess_service import preprocess_service


class LayoutService:
    def build_page_previews(self, job_id: str, page_images: list[Path], blocks: list[TextBlock]) -> list[PagePreview]:
        pages: list[PagePreview] = []
        for page_number, image_path in enumerate(page_images, start=1):
            width, height = preprocess_service.image_size(image_path)
            page_blocks = [block for block in blocks if block.page == page_number]
            pages.append(
                PagePreview(
                    page=page_number,
                    width=width,
                    height=height,
                    image_url=f"/storage/previews/{job_id}/{image_path.name}",
                    blocks=page_blocks,
                )
            )
        return pages

    def detect_visual_elements(self, page_images: list[Path], blocks: list[TextBlock]) -> list[VisualElement]:
        elements: list[VisualElement] = []
        elements.extend(self._detect_stamps(page_images))
        elements.extend(self._detect_table_like_regions(blocks))
        elements.extend(self._detect_mandatory_clauses(blocks))
        return elements

    def _detect_stamps(self, page_images: list[Path]) -> list[VisualElement]:
        elements: list[VisualElement] = []
        for page_number, image_path in enumerate(page_images, start=1):
            image = cv2.imread(str(image_path))
            if image is None:
                continue
            hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
            lower1 = np.array([0, 70, 80])
            upper1 = np.array([12, 255, 255])
            lower2 = np.array([165, 70, 80])
            upper2 = np.array([180, 255, 255])
            mask = cv2.inRange(hsv, lower1, upper1) | cv2.inRange(hsv, lower2, upper2)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for index, contour in enumerate(contours[:4], start=1):
                area = cv2.contourArea(contour)
                if area < 600:
                    continue
                x, y, w, h = cv2.boundingRect(contour)
                elements.append(
                    VisualElement(
                        id=f"stamp_{page_number}_{index}",
                        page=page_number,
                        label="疑似合同公章",
                        confidence=min(0.96, 0.62 + area / 50000),
                        bbox=BoundingBox(x=x, y=y, w=w, h=h),
                        evidence="基于红色像素连通域检测",
                    )
                )
        return elements

    def _detect_table_like_regions(self, blocks: list[TextBlock]) -> list[VisualElement]:
        elements: list[VisualElement] = []
        for block in blocks:
            score = sum(token in block.text for token in ("金额", "数量", "单价", "合计", "参数", "指标", "表"))
            if block.block_type == "table" or score >= 2:
                elements.append(
                    VisualElement(
                        id=f"table_{block.id}",
                        page=block.page,
                        label="疑似表格或技术参数区",
                        confidence=0.78,
                        bbox=block.bbox,
                        evidence=block.text[:80],
                    )
                )
        return elements

    def _detect_mandatory_clauses(self, blocks: list[TextBlock]) -> list[VisualElement]:
        pattern = re.compile(r"(必须|应当|不得|严禁|强制|shall|must)", re.IGNORECASE)
        elements: list[VisualElement] = []
        for block in blocks:
            if pattern.search(block.text):
                elements.append(
                    VisualElement(
                        id=f"clause_{block.id}",
                        page=block.page,
                        label="强制性条款",
                        confidence=0.84,
                        bbox=block.bbox,
                        evidence=block.text[:120],
                    )
                )
        return elements


layout_service = LayoutService()
