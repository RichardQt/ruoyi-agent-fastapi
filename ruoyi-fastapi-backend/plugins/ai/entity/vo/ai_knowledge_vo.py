from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

VisibilityType = Literal['private', 'public']
KgModeType = Literal['discovery', 'flexible', 'strict']
CHUNK_METHODS: tuple[str, ...] = (
    'naive',
    'manual',
    'qa',
    'table',
    'paper',
    'book',
    'laws',
    'presentation',
    'picture',
    'one',
    'knowledge_graph',
    'email',
    'tag',
)


class AiKnowledgeDatasetCreateModel(BaseModel):
    """创建知识库请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    name: str = Field(min_length=1, max_length=128, description='知识库名称')
    description: str | None = Field(default=None, max_length=2000, description='知识库描述')
    visibility: VisibilityType = Field(default='private', description='可见范围(private私有,public公开)')
    embedding_model: str | None = Field(default=None, max_length=255, description='嵌入模型')
    chunk_method: str | None = Field(default='naive', max_length=64, description='分块方法')
    parser_config: dict[str, Any] | None = Field(default=None, description='解析器配置')

    @field_validator('name')
    @classmethod
    def _strip_name(cls, value: str) -> str:
        """
        去除知识库名称首尾空白并校验非空。

        :param value: 原始名称
        :return: 去除首尾空白后的名称
        :raises ValueError: 名称去除空白后为空时抛出
        """
        stripped = value.strip()
        if not stripped:
            raise ValueError('知识库名称不能为空')
        return stripped


class AiKnowledgeDatasetUpdateModel(BaseModel):
    """更新知识库配置请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    name: str | None = Field(default=None, min_length=1, max_length=128, description='知识库名称')
    description: str | None = Field(default=None, max_length=2000, description='知识库描述')
    visibility: VisibilityType | None = Field(default=None, description='可见范围(private私有,public公开)')
    embedding_model: str | None = Field(default=None, max_length=255, description='嵌入模型')
    chunk_method: str | None = Field(default=None, max_length=64, description='分块方法')
    parser_config: dict[str, Any] | None = Field(default=None, description='解析器配置')

    @field_validator('name')
    @classmethod
    def _strip_optional_name(cls, value: str | None) -> str | None:
        """
        去除可选知识库名称首尾空白并校验非空。

        :param value: 原始名称，可为空值
        :return: 去除首尾空白后的名称，未传入时为空值
        :raises ValueError: 名称去除空白后为空时抛出
        """
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError('知识库名称不能为空')
        return stripped


class AiKnowledgeBatchIdsModel(BaseModel):
    """批量删除知识库或文档请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    ids: list[str] = Field(min_length=1, description='ID列表')


class AiKnowledgeParseModel(BaseModel):
    """启动或停止文档解析请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    document_ids: list[str] = Field(min_length=1, description='文档ID列表')
    extract_kg: bool = Field(default=True, description='解析完成后是否同步抽取知识图谱')
    kg_mode: KgModeType = Field(default='discovery', description='知识图谱抽取模式(discovery/flexible/strict)')


class AiKnowledgeDocumentChunkMethodUpdateModel(BaseModel):
    """修改单文档切块方法请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    chunk_method: str = Field(min_length=1, max_length=64, description='切块方法')
    auto_parse: bool = Field(default=False, description='修改完成后是否立即提交重新解析')

    @field_validator('chunk_method')
    @classmethod
    def _strip_chunk_method(cls, value: str) -> str:
        """
        去除切块方法首尾空白并校验非空。

        :param value: 原始切块方法
        :return: 去除首尾空白后的切块方法
        :raises ValueError: 切块方法去除空白后为空时抛出
        """
        stripped = value.strip()
        if not stripped:
            raise ValueError('切块方法不能为空')
        return stripped


class AiKnowledgeRetrievalModel(BaseModel):
    """知识库召回检索测试请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    question: str = Field(min_length=1, max_length=4000, description='查询问题')
    dataset_ids: list[str] = Field(min_length=1, description='知识库ID列表')
    document_ids: list[str] | None = Field(default=None, description='限定文档ID列表')
    top_k: int = Field(default=10, ge=1, le=50, description='返回分块数')
    similarity_threshold: float = Field(default=0.2, ge=0.0, le=1.0, description='相似度阈值')
    vector_similarity_weight: float = Field(default=0.3, ge=0.0, le=1.0, description='向量相似度权重')
    use_kg: bool = Field(default=False, description='是否启用知识图谱增强')

    @field_validator('question')
    @classmethod
    def _strip_question(cls, value: str) -> str:
        """
        去除检索问题首尾空白并校验非空。

        :param value: 原始检索问题
        :return: 去除首尾空白后的检索问题
        :raises ValueError: 检索问题去除空白后为空时抛出
        """
        stripped = value.strip()
        if not stripped:
            raise ValueError('检索问题不能为空')
        return stripped


class AiKnowledgeChatHistoryItem(BaseModel):
    """知识库对话历史消息项。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    role: Literal['user', 'assistant'] = Field(description='消息角色')
    content: str = Field(min_length=1, max_length=12000, description='消息内容')


class AiKnowledgeChatRequestModel(BaseModel):
    """知识库流式问答请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    question: str = Field(min_length=1, max_length=8000, description='当前用户问题')
    dataset_ids: list[str] = Field(min_length=1, description='多选的知识库ID列表')
    model_id: int = Field(description='模型管理中启用的对话模型ID')
    history: list[AiKnowledgeChatHistoryItem] = Field(default_factory=list, description='最近对话历史')
    document_ids: list[str] | None = Field(default=None, description='可选限定文档ID列表')
    top_k: int = Field(default=8, ge=1, le=30, description='检索返回分块数量')
    similarity_threshold: float = Field(default=0.2, ge=0.0, le=1.0, description='相似度阈值')
    vector_similarity_weight: float = Field(default=0.3, ge=0.0, le=1.0, description='向量相似度权重')
    use_kg: bool = Field(default=False, description='是否启用知识图谱增强')

    @field_validator('question')
    @classmethod
    def _strip_chat_question(cls, value: str) -> str:
        """
        去除提问内容首尾空白并校验非空。

        :param value: 原始提问内容
        :return: 去除首尾空白后的提问内容
        :raises ValueError: 提问内容去除空白后为空时抛出
        """
        stripped = value.strip()
        if not stripped:
            raise ValueError('提问内容不能为空')
        return stripped
