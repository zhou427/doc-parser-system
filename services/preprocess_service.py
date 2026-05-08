from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image


class PreprocessService:
    def enhance_image(self, image_path: Path) -> Path:
        image = cv2.imread(str(image_path))
        if image is None:
            return image_path

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        denoised = cv2.fastNlMeansDenoising(gray, None, 15, 7, 21)
        contrast = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(denoised)
        corrected = self._deskew(contrast)

        output_path = image_path.with_name(f"{image_path.stem}_enhanced.png")
        cv2.imwrite(str(output_path), corrected)
        return output_path

    def _deskew(self, gray: np.ndarray) -> np.ndarray:
        coords = np.column_stack(np.where(gray < 245))
        if coords.size == 0:
            return gray

        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle

        if abs(angle) < 0.4 or abs(angle) > 12:
            return gray

        height, width = gray.shape[:2]
        center = (width // 2, height // 2)
        matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
        return cv2.warpAffine(gray, matrix, (width, height), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

    def image_size(self, image_path: Path) -> tuple[int, int]:
        with Image.open(image_path) as image:
            return image.size


preprocess_service = PreprocessService()
