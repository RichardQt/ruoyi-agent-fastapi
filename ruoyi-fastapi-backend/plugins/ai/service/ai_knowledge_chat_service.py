import asyncio
import json
import time
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from module_admin.entity.vo.user_vo import CurrentUserModel
from plugins.ai.dao.ai_knowledge_dao import AiKnowledgeDao
from plugins.ai.entity.do.ai_agent_do import AiAgentModelBinding
from plugins.ai.entity.do.ai_model_do import AiModels
from plugins.ai.entity.vo.ai_knowledge_vo import (
    AiKnowledgeChatHistoryItem,
    AiKnowledgeChatRequestModel,
)
from plugins.ai.service.ai_agent_client import AiAgentClient, ai_agent_client, user_identity
from plugins.ai.service.ai_agent_mapping import UNSUPPORTED_MODEL_TYPES, build_chat_model_config
from plugins.ai.service.ai_agent_sync_service import AiAgentSyncService
from plugins.ai.service.ai_knowledge_service import AiKnowledgeService

MAX_HISTORY_MESSAGES = 16
MAX_SNIPPET_CHARS = 1800


@dataclass(frozen=True)
class PreparedKnowledgeChat:
    """
    已通过校验的知识库对话输入，用于在数据库事务之外执行 RAG 流式输出。

    :ivar user_id: 当前登录用户编号
    :ivar model: 所选对话模型的配置记录
    :ivar binding: 模型与凭据的绑定记录
    :ivar dataset_ids: 已校验权限的知识库标识列表
    :ivar dataset_info_map: 知识库标识到可见性信息的映射
    :ivar request: 对话请求参数
    """

    user_id: int
    model: AiModels
    binding: AiAgentModelBinding
    dataset_ids: list[str]
    dataset_info_map: dict[str, dict[str, Any]]
    request: AiKnowledgeChatRequestModel


def _sse_frame(event: str, payload: dict[str, Any]) -> bytes:
    """
    构造一条 SSE 事件帧的字节内容。

    :param event: SSE 事件名称
    :param payload: 事件携带的 JSON 数据
    :return: 编码后的 SSE 帧字节
    """
    data = json.dumps(payload, ensure_ascii=False)
    return f'event: {event}\ndata: {data}\n\n'.encode()


def build_rag_messages(
    question: str,
    citations: list[dict[str, Any]],
    history: list[AiKnowledgeChatHistoryItem] | None = None,
) -> list[dict[str, str]]:
    """
    基于带编号的检索引用构造系统、历史与用户消息列表。

    :param question: 用户提出的问题
    :param citations: 编号后的检索引用列表
    :param history: 对话历史消息列表
    :return: 按角色组织的消息列表
    """
    if citations:
        snippet_blocks: list[str] = []
        for item in citations:
            idx = item['index']
            kb_name = item.get('datasetName') or item.get('datasetId') or '知识库'
            doc_name = item.get('documentName') or '未命名文档'
            sim = item.get('similarity')
            score_part = f' | 相关度: {sim * 100:.1f}%' if isinstance(sim, (int, float)) else ''
            content = str(item.get('content') or '').strip()
            if len(content) > MAX_SNIPPET_CHARS:
                content = content[:MAX_SNIPPET_CHARS].rstrip() + '…'
            snippet_blocks.append(f'[{idx}] 知识库: {kb_name} | 文档: {doc_name}{score_part}\n{content}')

        context_text = '\n\n---\n\n'.join(snippet_blocks)
        system_prompt = (
            '你是专业的企业知识库问答助手。请严格依据下方编号参考片段回答用户问题。\n'
            '回答规范：\n'
            '1. 事实、数据和结论必须基于参考片段；在引用某条依据的句子或要点末尾使用对应的方括号编号（例如 [1]、[2]），'
            '禁止编造不存在的编号或片段之外的事实。\n'
            '2. 如果参考片段只能回答部分问题，请先给出有依据的部分并标注引用，再明确说明缺失的信息。\n'
            '3. 如果参考片段与问题无关或不足以回答，请直接说明当前选中的知识库中未检索到足够依据，不要凭空臆测。\n'
            '4. 回答语言与用户提问保持一致，结构清晰、重点突出。\n\n'
            f'=== 参考片段 ===\n{context_text}'
        )
    else:
        system_prompt = (
            '你是专业的企业知识库问答助手。本次在用户选中的知识库中未检索到匹配的参考片段。\n'
            '请明确告知用户：当前所选知识库中没有检索到相关资料（可建议切换/勾选更多知识库、降低相似度阈值或确认文档已完成解析），'
            '不要伪造引用编号或编造知识库内容。回答语言与用户提问保持一致。'
        )

    messages: list[dict[str, str]] = [{'role': 'system', 'content': system_prompt}]
    recent_history = (history or [])[-MAX_HISTORY_MESSAGES:]
    for turn in recent_history:
        text = (turn.content or '').strip()
        if text:
            messages.append({'role': turn.role, 'content': text})
    messages.append({'role': 'user', 'content': question.strip()})
    return messages


