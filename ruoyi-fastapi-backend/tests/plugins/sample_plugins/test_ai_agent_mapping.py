from types import SimpleNamespace
from typing import Any

import pytest

from plugins.ai.service.ai_agent_mapping import (
    UnsupportedProviderError,
    build_chat_model_config,
    build_credential_spec,
    build_probe_parameters,
    compute_config_hash,
)

DASHSCOPE_MAX_TEMPERATURE = 1.99
SHA256_HEX_LENGTH = 64


def _model(**overrides: object) -> Any:
    """
    构造默认的模型行对象，可按关键字覆盖字段。

    :param overrides: 覆盖默认字段的关键字参数
    :return: 模拟模型行的命名空间对象
    """
    values = {
        'model_id': 1,
        'model_code': 'gpt-test',
        'model_name': '测试模型',
        'provider': 'OpenAI',
        'model_type': 'chat',
        'base_url': 'https://api.openai.com/v1',
        'api_key': None,
        'temperature': 0.7,
        'max_tokens': 512,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_openai_credential_includes_key_and_base_url() -> None:
    """OpenAI 模型应映射为 openai_credential，并携带可选 Base URL。"""
    spec = build_credential_spec(_model(), 'sk-secret')

    assert spec.credential_type == 'openai_credential'
    assert spec.model_class == ''
    assert spec.data['api_key'] == 'sk-secret'
    assert spec.data['base_url'] == 'https://api.openai.com/v1'
    assert spec.data['name'] == 'ruoyi-model:1:gpt-test'
    assert spec.parameters == {'temperature': 0.7, 'max_tokens': 512}


def test_openai_responses_uses_response_model_class() -> None:
    """OpenAIResponses 需要显式使用 openai_response 模型类。"""
    spec = build_credential_spec(_model(provider='OpenAIResponses'), 'sk-secret')

    assert spec.credential_type == 'openai_credential'
    assert spec.model_class == 'openai_response'


def test_dashscope_temperature_is_clamped() -> None:
    """DashScope 温度上限为 1.99。"""
    spec = build_credential_spec(_model(provider='DashScope', temperature=2.3), 'sk-secret')

    assert spec.credential_type == 'dashscope_credential'
    assert spec.parameters['temperature'] == DASHSCOPE_MAX_TEMPERATURE


def test_ollama_uses_host_and_accepts_missing_key() -> None:
    """Ollama 使用 host，不要求 API Key。"""
    spec = build_credential_spec(
        _model(provider='Ollama', base_url='', api_key=None),
        '',
    )

    assert spec.credential_type == 'ollama_credential'
    assert spec.data['host'] == 'http://127.0.0.1:11434'
    assert 'api_key' not in spec.data


def test_xai_host_strips_scheme() -> None:
    """XAI 凭证只接受主机名。"""
    spec = build_credential_spec(
        _model(provider='xAI', base_url='https://gateway.example.com/v1'),
        'xai-key',
    )

    assert spec.credential_type == 'xai_credential'
    assert spec.data['api_host'] == 'gateway.example.com'


def test_openai_compatible_provider_requires_base_url() -> None:
    """有 Base URL 的 OpenAI 兼容供应商复用 openai_credential。"""
    spec = build_credential_spec(
        _model(provider='Groq', base_url='https://api.groq.com/openai/v1'),
        'groq-key',
    )

    assert spec.credential_type == 'openai_credential'
    assert spec.data['base_url'] == 'https://api.groq.com/openai/v1'

    with pytest.raises(UnsupportedProviderError):
        build_credential_spec(_model(provider='Groq', base_url=''), 'groq-key')


@pytest.mark.parametrize('provider', ['Cohere', 'Meta', 'UnknownProvider'])
def test_unsupported_providers_are_rejected(provider: str) -> None:
    """未支持的供应商应返回可读错误。"""
    with pytest.raises(UnsupportedProviderError):
        build_credential_spec(_model(provider=provider), 'key')


@pytest.mark.parametrize('model_type', ['embedding', 'rerank', 'tts', 'asr'])
def test_non_chat_models_are_rejected(model_type: str) -> None:
    """非对话模型不参与智能体对话同步。"""
    with pytest.raises(UnsupportedProviderError):
        build_credential_spec(_model(model_type=model_type), 'key')


def test_config_hash_is_stable_and_key_sensitive() -> None:
    """配置哈希应稳定，并在 API Key 或参数变化时改变。"""
    model = _model()
    spec = build_credential_spec(model, 'sk-one')

    first = compute_config_hash(model, spec, 'sk-one')
    second = compute_config_hash(model, build_credential_spec(model, 'sk-one'), 'sk-one')
    other_key = compute_config_hash(model, spec, 'sk-two')

    assert first == second
    assert first != other_key
    assert len(first) == SHA256_HEX_LENGTH
    assert 'sk-one' not in first


def test_chat_model_config_uses_binding_identity() -> None:
    """会话 chat_model_config 使用绑定记录中的凭证与模型类。"""
    binding: Any = SimpleNamespace(
        credential_id='cred-1',
        credential_type='openai_credential',
        model_class='',
    )
    model = _model()

    config = build_chat_model_config(binding, model)

    assert config == {
        'type': 'openai_credential',
        'credential_id': 'cred-1',
        'model': 'gpt-test',
        'model_class': '',
        'parameters': {'temperature': 0.7, 'max_tokens': 512},
    }


def test_build_probe_parameters_keeps_temperature_and_strips_max_tokens() -> None:
    """连通性探测参数应保留温度并剥离 max_tokens（探测固定只取 1 token）。"""
    assert build_probe_parameters(_model(temperature=0.6, max_tokens=4096)) == {'temperature': 0.6}
    assert build_probe_parameters(_model(provider='DashScope', temperature=2.5, max_tokens=100)) == {
        'temperature': DASHSCOPE_MAX_TEMPERATURE
    }
    assert build_probe_parameters(_model(temperature=None, max_tokens=512)) == {}
