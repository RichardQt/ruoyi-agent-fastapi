from typing import Annotated

from fastapi import File, Path, Query, Response, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from common.aspect.db_session import DBSessionDependency
from common.aspect.interface_auth import UserInterfaceAuthDependency
from common.aspect.pre_auth import CurrentUserDependency, PreAuthDependency
from common.router import APIRouterPro
from module_admin.entity.vo.user_vo import CurrentUserModel
from plugins.ai.entity.vo.ai_knowledge_vo import (
    AiKnowledgeBatchIdsModel,
    AiKnowledgeChatRequestModel,
    AiKnowledgeDatasetCreateModel,
    AiKnowledgeDatasetUpdateModel,
    AiKnowledgeDocumentChunkMethodUpdateModel,
    AiKnowledgeParseModel,
    AiKnowledgeRetrievalModel,
)
from plugins.ai.service.ai_knowledge_chat_service import AiKnowledgeChatService
from plugins.ai.service.ai_knowledge_service import AiKnowledgeService
from utils.response_util import ResponseUtil

ai_knowledge_controller = APIRouterPro(
    prefix='/ai/knowledge',
    order_num=20,
    tags=['AI管理-知识库'],
    dependencies=[PreAuthDependency()],
)


@ai_knowledge_controller.get(
    '/health',
    summary='知识库服务健康检查',
    description='检查与配置的知识库服务的连通性',
    dependencies=[UserInterfaceAuthDependency(['ai:knowledge:list', 'ai:knowledge:graph'])],
)
async def get_knowledge_health() -> Response:
    return ResponseUtil.success(data=await AiKnowledgeService.health())


@ai_knowledge_controller.get(
    '/embedding-models',
    summary='获取模型管理中已启用的嵌入模型列表',
    description='返回模型管理中已启用的嵌入模型，供知识库配置使用',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:list')],
)
async def list_knowledge_embedding_models(
    query_db: Annotated[AsyncSession, DBSessionDependency()],
) -> Response:
    rows = await AiKnowledgeService.list_embedding_models(query_db)
    return ResponseUtil.success(rows=rows, dict_content={'total': len(rows)})


# ----------------------------------------------------------------------
# 知识库管理
# ----------------------------------------------------------------------


@ai_knowledge_controller.get(
    '/datasets',
    summary='获取当前用户可见的知识库列表',
    description='分页获取当前用户可见的知识库列表及统计信息',
    dependencies=[UserInterfaceAuthDependency(['ai:knowledge:list', 'ai:knowledge:graph'])],
)
async def list_knowledge_datasets(
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    page: int = Query(default=1, ge=1, description='页码'),
    page_size: int = Query(default=30, ge=1, le=100, alias='pageSize', description='每页条数'),
    name: str | None = Query(default=None, description='按名称搜索'),
    scope: str | None = Query(default='all', description='筛选范围(all/mine/public/private)'),
    visibility: str | None = Query(default=None, description='可见范围(private/public)'),
) -> Response:
    data = await AiKnowledgeService.list_datasets(
        query_db,
        current_user,
        page=page,
        page_size=page_size,
        name=name,
        scope=scope,
        visibility=visibility,
    )
    return ResponseUtil.success(
        rows=data['rows'],
        dict_content={
            'total': data['total'],
            'page': data['page'],
            'pageSize': data['pageSize'],
            'isAdmin': data['isAdmin'],
            'currentUserId': data['currentUserId'],
            'stats': data['stats'],
        },
    )


