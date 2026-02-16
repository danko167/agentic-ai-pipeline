import os
from dataclasses import dataclass
from dotenv import load_dotenv

# Load .env file (only once, at import time)
load_dotenv()

@dataclass(frozen=True)
class Settings:
    APP_TITLE: str = os.getenv("APP_TITLE", "Agentic AI Pipeline")
    APP_VERSION: str = os.getenv("APP_VERSION", "0.0.1")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_PII: bool = os.getenv("LOG_PII", "false").lower() in {"1", "true", "yes"}
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./app.db")

    CORS_ORIGINS: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
        if origin.strip()
    )

    AZURE_QUEUE_CONN: str = os.getenv("AZURE_QUEUE_CONN", "")
    AZURE_QUEUE_NAME: str = os.getenv("AZURE_QUEUE_NAME", "email-jobs")

    # M365 / Graph
    M365_TENANT_ID: str = os.getenv("M365_TENANT_ID", "")
    M365_CLIENT_ID: str = os.getenv("M365_CLIENT_ID", "")
    M365_CLIENT_SECRET: str = os.getenv("M365_CLIENT_SECRET", "")
    M365_GRAPH_BASE: str = os.getenv("M365_GRAPH_BASE", "https://graph.microsoft.com/v1.0")
    PUBLIC_BASE_URL: str = os.getenv("PUBLIC_BASE_URL", "")
    M365_CLIENT_STATE: str = os.getenv("M365_CLIENT_STATE", "agentic-ai-pipeline-demo")

    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    OPENAI_TIMEOUT_SECONDS: int = int(os.getenv("OPENAI_TIMEOUT_SECONDS", "30"))
    OPENAI_MAX_RETRIES: int = int(os.getenv("OPENAI_MAX_RETRIES", "3"))
    OPENAI_RETRY_BACKOFF_SECONDS: float = float(os.getenv("OPENAI_RETRY_BACKOFF_SECONDS", "1.0"))

    APP_TIMEZONE: str = os.getenv("APP_TIMEZONE", "UTC")

    SUBSCRIPTION_RENEW_INTERVAL_SECONDS: int = int(
        os.getenv("SUBSCRIPTION_RENEW_INTERVAL_SECONDS", "10800")
    )
    SUBSCRIPTION_RENEW_THRESHOLD_HOURS: int = int(
        os.getenv("SUBSCRIPTION_RENEW_THRESHOLD_HOURS", "4")
    )
    SUBSCRIPTION_SYNC_LOOKBACK_HOURS: int = int(
        os.getenv("SUBSCRIPTION_SYNC_LOOKBACK_HOURS", "24")
    )

settings = Settings()
