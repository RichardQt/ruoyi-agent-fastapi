# -*- coding: utf-8 -*-
"""Configuration for the AgentScope sidecar."""
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Settings read from ``AI_SERVICE_*`` environment variables."""

    model_config = SettingsConfigDict(
        env_prefix='AI_SERVICE_',
        env_file=SERVICE_ROOT / '.env',
        env_file_encoding='utf-8',
        extra='ignore',
    )

    host: str = '127.0.0.1'
    port: int = 9100
    internal_token: SecretStr = SecretStr('')
    platform_owner_id: str = 'ruoyi:platform'

    storage_url: str = 'mysql+asyncmy://ruoyi_ai:change-me@127.0.0.1:3306/ruoyi_agentscope'

    message_bus: Literal['memory', 'redis'] = 'memory'
    redis_host: str = '127.0.0.1'
    redis_port: int = 6379
    redis_db: int = 3
    redis_password: str = ''

    qdrant_mode: Literal['path', 'url'] = 'path'
    qdrant_path: str = './data/qdrant'
    qdrant_url: str = 'http://127.0.0.1:6333'
    qdrant_api_key: str = ''

    workspace_dir: str = './data/workspaces'
    blob_dir: str = './data/blobs'
    allowed_stdio_commands: list[str] = []
    enable_index_worker: bool = True
    enable_scheduler: bool = False
    enable_public_hubs: bool = True
    log_level: str = 'INFO'

    @model_validator(mode='after')
    def _validate_and_resolve(self) -> 'Settings':
        if not self.internal_token.get_secret_value().strip():
            raise ValueError('AI_SERVICE_INTERNAL_TOKEN must be set')
        if not self.platform_owner_id.strip():
            raise ValueError('AI_SERVICE_PLATFORM_OWNER_ID must be set')
        self.workspace_dir = str(self._resolve(self.workspace_dir))
        self.blob_dir = str(self._resolve(self.blob_dir))
        self.qdrant_path = str(self._resolve(self.qdrant_path))
        return self

    @staticmethod
    def _resolve(value: str) -> Path:
        path = Path(value)
        return path if path.is_absolute() else (SERVICE_ROOT / path).resolve()


def get_settings() -> Settings:
    """Load settings from the environment and ``ai-service/.env``."""
    return Settings()
