import os
from typing import Optional
from pydantic_settings import BaseSettings

_BACKEND_ENV = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")

class Settings(BaseSettings):
    PROJECT_NAME: str = "Gyantra"
    PORT: int = 8000
    HOST: str = "0.0.0.0"
    
    # MongoDB
    MONGODB_URI: str = ""
    DATABASE_NAME: str = "gyantra"
    
    # AI Providers
    AI_PRIMARY_PROVIDER: str = "mistral"
    AI_SECONDARY_PROVIDER: str = "openrouter"
    
    MISTRAL_API_KEY: Optional[str] = None
    MISTRAL_MODEL: str = "ministral-8b-latest"

    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL: Optional[str] = "llama-3.3-70b-versatile"
    
    OPENROUTER_API_KEY: Optional[str] = None
    OPENROUTER_MODEL: str = "liquid/lfm-3-1.7b:free"
    
    YOUTUBE_API_KEY: Optional[str] = ""

    # SMTP & Auth
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_EMAIL: str = ""
    SMTP_PASSWORD: str = ""
    AUTH_SECRET: str = "gyantra-auth-secret-key"
    
    model_config = {
        "env_file": _BACKEND_ENV,
        "extra": "ignore"
    }

settings = Settings()