def _enrich_citations(
    raw_chunks: list[dict[str, Any]],
    dataset_info_map: dict[str, dict[str, Any]],
    fallback_dataset_id: str,
) -> list[dict[str, Any]]:
    """
    对检索分块去重并补充知识库元数据，生成编号引用列表。

    :param raw_chunks: 上游检索返回的原始分块列表
    :param dataset_info_map: 知识库标识到可见性信息的映射
    :param fallback_dataset_id: 分块缺少归属时使用的默认知识库标识
    :return: 编号后的引用列表
    """
    citations: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()
    for raw in raw_chunks:
        chunk_id = str(raw.get('id') or '').strip()
        content = str(raw.get('content') or '').strip()
        if not content:
            continue
        dedupe_key = (chunk_id, content[:120])
        if dedupe_key in seen_keys:
            continue
        seen_keys.add(dedupe_key)

        dataset_id = str(raw.get('dataset_id') or raw.get('kb_id') or fallback_dataset_id or '').strip()
        ds_info = dataset_info_map.get(dataset_id) or {}
        citations.append(
            {
                'index': len(citations) + 1,
                'id': chunk_id or f'cite-{len(citations) + 1}',
                'datasetId': dataset_id,
                'datasetName': ds_info.get('name') or '',
                'datasetVisibility': ds_info.get('visibility') or 'private',
                'documentId': str(raw.get('document_id') or ''),
                'documentName': str(
                    raw.get('docnm_kwd') or raw.get('document_keyword') or raw.get('document_name') or ''
                ),
                'content': content,
                'similarity': raw.get('similarity'),
                'vectorSimilarity': raw.get('vector_similarity'),
                'termSimilarity': raw.get('term_similarity'),
                'importantKeywords': raw.get('important_keywords') or [],
            }
        )
    return citations


