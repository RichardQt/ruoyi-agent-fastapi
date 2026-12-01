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

MAX_UPLOAD_BYTES = 100 * 1024 * 1024  # 单个文档最大 100 MB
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
    """
    将模型管理中维护的模型编码转换为 RAGFlow 的 ``{模型}@{厂商}`` 标识。

    :param model_code: 模型管理中配置的模型编码
    :param provider: 模型管理中配置的供应商标识
    :return: RAGFlow 格式的嵌入模型标识，无法转换时返回原编码
    """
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
    """
    知识库归属与可见性的解析结果。

    :ivar dataset_id: 知识库标识
    :ivar owner_user_id: 归属用户的用户编号
    :ivar owner_user_name: 归属用户的显示名称
    :ivar owner_is_admin: 归属用户是否为管理员
    :ivar visibility: 可见性标识
    """

    dataset_id: str
    owner_user_id: int
    owner_user_name: str
    owner_is_admin: bool
    visibility: str  # 取值 private 或 public


def is_admin_user(current_user: CurrentUserModel) -> bool:
    """
    判断当前登录用户是否为 RuoYi 管理员。

    :param current_user: 当前登录用户信息
    :return: 具备管理员身份时返回 True
    """
    if current_user.user and current_user.user.admin:
        return True
    roles = set(current_user.roles or [])
    permissions = set(current_user.permissions or [])
    return 'admin' in roles or '*:*:*' in permissions


def _current_user_display_name(current_user: CurrentUserModel) -> str:
    """
    取当前登录用户的显示名称，优先使用昵称。

    :param current_user: 当前登录用户信息
    :return: 用户显示名称，未登录时为空字符串
    """
    if not current_user.user:
        return ''
    return (current_user.user.nick_name or current_user.user.user_name or f'用户#{current_user.user.user_id}').strip()


def normalize_visibility(value: str | None) -> str:
    """
    将可见性输入归一化为 private 或 public。

    :param value: 待归一化的可见性字符串
    :return: 归一化后的可见性标识，非法值视为 private
    """
    return 'public' if str(value or '').strip().lower() == 'public' else 'private'


def _meta_owner_user_id(meta: AiKnowledgeDatasetMeta) -> int:
    """
    读取归属元数据记录的归属用户编号。

    断言仅用于收窄旧式 Column 声明的静态类型，不改变运行时行为。

    :param meta: 知识库归属元数据记录
    :return: 归属用户的用户编号
    """
    value = meta.owner_user_id
    assert isinstance(value, int)
    return value


def visibility_to_ragflow_permission(visibility: str) -> str:
    """
    将本地可见性映射为 RAGFlow 知识库权限标识。

    :param visibility: 本地可见性标识
    :return: RAGFlow 权限标识，公开为 team，私有为 me
    """
    return 'team' if normalize_visibility(visibility) == 'public' else 'me'


def resolve_dataset_meta(
    dataset_id: str,
    db_meta: AiKnowledgeDatasetMeta | None,
    upstream_item: dict[str, Any] | None = None,
    user_display_map: dict[int, str] | None = None,
) -> DatasetAccessMeta:
    """
    解析知识库的权威归属与可见性元数据。

    :param dataset_id: 知识库标识
    :param db_meta: 本地数据库中的元数据记录
    :param upstream_item: 上游 RAGFlow 返回的知识库数据
    :param user_display_map: 用户编号到显示名称的映射
    :return: 解析后的归属与可见性元数据
    """
    if db_meta is not None:
        owner_id = _meta_owner_user_id(db_meta)
        owner_name = db_meta.owner_user_name
        assert isinstance(owner_name, str)
        owner_admin = db_meta.owner_is_admin
        assert isinstance(owner_admin, str)
        owner_visibility = db_meta.visibility
        assert isinstance(owner_visibility, str)
        display_name = (user_display_map or {}).get(owner_id) or owner_name or f'用户#{owner_id}'
        return DatasetAccessMeta(
            dataset_id=dataset_id,
            owner_user_id=owner_id,
            owner_user_name=display_name,
            owner_is_admin=owner_admin == '1' or owner_id == DEFAULT_LEGACY_OWNER_ID,
            visibility=normalize_visibility(owner_visibility),
        )

    # 上游已存在但本地尚未记录的知识库：归属默认按平台管理员处理，
    # 仅当上游权限为 team 时视为公开，否则视为私有。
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
    """
    判断用户是否可以查看知识库。

    可见性规则：

    - 管理员可见全部知识库（无论归属与可见性）。
    - 普通用户可见本人创建的知识库以及所有公开知识库。

    :param meta: 知识库归属与可见性元数据
    :param current_user_id: 当前登录用户编号
    :param is_admin: 当前用户是否为管理员
    :return: 允许查看时返回 True
    """
    if is_admin:
        return True
    if meta.owner_user_id == current_user_id:
        return True
    return meta.visibility == 'public'


