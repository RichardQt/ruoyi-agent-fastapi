"""Model/credential synchronization and per-user agent provisioning."""
import asyncio
from collections import defaultdict
from http import HTTPStatus

from fastapi import HTTPException
from sqlalchemy import ColumnElement, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from exceptions.exception import ServiceException
from plugins.ai.dao.ai_agent_dao import AiAgentDao
from plugins.ai.entity.do.ai_agent_do import AiAgentModelBinding, AiAgentProfile
from plugins.ai.entity.do.ai_model_do import AiModels
from plugins.ai.service.ai_agent_client import AiAgentClient, ai_agent_client, platform_identity, user_identity
from plugins.ai.service.ai_agent_mapping import (
    UnsupportedProviderError,
    build_credential_spec,
    build_probe_parameters,
    compute_config_hash,
)
from utils.crypto_util import CryptoUtil
from utils.log_util import logger
from utils.time_util import TimezoneUtil

AGENT_NAME = 'RuoYi 智能助手'
AGENT_SYSTEM_PROMPT = '你是 RuoYi 智能助手。请使用与用户相同的语言回答；只有在确有必要时才调用工具。'

_model_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
_user_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)


class AiAgentSyncService:
    """Keeps ``ai_models`` and AgentScope credentials/agents in sync."""

    client: AiAgentClient = ai_agent_client

    @classmethod
    async def _save_binding(
        cls,
        query_db: AsyncSession,
        model_id: int,
        binding: AiAgentModelBinding | None,
        *,
        credential_id: str | None = None,
        credential_type: str | None = None,
        model_class: str | None = None,
        config_hash: str | None = None,
        status: str,
        message: str | None,
    ) -> AiAgentModelBinding:
        values = {
            'model_id': model_id,
            'credential_id': credential_id if credential_id is not None else (binding.credential_id if binding else ''),
            'credential_type': credential_type
            if credential_type is not None
            else (binding.credential_type if binding else ''),
            'model_class': model_class if model_class is not None else (binding.model_class if binding else ''),
            'config_hash': config_hash if config_hash is not None else (binding.config_hash if binding else ''),
            'sync_status': status,
            'sync_message': (message or None) and message[:500],
            'synced_at': TimezoneUtil.utc_now(),
        }
        result = await AiAgentDao.upsert_binding(query_db, values)
        await query_db.commit()
        return result

    @classmethod
    async def ensure_model_binding(
        cls,
        query_db: AsyncSession,
        model_id: int,
        *,
        force: bool = False,
    ) -> AiAgentModelBinding:
        """Ensure the model has a fresh AgentScope credential and return the binding."""
        model = (await query_db.execute(select(AiModels).where(AiModels.model_id == model_id))).scalars().first()
        if model is None:
            raise ServiceException(message='AI模型不存在', msg_key='ai.model.missing', domain='plugin.ai')
        if model.status != '0':
            raise ServiceException(message='模型已停用', msg_key='ai.model.disabled', domain='plugin.ai')

        binding = await AiAgentDao.get_binding_by_model_id(query_db, model_id)
        api_key = CryptoUtil.decrypt(model.api_key or '')
        try:
            spec = build_credential_spec(model, api_key)
        except UnsupportedProviderError as exc:
            await cls._save_binding(query_db, model_id, binding, status='2', message=str(exc))
            raise ServiceException(
                message=str(exc),
                msg_key='ai.agent.modelUnsupported',
                domain='plugin.ai',
            ) from exc

        config_hash = compute_config_hash(model, spec, api_key)
        if (
            not force
            and binding is not None
            and binding.sync_status == '0'
            and binding.config_hash == config_hash
            and binding.credential_id
        ):
            return binding

        async with _model_locks[model_id]:
            binding = await AiAgentDao.get_binding_by_model_id(query_db, model_id)
            if (
                not force
                and binding is not None
                and binding.sync_status == '0'
                and binding.config_hash == config_hash
                and binding.credential_id
            ):
                return binding

            try:
                credential_id = await cls._upsert_credential(None if force else binding, spec.data)
            except HTTPException as exc:
                message = str(exc.detail) if isinstance(exc.detail, str) else '同步失败'
                await cls._save_binding(query_db, model_id, binding, config_hash=config_hash, status='3', message=message)
                raise

            result = await cls._save_binding(
                query_db,
                model_id,
                binding,
                credential_id=credential_id,
                credential_type=spec.credential_type,
                model_class=spec.model_class,
                config_hash=config_hash,
                status='0',
                message=None,
            )
            logger.info('Synced AI model %s to AgentScope credential %s', model_id, credential_id)
            return result

    @classmethod
    async def sync_model_after_edit(cls, query_db: AsyncSession, model_id: int) -> None:
        """Best-effort re-sync after a model row is edited in Model Management."""
        model = (await query_db.execute(select(AiModels).where(AiModels.model_id == model_id))).scalars().first()
        if model is None:
            return
        binding = await AiAgentDao.get_binding_by_model_id(query_db, model_id)
        if model.status != '0':
            if binding is not None:
                await cls._save_binding(query_db, model_id, binding, status='1', message='模型已停用')
            return
        if not cls.client.settings.internal_token.get_secret_value():
            return
        try:
            await cls.ensure_model_binding(query_db, model_id)
        except Exception as exc:  # pylint: disable=broad-except
            logger.warning('Best-effort sync after model edit failed for model %s: %s', model_id, exc)

    @classmethod
    async def cleanup_deleted_models(cls, query_db: AsyncSession, model_ids: list[int]) -> None:
        """Best-effort cleanup of bindings and credentials when models are deleted."""
        for model_id in model_ids:
            binding = await AiAgentDao.get_binding_by_model_id(query_db, model_id)
            if binding is None:
                continue
            if binding.credential_id and cls.client.settings.internal_token.get_secret_value():
                try:
                    await cls.client.request(
                        'DELETE',
                        f'/credential/{binding.credential_id}',
                        user_id=platform_identity(),
                    )
                except HTTPException:
                    logger.warning('Failed to delete AgentScope credential %s', binding.credential_id)
            await AiAgentDao.delete_binding(query_db, model_id)
        await query_db.commit()

    @classmethod
    async def _upsert_credential(cls, binding: AiAgentModelBinding | None, data: dict) -> str:
        if binding is not None and binding.credential_id:
            try:
                await cls.client.request(
                    'PATCH',
                    f'/credential/{binding.credential_id}',
                    user_id=platform_identity(),
                    json={'data': data},
                )
                return binding.credential_id
            except HTTPException as exc:
                if exc.status_code != HTTPStatus.NOT_FOUND:
                    raise

        created = await cls.client.request(
            'POST',
            '/credential/',
            user_id=platform_identity(),
            json={'data': data},
        )
        return created['credential_id']

    @classmethod
    async def ensure_user_agent(cls, query_db: AsyncSession, user_id: int) -> AiAgentProfile:
        """Return the user's default AgentScope agent, creating it on first use."""
        profile = await AiAgentDao.get_profile(query_db, user_id)
        if profile is not None and profile.agentscope_agent_id:
            return profile

        async with _user_locks[user_id]:
            profile = await AiAgentDao.get_profile(query_db, user_id)
            if profile is not None and profile.agentscope_agent_id:
                return profile

            try:
                created = await cls.client.request(
                    'POST',
                    '/agent/',
                    user_id=user_identity(user_id),
                    json={'name': AGENT_NAME, 'system_prompt': AGENT_SYSTEM_PROMPT},
                )
            except HTTPException as exc:
                if profile is None:
                    await cls._save_profile_failure(query_db, user_id, exc)
                raise

            try:
                result = await AiAgentDao.upsert_profile(
                    query_db,
                    user_id,
                    {
                        'name': AGENT_NAME,
                        'system_prompt': AGENT_SYSTEM_PROMPT,
                        'agentscope_agent_id': created['agent_id'],
                        'sync_status': '0',
                        'sync_message': None,
                        'synced_at': TimezoneUtil.utc_now(),
                    },
                )
                await query_db.commit()
                return result
            except IntegrityError:
                await query_db.rollback()
                existing = await AiAgentDao.get_profile(query_db, user_id)
                if existing is not None and existing.agentscope_agent_id:
                    return existing
                raise

    @classmethod
    async def _save_profile_failure(cls, query_db: AsyncSession, user_id: int, exc: HTTPException) -> None:
        message = str(exc.detail) if isinstance(exc.detail, str) else '创建智能体失败'
        try:
            await AiAgentDao.upsert_profile(
                query_db,
                user_id,
                {
                    'name': AGENT_NAME,
                    'system_prompt': AGENT_SYSTEM_PROMPT,
                    'sync_status': '3',
                    'sync_message': message[:500],
                    'synced_at': TimezoneUtil.utc_now(),
                },
            )
            await query_db.commit()
        except Exception:  # pylint: disable=broad-except
            await query_db.rollback()

    @classmethod
    async def recreate_user_agent(
        cls,
        query_db: AsyncSession,
        profile: AiAgentProfile,
        user_id: int,
    ) -> AiAgentProfile:
        """Recreate an agent that disappeared from the sidecar."""
        created = await cls.client.request(
            'POST',
            '/agent/',
            user_id=user_identity(user_id),
            json={'name': AGENT_NAME, 'system_prompt': AGENT_SYSTEM_PROMPT},
        )
        result = await AiAgentDao.upsert_profile(
            query_db,
            user_id,
            {
                'name': AGENT_NAME,
                'system_prompt': AGENT_SYSTEM_PROMPT,
                'agentscope_agent_id': created['agent_id'],
                'sync_status': '0',
                'sync_message': None,
                'synced_at': TimezoneUtil.utc_now(),
            },
        )
        await query_db.commit()
        return result

    @classmethod
    async def test_model(cls, query_db: AsyncSession, model_id: int, timeout: float = 30.0) -> dict:
        """Ensure the model credential is synced, then run a one-shot probe.

        The probe builds the model instance from the stored credential and
        sends a minimal ``ping`` message, so it exercises API key, Base URL
        and model code exactly the way a real chat would.
        """
        binding = await cls.ensure_model_binding(query_db, model_id)
        model = (await query_db.execute(select(AiModels).where(AiModels.model_id == model_id))).scalars().first()
        if model is None:  # pragma: no cover - ensured by ensure_model_binding
            raise ServiceException(message='AI模型不存在', msg_key='ai.model.missing', domain='plugin.ai')

        # 只做连通性探测：模型装配 + 一次极小的补全，避免产生长回复费用。
        payload = {
            'type': 'ai_model_probe',
            'credential_id': binding.credential_id,
            'model': model.model_code,
            'model_class': binding.model_class or '',
            'max_tokens': 1,
            'parameters': build_probe_parameters(model),
            'timeout': timeout,
        }
        started = TimezoneUtil.utc_now()
        result = await cls.client.request(
            'POST',
            '/model/probe/',
            user_id=platform_identity(),
            json=payload,
        )
        elapsed = (TimezoneUtil.utc_now() - started).total_seconds()

        if not isinstance(result, dict) or not result.get('ok'):
            message = result.get('error') if isinstance(result, dict) else str(result)
            await cls._save_binding(
                query_db,
                model_id,
                binding,
                status='3',
                message=f"连通性测试失败：{str(message)[:400]}",
            )
            raise ServiceException(
                message=f"连通性测试失败：{str(message)[:300]}",
                msg_key='ai.agent.testFailed',
                domain='plugin.ai',
            )

        return {
            'modelId': model_id,
            'modelCode': model.model_code,
            'provider': model.provider,
            'elapsedSeconds': round(elapsed, 3),
            'usage': result.get('usage'),
        }

    @classmethod
    async def list_models(cls, query_db: AsyncSession, data_scope_sql: ColumnElement | None = None) -> list[dict]:
        """Return visible models plus their credential sync status."""
        query = select(AiModels).order_by(AiModels.model_sort, AiModels.model_id)
        if data_scope_sql is not None:
            query = query.where(data_scope_sql)
        models = list((await query_db.execute(query)).scalars().all())
        bindings = {binding.model_id: binding for binding in await AiAgentDao.list_bindings(query_db)}
        rows = []
        for model in models:
            binding = bindings.get(model.model_id)
            rows.append(
                {
                    'modelId': model.model_id,
                    'modelCode': model.model_code,
                    'modelName': model.model_name,
                    'provider': model.provider,
                    'modelType': model.model_type,
                    'supportReasoning': model.support_reasoning,
                    'supportImages': model.support_images,
                    'status': model.status,
                    'temperature': model.temperature,
                    'maxTokens': model.max_tokens,
                    'syncStatus': binding.sync_status if binding is not None else '1',
                    'syncMessage': binding.sync_message if binding is not None else None,
                },
            )
        return rows

    @classmethod
    async def sync_all(
        cls,
        query_db: AsyncSession,
        data_scope_sql: ColumnElement | None = None,
        model_ids: list[int] | None = None,
    ) -> dict:
        """Sync enabled visible models and clean credentials for deleted models."""
        query = select(AiModels).where(AiModels.status == '0').order_by(AiModels.model_sort, AiModels.model_id)
        if data_scope_sql is not None:
            query = query.where(data_scope_sql)
        if model_ids:
            query = query.where(AiModels.model_id.in_(model_ids))
        models = list((await query_db.execute(query)).scalars().all())

        results = []
        for model in models:
            try:
                binding = await cls.ensure_model_binding(query_db, model.model_id)
                results.append({'modelId': model.model_id, 'success': True, 'syncStatus': binding.sync_status})
            except Exception as exc:  # pylint: disable=broad-except  # noqa: PERF203
                results.append({'modelId': model.model_id, 'success': False, 'message': str(exc)[:300]})

        existing_ids = set((await query_db.execute(select(AiModels.model_id))).scalars().all())
        cleaned = 0
        for binding in await AiAgentDao.list_bindings(query_db):
            if binding.model_id in existing_ids:
                continue
            if binding.credential_id:
                try:
                    await cls.client.request(
                        'DELETE',
                        f'/credential/{binding.credential_id}',
                        user_id=platform_identity(),
                    )
                except HTTPException:
                    logger.warning('Failed to delete stale AgentScope credential %s', binding.credential_id)
            await AiAgentDao.delete_binding(query_db, binding.model_id)
            cleaned += 1
        await query_db.commit()
        return {'results': results, 'cleaned': cleaned}

    @classmethod
    async def get_user_agent_detail(cls, query_db: AsyncSession, user_id: int) -> dict:
        """Return the user's default AgentScope agent enriched with runtime config."""
        profile = await cls.ensure_user_agent(query_db, user_id)
        max_iters = 50
        name = profile.name
        system_prompt = profile.system_prompt
        try:
            listing = await cls.client.request('GET', '/agent/', user_id=user_identity(user_id))
            matched = None
            for item in (listing or {}).get('agents', []):
                if item.get('id') == profile.agentscope_agent_id:
                    matched = item
                    break
            if matched is None:
                profile = await cls.recreate_user_agent(query_db, profile, user_id)
                name = profile.name
                system_prompt = profile.system_prompt
            else:
                data = matched.get('data') or {}
                name = data.get('name') or name
                system_prompt = data.get('system_prompt') if data.get('system_prompt') is not None else system_prompt
                react_cfg = (data.get('chat_config') or {}).get('react_config') or {}
                if react_cfg.get('max_iters') is not None:
                    max_iters = int(react_cfg['max_iters'])
        except HTTPException:
            pass
        return {
            'agentId': profile.agentscope_agent_id,
            'name': name,
            'systemPrompt': system_prompt,
            'maxIters': max_iters,
            'syncStatus': profile.sync_status,
        }

    @classmethod
    async def update_user_agent(
        cls,
        query_db: AsyncSession,
        user_id: int,
        agent_id: str,
        *,
        name: str | None = None,
        system_prompt: str | None = None,
        max_iters: int | None = None,
    ) -> dict:
        """Update the user's AgentScope agent config and mirror identity to RuoYi DB."""
        profile = await cls.ensure_user_agent(query_db, user_id)
        identity = user_identity(user_id)
        patch: dict = {}
        if name is not None:
            patch['name'] = name
        if system_prompt is not None:
            patch['system_prompt'] = system_prompt
        if max_iters is not None:
            current_react = {}
            listing = await cls.client.request('GET', '/agent/', user_id=identity)
            for item in (listing or {}).get('agents', []):
                if item.get('id') == agent_id:
                    current_react = ((item.get('data') or {}).get('chat_config') or {}).get('react_config') or {}
                    break
            patch['chat_config'] = {'react_config': {**current_react, 'max_iters': max_iters}}

        if patch:
            try:
                updated = await cls.client.request('PATCH', f'/agent/{agent_id}', user_id=identity, json=patch)
            except HTTPException as exc:
                if exc.status_code != HTTPStatus.NOT_FOUND or agent_id != profile.agentscope_agent_id:
                    raise
                profile = await cls.recreate_user_agent(query_db, profile, user_id)
                agent_id = profile.agentscope_agent_id
                updated = await cls.client.request('PATCH', f'/agent/{agent_id}', user_id=identity, json=patch)
        else:
            updated = None

        data = (updated or {}).get('data') or {}
        next_name = data.get('name') or name or profile.name
        next_prompt = (
            data.get('system_prompt')
            if data.get('system_prompt') is not None
            else (system_prompt if system_prompt is not None else profile.system_prompt)
        )
        next_max_iters = (((data.get('chat_config') or {}).get('react_config') or {}).get('max_iters')) or max_iters or 50

        if agent_id == profile.agentscope_agent_id:
            await AiAgentDao.upsert_profile(
                query_db,
                user_id,
                {
                    'name': next_name,
                    'system_prompt': next_prompt,
                    'agentscope_agent_id': agent_id,
                    'sync_status': '0',
                    'sync_message': None,
                    'synced_at': TimezoneUtil.utc_now(),
                },
            )
            await query_db.commit()

        return {
            'agentId': agent_id,
            'name': next_name,
            'systemPrompt': next_prompt,
            'maxIters': int(next_max_iters),
            'syncStatus': '0',
        }

