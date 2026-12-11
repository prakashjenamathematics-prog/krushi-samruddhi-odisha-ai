import os
from pathlib import Path

from dotenv import load_dotenv

# Always load backend/.env reliably regardless of working directory
_BACKEND_ENV = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=_BACKEND_ENV)
load_dotenv()


class Config:
    # =========================================================================
    # MONGODB ATLAS CONFIGURATION (Primary Cloud Database)
    # =========================================================================
    MONGODB_URI = os.getenv("MONGODB_URI", "").strip()
    MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "krushi_samruddhi_odisha").strip()

    # Optional Legacy MySQL variables (used only by one-time migration scripts)
    MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "krushi_samruddhi_odisha")

    FLASK_PORT = int(os.getenv("PORT", os.getenv("FLASK_PORT", "5000")))
    SERVE_FRONTEND = os.getenv("SERVE_FRONTEND", "false").strip().lower() in ("1", "true", "yes")
    ALLOW_IFRAME_EMBED = os.getenv("ALLOW_IFRAME_EMBED", "false").strip().lower() in ("1", "true", "yes")

    JWT_SECRET_KEY = os.getenv(
        "JWT_SECRET_KEY",
        "krushi-samruddhi-odisha-dev-jwt-secret-change-in-production-2026",
    )
    JWT_EXPIRES_HOURS = int(os.getenv("JWT_EXPIRES_HOURS", "24"))

    WEATHER_PROVIDER = os.getenv("WEATHER_PROVIDER", "open-meteo")
    WEATHER_CACHE_TTL_MINUTES = int(os.getenv("WEATHER_CACHE_TTL_MINUTES", "60"))
    WEATHER_TIMEOUT_SECONDS = int(os.getenv("WEATHER_TIMEOUT_SECONDS", "8"))
    SOILGRIDS_TIMEOUT_SECONDS = int(os.getenv("SOILGRIDS_TIMEOUT_SECONDS", "5"))

    # Optional backend-only LLM credentials for generative SATHI synthesis (never exposed to frontend)
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()

    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024

    CORS_ORIGINS = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
        ).split(",")
        if o.strip()
    ]
