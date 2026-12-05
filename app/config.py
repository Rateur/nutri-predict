"""Configuration lue dans l'environnement (fichier .env en local). Aucun secret dans le code."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "NutriPredict"
    environment: str = "dev"
    database_url: str = "sqlite:///./nutripredict.db"
    # Clé AES-256 en base64 URL-safe (32 octets) pour les données de santé, et secret de signature JWT.
    encryption_key: str
    jwt_secret: str
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    # Clé d'API des partenaires pour l'API de données (C5), distincte des comptes utilisateurs.
    data_api_keys: str = ""
    allowed_origins: str = "http://localhost:8000"
    # Service LLM compatible OpenAI (Mistral par défaut). Sans clé : mode de secours déterministe.
    llm_api_url: str = "https://api.mistral.ai/v1/chat/completions"
    llm_model: str = "mistral-small-latest"
    llm_api_key: str = ""
    llm_timeout_seconds: float = 20
    # Modèles à raisonnement servis par Ollama (gpt-oss, qwen3) : "low" pour des réponses rapides en démonstration.
    llm_reasoning_effort: str = ""
    off_user_agent: str = "educational-data-pipeline/2.0"
    demo_password: str = ""
    # Jeton partagé avec Alertmanager pour le webhook /api/v1/ops/alerts
    alert_webhook_token: str = ""

    @property
    def data_api_key_set(self) -> set[str]:
        return {k.strip() for k in self.data_api_keys.split(",") if k.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