def can_manage_dataset(meta: DatasetAccessMeta, current_user_id: int, is_admin: bool) -> bool:
    """
    判断用户是否可以管理知识库（编辑、删除、上传、解析）。

    :param meta: 知识库归属与可见性元数据
    :param current_user_id: 当前登录用户编号
    :param is_admin: 当前用户是否为管理员
    :return: 允许管理时返回 True
    """
    if is_admin:
        return True
    return meta.owner_user_id == current_user_id


class AiKnowledgeService:
    """
    知识库管理的业务逻辑与权限校验服务。

    :cvar client: RAGFlow 知识库服务的 HTTP 客户端
    """

    client: AiKnowledgeClient = ai_knowledge_client

    @staticmethod
    def _extract_list(
        payload: Any, nested_keys: tuple[str, ...] = ('datasets', 'docs', 'items', 'chunks')
    ) -> list[dict[str, Any]]:
        """
        从上游响应中提取字典元素列表。

        :param payload: 上游服务返回的响应数据
        :param nested_keys: 响应中可能承载列表的嵌套键名
        :return: 提取出的字典元素列表
        """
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
        """
        将上游知识库数据序列化为前端所需的结构。

        :param raw: 上游返回的知识库原始数据
        :param meta: 知识库归属与可见性元数据
        :param current_user_id: 当前登录用户编号
        :param is_admin: 当前用户是否为管理员
        :return: 序列化后的知识库数据
        """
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
            # RuoYi 归属与可见性元数据
            'visibility': meta.visibility,
            'ownerUserId': meta.owner_user_id,
            'ownerUserName': meta.owner_user_name,
            'ownerIsAdmin': meta.owner_is_admin,
            'isOwner': meta.owner_user_id == current_user_id,
            'canManage': can_manage_dataset(meta, current_user_id, is_admin),
        }

    @staticmethod
    def _serialize_document(raw: dict[str, Any]) -> dict[str, Any]:
        """
        将上游文档数据序列化为前端所需的结构。

        :param raw: 上游返回的文档原始数据
        :return: 序列化后的文档数据
        """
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
        """
        将上游分块数据序列化为前端所需的结构。

        :param raw: 上游返回的分块原始数据
        :return: 序列化后的分块数据
        """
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
        """
        分页拉取上游 RAGFlow 的全部知识库，最多遍历 10 页。

        :param name: 按名称过滤的搜索关键字
        :return: 去重后的上游知识库列表
        """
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
        """
        加载知识库元数据并校验查看或管理权限。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param dataset_id: 知识库标识
        :param require_manage: 是否要求管理权限
        :param upstream_item: 已获取的上游知识库数据，避免重复请求
        :return: 解析后的归属与可见性元数据
        :raises HTTPException: 无权查看或管理该知识库时抛出 403
        """
        is_admin = is_admin_user(current_user)
        user_id = int(current_user.user.user_id)
        db_meta = await AiKnowledgeDao.get_meta_by_dataset_id(db, dataset_id)

        # 本地缺少元数据且未传入上游数据时，向上游查询详情，
        # 使推断的可见性与上游权限保持一致，同时不泄露私有数据。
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
            [_meta_owner_user_id(db_meta) if db_meta is not None else DEFAULT_LEGACY_OWNER_ID],
        )
        meta = resolve_dataset_meta(dataset_id, db_meta, item, user_map)

        if not can_view_dataset(meta, user_id, is_admin):
            raise HTTPException(status_code=403, detail='无权访问该私有知识库')
        if require_manage and not can_manage_dataset(meta, user_id, is_admin):
            raise HTTPException(status_code=403, detail='无权管理该知识库，仅创建者或管理员可操作')
        return meta

    # ------------------------------------------------------------------
    # 健康检查
    # ------------------------------------------------------------------

    @classmethod
    async def health(cls) -> dict[str, Any]:
        """
        检查上游知识库服务的配置与连通状态。

        :return: 包含在线状态、配置状态与提示信息的字典
        """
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
    # 嵌入模型（来自 RuoYi 模型管理）
    # ------------------------------------------------------------------

    @classmethod
    async def list_embedding_models(cls, db: AsyncSession) -> list[dict[str, Any]]:
        """
        列出模型管理中启用的嵌入模型。

        :param db: 数据库会话
        :return: 可供知识库选择的嵌入模型列表
        """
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
    # 知识库增删改查与同步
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
        """
        按权限过滤并分页列出当前用户可见的知识库。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param page: 页码
        :param page_size: 每页条数
        :param name: 按名称过滤的搜索关键字
        :param scope: 列表范围，可选 all、mine、public、private
        :param visibility: 按可见性过滤，可选 private、public
        :return: 分页结果及各类统计信息
        """
        is_admin = is_admin_user(current_user)
        user_id = int(current_user.user.user_id)
        search_name = (name or '').strip() or None

        upstream_items = await cls._fetch_all_upstream_datasets(name=search_name)
        dataset_ids = [str(item.get('id')) for item in upstream_items if item.get('id')]
        meta_map = await AiKnowledgeDao.list_meta_by_dataset_ids(db, dataset_ids)
        owner_ids = [_meta_owner_user_id(m) for m in meta_map.values()] + [DEFAULT_LEGACY_OWNER_ID]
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
        """
        查询单个知识库的详情并校验查看权限。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param dataset_id: 知识库标识
        :return: 序列化后的知识库详情
        :raises HTTPException: 知识库不存在时抛出 404
        """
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
        """
        创建知识库并记录本地归属与可见性元数据。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param body: 知识库创建请求参数
        :return: 序列化后的新建知识库数据
        :raises HTTPException: 上游未返回知识库 ID 时抛出 502
        """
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
        """
        更新知识库信息并同步本地可见性元数据。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param dataset_id: 知识库标识
        :param body: 知识库更新请求参数
        :return: 序列化后的知识库详情
        """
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
        """
        批量删除知识库并清理本地元数据。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param ids: 待删除的知识库标识列表
        :return: 已删除的标识列表与数量
        :raises HTTPException: 未选择知识库时抛出 400
        """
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
        """
        触发上游元数据同步并为新发现的知识库补齐本地元数据。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :return: 同步结果及初始化元数据数量
        :raises HTTPException: 非管理员调用时抛出 403
        """
        if not is_admin_user(current_user):
            raise HTTPException(status_code=403, detail='仅管理员可执行 RAGFlow 元数据同步')

        sync_result = await cls.client.request('POST', '/api/kb/datasets/sync')

        # 为新发现的 RAGFlow 知识库补建默认的本地元数据，且不覆盖已有记录。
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
    # 文档管理与解析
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
        """
        分页列出指定知识库中的文档。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param dataset_id: 知识库标识
        :param page: 页码
        :param page_size: 每页条数
        :param keywords: 按文档名过滤的关键字
        :param status: 按解析状态过滤
        :return: 分页后的文档列表
        """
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
        """
        查询知识库中单个文档的详情。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param dataset_id: 知识库标识
        :param document_id: 文档标识
        :return: 序列化后的文档详情
        :raises HTTPException: 文档不存在时抛出 404
        """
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
        """
        上传文档到指定知识库。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param dataset_id: 知识库标识
        :param file: 待上传的文件
        :return: 序列化后的文档数据
        :raises HTTPException: 文件名缺失、文件为空或超过大小限制时抛出 400
        """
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
        """
        批量删除知识库中的文档。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param dataset_id: 知识库标识
        :param ids: 待删除的文档标识列表
        :return: 已删除的标识列表与数量
        :raises HTTPException: 未选择文档时抛出 400
        """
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
        """
        启动指定文档的解析任务。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param dataset_id: 知识库标识
        :param document_ids: 待解析的文档标识列表
        :return: 解析任务标识与上游响应
        :raises HTTPException: 未选择文档时抛出 400
        """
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
        """
        停止指定文档的解析任务。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param dataset_id: 知识库标识
        :param document_ids: 待停止解析的文档标识列表
        :return: 解析任务标识与上游响应
        :raises HTTPException: 未选择文档时抛出 400
        """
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
    # 分块与检索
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
        """
        分页列出指定文档的分块数据。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param dataset_id: 知识库标识
        :param document_id: 文档标识
        :param page: 页码
        :param page_size: 每页条数
        :return: 分页后的分块列表及所属文档信息
        """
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
        """
        在多个知识库中执行检索并返回分块结果。

        :param db: 数据库会话
        :param current_user: 当前登录用户信息
        :param body: 检索请求参数
        :return: 检索到的分块、文档聚合与总数
        :raises HTTPException: 未选择知识库时抛出 400
        """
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
