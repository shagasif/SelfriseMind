from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    app_name: str = "SelfriseMind API"
    app_env: str = "development"
    cors_origins: str = "http://localhost:3000"
    database_url: str = (
        "postgresql+asyncpg://selfrisemind:selfrisemind_dev_password@localhost:5433/selfrisemind"
    )
    jwt_secret_key: str = Field(..., min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    storage_dir: str = "storage"
    max_file_size_bytes: int = 500 * 1024 * 1024
    max_docx_size_bytes: int = 100 * 1024 * 1024
    max_image_size_bytes: int = 20 * 1024 * 1024
    max_pages_per_file: int = 1000
    max_files_per_workspace: int = 5
    max_workspace_storage_bytes: int = 2 * 1024 * 1024 * 1024
    upload_chunk_size_bytes: int = 5 * 1024 * 1024
    internal_page_batch_size: int = 10
    ocr_dpi: int = 300
    ocr_page_timeout_seconds: int = 30
    ocr_languages_arabic: str = "ara"
    ocr_languages_urdu_mixed: str = "urd+ara+eng"
    ocr_languages_default: str = "ara+eng"
    tesseract_cmd: str | None = None
    tessdata_dir: str = "tessdata"
    ollama_base_url: str = "http://localhost:11434"
    ollama_chat_model: str = "llama3.2:latest"
    ollama_num_ctx: int = 2048
    ollama_timeout_seconds: int = 90
    daily_teacher_message_limit: int = 100

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        """Return allowed CORS origins as a cleaned list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
