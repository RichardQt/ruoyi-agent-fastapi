import json
from http import HTTPStatus
from typing import Any

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from config.database import Base
from module_admin.entity.do.user_do import SysUser
from module_admin.entity.vo.user_vo import CurrentUserModel, UserInfoModel
from plugins.ai.config import AiServiceSettings, KbServiceSettings
from plugins.ai.dao.ai_knowledge_dao import AiKnowledgeDao
from plugins.ai.entity.do.ai_agent_do import AiAgentModelBinding
from plugins.ai.entity.do.ai_knowledge_do import AiKnowledgeDatasetMeta
from plugins.ai.entity.do.ai_model_do import AiModels
from plugins.ai.entity.vo.ai_knowledge_vo import (
    AiKnowledgeChatHistoryItem,
    AiKnowledgeChatRequestModel,
)
from plugins.ai.service.ai_agent_client import AiAgentClient
from plugins.ai.service.ai_knowledge_chat_service import (
    AiKnowledgeChatService,
    build_rag_messages,
)
from plugins.ai.service.ai_knowledge_client import AiKnowledgeClient
from plugins.ai.service.ai_knowledge_service import AiKnowledgeService


def _make_user(
    user_id: int,
    user_name: str,
    nick_name: str,
    *,
    roles: list[str] | None = None,
    perms: list[str] | None = None,
) -> CurrentUserModel:
    """
    构造测试用的当前用户对象。

    :param user_id: 用户ID
    :param user_name: 登录名
    :param nick_name: 昵称
    :param roles: 角色列表，缺省按超管/普通用户推断
    :param perms: 权限列表，缺省按超管/普通用户推断
    :return: 当前用户模型
    """
    return CurrentUserModel(
        user=UserInfoModel(user_id=user_id, user_name=user_name, nick_name=nick_name),
        roles=roles or (['admin'] if user_id == 1 else ['common']),
        permissions=perms or (['*:*:*'] if user_id == 1 else ['ai:knowledge:chat']),
    )


def _parse_sse_frames(raw_chunks: list[bytes]) -> list[tuple[str, dict[str, Any]]]:
    """
    将 SSE 字节流解析为事件名与数据载荷列表。

    :param raw_chunks: SSE 响应的原始字节块
    :return: (事件名, 数据载荷) 元组列表
    """
    text = b''.join(raw_chunks).decode('utf-8')
    events: list[tuple[str, dict[str, Any]]] = []
    cur_event = ''
    for line in text.splitlines():
        if line.startswith('event:'):
            cur_event = line.split(':', 1)[1].strip()
        elif line.startswith('data:'):
            events.append((cur_event, json.loads(line.split(':', 1)[1].strip())))
    return events


def test_build_rag_messages_includes_citations_and_history() -> None:
    """验证 RAG 提示词包含引用片段与历史消息，空检索时给出无命中提示。"""
    citations = [
        {
            'index': 1,
            'datasetName': '产品资料库',
            'documentName': '成果汇总.xlsx',
            'similarity': 0.88,
            'content': '自凝胶止血粉由兰州大学研发。',
        }
    ]
    history = [
        AiKnowledgeChatHistoryItem(role='user', content='你好'),
        AiKnowledgeChatHistoryItem(role='assistant', content='你好，请问想查什么资料？'),
    ]
    msgs = build_rag_messages('自凝胶止血粉的研发单位是谁？', citations, history)
    assert msgs[0]['role'] == 'system'
    assert '[1] 知识库: 产品资料库 | 文档: 成果汇总.xlsx' in msgs[0]['content']
    assert '自凝胶止血粉由兰州大学研发。' in msgs[0]['content']
    assert msgs[1] == {'role': 'user', 'content': '你好'}
    assert msgs[2] == {'role': 'assistant', 'content': '你好，请问想查什么资料？'}
    assert msgs[3] == {'role': 'user', 'content': '自凝胶止血粉的研发单位是谁？'}

    empty_msgs = build_rag_messages('无命中问题', [], [])
    assert '未检索到匹配的参考片段' in empty_msgs[0]['content']


