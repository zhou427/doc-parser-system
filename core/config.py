import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings:
    PROJECT_NAME: str = "复杂文档智能解析与合规审查系统"
    API_PREFIX: str = "/api"

    STORAGE_DIR: Path = BASE_DIR / "storage"
    UPLOAD_DIR: Path = STORAGE_DIR / "uploads"
    RESULT_DIR: Path = STORAGE_DIR / "results"
    PREVIEW_DIR: Path = STORAGE_DIR / "previews"
    EXPORT_DIR: Path = STORAGE_DIR / "exports"

    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")
    DEEPSEEK_BASE_URL: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    DEEPSEEK_MODEL: str = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    QWEN_API_KEY: str = os.getenv("QWEN_API_KEY", "")
    QWEN_BASE_URL: str = os.getenv("QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    OPENAI_COMPATIBLE_API_KEY: str = os.getenv("OPENAI_COMPATIBLE_API_KEY", "")
    OPENAI_COMPATIBLE_BASE_URL: str = os.getenv("OPENAI_COMPATIBLE_BASE_URL", "")
    ENABLE_LLM: bool = os.getenv("ENABLE_LLM", "true").lower() in {"1", "true", "yes"}

    OCR_LANG: str = os.getenv("OCR_LANG", "ch")
    MAX_RENDER_PAGES: int = int(os.getenv("MAX_RENDER_PAGES", "8"))
    PDF_RENDER_ZOOM: float = float(os.getenv("PDF_RENDER_ZOOM", "2.0"))

    ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".txt"}

    def ensure_dirs(self) -> None:
        for path in (
            self.STORAGE_DIR,
            self.UPLOAD_DIR,
            self.RESULT_DIR,
            self.PREVIEW_DIR,
            self.EXPORT_DIR,
        ):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
