"""Map RuoYi AI models to AgentScope credentials and chat model configs."""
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
    """Raised when a model cannot be represented by an AgentScope credential."""


@dataclass(frozen=True)
class CredentialSpec:
    """An AgentScope credential payload plus its chat model parameters."""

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
    if not api_key:
        raise UnsupportedProviderError(f'模型提供商 {provider} 缺少 API Key')
    return api_key


def _xai_host(base_url: str | None) -> str:
    if not base_url:
        return 'api.x.ai'
    parsed = urlparse(base_url if '://' in base_url else f'https://{base_url}')
    return parsed.netloc or parsed.path or 'api.x.ai'


def _build_parameters(model: AiModels) -> dict[str, Any]:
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
    """Convert an ``ai_models`` row into an AgentScope credential spec.

    Raises:
        UnsupportedProviderError: if the model type/provider cannot be mapped.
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
    """Hash the model configuration without persisting the plaintext key."""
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
    """Return non-budget model parameters to validate during connectivity tests."""
    params = _build_parameters(model)
    params.pop('max_tokens', None)
    return params


def build_chat_model_config(binding: 'AiAgentModelBinding', model: AiModels) -> dict[str, Any]:
    """Build the ``chat_model_config`` object accepted by AgentScope sessions."""
    return {
        'type': binding.credential_type,
        'credential_id': binding.credential_id,
        'model': model.model_code,
        'model_class': binding.model_class or '',
        'parameters': _build_parameters(model),
    }
