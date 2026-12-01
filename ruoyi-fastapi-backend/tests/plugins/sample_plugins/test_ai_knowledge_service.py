"""Unit tests for Knowledge Base BFF client, service, and visibility/permission matrix."""
import json
from io import BytesIO

import httpx
import pytest
from fastapi import HTTPException, UploadFile
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from config.database import Base
from module_admin.entity.do.user_do import SysUser
from module_admin.entity.vo.user_vo import CurrentUserModel, UserInfoModel
from plugins.ai.config import KbServiceSettings
from plugins.ai.dao.ai_knowledge_dao import AiKnowledgeDao
from plugins.ai.entity.do.ai_knowledge_do import AiKnowledgeDatasetMeta
from plugins.ai.entity.do.ai_model_do import AiModels
from plugins.ai.entity.vo.ai_knowledge_vo import (
    AiKnowledgeDatasetCreateModel,
    AiKnowledgeDatasetUpdateModel,
    AiKnowledgeRetrievalModel,
)
from plugins.ai.service.ai_knowledge_client import AiKnowledgeClient
from plugins.ai.service.ai_knowledge_service import (
    AiKnowledgeService,
    DatasetAccessMeta,
    can_manage_dataset,
    can_view_dataset,
    format_ragflow_embedding_model,
    is_admin_user,
)


def _make_user(user_id: int, user_name: str, nick_name: str, *, roles: list[str] | None = None, perms: list[str] | None = None) -> CurrentUserModel:
    return CurrentUserModel(
        user=UserInfoModel(userId=user_id, userName=user_name, nickName=nick_name),
        roles=roles or (['admin'] if user_id == 1 else ['common']),
        permissions=perms or (['*:*:*'] if user_id == 1 else ['ai:knowledge:list']),
    )


@pytest.mark.parametrize(
    ('owner_id', 'owner_is_admin', 'visibility', 'viewer_id', 'viewer_is_admin', 'expected_view', 'expected_manage'),
    [
        # 普通用户·私有
        (10, False, 'private', 10, False, True, True),   # 创建者本人
        (10, False, 'private', 20, False, False, False), # 其他普通用户
        (10, False, 'private', 1, True, True, True),     # 管理员
        # 普通用户·公开
        (10, False, 'public', 10, False, True, True),    # 创建者本人
        (10, False, 'public', 20, False, True, False),   # 其他普通用户（只读）
        (10, False, 'public', 1, True, True, True),      # 管理员
        # 管理员·私有
        (1, True, 'private', 1, True, True, True),       # 管理员本人
        (1, True, 'private', 2, True, True, True),       # 其他管理员
        (1, True, 'private', 10, False, False, False),   # 普通用户
        # 管理员·公开
        (1, True, 'public', 1, True, True, True),        # 管理员本人
        (1, True, 'public', 10, False, True, False),     # 普通用户（只读）
    ],
)
def test_visibility_and_manage_matrix(
    owner_id: int,
    owner_is_admin: bool,
    visibility: str,
    viewer_id: int,
    viewer_is_admin: bool,
    expected_view: bool,
    expected_manage: bool,
) -> None:
    meta = DatasetAccessMeta(
        dataset_id='ds-test',
        owner_user_id=owner_id,
        owner_user_name=f'user-{owner_id}',
        owner_is_admin=owner_is_admin,
        visibility=visibility,
    )
    assert can_view_dataset(meta, viewer_id, viewer_is_admin) is expected_view
    assert can_manage_dataset(meta, viewer_id, viewer_is_admin) is expected_manage


def test_is_admin_user_recognizes_super_admin_and_admin_role() -> None:
    assert is_admin_user(_make_user(1, 'admin', '超级管理员')) is True
    assert is_admin_user(_make_user(2, 'ops_admin', '业务管理员', roles=['admin'], perms=['ai:knowledge:list'])) is True
    assert is_admin_user(_make_user(10, 'alice', '普通用户A', roles=['common'], perms=['ai:knowledge:list'])) is False