@pytest.mark.asyncio
async def test_knowledge_chat_permissions_and_streaming(monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: PLR0915
    """端到端验证知识库对话的权限过滤与 SSE 流式输出（含引用与用量事件）。"""
    engine = create_async_engine('sqlite+aiosqlite:///:memory:')
    session_maker = async_sessionmaker(bind=engine, expire_on_commit=False)

    upstream_datasets = [
        {
            'id': 'ds-emp-priv',
            'name': '员工A私有库',
            'permission': 'me',
            'document_count': 1,
            'chunk_count': 4,
            'token_num': 400,
        },
        {
            'id': 'ds-other-priv',
            'name': '员工B私有库',
            'permission': 'me',
            'document_count': 1,
            'chunk_count': 4,
            'token_num': 400,
        },
        {
            'id': 'ds-admin-pub',
            'name': '平台公开库',
            'permission': 'team',
            'document_count': 2,
            'chunk_count': 12,
            'token_num': 1200,
        },
        {
            'id': 'ds-admin-priv',
            'name': '管理员私有库',
            'permission': 'me',
            'document_count': 1,
            'chunk_count': 6,
            'token_num': 600,
        },
    ]

    def kb_handler(request: httpx.Request) -> httpx.Response:
        """
        模拟上游知识库服务的各类响应。

        :param request: 收到的 HTTP 请求
        :return: 按请求路径构造的模拟响应
        """
        if request.url.path == '/health':
            return httpx.Response(200, json={'status': 'ok', 'service': 'ragflow-kb-platform'})
        if request.url.path == '/api/kb/datasets':
            return httpx.Response(200, json={'code': 0, 'data': upstream_datasets})
        if request.url.path.startswith('/api/kb/datasets/'):
            ds_id = request.url.path.rsplit('/', 1)[-1]
            found = next((d for d in upstream_datasets if d['id'] == ds_id), None)
            if not found:
                return httpx.Response(404, json={'detail': 'not found'})
            return httpx.Response(200, json={'code': 0, 'data': found})
        if request.url.path == '/api/kb/retrieval' and request.method == 'POST':
            return httpx.Response(
                200,
                json={
                    'code': 0,
                    'data': {
                        'chunks': [
                            {
                                'id': 'chunk-1',
                                'dataset_id': 'ds-admin-pub',
                                'document_id': 'doc-1',
                                'docnm_kwd': '成果汇总.xlsx',
                                'content': '自凝胶止血粉由兰州大学研发。',
                                'similarity': 0.91,
                                'vector_similarity': 0.89,
                                'term_similarity': 0.95,
                                'important_keywords': ['止血粉', '兰州大学'],
                            }
                        ],
                        'doc_aggs': [{'doc_id': 'doc-1', 'doc_name': '成果汇总.xlsx', 'count': 1}],
                        'total': 1,
                    },
                },
            )
        return httpx.Response(404, json={'detail': f'unhandled {request.url.path}'})

    def sidecar_handler(request: httpx.Request) -> httpx.Response:
        """
        模拟 AgentScope sidecar 的 SSE 流式响应。

        :param request: 收到的 HTTP 请求
        :return: 按请求路径构造的模拟响应
        """
        if request.url.path == '/model/stream/' and request.method == 'POST':
            sse_body = (
                ': connected\n\n'
                'event: thinking\n'
                'data: {"delta": "查阅参考片段[1]"}\n\n'
                'event: delta\n'
                'data: {"delta": "研发单位为"}\n\n'
                'event: delta\n'
                'data: {"delta": "兰州大学[1]。"}\n\n'
                'event: done\n'
                'data: {"usage": {"input_tokens": 120, "output_tokens": 18, "total_tokens": 138}, "elapsed_ms": 350}\n\n'
            )
            return httpx.Response(
                200,
                content=sse_body.encode('utf-8'),
                headers={'content-type': 'text/event-stream'},
            )
        return httpx.Response(404, json={'detail': f'unhandled {request.url.path}'})

    mock_kb_client = AiKnowledgeClient(
        settings=KbServiceSettings(base_url='https://kb.test'),
        transport=httpx.MockTransport(kb_handler),
    )
    mock_agent_client = AiAgentClient(
        settings=AiServiceSettings(base_url='http://sidecar.test', internal_token='test-token'),
        transport=httpx.MockTransport(sidecar_handler),
    )

    class _FakeSyncService:
        """替换真实同步服务的桩类，直接返回预制凭证绑定。"""

        @staticmethod
        async def ensure_model_binding(db: AsyncSession, model_id: int, *, force: bool = False) -> AiAgentModelBinding:
            """
            返回预制的凭证绑定而不访问外部服务。

            :param db: 数据库会话（忽略）
            :param model_id: AI模型ID
            :param force: 是否强制重同步（忽略）
            :return: 预制的凭证绑定对象
            """
            del db, force
            return AiAgentModelBinding(
                model_id=model_id,
                credential_id='cred-chat-1',
                credential_type='openai_credential',
                model_class='openai_response',
                config_hash='0' * 64,
                sync_status='0',
            )

    monkeypatch.setattr(AiKnowledgeService, 'client', mock_kb_client)
    monkeypatch.setattr(AiKnowledgeChatService, 'agent_client', mock_agent_client)
    monkeypatch.setattr(AiKnowledgeChatService, 'sync_service', _FakeSyncService)

    admin = _make_user(1, 'admin', '超级管理员')
    emp_a = _make_user(10, 'alice', '员工A')

    try:
        async with engine.begin() as conn:
            await conn.run_sync(
                Base.metadata.create_all,
                tables=[SysUser.get_table(), AiKnowledgeDatasetMeta.get_table(), AiModels.get_table()],
            )

        async with session_maker() as db:
            db.add_all(
                [
                    SysUser(user_id=1, user_name='admin', nick_name='超级管理员'),
                    SysUser(user_id=10, user_name='alice', nick_name='员工A'),
                    SysUser(user_id=20, user_name='bob', nick_name='员工B'),
                    AiModels(
                        model_id=2,
                        model_code='deepseek-chat',
                        model_name='DeepSeek Chat',
                        provider='OpenAIResponses',
                        model_sort=1,
                        model_type=None,
                        status='0',
                        support_reasoning='Y',
                    ),
                    AiModels(
                        model_id=5,
                        model_code='BAAI/bge-large-zh-v1.5',
                        model_name='BGE Embedding',
                        provider='SiliconFlow',
                        model_sort=2,
                        model_type='embedding',
                        status='0',
                    ),
                ]
            )
            await AiKnowledgeDao.upsert_meta(
                db, 'ds-emp-priv', owner_user_id=10, owner_user_name='员工A', owner_is_admin='0', visibility='private'
            )
            await AiKnowledgeDao.upsert_meta(
                db, 'ds-other-priv', owner_user_id=20, owner_user_name='员工B', owner_is_admin='0', visibility='private'
            )
            await AiKnowledgeDao.upsert_meta(
                db,
                'ds-admin-pub',
                owner_user_id=1,
                owner_user_name='超级管理员',
                owner_is_admin='1',
                visibility='public',
            )
            await AiKnowledgeDao.upsert_meta(
                db,
                'ds-admin-priv',
                owner_user_id=1,
                owner_user_name='超级管理员',
                owner_is_admin='1',
                visibility='private',
            )
            await db.commit()

            # 1. 选项：员工可见本人私有库与平台公开库，模型列表仅含 chat 类型
            opt_emp = await AiKnowledgeChatService.get_chat_options(db, emp_a)
            assert {d['id'] for d in opt_emp['datasets']} == {'ds-emp-priv', 'ds-admin-pub'}
            assert [m['modelId'] for m in opt_emp['models']] == [2]

            # 2. 选项：管理员可见全部4个库
            opt_admin = await AiKnowledgeChatService.get_chat_options(db, admin)
            assert {d['id'] for d in opt_admin['datasets']} == {
                'ds-emp-priv',
                'ds-other-priv',
                'ds-admin-pub',
                'ds-admin-priv',
            }

            # 3. 员工选择其他员工或管理员的私有库被拒绝
            with pytest.raises(HTTPException) as err_other_priv:
                await AiKnowledgeChatService.prepare_chat_stream(
                    db,
                    emp_a,
                    AiKnowledgeChatRequestModel(
                        question='测试',
                        dataset_ids=['ds-emp-priv', 'ds-other-priv'],
                        model_id=2,
                    ),
                )
            assert err_other_priv.value.status_code == HTTPStatus.FORBIDDEN

            with pytest.raises(HTTPException) as err_admin_priv:
                await AiKnowledgeChatService.prepare_chat_stream(
                    db,
                    emp_a,
                    AiKnowledgeChatRequestModel(
                        question='测试',
                        dataset_ids=['ds-admin-priv'],
                        model_id=2,
                    ),
                )
            assert err_admin_priv.value.status_code == HTTPStatus.FORBIDDEN

            # 4. embedding 模型不能用于对话
            with pytest.raises(HTTPException) as err_emb:
                await AiKnowledgeChatService.prepare_chat_stream(
                    db,
                    emp_a,
                    AiKnowledgeChatRequestModel(
                        question='测试',
                        dataset_ids=['ds-emp-priv'],
                        model_id=5,
                    ),
                )
            assert err_emb.value.status_code == HTTPStatus.BAD_REQUEST

            # 5. 员工同时选择本人私有库与平台公开库，流式返回引用与答案
            prepared_emp = await AiKnowledgeChatService.prepare_chat_stream(
                db,
                emp_a,
                AiKnowledgeChatRequestModel(
                    question='止血粉研发单位？',
                    dataset_ids=['ds-emp-priv', 'ds-admin-pub'],
                    model_id=2,
                ),
            )
            chunks = [chunk async for chunk in AiKnowledgeChatService.stream_chat(prepared_emp)]
            events = _parse_sse_frames(chunks)
            event_names = [name for name, _ in events]
            assert event_names == ['stage', 'citations', 'stage', 'thinking', 'delta', 'delta', 'done']
            citations_evt = dict(events)['citations']
            assert citations_evt['total'] == 1
            assert citations_evt['citations'][0]['datasetName'] == '平台公开库'
            assert citations_evt['citations'][0]['index'] == 1
            answer = ''.join(p['delta'] for name, p in events if name == 'delta')
            assert answer == '研发单位为兰州大学[1]。'

            # 6. 管理员可同时选择全部库（含员工私有库与管理员私有库）
            admin_kb_selection = ['ds-emp-priv', 'ds-other-priv', 'ds-admin-priv', 'ds-admin-pub']
            prepared_admin = await AiKnowledgeChatService.prepare_chat_stream(
                db,
                admin,
                AiKnowledgeChatRequestModel(
                    question='跨库统计',
                    dataset_ids=admin_kb_selection,
                    model_id=2,
                ),
            )
            assert len(prepared_admin.dataset_ids) == len(admin_kb_selection)
    finally:
        await engine.dispose()
