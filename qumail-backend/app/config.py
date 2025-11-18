from pydantic_settings import BaseSettings
from pydantic import Field, ConfigDict
from functools import lru_cache

class Settings(BaseSettings):
    model_config = ConfigDict(
        case_sensitive=True,
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"  # Allow extra fields to be ignored
    )
    
    app_name: str = Field(default="QuMail Backend", alias="APP_NAME")
    app_version: str = Field(default="1.0.0", alias="APP_VERSION")
    app_env: str = Field(default="development", alias="APP_ENV")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    debug: bool = Field(default=False, alias="DEBUG")

    database_url: str = Field(default="sqlite+aiosqlite:///./qumail.db", alias="DATABASE_URL")

    secret_key: str = Field(alias="SECRET_KEY")
    access_token_expire_minutes: int = Field(default=60, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    encryption_master_key: str = Field(alias="ENCRYPTION_MASTER_KEY", description="Base64 fernet key")

    google_client_id: str = Field(alias="GOOGLE_CLIENT_ID")
    google_client_secret: str = Field(alias="GOOGLE_CLIENT_SECRET")
    google_redirect_uri: str = Field(alias="GOOGLE_REDIRECT_URI")

    # Cloud KM Configuration (preferred)
    use_cloud_km: bool = Field(default=True, alias="USE_CLOUD_KM")
    cloud_km_sender_url: str = Field(default="", alias="CLOUD_KM_SENDER_URL")
    cloud_km_receiver_url: str = Field(default="", alias="CLOUD_KM_RECEIVER_URL")
    cloud_km_client_id: str = Field(default="", alias="CLOUD_KM_CLIENT_ID")
    cloud_km_client_secret: str = Field(default="", alias="CLOUD_KM_CLIENT_SECRET")

    # Local KM Configuration (optional - only needed if USE_CLOUD_KM=false)
    km1_base_url: str = Field(default="http://127.0.0.1:8010", alias="KM1_BASE_URL")
    km2_base_url: str = Field(default="http://127.0.0.1:8020", alias="KM2_BASE_URL")
    km1_client_cert_pfx: str = Field(default="", alias="KM1_CLIENT_CERT_PFX")
    km2_client_cert_pfx: str = Field(default="", alias="KM2_CLIENT_CERT_PFX")
    km1_client_key: str = Field(default="", alias="KM1_CLIENT_KEY")
    km2_client_key: str = Field(default="", alias="KM2_CLIENT_KEY")
    km_client_cert_password: str = Field(default="", alias="KM_CLIENT_CERT_PASSWORD")
    km1_ca_cert: str = Field(default="", alias="KM1_CA_CERT")
    km2_ca_cert: str = Field(default="", alias="KM2_CA_CERT")
    sender_sae_id: int = Field(default=1, alias="SENDER_SAE_ID")
    receiver_sae_id: int = Field(default=2, alias="RECEIVER_SAE_ID")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_file: str = Field(default="qumail-backend.log", alias="LOG_FILE")
    
    # CORS and security
    allowed_origins: str = Field(default="http://localhost:3000", alias="ALLOWED_ORIGINS")
    cors_enabled: bool = Field(default=True, alias="CORS_ENABLED")
    
    # Rate limiting
    rate_limit_requests_per_minute: int = Field(default=60, alias="RATE_LIMIT_REQUESTS_PER_MINUTE")
    
    # Development settings
    reload_on_change: bool = Field(default=False, alias="RELOAD_ON_CHANGE")
    show_docs: bool = Field(default=True, alias="SHOW_DOCS")
    
    # Health and monitoring
    health_check_timeout: int = Field(default=10, alias="HEALTH_CHECK_TIMEOUT")
    km_connection_timeout: int = Field(default=5, alias="KM_CONNECTION_TIMEOUT")
    
    # Performance
    workers: int = Field(default=1, alias="WORKERS")
    max_connections: int = Field(default=100, alias="MAX_CONNECTIONS")
    keepalive_timeout: int = Field(default=5, alias="KEEPALIVE_TIMEOUT")

def get_settings() -> Settings:
    return Settings()  # type: ignore
