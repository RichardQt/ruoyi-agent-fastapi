"""BFF settings for the AgentScope sidecar."""
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class AiServiceSettings(BaseSettings):
    """Settings shared with the AgentScope sidecar via ``AI_SERVICE_*``."""

    model_config = SettingsConfigDict(env_prefix='AI_SERVICE_', extra='ignore')

    base_url: str = 'http://127.0.0.1:9100'
    internal_token: SecretStr = SecretStr('')
    platform_owner_id: str = 'ruoyi:platform'
    connect_timeout: float = 5.0
    request_timeout: float = 30.0


ai_service_settings = AiServiceSettings()