class AiKnowledgeChatService:
    """
    编排多知识库权限校验、RAG 检索与模型 SSE 流式输出的对话服务。

    :cvar agent_client: AgentScope 侧车服务的 HTTP 客户端
    :cvar sync_service: 模型绑定同步服务
    """

    agent_client: AiAgentClient = ai_agent_client
    sync_service = AiAgentSyncService

    @classmethod
    async def get_chat_options(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
    ) -> dict[str, Any]:
        """
        汇总可见知识库、可用对话模型与知识库服务健康状态。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :return: 对话页初始化所需的数据字典
        """
        chat_models = await AiKnowledgeDao.list_enabled_chat_models(db)
        serialized_models = [
            {
                'modelId': model.model_id,
                'modelCode': model.model_code,
                'modelName': model.model_name or model.model_code,
                'provider': model.provider,
                'supportReasoning': model.support_reasoning == 'Y',
                'remark': model.remark or '',
            }
            for model in chat_models
        ]

        kb_health = await AiKnowledgeService.health()
        datasets_result: dict[str, Any] = {
            'rows': [],
            'total': 0,
            'isAdmin': False,
            'currentUserId': int(current_user.user.user_id),
            'stats': {'all': 0, 'mine': 0, 'public': 0, 'private': 0},
        }
        datasets_error = ''
        try:
            datasets_result = await AiKnowledgeService.list_datasets(
                db,
                current_user,
                page=1,
                page_size=100,
                scope='all',
            )
        except HTTPException as exc:
            datasets_error = str(exc.detail)

        return {
            'datasets': datasets_result['rows'],
            'stats': datasets_result['stats'],
            'isAdmin': datasets_result['isAdmin'],
            'currentUserId': datasets_result['currentUserId'],
            'models': serialized_models,
            'health': kb_health,
            'datasetsError': datasets_error,
        }

    @classmethod
    async def prepare_chat_stream(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        body: AiKnowledgeChatRequestModel,
    ) -> PreparedKnowledgeChat:
        """
        在流式输出开始前校验知识库可见性与对话模型凭据。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param body: 知识库对话请求参数
        :return: 校验通过后的对话输入
        :raises HTTPException: 知识库选择无效、模型缺失或不可用时抛出
        """
        clean_dataset_ids: list[str] = []
        seen_ds: set[str] = set()
        for raw_id in body.dataset_ids:
            ds_id = str(raw_id).strip()
            if ds_id and ds_id not in seen_ds:
                seen_ds.add(ds_id)
                clean_dataset_ids.append(ds_id)
        if not clean_dataset_ids:
            raise HTTPException(status_code=400, detail='请至少选择一个可访问的知识库')

        # 预先解析可见知识库列表，便于快速查询元数据并校验可见性。
        visible_catalog = await AiKnowledgeService.list_datasets(
            db,
            current_user,
            page=1,
            page_size=100,
            scope='all',
        )
        visible_by_id = {row['id']: row for row in visible_catalog['rows']}
        dataset_info_map: dict[str, dict[str, Any]] = {}

        for ds_id in clean_dataset_ids:
            if ds_id in visible_by_id:
                dataset_info_map[ds_id] = visible_by_id[ds_id]
            else:
                # 不在可见列表时显式复核，私有知识库会抛出 403，超出分页上限时仍可加载。
                detail = await AiKnowledgeService.get_dataset(db, current_user, ds_id)
                dataset_info_map[ds_id] = detail

        model = (await db.execute(select(AiModels).where(AiModels.model_id == body.model_id))).scalars().first()
        if model is None:
            raise HTTPException(status_code=404, detail='所选对话模型不存在，请前往模型管理检查')
        if model.status != '0':
            raise HTTPException(status_code=400, detail='所选对话模型已停用，请切换其他可用模型')
        model_type = (model.model_type or '').strip().lower()
        if model_type in UNSUPPORTED_MODEL_TYPES:
            raise HTTPException(status_code=400, detail=f'模型类型 {model_type} 不支持知识库对话，请选择对话模型')

        binding = await cls.sync_service.ensure_model_binding(db, model.model_id)
        return PreparedKnowledgeChat(
            user_id=int(current_user.user.user_id),
            model=model,
            binding=binding,
            dataset_ids=clean_dataset_ids,
            dataset_info_map=dataset_info_map,
            request=body,
        )

    @classmethod
    async def _retrieve_citations(
        cls,
        prepared: PreparedKnowledgeChat,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
        """
        调用上游检索接口并生成编号引用与文档聚合。

        :param prepared: 已校验的对话输入
        :return: 引用列表、文档聚合与检索耗时毫秒数
        """
        req_payload: dict[str, Any] = {
            'question': prepared.request.question,
            'dataset_ids': prepared.dataset_ids,
            'top_k': prepared.request.top_k,
            'similarity_threshold': prepared.request.similarity_threshold,
            'vector_similarity_weight': prepared.request.vector_similarity_weight,
            'use_kg': prepared.request.use_kg,
        }
        if prepared.request.document_ids:
            req_payload['document_ids'] = prepared.request.document_ids

        retrieval_started = time.perf_counter()
        retrieval_payload = await AiKnowledgeService.client.request(
            'POST',
            '/api/kb/retrieval',
            json=req_payload,
            timeout_seconds=45.0,
        )
        retrieval_ms = int((time.perf_counter() - retrieval_started) * 1000)
        raw_chunks = AiKnowledgeService._extract_list(retrieval_payload, ('chunks', 'items'))
        fallback_ds_id = prepared.dataset_ids[0] if len(prepared.dataset_ids) == 1 else ''
        citations = _enrich_citations(raw_chunks, prepared.dataset_info_map, fallback_ds_id)
        doc_aggs = (
            [
                {
                    'docId': agg.get('doc_id') or '',
                    'docName': agg.get('doc_name') or '',
                    'count': int(agg.get('count') or 0),
                }
                for agg in retrieval_payload['doc_aggs']
                if isinstance(agg, dict)
            ]
            if isinstance(retrieval_payload, dict) and isinstance(retrieval_payload.get('doc_aggs'), list)
            else []
        )
        return citations, doc_aggs, retrieval_ms

    @staticmethod
    def _build_done_payload(
        prepared: PreparedKnowledgeChat,
        *,
        usage: dict[str, Any] | None,
        started: float,
        retrieval_ms: int,
        citation_count: int,
    ) -> dict[str, Any]:
        """
        构造对话结束事件的负载数据。

        :param prepared: 已校验的对话输入
        :param usage: 模型用量统计
        :param started: 对话开始的单调时钟时间戳
        :param retrieval_ms: 检索耗时毫秒数
        :param citation_count: 引用数量
        :return: 结束事件的负载字典
        """
        return {
            'usage': usage,
            'elapsedMs': int((time.perf_counter() - started) * 1000),
            'retrievalMs': retrieval_ms,
            'citationCount': citation_count,
            'modelCode': prepared.model.model_code,
            'modelName': prepared.model.model_name or prepared.model.model_code,
        }

    @classmethod
    async def _iter_sidecar_events(
        cls,
        prepared: PreparedKnowledgeChat,
        stream_payload: dict[str, Any],
    ) -> AsyncGenerator[tuple[str, dict[str, Any]], None]:
        """
        逐行解析侧车模型服务的 SSE 事件流。

        :param prepared: 已校验的对话输入
        :param stream_payload: 发送给侧车服务的流式请求负载
        :yield: 事件名称与事件数据组成的二元组
        """
        client: httpx.AsyncClient | None = None
        response: httpx.Response | None = None
        try:
            client, response = await cls.agent_client.open_model_stream(
                user_id=user_identity(prepared.user_id),
                payload=stream_payload,
            )
            current_event = ''
            async for raw_line in response.aiter_lines():
                line = raw_line.strip('\r')
                if not line or line.startswith(':'):
                    continue
                if line.startswith('event:'):
                    current_event = line.split(':', 1)[1].strip()
                    continue
                if not line.startswith('data:'):
                    continue
                try:
                    event_data = json.loads(line.split(':', 1)[1].strip())
                except ValueError:
                    continue
                if isinstance(event_data, dict):
                    yield current_event, event_data
        finally:
            if response is not None:
                await response.aclose()
            if client is not None:
                await client.aclose()

    @classmethod
    async def stream_chat(cls, prepared: PreparedKnowledgeChat) -> AsyncGenerator[bytes, None]:
        """
        执行 RAG 检索、推送引用并以 SSE 流式输出模型生成结果。

        :param prepared: 已校验的对话输入
        :yield: 编码后的 SSE 帧字节
        :raises asyncio.CancelledError: 客户端断开导致协程被取消时向上传递
        """
        started = time.perf_counter()
        yield b': connected\n\n'
        yield _sse_frame('stage', {'stage': 'retrieving', 'datasetCount': len(prepared.dataset_ids)})

        try:
            citations, doc_aggs, retrieval_ms = await cls._retrieve_citations(prepared)
        except HTTPException as exc:
            yield _sse_frame('error', {'message': f'知识库检索失败：{exc.detail}'})
            return
        except Exception as exc:
            yield _sse_frame('error', {'message': f'知识库检索异常：{exc!s}'[:300]})
            return

        yield _sse_frame(
            'citations',
            {
                'citations': citations,
                'docAggs': doc_aggs,
                'total': len(citations),
                'retrievalMs': retrieval_ms,
            },
        )
        yield _sse_frame('stage', {'stage': 'generating'})

        chat_cfg = build_chat_model_config(prepared.binding, prepared.model)
        stream_payload = {
            'credential_id': chat_cfg['credential_id'],
            'model': chat_cfg['model'],
            'model_class': chat_cfg['model_class'],
            'parameters': chat_cfg['parameters'],
            'messages': build_rag_messages(prepared.request.question, citations, prepared.request.history),
            'timeout': 180.0,
        }

        final_usage: dict[str, Any] | None = None
        saw_terminal = False
        try:
            async for event_name, event_data in cls._iter_sidecar_events(prepared, stream_payload):
                if event_name in ('thinking', 'delta'):
                    yield _sse_frame(event_name, event_data)
                elif event_name == 'done':
                    final_usage = event_data.get('usage')
                    saw_terminal = True
                    yield _sse_frame(
                        'done',
                        cls._build_done_payload(
                            prepared,
                            usage=final_usage,
                            started=started,
                            retrieval_ms=retrieval_ms,
                            citation_count=len(citations),
                        ),
                    )
                elif event_name == 'error':
                    saw_terminal = True
                    yield _sse_frame('error', {'message': str(event_data.get('message') or '模型生成失败')})

            if not saw_terminal:
                yield _sse_frame(
                    'done',
                    cls._build_done_payload(
                        prepared,
                        usage=final_usage,
                        started=started,
                        retrieval_ms=retrieval_ms,
                        citation_count=len(citations),
                    ),
                )
        except asyncio.CancelledError:
            raise
        except HTTPException as exc:
            yield _sse_frame('error', {'message': f'模型服务调用失败：{exc.detail}'})
        except httpx.HTTPError:
            yield _sse_frame('error', {'message': 'AI 模型流式服务连接中断，请检查侧车与模型服务状态'})