@pytest.mark.asyncio
async def test_client_requires_base_url_and_handles_upstream_errors() -> None:
    empty_client = AiKnowledgeClient(settings=KbServiceSettings(base_url=''))
    with pytest.raises(HTTPException) as exc_info:
        await empty_client.request('GET', '/health')
    assert exc_info.value.status_code == 503
    assert 'KB_SERVICE_BASE_URL' in str(exc_info.value.detail)

    seen_headers: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.update(dict(request.headers))
        if request.url.path == '/api/kb/error-detail':
            return httpx.Response(400, json={'detail': {'code': 101, 'message': '知识库名称已存在'}})
        if request.url.path == '/api/kb/html-page':
            return httpx.Response(200, text='<html>ngrok offline</html>', headers={'content-type': 'text/html'})
        if request.url.path == '/api/kb/biz-error':
            return httpx.Response(200, json={'code': 102, 'message': 'RAGFlow 连接异常'})
        return httpx.Response(200, json={'code': 0, 'message': 'ok', 'data': {'ok': True}})

    client = AiKnowledgeClient(
        settings=KbServiceSettings(base_url='https://kb.example.test/'),
        transport=httpx.MockTransport(handler),
    )
    assert await client.request('GET', '/api/kb/ok') == {'ok': True}
    assert seen_headers.get('ngrok-skip-browser-warning') == 'true'

    with pytest.raises(HTTPException) as err1:
        await client.request('GET', '/api/kb/error-detail')
    assert err1.value.status_code == 400
    assert '知识库名称已存在' in str(err1.value.detail)

    with pytest.raises(HTTPException) as err2:
        await client.request('GET', '/api/kb/html-page')
    assert err2.value.status_code == 503

    with pytest.raises(HTTPException) as err3:
        await client.request('GET', '/api/kb/biz-error')
    assert err3.value.status_code == 400
    assert 'RAGFlow 连接异常' in str(err3.value.detail)


