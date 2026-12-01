from sqlalchemy import CHAR, BigInteger, Column, Index, Integer, String, UniqueConstraint

from common.mixin import AuditTimeMixin
from config.database import Base


class AiKnowledgeDatasetMeta(AuditTimeMixin, Base):
    """AI 知识库可见性与归属元数据表。"""

    __tablename__ = 'ai_knowledge_dataset_meta'
    __table_args__ = (
        UniqueConstraint('dataset_id', name='uk_ai_kb_dataset_meta_dataset'),
        Index('idx_ai_kb_dataset_meta_owner', 'owner_user_id'),
        Index('idx_ai_kb_dataset_meta_visibility', 'visibility'),
        {'comment': 'AI知识库可见性与归属元数据表'},
    )

    meta_id = Column(
        BigInteger().with_variant(Integer, 'sqlite'),
        primary_key=True,
        nullable=False,
        autoincrement=True,
        comment='元数据主键',
    )
    dataset_id = Column(String(64), nullable=False, comment='知识库ID（上游RAGFlow ID）')
    owner_user_id = Column(BigInteger, nullable=False, comment='创建者用户ID')
    owner_user_name = Column(String(64), nullable=False, server_default='', comment='创建者显示名称')
    owner_is_admin = Column(
        CHAR(1),
        nullable=False,
        server_default='0',
        comment='创建者是否管理员(0普通用户,1管理员)',
    )
    visibility = Column(
        String(16),
        nullable=False,
        server_default='private',
        comment='可见范围(private私有,public公开)',
    )
