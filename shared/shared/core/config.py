from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    service_name: str = "shared"
    environment: str = "development"
    debug: bool = False
    version: str = "1.0.0"
    auto_create_tables: bool = True
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://jobintel:jobintel@localhost:5432/jobintel"
    redis_url: str = "redis://localhost:6379/0"
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672//"

    elasticsearch_url: str = "http://localhost:9200"
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "jobs"

    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_bucket: str = "jobintel"

    llm_provider: str = "openai"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_provider: str = "local"
    embedding_model: str = "all-MiniLM-L6-v2"
    llama_base_url: str = "http://localhost:11434/v1"
    llama_model: str = "llama3.1"

    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_ttl: int = 900
    refresh_token_ttl: int = 604800
    auth_enabled: bool = True
    cors_origins: str = "*"

    loki_url: str = "http://localhost:3100"

    upstreams: str = (
        "auth:8001,users:8002,scheduler:8003,company-discovery:8004,career-monitor:8005,"
        "job-collection:8006,ats-detection:8007,job-parsing:8008,ai-processing:8009,"
        "matching:8010,notifications:8011,analytics:8012,logs:8013"
    )

    linkedin_email: str = ""
    linkedin_password: str = ""
    glassdoor_username: str = ""
    glassdoor_password: str = ""
    indeed_email: str = ""
    indeed_password: str = ""
    naukri_email: str = ""
    naukri_password: str = ""
    zoho_client_id: str = ""
    zoho_client_secret: str = ""
    zoho_refresh_token: str = ""
    zoho_organization_id: str = ""

    crunchbase_api_key: str = ""
    producthunt_token: str = ""
    github_token: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
