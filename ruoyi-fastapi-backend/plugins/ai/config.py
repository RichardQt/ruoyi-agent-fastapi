"""BFF settings for the AgentScope sidecar and Knowledge Base platform."""
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ROOT_ENV_FILE = PROJECT_ROOT / '.env'


class AiServiceSettings(BaseSettings):
    """Settings shared with the AgentScope sidecar via ``AI_SERVICE_*``."""

    model_config = SettingsConfigDict(env_prefix='AI_SERVICE_', extra='ignore')

    base_url: str = 'http://127.0.0.1:9100'
    internal_token: SecretStr = SecretStr('')
    platform_owner_id: str = 'ruoyi:platform'
    connect_timeout: float = 5.0
    request_timeout: float = 30.0


class KbServiceSettings(BaseSettings):
    """Settings for the external Knowledge Base platform loaded from project root ``.env``."""

    model_config = SettingsConfigDict(
        env_prefix='KB_SERVICE_',
        env_file=ROOT_ENV_FILE,
        env_file_encoding='utf-8',
        extra='ignore',
    )

    base_url: str = ''
    connect_timeout: float = 10.0
    request_timeout: float = 30.0
    upload_timeout: float = 120.0

    @field_validator('base_url', mode='before')
    @classmethod
    def _normalize_base_url(cls, value: object) -> str:
        if value is None:
            return ''
        return str(value).strip().rstrip('/')


_kb_settings_cache: tuple[int | None, KbServiceSettings] | None = None


def get_kb_service_settings() -> KbServiceSettings:
    """Return KB service settings, refreshing automatically if project root ``.env`` changes."""
    global _kb_settings_cache  # noqa: PLW0603
    mtime_ns = ROOT_ENV_FILE.stat().st_mtime_ns if ROOT_ENV_FILE.is_file() else None
    if _kb_settings_cache is None or _kb_settings_cache[0] != mtime_ns:
        _kb_settings_cache = (mtime_ns, KbServiceSettings())
    return _kb_settings_cache[1]


ai_service_settings = AiServiceSettings()
kb_service_settings = get_kb_service_settings()
