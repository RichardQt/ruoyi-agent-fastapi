"""Knowledge Base BFF service with creator & visibility permission enforcement."""
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from module_admin.entity.vo.user_vo import CurrentUserModel
from plugins.ai.dao.ai_knowledge_dao import AiKnowledgeDao
from plugins.ai.entity.do.ai_knowledge_do import AiKnowledgeDatasetMeta
from plugins.ai.entity.vo.ai_knowledge_vo import (
    AiKnowledgeDatasetCreateModel,
    AiKnowledgeDatasetUpdateModel,
    AiKnowledgeRetrievalModel,
)
from plugins.ai.service.ai_knowledge_client import AiKnowledgeClient, ai_knowledge_client

MAX_UPLOAD_BYTES = 100 * 1024 * 1024  # 100 MB
DEFAULT_LEGACY_OWNER_ID = 1
DEFAULT_LEGACY_OWNER_NAME = 'admin'

_RAGFLOW_PROVIDER_MAP: dict[str, str] = {
    'siliconflow': 'SILICONFLOW',
    'openai': 'OpenAI',
    'openairesponses': 'OpenAI',
    'dashscope': 'Tongyi-Qianwen',
    'ollama': 'Ollama',
    'volcengine': 'VolcEngine',
    'google': 'Google Cloud',
    'cohere': 'Cohere',
    'mistral': 'Mistral',
    'huggingface': 'HuggingFace',
    'together': 'TogetherAI',
    'deepinfra': 'DeepInfra',
    'nvidia': 'NVIDIA',
    'vllm': 'VLLM',
    'lmstudio': 'LM-Studio',
}


def format_ragflow_embedding_model(model_code: str, provider: str | None) -> str:
    """Format a RuoYi Model Management row into RAGFlow's ``{model}@{FACTORY}`` identifier."""
    code = (model_code or '').strip()
    if not code or '@' in code:
        return code
    prov = (provider or '').strip()
    if not prov:
        return code
    factory = _RAGFLOW_PROVIDER_MAP.get(prov.lower(), prov)
    return f'{code}@{factory}'


@dataclass(frozen=True)
class DatasetAccessMeta:
    """Resolved ownership and visibility metadata for a knowledge base."""

    dataset_id: str
    owner_user_id: int
    owner_user_name: str
    owner_is_admin: bool
    visibility: str  # 'private' | 'public'


def is_admin_user(current_user: CurrentUserModel) -> bool:
    """Return True if the authenticated RuoYi user is an administrator."""
    if current_user.user and current_user.user.admin:
        return True
    roles = set(current_user.roles or [])
    permissions = set(current_user.permissions or [])
    return 'admin' in roles or '*:*:*' in permissions


def _current_user_display_name(current_user: CurrentUserModel) -> str:
    if not current_user.user:
        return ''
    return (current_user.user.nick_name or current_user.user.user_name or f'用户#{current_user.user.user_id}').strip()


def normalize_visibility(value: str | None) -> str:
    return 'public' if str(value or '').strip().lower() == 'public' else 'private'


def visibility_to_ragflow_permission(visibility: str) -> str:
    return 'team' if normalize_visibility(visibility) == 'public' else 'me'


def resolve_dataset_meta(
    dataset_id: str,
    db_meta: AiKnowledgeDatasetMeta | None,
    upstream_item: dict[str, Any] | None = None,
    user_display_map: dict[int, str] | None = None,
) -> DatasetAccessMeta:
    """Resolve authoritative ownership & visibility metadata for a dataset."""
    if db_meta is not None:
        display_name = (
            (user_display_map or {}).get(db_meta.owner_user_id)
            or db_meta.owner_user_name
            or f'用户#{db_meta.owner_user_id}'
        )
        return DatasetAccessMeta(
            dataset_id=dataset_id,
            owner_user_id=int(db_meta.owner_user_id),
            owner_user_name=display_name,
            owner_is_admin=db_meta.owner_is_admin == '1' or int(db_meta.owner_user_id) == DEFAULT_LEGACY_OWNER_ID,
            visibility=normalize_visibility(db_meta.visibility),
        )

    # Pre-existing upstream dataset not yet recorded locally:
    # default to platform admin owner; public only if upstream permission is 'team', otherwise private.
    upstream_perm = str((upstream_item or {}).get('permission') or '').strip().lower()
    inferred_visibility = 'public' if upstream_perm == 'team' else 'private'
    display_name = (user_display_map or {}).get(DEFAULT_LEGACY_OWNER_ID) or DEFAULT_LEGACY_OWNER_NAME
    return DatasetAccessMeta(
        dataset_id=dataset_id,
        owner_user_id=DEFAULT_LEGACY_OWNER_ID,
        owner_user_name=display_name,
        owner_is_admin=True,
        visibility=inferred_visibility,
    )


