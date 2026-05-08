from __future__ import annotations

import shutil
import uuid
from pathlib import Path

import fitz
from PIL import Image, ImageDraw, ImageFont

from core.config import settings


class DocumentService:
    def save_upload(self, filename: str, source_file) -> tuple[str, Path]:
        suffix = Path(filename).suffix.lower()
        job_id = uuid.uuid4().hex
        safe_name = f"{job_id}{suffix}"
        target = settings.UPLOAD_DIR / safe_name
        with target.open("wb") as buffer:
            shutil.copyfileobj(source_file, buffer)
        return job_id, target

    def render_pages(self, file_path: Path, job_id: str) -> list[Path]:
        suffix = file_path.suffix.lower()
        output_dir = settings.PREVIEW_DIR / job_id
        output_dir.mkdir(parents=True, exist_ok=True)

        if suffix == ".pdf":
            return self._render_pdf(file_path, output_dir)
        if suffix == ".txt":
            return [self._render_text(file_path, output_dir)]
        return [self._copy_image(file_path, output_dir)]

    def _render_pdf(self, file_path: Path, output_dir: Path) -> list[Path]:
        pages: list[Path] = []
        document = fitz.open(file_path)
        zoom = settings.PDF_RENDER_ZOOM
        matrix = fitz.Matrix(zoom, zoom)
        for index in range(min(len(document), settings.MAX_RENDER_PAGES)):
            page = document[index]
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            target = output_dir / f"page_{index + 1}.png"
            pix.save(str(target))
            pages.append(target)
        document.close()
        return pages

    def _render_text(self, file_path: Path, output_dir: Path) -> Path:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        width, height = 1240, max(1754, 180 + len(text.splitlines()) * 34)
        image = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default()
        y = 64
        for line in text.splitlines() or [""]:
            draw.text((72, y), line[:110], fill=(26, 32, 44), font=font)
            y += 30
        target = output_dir / "page_1.png"
        image.save(target)
        return target

    def _copy_image(self, file_path: Path, output_dir: Path) -> Path:
        target = output_dir / "page_1.png"
        with Image.open(file_path) as image:
            image.convert("RGB").save(target)
        return target


document_service = DocumentService()
