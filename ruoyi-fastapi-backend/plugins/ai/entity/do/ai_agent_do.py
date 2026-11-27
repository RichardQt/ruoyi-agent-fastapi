from sqlalchemy import CHAR, BigInteger, Column, String, Text, UniqueConstraint

from common.mixin import AuditTimeMixin
from common.types import DbUtcDateTime
from config.database import Base


class AiAgentModelBinding(AuditTimeMixin, Base):
    """
    AI智能体模型凭证同步表
    """

    __tablename__ = 'ai_agent_model_binding'
    __table_args__ = (
        UniqueConstraint('model_id', name='uk_ai_agent_model_model'),
        {'comment': 'AI智能体模型凭证同步表'},
    )

    binding_id = Column(BigInteger, primary_key=True, nullable=False, autoincrement=True, comment='绑定主键')
    model_id = Column(BigInteger, nullable=False, comment='AI模型ID')
    credential_id = Column(String(255), nullable=False, comment='AgentScope凭证ID')
    credential_type = Column(String(64), nullable=False, comment='AgentScope凭证类型')
    model_class = Column(String(64), nullable=False, server_default='', comment='AgentScope模型实现类')
    config_hash = Column(CHAR(64), nullable=False, comment='配置哈希')
    sync_status = Column(
        CHAR(1),
        nullable=False,
        server_default='0',
        comment='同步状态(0成功,1待同步,2不支持,3失败)',
    )
    sync_message = Column(String(500), nullable=True, comment='同步消息')
    synced_at = Column(DbUtcDateTime, nullable=True, comment='同步时间')


class AiAgentProfile(AuditTimeMixin, Base):
    """
    AI智能体用户代理表
    """

    __tablename__ = 'ai_agent_profile'
    __table_args__ = (
        UniqueConstraint('user_id', 'agent_key', name='uk_ai_agent_profile_user_key'),
        {'comment': 'AI智能体用户代理表'},
    )

    profile_id = Column(BigInteger, primary_key=True, nullable=False, autoincrement=True, comment='代理主键')
    user_id = Column(BigInteger, nullable=False, comment='用户ID')
    agent_key = Column(String(64), nullable=False, server_default='default', comment='代理键')
    agentscope_agent_id = Column(String(255), nullable=True, comment='AgentScope代理ID')
    name = Column(String(100), nullable=False, comment='代理名称')
    system_prompt = Column(Text, nullable=True, comment='系统提示词')
    sync_status = Column(
        CHAR(1),
        nullable=False,
        server_default='1',
        comment='同步状态(0成功,1待同步,2不支持,3失败)',
    )
    sync_message = Column(String(500), nullable=True, comment='同步消息')
    synced_at = Column(DbUtcDateTime, nullable=True, comment='同步时间')
