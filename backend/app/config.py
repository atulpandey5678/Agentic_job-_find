from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    openai_api_key: str
    supabase_url: str
    supabase_anon_key: str
    supabase_service_role_key: str
    serpapi_key: str = ""          # SERPAPI_KEY in .env
    serpapi_api_key: str = ""      # legacy alias
    frontend_url: str = "http://localhost:3000"
    environment: str = "development"

    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
        "extra": "ignore",         # ignore any unknown .env keys
    }


@lru_cache()
def get_settings() -> Settings:
    return Settings()