@pytest.mark.asyncio
async def test_knowledge_service_full_permission_flow(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = create_async_engine('sqlite+aiosqlite:///:memory:')
    session_maker = async_sessionmaker(bind=engine, expire_on_commit=False)

    upstream_datasets: dict[str, dict] = {
        'ds-user-priv': {
            'id': 'ds-user-priv',
            'name': '用户A私有库',
            'description': 'private',
            'embedding_model': 'BAAI/bge-large-zh-v1.5@SILICONFLOW',
            'chunk_method': 'naive',
            'permission': 'me',
            'document_count': 1,
            'chunk_count': 5,
            'token_num': 500,
        },
        'ds-user-pub': {
            'id': 'ds-user-pub',
            'name': '用户A公开库',
            'description': 'public',
            'embedding_model': 'BAAI/bge-large-zh-v1.5@SILICONFLOW',
            'chunk_method': 'naive',
            'permission': 'team',
            'document_count': 2,
            'chunk_count': 10,
            'token_num': 1000,
        },
        'ds-admin-priv': {
            'id': 'ds-admin-priv',
            'name': '管理员私有库',
            'description': 'admin private',
            'embedding_model': 'BAAI/bge-large-zh-v1.5@SILICONFLOW',
            'chunk_method': 'table',
            'permission': 'me',
            'document_count': 0,
            'chunk_count': 0,
            'token_num': 0,
        },
        'ds-admin-pub': {
            'id': 'ds-admin-pub',
            'name': '管理员公开库',
            'description': 'admin public',
            'embedding_model': 'BAAI/bge-large-zh-v1.5@SILICONFLOW',
            'chunk_method': 'naive',
            'permission': 'team',
            'document_count': 3,
            'chunk_count': 20,
            'token_num': 2000,
        },
    }
    captured_requests: list[tuple[str, str, dict | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        body = None
        if request.content and 'application/json' in request.headers.get('content-type', ''):
            body = json.loads(request.content.decode('utf-8'))
        captured_requests.append((request.method, path, body))

        if path == '/api/kb/datasets' and request.method == 'GET':
            return httpx.Response(200, json={'code': 0, 'data': list(upstream_datasets.values())})
        if path == '/api/kb/datasets' and request.method == 'POST':
            new_id = 'ds-created-1'
            record = {
                'id': new_id,
                'name': body['name'],
                'description': body.get('description', ''),
                'embedding_model': body.get('embedding_model', 'BAAI/bge-large-zh-v1.5@SILICONFLOW'),
                'chunk_method': body.get('chunk_method', 'naive'),
                'permission': body.get('permission', 'me'),
                'document_count': 0,
                'chunk_count': 0,
                'token_num': 0,
            }
            upstream_datasets[new_id] = record
            return httpx.Response(200, json={'code': 0, 'data': record})
        if path == '/api/kb/datasets' and request.method == 'DELETE':
            for did in body['ids']:
                upstream_datasets.pop(did, None)
            return httpx.Response(200, json={'code': 0, 'data': {'deleted': body['ids']}})
        if path == '/api/kb/datasets/sync' and request.method == 'POST':
            return httpx.Response(200, json={'code': 0, 'data': {'synced': len(upstream_datasets)}})
        if path.startswith('/api/kb/datasets/') and path.count('/') == 4:
            ds_id = path.rsplit('/', 1)[-1]
            if request.method == 'GET':
                if ds_id not in upstream_datasets:
                    return httpx.Response(404, json={'detail': {'code': 102, 'message': 'not found'}})
                return httpx.Response(200, json={'code': 0, 'data': upstream_datasets[ds_id]})
            if request.method == 'PUT':
                upstream_datasets[ds_id].update(body or {})
                return httpx.Response(200, json={'code': 0, 'data': upstream_datasets[ds_id]})
        if path.endswith('/documents/upload') and request.method == 'POST':
            ds_id = path.split('/')[4]
            return httpx.Response(
                200,
                json={'code': 0, 'data': {'id': 'doc-1', 'dataset_id': ds_id, 'name': 'demo.txt', 'run': 'UNSTART'}},
            )
        if path == '/api/kb/retrieval' and request.method == 'POST':
            return httpx.Response(
                200,
                json={
                    'code': 0,
                    'data': {
                        'chunks': [{'id': 'c1', 'content': '命中片段', 'docnm_kwd': 'demo.txt', 'similarity': 0.88}],
                        'doc_aggs': [{'doc_id': 'doc-1', 'doc_name': 'demo.txt', 'count': 1}],
                        'total': 1,
                    },
                },
            )
        return httpx.Response(404, json={'detail': f'unhandled {request.method} {path}'})

    mock_client = AiKnowledgeClient(
        settings=KbServiceSettings(base_url='https://kb.test'),
        transport=httpx.MockTransport(handler),
    )
    monkeypatch.setattr(AiKnowledgeService, 'client', mock_client)

    admin = _make_user(1, 'admin', '系统管理员')
    user_a = _make_user(10, 'alice', '普通用户A')
    user_b = _make_user(20, 'bob', '普通用户B')

    try:
        async with engine.begin() as conn:
            await conn.run_sync(
                Base.metadata.create_all,
                tables=[SysUser.__table__, AiKnowledgeDatasetMeta.__table__],
            )

        async with session_maker() as db:
            db.add_all(
                [
                    SysUser(user_id=1, user_name='admin', nick_name='系统管理员'),
                    SysUser(user_id=10, user_name='alice', nick_name='普通用户A'),
                    SysUser(user_id=20, user_name='bob', nick_name='普通用户B'),
                ]
            )
            await AiKnowledgeDao.upsert_meta(
                db, 'ds-user-priv', owner_user_id=10, owner_user_name='普通用户A', owner_is_admin='0', visibility='private'
            )
            await AiKnowledgeDao.upsert_meta(
                db, 'ds-user-pub', owner_user_id=10, owner_user_name='普通用户A', owner_is_admin='0', visibility='public'
            )
            await AiKnowledgeDao.upsert_meta(
                db, 'ds-admin-priv', owner_user_id=1, owner_user_name='系统管理员', owner_is_admin='1', visibility='private'
            )
            await AiKnowledgeDao.upsert_meta(
                db, 'ds-admin-pub', owner_user_id=1, owner_user_name='系统管理员', owner_is_admin='1', visibility='public'
            )
            await db.commit()

            # 1. Admin sees ALL 4 datasets (including user_a's private KB) and canManage all 4
            res_admin = await AiKnowledgeService.list_datasets(db, admin)
            assert {r['id'] for r in res_admin['rows']} == {'ds-user-priv', 'ds-user-pub', 'ds-admin-priv', 'ds-admin-pub'}
            assert all(r['canManage'] is True for r in res_admin['rows'])
            assert res_admin['isAdmin'] is True

            # 2. User A sees own (private + public) + admin's public (NOT admin's private)
            res_a = await AiKnowledgeService.list_datasets(db, user_a)
            assert {r['id'] for r in res_a['rows']} == {'ds-user-priv', 'ds-user-pub', 'ds-admin-pub'}
            by_id_a = {r['id']: r for r in res_a['rows']}
            assert by_id_a['ds-user-priv']['canManage'] is True
            assert by_id_a['ds-user-pub']['canManage'] is True
            assert by_id_a['ds-admin-pub']['canManage'] is False

            # 3. User B sees ONLY public KBs (user_a's public + admin's public); neither private KB!
            res_b = await AiKnowledgeService.list_datasets(db, user_b)
            assert {r['id'] for r in res_b['rows']} == {'ds-user-pub', 'ds-admin-pub'}
            assert all(r['canManage'] is False for r in res_b['rows'])

            # 4. User B is blocked from viewing/retrieving private KBs
            with pytest.raises(HTTPException) as e_priv_view:
                await AiKnowledgeService.get_dataset(db, user_b, 'ds-user-priv')
            assert e_priv_view.value.status_code == 403

            with pytest.raises(HTTPException) as e_admin_priv_ret:
                await AiKnowledgeService.retrieve(
                    db,
                    user_b,
                    AiKnowledgeRetrievalModel(question='测试', dataset_ids=['ds-admin-priv']),
                )
            assert e_admin_priv_ret.value.status_code == 403

            # 5. User B CAN retrieve against public KBs, but CANNOT edit/delete/upload to them
            ret_ok = await AiKnowledgeService.retrieve(
                db,
                user_b,
                AiKnowledgeRetrievalModel(question='测试', dataset_ids=['ds-user-pub', 'ds-admin-pub']),
            )
            assert ret_ok['total'] == 1

            with pytest.raises(HTTPException) as e_edit_pub:
                await AiKnowledgeService.update_dataset(
                    db,
                    user_b,
                    'ds-user-pub',
                    AiKnowledgeDatasetUpdateModel(name='篡改名称'),
                )
            assert e_edit_pub.value.status_code == 403

            with pytest.raises(HTTPException) as e_upload_pub:
                await AiKnowledgeService.upload_document(
                    db,
                    user_b,
                    'ds-admin-pub',
                    UploadFile(filename='evil.txt', file=BytesIO(b'hello')),
                )
            assert e_upload_pub.value.status_code == 403

            with pytest.raises(HTTPException) as e_sync:
                await AiKnowledgeService.sync_datasets(db, user_b)
            assert e_sync.value.status_code == 403

            # 6. User B creates a new public dataset -> immediately recorded as owned by User B
            created = await AiKnowledgeService.create_dataset(
                db,
                user_b,
                AiKnowledgeDatasetCreateModel(name='用户B新建公开库', description='desc', visibility='public'),
            )
            assert created['id'] == 'ds-created-1'
            assert created['ownerUserId'] == 20
            assert created['ownerIsAdmin'] is False
            assert created['visibility'] == 'public'
            assert created['canManage'] is True

            # 7. Admin edits User A's private KB to public -> preserves original owner (user_a)
            updated = await AiKnowledgeService.update_dataset(
                db,
                admin,
                'ds-user-priv',
                AiKnowledgeDatasetUpdateModel(visibility='public'),
            )
            assert updated['ownerUserId'] == 10
            assert updated['ownerIsAdmin'] is False
            assert updated['visibility'] == 'public'

            # Now User B can see ds-user-priv too!
            res_b2 = await AiKnowledgeService.list_datasets(db, user_b)
            assert 'ds-user-priv' in {r['id'] for r in res_b2['rows']}

            # 8. User B can delete own dataset and local metadata is cleaned up
            await AiKnowledgeService.delete_datasets(db, user_b, ['ds-created-1'])
            assert await AiKnowledgeDao.get_meta_by_dataset_id(db, 'ds-created-1') is None
    finally:
        await engine.dispose()


def test_format_ragflow_embedding_model() -> None:
    assert format_ragflow_embedding_model('BAAI/bge-large-zh-v1.5', 'SiliconFlow') == 'BAAI/bge-large-zh-v1.5@SILICONFLOW'
    assert (
        format_ragflow_embedding_model('BAAI/bge-large-zh-v1.5@SILICONFLOW', 'SiliconFlow')
        == 'BAAI/bge-large-zh-v1.5@SILICONFLOW'
    )
    assert format_ragflow_embedding_model('text-embedding-3-small', 'OpenAI') == 'text-embedding-3-small@OpenAI'
    assert format_ragflow_embedding_model('text-embedding-v3', 'DashScope') == 'text-embedding-v3@Tongyi-Qianwen'


@pytest.mark.asyncio
async def test_list_embedding_models_reads_only_enabled_embedding_rows() -> None:
    engine = create_async_engine('sqlite+aiosqlite:///:memory:')
    session_maker = async_sessionmaker(bind=engine, expire_on_commit=False)

    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all, tables=[AiModels.__table__])

        async with session_maker() as db:
            db.add_all(
                [
                    AiModels(
                        model_id=1,
                        model_code='deepseek-v3',
                        model_name='DeepSeek V3',
                        provider='DeepSeek',
                        model_sort=1,
                        model_type='chat',
                        status='0',
                        api_key='secret-chat',
                    ),
                    AiModels(
                        model_id=2,
                        model_code='BAAI/bge-m3',
                        model_name='BGE M3',
                        provider='SiliconFlow',
                        model_sort=20,
                        model_type='embedding',
                        status='0',
                        api_key='secret-emb-2',
                    ),
                    AiModels(
                        model_id=3,
                        model_code='BAAI/bge-large-zh-v1.5',
                        model_name='BGE Large ZH',
                        provider='SiliconFlow',
                        model_sort=10,
                        model_type='embedding',
                        status='0',
                        api_key='secret-emb-1',
                    ),
                    AiModels(
                        model_id=4,
                        model_code='disabled-emb',
                        model_name='Disabled Emb',
                        provider='OpenAI',
                        model_sort=5,
                        model_type='embedding',
                        status='1',
                        api_key='secret-disabled',
                    ),
                ]
            )
            await db.commit()

            rows = await AiKnowledgeService.list_embedding_models(db)
            assert [r['modelId'] for r in rows] == [3, 2]
            assert rows[0]['embeddingValue'] == 'BAAI/bge-large-zh-v1.5@SILICONFLOW'
            assert rows[1]['embeddingValue'] == 'BAAI/bge-m3@SILICONFLOW'
            assert all('apiKey' not in r and 'api_key' not in r for r in rows)
    finally:
        await engine.dispose()
