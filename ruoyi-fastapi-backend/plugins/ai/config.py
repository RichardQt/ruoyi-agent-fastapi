from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ROOT_ENV_FILE = PROJECT_ROOT / '.env'


class AiServiceSettings(BaseSettings):
    """通过 AI_SERVICE_* 环境变量与 AgentScope 侧车共享的 BFF 配置。"""

    model_config = SettingsConfigDict(env_prefix='AI_SERVICE_', extra='ignore')

    base_url: str = Field(default='http://127.0.0.1:9100', description='侧车服务的基础地址')
    internal_token: SecretStr = Field(default=SecretStr(''), description='侧车鉴权使用的内部令牌')
    platform_owner_id: str = Field(default='ruoyi:platform', description='平台级资源的归属标识')
    connect_timeout: float = Field(default=5.0, description='连接超时秒数')
    request_timeout: float = Field(default=30.0, description='请求超时秒数')


class KbServiceSettings(BaseSettings):
    """外部知识库平台配置，从项目根目录 .env 文件加载。"""

    model_config = SettingsConfigDict(
        env_prefix='KB_SERVICE_',
        env_file=ROOT_ENV_FILE,
        env_file_encoding='utf-8',
        extra='ignore',
    )

    base_url: str = Field(default='', description='知识库平台的基础地址')
    connect_timeout: float = Field(default=10.0, description='连接超时秒数')
    request_timeout: float = Field(default=30.0, description='请求超时秒数')
    upload_timeout: float = Field(default=120.0, description='上传超时秒数')

    @field_validator('base_url', mode='before')
    @classmethod
    def _normalize_base_url(cls, value: object) -> str:
        """
        规整基础地址，去除首尾空白与末尾斜杠。

        :param value: 原始配置值
        :return: 规整后的服务地址，未配置时为空字符串
        """
        if value is None:
            return ''
        return str(value).strip().rstrip('/')


_kb_settings_cache: tuple[int | None, KbServiceSettings] | None = None


def get_kb_service_settings() -> KbServiceSettings:
    """
    返回知识库平台配置，项目根目录 .env 变更后自动刷新。

    :return: 最新的知识库平台配置
    """
    global _kb_settings_cache  # noqa: PLW0603
    mtime_ns = ROOT_ENV_FILE.stat().st_mtime_ns if ROOT_ENV_FILE.is_file() else None
    if _kb_settings_cache is None or _kb_settings_cache[0] != mtime_ns:
        _kb_settings_cache = (mtime_ns, KbServiceSettings())
    return _kb_settings_cache[1]


ai_service_settings = AiServiceSettings()
kb_service_settings = get_kb_service_settings()