@ai_knowledge_controller.post(
    '/datasets',
    summary='创建知识库',
    description='按提交的配置创建新的知识库',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:list')],
)
async def create_knowledge_dataset(
    body: AiKnowledgeDatasetCreateModel,
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiKnowledgeService.create_dataset(query_db, current_user, body)
    return ResponseUtil.success(data=data)


@ai_knowledge_controller.delete(
    '/datasets',
    summary='批量删除知识库',
    description='按 ID 列表批量删除知识库',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:list')],
)
async def delete_knowledge_datasets(
    body: AiKnowledgeBatchIdsModel,
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiKnowledgeService.delete_datasets(query_db, current_user, body.ids)
    return ResponseUtil.success(data=data)


@ai_knowledge_controller.post(
    '/datasets/sync',
    summary='从RAGFlow同步知识库元数据（仅管理员）',
    description='从 RAGFlow 同步知识库元数据，仅管理员可用',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:list')],
)
async def sync_knowledge_datasets(
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiKnowledgeService.sync_datasets(query_db, current_user)
    return ResponseUtil.success(data=data)


@ai_knowledge_controller.get(
    '/datasets/{dataset_id}',
    summary='获取知识库详情',
    description='获取指定知识库的详细信息',
    dependencies=[UserInterfaceAuthDependency(['ai:knowledge:list', 'ai:knowledge:graph'])],
)
async def get_knowledge_dataset_detail(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiKnowledgeService.get_dataset(query_db, current_user, dataset_id)
    return ResponseUtil.success(data=data)


@ai_knowledge_controller.put(
    '/datasets/{dataset_id}',
    summary='更新知识库配置',
    description='更新指定知识库的配置',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:list')],
)
async def update_knowledge_dataset(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    body: AiKnowledgeDatasetUpdateModel,
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiKnowledgeService.update_dataset(query_db, current_user, dataset_id, body)
    return ResponseUtil.success(data=data)


# ----------------------------------------------------------------------
# 文档管理与解析
# ----------------------------------------------------------------------


@ai_knowledge_controller.get(
    '/datasets/{dataset_id}/documents',
    summary='获取知识库文档列表',
    description='分页获取指定知识库中的文档列表',
    dependencies=[UserInterfaceAuthDependency(['ai:knowledge:list', 'ai:knowledge:graph'])],
)
async def list_knowledge_documents(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    page: int = Query(default=1, ge=1, description='页码'),
    page_size: int = Query(default=20, ge=1, le=100, alias='pageSize', description='每页条数'),
    keywords: str | None = Query(default=None, description='关键词搜索'),
    status: str | None = Query(default=None, description='解析状态筛选'),
) -> Response:
    data = await AiKnowledgeService.list_documents(
        query_db,
        current_user,
        dataset_id,
        page=page,
        page_size=page_size,
        keywords=keywords,
        status=status,
    )
    return ResponseUtil.success(
        rows=data['rows'],
        dict_content={'total': data['total'], 'page': data['page'], 'pageSize': data['pageSize']},
    )


@ai_knowledge_controller.post(
    '/datasets/{dataset_id}/documents/upload',
    summary='上传文档到知识库',
    description='上传文档文件到指定知识库',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:list')],
)
async def upload_knowledge_document(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    file: UploadFile = File(description='待上传文档'),
) -> Response:
    data = await AiKnowledgeService.upload_document(query_db, current_user, dataset_id, file)
    return ResponseUtil.success(data=data)


@ai_knowledge_controller.delete(
    '/datasets/{dataset_id}/documents',
    summary='批量删除知识库文档',
    description='按 ID 列表批量删除指定知识库中的文档',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:list')],
)
async def delete_knowledge_documents(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    body: AiKnowledgeBatchIdsModel,
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiKnowledgeService.delete_documents(query_db, current_user, dataset_id, body.ids)
    return ResponseUtil.success(data=data)


@ai_knowledge_controller.get(
    '/datasets/{dataset_id}/documents/{document_id}',
    summary='获取文档详情',
    description='获取指定知识库中指定文档的详细信息',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:list')],
)
async def get_knowledge_document_detail(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    document_id: Annotated[str, Path(description='文档ID')],
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiKnowledgeService.get_document(query_db, current_user, dataset_id, document_id)
    return ResponseUtil.success(data=data)


@ai_knowledge_controller.put(
    '/datasets/{dataset_id}/documents/{document_id}',
    summary='修改单文档切块方法',
    description='修改指定文档的切块方法（会清空旧分块并重置状态），可选立即提交重新解析',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:list')],
)
async def update_knowledge_document_chunk_method(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    document_id: Annotated[str, Path(description='文档ID')],
    body: AiKnowledgeDocumentChunkMethodUpdateModel,
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    result = await AiKnowledgeService.update_document_chunk_method(
        query_db,
        current_user,
        dataset_id,
        document_id,
        body,
    )
    return ResponseUtil.success(msg=result['message'] or None, data=result['document'])


@ai_knowledge_controller.post(
    '/datasets/{dataset_id}/parse',
    summary='启动文档解析并抽取图谱',
    description='启动指定知识库中指定文档的解析任务，默认在解析完成后同步抽取知识图谱',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:list')],
)
async def start_knowledge_document_parse(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    body: AiKnowledgeParseModel,
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiKnowledgeService.start_parse(
        query_db,
        current_user,
        dataset_id,
        body.document_ids,
        extract_kg=body.extract_kg,
        kg_mode=body.kg_mode,
    )
    return ResponseUtil.success(data=data)


@ai_knowledge_controller.delete(
    '/datasets/{dataset_id}/parse',
    summary='停止文档解析',
    description='停止指定知识库中指定文档的解析任务',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:list')],
)
async def stop_knowledge_document_parse(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    body: AiKnowledgeParseModel,
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiKnowledgeService.stop_parse(query_db, current_user, dataset_id, body.document_ids)
    return ResponseUtil.success(data=data)


# ----------------------------------------------------------------------
# 文档分块与召回检索
# ----------------------------------------------------------------------


@ai_knowledge_controller.get(
    '/datasets/{dataset_id}/documents/{document_id}/chunks',
    summary='获取文档分块列表',
    description='分页获取指定文档的分块列表',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:list')],
)
async def list_knowledge_document_chunks(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    document_id: Annotated[str, Path(description='文档ID')],
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    page: int = Query(default=1, ge=1, description='页码'),
    page_size: int = Query(default=20, ge=1, le=100, alias='pageSize', description='每页条数'),
) -> Response:
    data = await AiKnowledgeService.list_chunks(
        query_db,
        current_user,
        dataset_id,
        document_id,
        page=page,
        page_size=page_size,
    )
    return ResponseUtil.success(
        rows=data['rows'],
        dict_content={
            'doc': data['doc'],
            'total': data['total'],
            'page': data['page'],
            'pageSize': data['pageSize'],
        },
    )


@ai_knowledge_controller.post(
    '/retrieval',
    summary='知识库召回检索测试',
    description='按提交的检索条件测试知识库召回效果',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:list')],
)
async def retrieve_knowledge_chunks(
    body: AiKnowledgeRetrievalModel,
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiKnowledgeService.retrieve(query_db, current_user, body)
    return ResponseUtil.success(data=data)


# ----------------------------------------------------------------------
# 知识图谱（抽取状态、知识库父图、文档子图、节点邻居）
# ----------------------------------------------------------------------


@ai_knowledge_controller.get(
    '/datasets/{dataset_id}/documents/{document_id}/kgraph/status',
    summary='查询文档知识图谱抽取状态',
    description='只读查询指定文档的知识图谱抽取状态（NOT_STARTED/EXTRACTING/SUCCESS/FAILED）',
    dependencies=[UserInterfaceAuthDependency(['ai:knowledge:list', 'ai:knowledge:graph'])],
)
async def get_document_kgraph_status(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    document_id: Annotated[str, Path(description='文档ID')],
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiKnowledgeService.get_document_kgraph_status(query_db, current_user, dataset_id, document_id)
    return ResponseUtil.success(data=data)


@ai_knowledge_controller.get(
    '/datasets/{dataset_id}/kgraph/graph',
    summary='获取知识库父图',
    description='按 PageRank 返回指定知识库前 topK 个实体及其内部关系边',
    dependencies=[UserInterfaceAuthDependency(['ai:knowledge:graph', 'ai:knowledge:list'])],
)
async def get_knowledge_graph(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    top_k: int = Query(default=200, ge=1, le=2000, alias='topK', description='按 PageRank 返回前 N 个实体（1-2000）'),
) -> Response:
    data = await AiKnowledgeService.get_kgraph_graph(query_db, current_user, dataset_id, top_k=top_k)
    return ResponseUtil.success(data=data)


@ai_knowledge_controller.get(
    '/datasets/{dataset_id}/kgraph/documents/{document_id}/subgraph',
    summary='获取文档知识图谱子图',
    description='按 PageRank 返回指定文档产出的前 topK 个实体及其关系边',
    dependencies=[UserInterfaceAuthDependency(['ai:knowledge:list', 'ai:knowledge:graph'])],
)
async def get_document_knowledge_subgraph(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    document_id: Annotated[str, Path(description='文档ID')],
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    top_k: int = Query(default=200, ge=1, le=2000, alias='topK', description='按 PageRank 返回前 N 个实体（1-2000）'),
) -> Response:
    data = await AiKnowledgeService.get_document_kgraph_subgraph(
        query_db,
        current_user,
        dataset_id,
        document_id,
        top_k=top_k,
    )
    return ResponseUtil.success(data=data)


@ai_knowledge_controller.get(
    '/datasets/{dataset_id}/kgraph/neighbors',
    summary='查询节点 N 跳邻居子图',
    description='以指定节点名（VID）为起点按跳数（1-10）执行 BFS 查询邻居实体与关系',
    dependencies=[UserInterfaceAuthDependency(['ai:knowledge:graph', 'ai:knowledge:list'])],
)
async def get_knowledge_graph_neighbors(
    dataset_id: Annotated[str, Path(description='知识库ID')],
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    vid: str = Query(min_length=1, description='节点名（VID）'),
    entity_type: str | None = Query(default=None, alias='entityType', description='起始节点类型过滤'),
    hops: int = Query(default=1, ge=1, le=10, description='跳数（1-10），对应上游 neighbors 接口的 top_k 参数'),
) -> Response:
    data = await AiKnowledgeService.get_kgraph_neighbors(
        query_db,
        current_user,
        dataset_id,
        vid=vid,
        entity_type=entity_type,
        hops=hops,
    )
    return ResponseUtil.success(data=data)


# ----------------------------------------------------------------------
# 知识库对话（多知识库 RAG 流式问答与引用）
# ----------------------------------------------------------------------


@ai_knowledge_controller.get(
    '/chat/options',
    summary='获取知识库对话可用知识库（按权限过滤）与对话模型列表',
    description='返回按权限过滤的可用知识库与对话模型列表',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:chat')],
)
async def get_knowledge_chat_options(
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiKnowledgeChatService.get_chat_options(query_db, current_user)
    return ResponseUtil.success(data=data)


@ai_knowledge_controller.post(
    '/chat/stream',
    summary='多知识库流式检索问答（SSE）',
    description='以 SSE 流式返回多知识库检索增强问答结果及引用',
    dependencies=[UserInterfaceAuthDependency('ai:knowledge:chat')],
)
async def stream_knowledge_chat(
    body: AiKnowledgeChatRequestModel,
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> StreamingResponse:
    prepared = await AiKnowledgeChatService.prepare_chat_stream(query_db, current_user, body)
    return StreamingResponse(
        AiKnowledgeChatService.stream_chat(prepared),
        media_type='text/event-stream',
        headers={
            'Cache-Control': 'no-cache, no-transform',
            'Connection': 'keep-alive',
            'X-Accel-Buffering': 'no',
        },
    )
