import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    inference_provider: str = os.getenv("INFERENCE_PROVIDER", "ollama")
    ollama_base_url: str = os.getenv(
        "OLLAMA_BASE_URL", "http://localhost:11434"
    ).rstrip("/")
    ollama_chat_model: str = os.getenv("OLLAMA_CHAT_MODEL", "")
    ollama_embedding_model: str = os.getenv("OLLAMA_EMBEDDING_MODEL", "")
    ollama_timeout_seconds: float = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120"))
    database_url: str = os.getenv("DATABASE_URL", "")
    database_admin_url: str = os.getenv("DATABASE_ADMIN_URL", "") or database_url
    database_audit_reader_url: str = (
        os.getenv("DATABASE_AUDIT_READER_URL", "") or database_admin_url
    )
    document_storage_path: str = os.getenv(
        "DOCUMENT_STORAGE_PATH", "/var/lib/airgap/documents"
    )
    clamav_host: str = os.getenv("CLAMAV_HOST", "clamav")
    clamav_port: int = int(os.getenv("CLAMAV_PORT", "3310"))
    clamav_timeout_seconds: float = float(os.getenv("CLAMAV_TIMEOUT_SECONDS", "15"))
    pdf_parser_url: str = os.getenv("PDF_PARSER_URL", "http://pdf-parser:8081")
    workspace_storage_quota_bytes: int = int(
        os.getenv("WORKSPACE_STORAGE_QUOTA_BYTES", "1073741824")
    )
    uploads_per_minute: int = int(os.getenv("UPLOADS_PER_MINUTE", "5"))
    oidc_issuer: str = os.getenv("OIDC_ISSUER", "").rstrip("/")
    oidc_audience: str = os.getenv("OIDC_AUDIENCE", "")
    oidc_jwks_url: str = os.getenv("OIDC_JWKS_URL", "")


settings = Settings()