def can_view_dataset(meta: DatasetAccessMeta, current_user_id: int, is_admin: bool) -> bool:
    """Check whether the user can view a knowledge base.

    Visibility matrix:
    - Admin: always visible (own/other, private/public).
    - Ordinary user: own (private + public) + all public (other users' public + admin's public).
    """
    if is_admin:
        return True
    if meta.owner_user_id == current_user_id:
        return True
    return meta.visibility == 'public'


def can_manage_dataset(meta: DatasetAccessMeta, current_user_id: int, is_admin: bool) -> bool:
    """Check whether the user can mutate a knowledge base (edit/delete/upload/parse)."""
    if is_admin:
        return True
    return meta.owner_user_id == current_user_id


class AiKnowledgeService:
    """Business logic and permission enforcement for Knowledge Base Management."""

    client: AiKnowledgeClient = ai_knowledge_client

    @staticmethod
    def _extract_list(payload: Any, nested_keys: tuple[str, ...] = ('datasets', 'docs', 'items', 'chunks')) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        if isinstance(payload, dict):
            for key in nested_keys:
                val = payload.get(key)
                if isinstance(val, list):
                    return [item for item in val if isinstance(item, dict)]
        return []

    @classmethod
    def _serialize_dataset(
        cls,
        raw: dict[str, Any],
        meta: DatasetAccessMeta,
        current_user_id: int,
        is_admin: bool,
    ) -> dict[str, Any]:
        return {
            'id': raw.get('id') or meta.dataset_id,
            'name': raw.get('name') or '',
            'description': raw.get('description') or '',
            'embeddingModel': raw.get('embedding_model') or '',
            'chunkMethod': raw.get('chunk_method') or 'naive',
            'permission': raw.get('permission') or visibility_to_ragflow_permission(meta.visibility),
            'parserConfig': raw.get('parser_config') or {},
            'documentCount': int(raw.get('document_count') or 0),
            'chunkCount': int(raw.get('chunk_count') or 0),
            'tokenNum': int(raw.get('token_num') or 0),
            'similarityThreshold': raw.get('similarity_threshold'),
            'vectorSimilarityWeight': raw.get('vector_similarity_weight'),
            'status': str(raw.get('status') or '1'),
            'language': raw.get('language') or '',
            'createDate': raw.get('create_date') or '',
            'updateDate': raw.get('update_date') or '',
            'createTime': raw.get('create_time'),
            'updateTime': raw.get('update_time'),
            # RuoYi ownership & visibility metadata
            'visibility': meta.visibility,
            'ownerUserId': meta.owner_user_id,
            'ownerUserName': meta.owner_user_name,
            'ownerIsAdmin': meta.owner_is_admin,
            'isOwner': meta.owner_user_id == current_user_id,
            'canManage': can_manage_dataset(meta, current_user_id, is_admin),
        }

    @staticmethod
    def _serialize_document(raw: dict[str, Any]) -> dict[str, Any]:
        return {
            'id': raw.get('id') or '',
            'datasetId': raw.get('dataset_id') or '',
            'name': raw.get('name') or raw.get('location') or '',
            'location': raw.get('location') or '',
            'size': int(raw.get('size') or 0),
            'suffix': raw.get('suffix') or '',
            'type': raw.get('type') or '',
            'run': str(raw.get('run') or 'UNSTART').upper(),
            'progress': float(raw.get('progress') or 0.0),
            'progressMsg': raw.get('progress_msg') or '',
            'chunkCount': int(raw.get('chunk_count') or 0),
            'tokenCount': int(raw.get('token_count') or 0),
            'chunkMethod': raw.get('chunk_method') or '',
            'status': str(raw.get('status') or '1'),
            'sourceType': raw.get('source_type') or 'local',
            'parserConfig': raw.get('parser_config') or {},
            'processBeginAt': raw.get('process_begin_at') or '',
            'processDuration': raw.get('process_duration'),
            'createDate': raw.get('create_date') or '',
            'updateDate': raw.get('update_date') or '',
        }

    @staticmethod
    def _serialize_chunk(raw: dict[str, Any]) -> dict[str, Any]:
        return {
            'id': raw.get('id') or '',
            'content': raw.get('content') or '',
            'documentId': raw.get('document_id') or '',
            'documentName': raw.get('docnm_kwd') or raw.get('document_keyword') or raw.get('document_name') or '',
            'datasetId': raw.get('dataset_id') or raw.get('kb_id') or '',
            'available': raw.get('available', True),
            'importantKeywords': raw.get('important_keywords') or [],
            'questions': raw.get('questions') or [],
            'positions': raw.get('positions') or [],
            'similarity': raw.get('similarity'),
            'vectorSimilarity': raw.get('vector_similarity'),
            'termSimilarity': raw.get('term_similarity'),
            'imageId': raw.get('image_id') or '',
        }

    @classmethod
    async def _fetch_all_upstream_datasets(cls, name: str | None = None) -> list[dict[str, Any]]:
        """Fetch datasets from upstream RAGFlow service across pages (capped safely at 1000)."""
        all_items: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        batch_size = 100
        max_pages = 10
        for page_num in range(1, max_pages + 1):
            params: dict[str, Any] = {'page': page_num, 'page_size': batch_size}
            if name:
                params['name'] = name
            payload = await cls.client.request('GET', '/api/kb/datasets', params=params)
            batch = cls._extract_list(payload)
            if not batch:
                break
            added_in_batch = 0
            for item in batch:
                ds_id = str(item.get('id') or '').strip()
                if ds_id and ds_id not in seen_ids:
                    seen_ids.add(ds_id)
                    all_items.append(item)
                    added_in_batch += 1
            if len(batch) < batch_size or added_in_batch == 0:
                break
        return all_items

    @classmethod
    async def _require_dataset_access(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        dataset_id: str,
        *,
        require_manage: bool = False,
        upstream_item: dict[str, Any] | None = None,
    ) -> DatasetAccessMeta:
        """Load dataset metadata and verify view or manage access."""
        is_admin = is_admin_user(current_user)
        user_id = int(current_user.user.user_id)
        db_meta = await AiKnowledgeDao.get_meta_by_dataset_id(db, dataset_id)

        # If we have no local metadata yet and no upstream item was supplied, fetch upstream detail
        # so inferred visibility aligns with upstream permission while never exposing private data.
        item = upstream_item
        if db_meta is None and item is None:
            try:
                detail = await cls.client.request('GET', f'/api/kb/datasets/{dataset_id}')
                if isinstance(detail, dict):
                    item = detail
            except HTTPException:
                item = None

        user_map = await AiKnowledgeDao.get_user_display_map(
            db,
            [db_meta.owner_user_id if db_meta is not None else DEFAULT_LEGACY_OWNER_ID],
        )
        meta = resolve_dataset_meta(dataset_id, db_meta, item, user_map)

        if not can_view_dataset(meta, user_id, is_admin):
            raise HTTPException(status_code=403, detail='无权访问该私有知识库')
        if require_manage and not can_manage_dataset(meta, user_id, is_admin):
            raise HTTPException(status_code=403, detail='无权管理该知识库，仅创建者或管理员可操作')
        return meta

    # ------------------------------------------------------------------
    # Health
    # ------------------------------------------------------------------

    @classmethod
    async def health(cls) -> dict[str, Any]:
        configured = bool((cls.client.settings.base_url or '').strip())
        if not configured:
            return {
                'online': False,
                'configured': False,
                'service': None,
                'message': '未配置 KB_SERVICE_BASE_URL，请检查项目根目录 .env 文件',
            }
        try:
            payload = await cls.client.request('GET', '/health', unwrap=False, timeout_seconds=8.0)
            if isinstance(payload, dict):
                status_val = str(payload.get('status') or '').lower()
                return {
                    'online': status_val in ('ok', 'healthy', 'up', '') or payload.get('code') == 0,
                    'configured': True,
                    'service': payload.get('service') or 'ragflow-kb-platform',
                    'message': 'ok',
                }
            return {'online': True, 'configured': True, 'service': 'ragflow-kb-platform', 'message': 'ok'}
        except HTTPException as exc:
            return {
                'online': False,
                'configured': True,
                'service': None,
                'message': str(exc.detail),
            }

    # ------------------------------------------------------------------
    # Embedding Models (from RuoYi Model Management)
    # ------------------------------------------------------------------

    @classmethod
    async def list_embedding_models(cls, db: AsyncSession) -> list[dict[str, Any]]:
        """Return enabled embedding models maintained in AI Model Management."""
        models = await AiKnowledgeDao.list_enabled_embedding_models(db)
        return [
            {
                'modelId': model.model_id,
                'modelCode': model.model_code,
                'modelName': model.model_name or model.model_code,
                'provider': model.provider,
                'embeddingValue': format_ragflow_embedding_model(model.model_code, model.provider),
                'remark': model.remark or '',
            }
            for model in models
        ]

    # ------------------------------------------------------------------
    # Dataset CRUD & Sync
    # ------------------------------------------------------------------

    @classmethod
    async def list_datasets(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        *,
        page: int = 1,
        page_size: int = 30,
        name: str | None = None,
        scope: str | None = None,
        visibility: str | None = None,
    ) -> dict[str, Any]:
        is_admin = is_admin_user(current_user)
        user_id = int(current_user.user.user_id)
        search_name = (name or '').strip() or None

        upstream_items = await cls._fetch_all_upstream_datasets(name=search_name)
        dataset_ids = [str(item.get('id')) for item in upstream_items if item.get('id')]
        meta_map = await AiKnowledgeDao.list_meta_by_dataset_ids(db, dataset_ids)
        owner_ids = [m.owner_user_id for m in meta_map.values()] + [DEFAULT_LEGACY_OWNER_ID]
        user_display_map = await AiKnowledgeDao.get_user_display_map(db, owner_ids)

        visible_rows: list[dict[str, Any]] = []
        for raw in upstream_items:
            ds_id = str(raw.get('id') or '').strip()
            if not ds_id:
                continue
            if search_name and search_name.lower() not in str(raw.get('name') or '').lower():
                continue
            meta = resolve_dataset_meta(ds_id, meta_map.get(ds_id), raw, user_display_map)
            if not can_view_dataset(meta, user_id, is_admin):
                continue
            visible_rows.append(cls._serialize_dataset(raw, meta, user_id, is_admin))

        stats = {
            'all': len(visible_rows),
            'mine': sum(1 for row in visible_rows if row['isOwner']),
            'public': sum(1 for row in visible_rows if row['visibility'] == 'public'),
            'private': sum(1 for row in visible_rows if row['visibility'] == 'private'),
        }

        filtered = visible_rows
        scope_key = (scope or 'all').strip().lower()
        if scope_key == 'mine':
            filtered = [row for row in filtered if row['isOwner']]
        elif scope_key == 'public':
            filtered = [row for row in filtered if row['visibility'] == 'public']
        elif scope_key == 'private':
            filtered = [row for row in filtered if row['visibility'] == 'private']

        vis_filter = (visibility or '').strip().lower()
        if vis_filter in ('private', 'public'):
            filtered = [row for row in filtered if row['visibility'] == vis_filter]

        total = len(filtered)
        start = max(0, (page - 1) * page_size)
        paged_rows = filtered[start : start + page_size]

        return {
            'rows': paged_rows,
            'total': total,
            'page': page,
            'pageSize': page_size,
            'isAdmin': is_admin,
            'currentUserId': user_id,
            'stats': stats,
        }

    @classmethod
    async def get_dataset(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        dataset_id: str,
    ) -> dict[str, Any]:
        is_admin = is_admin_user(current_user)
        user_id = int(current_user.user.user_id)

        raw = await cls.client.request('GET', f'/api/kb/datasets/{dataset_id}')
        if not isinstance(raw, dict):
            raise HTTPException(status_code=404, detail='知识库不存在')
        meta = await cls._require_dataset_access(
            db,
            current_user,
            dataset_id,
            require_manage=False,
            upstream_item=raw,
        )
        return cls._serialize_dataset(raw, meta, user_id, is_admin)

    @classmethod
    async def create_dataset(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        body: AiKnowledgeDatasetCreateModel,
    ) -> dict[str, Any]:
        is_admin = is_admin_user(current_user)
        user_id = int(current_user.user.user_id)
        owner_name = _current_user_display_name(current_user)
        visibility = normalize_visibility(body.visibility)

        payload: dict[str, Any] = {
            'name': body.name,
            'permission': visibility_to_ragflow_permission(visibility),
        }
        if body.description is not None:
            payload['description'] = body.description
        if body.embedding_model:
            payload['embedding_model'] = body.embedding_model
        if body.chunk_method:
            payload['chunk_method'] = body.chunk_method
        if body.parser_config is not None:
            payload['parser_config'] = body.parser_config

        created = await cls.client.request('POST', '/api/kb/datasets', json=payload)
        if not isinstance(created, dict) or not created.get('id'):
            raise HTTPException(status_code=502, detail='创建知识库失败：上游未返回知识库 ID')

        dataset_id = str(created['id'])
        db_meta = await AiKnowledgeDao.upsert_meta(
            db,
            dataset_id,
            owner_user_id=user_id,
            owner_user_name=owner_name,
            owner_is_admin='1' if is_admin else '0',
            visibility=visibility,
            preserve_owner=False,
        )
        await db.commit()

        meta = resolve_dataset_meta(dataset_id, db_meta, created, {user_id: owner_name})
        return cls._serialize_dataset(created, meta, user_id, is_admin)

    @classmethod
    async def update_dataset(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        dataset_id: str,
        body: AiKnowledgeDatasetUpdateModel,
    ) -> dict[str, Any]:
        meta = await cls._require_dataset_access(db, current_user, dataset_id, require_manage=True)

        upstream_payload: dict[str, Any] = {}
        if body.name is not None:
            upstream_payload['name'] = body.name
        if body.description is not None:
            upstream_payload['description'] = body.description
        if body.embedding_model is not None:
            upstream_payload['embedding_model'] = body.embedding_model
        if body.chunk_method is not None:
            upstream_payload['chunk_method'] = body.chunk_method
        if body.parser_config is not None:
            upstream_payload['parser_config'] = body.parser_config
        if body.visibility is not None:
            upstream_payload['permission'] = visibility_to_ragflow_permission(body.visibility)

        if upstream_payload:
            await cls.client.request('PUT', f'/api/kb/datasets/{dataset_id}', json=upstream_payload)

        if body.visibility is not None:
            new_visibility = normalize_visibility(body.visibility)
            await AiKnowledgeDao.upsert_meta(
                db,
                dataset_id,
                owner_user_id=meta.owner_user_id,
                owner_user_name=meta.owner_user_name,
                owner_is_admin='1' if meta.owner_is_admin else '0',
                visibility=new_visibility,
                preserve_owner=True,
            )
            await db.commit()

        return await cls.get_dataset(db, current_user, dataset_id)

    @classmethod
    async def delete_datasets(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        ids: list[str],
    ) -> dict[str, Any]:
        clean_ids = [str(item).strip() for item in ids if str(item).strip()]
        if not clean_ids:
            raise HTTPException(status_code=400, detail='请选择要删除的知识库')

        for dataset_id in clean_ids:
            await cls._require_dataset_access(db, current_user, dataset_id, require_manage=True)

        await cls.client.request('DELETE', '/api/kb/datasets', json={'ids': clean_ids})
        await AiKnowledgeDao.delete_meta_by_dataset_ids(db, clean_ids)
        await db.commit()
        return {'deletedIds': clean_ids, 'count': len(clean_ids)}

    @classmethod
    async def sync_datasets(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
    ) -> dict[str, Any]:
        if not is_admin_user(current_user):
            raise HTTPException(status_code=403, detail='仅管理员可执行 RAGFlow 元数据同步')

        sync_result = await cls.client.request('POST', '/api/kb/datasets/sync')

        # Ensure newly discovered RAGFlow datasets get default local metadata rows without overwriting existing ones.
        upstream_items = await cls._fetch_all_upstream_datasets()
        dataset_ids = [str(item.get('id')) for item in upstream_items if item.get('id')]
        existing = await AiKnowledgeDao.list_meta_by_dataset_ids(db, dataset_ids)
        created_count = 0
        for raw in upstream_items:
            ds_id = str(raw.get('id') or '').strip()
            if not ds_id or ds_id in existing:
                continue
            inferred_vis = 'public' if str(raw.get('permission') or '').lower() == 'team' else 'private'
            await AiKnowledgeDao.upsert_meta(
                db,
                ds_id,
                owner_user_id=DEFAULT_LEGACY_OWNER_ID,
                owner_user_name=DEFAULT_LEGACY_OWNER_NAME,
                owner_is_admin='1',
                visibility=inferred_vis,
                preserve_owner=True,
            )
            created_count += 1
        if created_count:
            await db.commit()

        return {
            'syncedTotal': len(upstream_items),
            'initializedMetaCount': created_count,
            'upstream': sync_result,
        }

    # ------------------------------------------------------------------
    # Document Management & Parsing
    # ------------------------------------------------------------------

    @classmethod
    async def list_documents(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        dataset_id: str,
        *,
        page: int = 1,
        page_size: int = 20,
        keywords: str | None = None,
        status: str | None = None,
    ) -> dict[str, Any]:
        await cls._require_dataset_access(db, current_user, dataset_id, require_manage=False)
        params: dict[str, Any] = {'page': page, 'page_size': page_size}
        if keywords and keywords.strip():
            params['keywords'] = keywords.strip()
        if status and status.strip():
            params['status'] = status.strip()

        payload = await cls.client.request('GET', f'/api/kb/datasets/{dataset_id}/documents', params=params)
        docs = cls._extract_list(payload, ('docs', 'documents', 'items'))
        total = int(payload.get('total', len(docs))) if isinstance(payload, dict) else len(docs)
        return {
            'rows': [cls._serialize_document(doc) for doc in docs],
            'total': total,
            'page': page,
            'pageSize': page_size,
        }

    @classmethod
    async def get_document(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        dataset_id: str,
        document_id: str,
    ) -> dict[str, Any]:
        await cls._require_dataset_access(db, current_user, dataset_id, require_manage=False)
        payload = await cls.client.request('GET', f'/api/kb/datasets/{dataset_id}/documents/{document_id}')
        if not isinstance(payload, dict):
            raise HTTPException(status_code=404, detail='文档不存在')
        return cls._serialize_document(payload)

    @classmethod
    async def upload_document(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        dataset_id: str,
        file: UploadFile,
    ) -> dict[str, Any]:
        await cls._require_dataset_access(db, current_user, dataset_id, require_manage=True)
        filename = (file.filename or '').strip()
        if not filename:
            raise HTTPException(status_code=400, detail='上传文件缺少文件名')

        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail='不能上传空文件')
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=400, detail='单个文档大小不能超过 100 MB')

        payload = await cls.client.upload_file(
            f'/api/kb/datasets/{dataset_id}/documents/upload',
            filename=filename,
            content=content,
            content_type=file.content_type,
        )
        if isinstance(payload, list) and payload and isinstance(payload[0], dict):
            return cls._serialize_document(payload[0])
        if isinstance(payload, dict):
            if 'docs' in payload and isinstance(payload['docs'], list) and payload['docs']:
                return cls._serialize_document(payload['docs'][0])
            return cls._serialize_document(payload)
        return {'name': filename, 'datasetId': dataset_id}

    @classmethod
    async def delete_documents(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        dataset_id: str,
        ids: list[str],
    ) -> dict[str, Any]:
        await cls._require_dataset_access(db, current_user, dataset_id, require_manage=True)
        clean_ids = [str(item).strip() for item in ids if str(item).strip()]
        if not clean_ids:
            raise HTTPException(status_code=400, detail='请选择要删除的文档')
        await cls.client.request('DELETE', f'/api/kb/datasets/{dataset_id}/documents', json={'ids': clean_ids})
        return {'deletedIds': clean_ids, 'count': len(clean_ids)}

    @classmethod
    async def start_parse(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        dataset_id: str,
        document_ids: list[str],
    ) -> dict[str, Any]:
        await cls._require_dataset_access(db, current_user, dataset_id, require_manage=True)
        clean_ids = [str(item).strip() for item in document_ids if str(item).strip()]
        if not clean_ids:
            raise HTTPException(status_code=400, detail='请选择要解析的文档')
        result = await cls.client.request(
            'POST',
            f'/api/kb/datasets/{dataset_id}/parse',
            json={'document_ids': clean_ids},
        )
        return {'documentIds': clean_ids, 'result': result}

    @classmethod
    async def stop_parse(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        dataset_id: str,
        document_ids: list[str],
    ) -> dict[str, Any]:
        await cls._require_dataset_access(db, current_user, dataset_id, require_manage=True)
        clean_ids = [str(item).strip() for item in document_ids if str(item).strip()]
        if not clean_ids:
            raise HTTPException(status_code=400, detail='请选择要停止解析的文档')
        result = await cls.client.request(
            'DELETE',
            f'/api/kb/datasets/{dataset_id}/parse',
            json={'document_ids': clean_ids},
        )
        return {'documentIds': clean_ids, 'result': result}

    # ------------------------------------------------------------------
    # Chunks & Retrieval
    # ------------------------------------------------------------------

    @classmethod
    async def list_chunks(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        dataset_id: str,
        document_id: str,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        await cls._require_dataset_access(db, current_user, dataset_id, require_manage=False)
        payload = await cls.client.request(
            'GET',
            f'/api/kb/datasets/{dataset_id}/documents/{document_id}/chunks',
            params={'page': page, 'page_size': page_size},
        )
        chunks = cls._extract_list(payload, ('chunks', 'items'))
        total = int(payload.get('total', len(chunks))) if isinstance(payload, dict) else len(chunks)
        doc_info = (
            cls._serialize_document(payload['doc'])
            if isinstance(payload, dict) and isinstance(payload.get('doc'), dict)
            else None
        )
        return {
            'rows': [cls._serialize_chunk(chunk) for chunk in chunks],
            'doc': doc_info,
            'total': total,
            'page': page,
            'pageSize': page_size,
        }

    @classmethod
    async def retrieve(
        cls,
        db: AsyncSession,
        current_user: CurrentUserModel,
        body: AiKnowledgeRetrievalModel,
    ) -> dict[str, Any]:
        clean_dataset_ids = [str(ds_id).strip() for ds_id in body.dataset_ids if str(ds_id).strip()]
        if not clean_dataset_ids:
            raise HTTPException(status_code=400, detail='请至少选择一个知识库进行检索')

        for dataset_id in clean_dataset_ids:
            await cls._require_dataset_access(db, current_user, dataset_id, require_manage=False)

        req_payload: dict[str, Any] = {
            'question': body.question,
            'dataset_ids': clean_dataset_ids,
            'top_k': body.top_k,
            'similarity_threshold': body.similarity_threshold,
            'vector_similarity_weight': body.vector_similarity_weight,
            'use_kg': body.use_kg,
        }
        if body.document_ids:
            req_payload['document_ids'] = body.document_ids

        payload = await cls.client.request('POST', '/api/kb/retrieval', json=req_payload, timeout_seconds=45.0)
        chunks = cls._extract_list(payload, ('chunks', 'items'))
        doc_aggs = (
            [
                {
                    'docId': agg.get('doc_id') or '',
                    'docName': agg.get('doc_name') or '',
                    'count': int(agg.get('count') or 0),
                }
                for agg in payload['doc_aggs']
                if isinstance(agg, dict)
            ]
            if isinstance(payload, dict) and isinstance(payload.get('doc_aggs'), list)
            else []
        )
        total = int(payload.get('total', len(chunks))) if isinstance(payload, dict) else len(chunks)
        return {
            'chunks': [cls._serialize_chunk(chunk) for chunk in chunks],
            'docAggs': doc_aggs,
            'total': total,
        }
