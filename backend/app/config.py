"""
Application configuration management
"""
import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from cryptography.fernet import Fernet


class Settings(BaseSettings):
    """Application settings"""

    # Application
    APP_NAME: str = "XCert"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # API
    API_V1_PREFIX: str = "/api/v1"

    # Security
    SECRET_KEY: str = os.getenv("SECRET_KEY", "changeme-in-production")
    ENCRYPTION_KEY: str = os.getenv("ENCRYPTION_KEY", Fernet.generate_key().decode())
    API_TOKEN: Optional[str] = os.getenv("API_TOKEN")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "sqlite:///./data/db/xcert.db"
    )

    # ACME
    ACME_DIRECTORY_URL: str = os.getenv(
        "ACME_DIRECTORY_URL",
        "https://acme-v02.api.letsencrypt.org/directory"
    )
    ACME_STAGING_URL: str = "https://acme-staging-v02.api.letsencrypt.org/directory"
    ACME_EMAIL: Optional[str] = os.getenv("ACME_EMAIL")

    # Paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    DATA_DIR: Path = BASE_DIR.parent / "data"
    CERT_DIR: Path = DATA_DIR / "certs"
    LOG_DIR: Path = DATA_DIR / "logs"
    DB_DIR: Path = DATA_DIR / "db"

    # Certificate settings
    DEFAULT_KEY_SIZE: int = 2048  # RSA key size
    DEFAULT_RENEW_DAYS: int = 5  # Renew 5 days before expiry
    DNS_PROPAGATION_WAIT: int = 60  # Wait 60 seconds for DNS propagation

    # Scheduler
    SCHEDULER_ENABLED: bool = True
    RENEW_CHECK_INTERVAL_HOURS: int = 1
    CLEANUP_HOUR: int = 3  # Run cleanup at 3 AM

    # CORS
    CORS_ORIGINS: list = [
        "http://localhost",
        "http://localhost:3000",
        "http://localhost:8080",
        "http://localhost:5173",
    ]

    class Config:
        env_file = ".env"
        case_sensitive = True

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Ensure directories exist
        self.CERT_DIR.mkdir(parents=True, exist_ok=True)
        self.LOG_DIR.mkdir(parents=True, exist_ok=True)
        self.DB_DIR.mkdir(parents=True, exist_ok=True)


# Global settings instance
settings = Settings()
