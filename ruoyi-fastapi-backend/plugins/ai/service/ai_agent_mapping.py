import json
from dataclasses import dataclass, field
from hashlib import sha256
from hmac import new as hmac_new
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

from config.env import JwtConfig
from plugins.ai.entity.do.ai_model_do import AiModels

if TYPE_CHECKING:
    from plugins.ai.entity.do.ai_agent_do import AiAgentModelBinding


class UnsupportedProviderError(ValueError):
    """模型无法映射为 AgentScope 凭据时抛出。"""


@dataclass(frozen=True)
class CredentialSpec:
    """
    AgentScope 凭据负载及其配套的对话模型参数。

    :ivar credential_type: AgentScope 凭据类型。
    :ivar model_class: 对话模型实现类名，无特殊实现时为空字符串。
    :ivar data: 提交给凭据接口的负载数据。
    :ivar parameters: 随凭据生效的对话模型参数。
    """

    credential_type: str
    model_class: str
    data: dict[str, Any] = field(default_factory=dict)
    parameters: dict[str, Any] = field(default_factory=dict)


OPENAI_COMPATIBLE_PROVIDERS = frozenset(
    {
        'AIMLAPI',
        'Cerebras',
        'CerebrasOpenAI',
        'CometAPI',
        'DeepInfra',
        'Fireworks',
        'Groq',
        'HuggingFace',
        'LMStudio',
        'LangDB',
        'LiteLLM',
        'LiteLLMOpenAI',
        'LlamaCpp',
        'Mistral',
        'N1N',
        'Nebius',
        'Nexus',
        'Nvidia',
        'OpenRouter',
        'Perplexity',
        'Portkey',
        'Requesty',
        'Sambanova',
        'SiliconFlow',
        'Together',
        'VLLM',
        'Vercel',
    },
)
UNSUPPORTED_PROVIDERS = frozenset({'Cohere', 'Meta'})
UNSUPPORTED_MODEL_TYPES = frozenset({'embedding', 'rerank', 'tts', 'asr'})


def _require_api_key(api_key: str, provider: str) -> str:
    """
    校验并返回非空的 API Key。

    :param api_key: 解密后的 API Key。
    :param provider: 模型提供商名称。
    :return: 非空的 API Key。
    :raises UnsupportedProviderError: API Key 为空时抛出。
    """
    if not api_key:
        raise UnsupportedProviderError(f'模型提供商 {provider} 缺少 API Key')
    return api_key


def _xai_host(base_url: str | None) -> str:
    """
    从 Base URL 解析 xAI 的 API 主机名。

    :param base_url: 模型配置的 Base URL，可为空。
    :return: xAI API 主机名。
    """
    if not base_url:
        return 'api.x.ai'
    parsed = urlparse(base_url if '://' in base_url else f'https://{base_url}')
    return parsed.netloc or parsed.path or 'api.x.ai'


def _build_parameters(model: AiModels) -> dict[str, Any]:
    """
    组装随模型生效的生成参数。

    :param model: ai_models 模型记录。
    :return: 包含 temperature 与 max_tokens 的参数字典。
    """
    parameters: dict[str, Any] = {}
    if model.temperature is not None:
        temperature = float(model.temperature)
        if model.provider == 'DashScope':
            temperature = min(temperature, 1.99)
        parameters['temperature'] = temperature
    if model.max_tokens is not None:
        parameters['max_tokens'] = int(model.max_tokens)
    return parameters


def build_credential_spec(model: AiModels, api_key: str) -> CredentialSpec:  # noqa: PLR0912
    """
    将 ai_models 记录转换为 AgentScope 凭据规格。

    :param model: ai_models 模型记录。
    :param api_key: 解密后的 API Key。
    :return: 凭据类型、模型实现类与负载数据。
    :raises UnsupportedProviderError: 模型类型或提供商无法映射为凭据时抛出。
    """
    provider = (model.provider or '').strip()
    model_type = (model.model_type or '').strip().lower()
    if model_type in UNSUPPORTED_MODEL_TYPES:
        raise UnsupportedProviderError(f'模型类型 {model_type} 不支持智能体对话')

    base_url = (model.base_url or '').strip() or None
    api_key = (api_key or '').strip()
    name = f'ruoyi-model:{model.model_id}:{model.model_code}'
    data: dict[str, Any] = {'name': name}
    model_class = ''

    if provider in ('OpenAI', 'OpenAIResponses'):
        data.update({'type': 'openai_credential', 'api_key': _require_api_key(api_key, provider)})
        if base_url:
            data['base_url'] = base_url
        if provider == 'OpenAIResponses':
            model_class = 'openai_response'
    elif provider == 'Anthropic':
        data.update({'type': 'anthropic_credential', 'api_key': _require_api_key(api_key, provider)})
        if base_url:
            data['base_url'] = base_url
    elif provider == 'DashScope':
        data.update({'type': 'dashscope_credential', 'api_key': _require_api_key(api_key, provider)})
        if base_url:
            data['base_url'] = base_url
    elif provider == 'DeepSeek':
        data.update({'type': 'deepseek_credential', 'api_key': _require_api_key(api_key, provider)})
        if base_url:
            data['base_url'] = base_url
    elif provider == 'Google':
        data.update({'type': 'gemini_credential', 'api_key': _require_api_key(api_key, provider)})
    elif provider == 'Ollama':
        data.update({'type': 'ollama_credential', 'host': base_url or 'http://127.0.0.1:11434'})
    elif provider == 'xAI':
        data.update(
            {
                'type': 'xai_credential',
                'api_key': _require_api_key(api_key, provider),
                'api_host': _xai_host(base_url),
            },
        )
    elif provider in ('Moonshot', 'MiniMax', 'Volcengine', 'TypeSafe'):
        credential_type = {
            'Moonshot': 'moonshot_credential',
            'MiniMax': 'minimax_credential',
            'Volcengine': 'volcengine_credential',
            'TypeSafe': 'typesafe_credential',
        }[provider]
        data.update({'type': credential_type, 'api_key': _require_api_key(api_key, provider)})
        if base_url:
            data['base_url'] = base_url
    elif provider in UNSUPPORTED_PROVIDERS:
        raise UnsupportedProviderError(f'模型提供商 {provider} 暂不支持')
    elif base_url and provider in OPENAI_COMPATIBLE_PROVIDERS:
        data.update({'type': 'openai_credential', 'api_key': _require_api_key(api_key, provider), 'base_url': base_url})
    else:
        raise UnsupportedProviderError(f'模型提供商 {provider or "unknown"} 暂不支持')

    return CredentialSpec(
        credential_type=data['type'],
        model_class=model_class,
        data=data,
        parameters=_build_parameters(model),
    )


def compute_config_hash(model: AiModels, spec: CredentialSpec, api_key: str) -> str:
    """
    对模型配置计算哈希，不落盘明文密钥。

    :param model: ai_models 模型记录。
    :param spec: 已构建的凭据规格。
    :param api_key: 解密后的 API Key。
    :return: 配置指纹的十六进制摘要。
    """
    payload = {
        'provider': model.provider,
        'model_code': model.model_code,
        'model_class': spec.model_class,
        'data': {key: value for key, value in spec.data.items() if key != 'api_key'},
        'api_key_digest': sha256((api_key or '').encode('utf-8')).hexdigest(),
        'parameters': spec.parameters,
    }
    secret = JwtConfig.jwt_secret_key.encode('utf-8')
    return hmac_new(secret, json.dumps(payload, sort_keys=True, ensure_ascii=False).encode('utf-8'), sha256).hexdigest()


def build_probe_parameters(model: AiModels) -> dict[str, Any]:
    """
    返回连通性测试中需要校验的非计费模型参数。

    :param model: ai_models 模型记录。
    :return: 去除 max_tokens 后的探测参数。
    """
    params = _build_parameters(model)
    params.pop('max_tokens', None)
    return params


def build_chat_model_config(binding: 'AiAgentModelBinding', model: AiModels) -> dict[str, Any]:
    """
    构建 AgentScope 会话接受的 ``chat_model_config`` 对象。

    :param binding: 模型与凭据的同步绑定。
    :param model: ai_models 模型记录。
    :return: 可直接传给会话的 chat_model_config 字典。
    """
    return {
        'type': binding.credential_type,
        'credential_id': binding.credential_id,
        'model': model.model_code,
        'model_class': binding.model_class or '',
        'parameters': _build_parameters(model),
    }
