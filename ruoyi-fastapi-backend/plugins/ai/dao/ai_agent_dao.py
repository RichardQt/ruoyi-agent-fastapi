from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from plugins.ai.entity.do.ai_agent_do import AiAgentModelBinding, AiAgentProfile


class AiAgentDao:
    """AI智能体数据库操作层。"""

    @classmethod
    async def get_binding_by_model_id(cls, db: AsyncSession, model_id: int) -> AiAgentModelBinding | None:
        """
        按模型ID获取凭证绑定。

        :param db: 数据库会话对象
        :param model_id: AI模型主键
        :return: 凭证绑定记录，不存在时为空值
        """
        return (
            (await db.execute(select(AiAgentModelBinding).where(AiAgentModelBinding.model_id == model_id)))
            .scalars()
            .first()
        )

    @classmethod
    async def list_bindings(cls, db: AsyncSession) -> list[AiAgentModelBinding]:
        """
        获取全部凭证绑定。

        :param db: 数据库会话对象
        :return: 全部凭证绑定记录列表
        """
        return list((await db.execute(select(AiAgentModelBinding))).scalars().all())

    @classmethod
    async def upsert_binding(cls, db: AsyncSession, values: dict[str, Any]) -> AiAgentModelBinding:
        """
        按模型ID写入或更新凭证绑定。

        :param db: 数据库会话对象
        :param values: 待写入的凭证绑定字段字典，须包含 model_id
        :return: 写入或更新后的凭证绑定记录
        """
        binding = await cls.get_binding_by_model_id(db, values['model_id'])
        if binding is None:
            binding = AiAgentModelBinding(**values)
            db.add(binding)
        else:
            for key, value in values.items():
                setattr(binding, key, value)
        await db.flush()
        return binding

    @classmethod
    async def delete_binding(cls, db: AsyncSession, model_id: int) -> None:
        """
        删除模型的凭证绑定。

        :param db: 数据库会话对象
        :param model_id: AI模型主键
        """
        await db.execute(delete(AiAgentModelBinding).where(AiAgentModelBinding.model_id == model_id))

    @classmethod
    async def get_profile(cls, db: AsyncSession, user_id: int, agent_key: str = 'default') -> AiAgentProfile | None:
        """
        获取用户的默认智能体代理。

        :param db: 数据库会话对象
        :param user_id: 用户主键
        :param agent_key: 智能体标识，默认为 default
        :return: 智能体代理记录，不存在时为空值
        """
        return (
            (
                await db.execute(
                    select(AiAgentProfile).where(
                        AiAgentProfile.user_id == user_id,
                        AiAgentProfile.agent_key == agent_key,
                    ),
                )
            )
            .scalars()
            .first()
        )

    @classmethod
    async def upsert_profile(
        cls,
        db: AsyncSession,
        user_id: int,
        values: dict[str, Any],
        agent_key: str = 'default',
    ) -> AiAgentProfile:
        """
        写入或更新用户的默认智能体代理。

        :param db: 数据库会话对象
        :param user_id: 用户主键
        :param values: 待写入的智能体代理字段字典
        :param agent_key: 智能体标识，默认为 default
        :return: 写入或更新后的智能体代理记录
        """
        profile = await cls.get_profile(db, user_id, agent_key)
        if profile is None:
            profile = AiAgentProfile(user_id=user_id, agent_key=agent_key, **values)
            db.add(profile)
        else:
            for key, value in values.items():
                setattr(profile, key, value)
        await db.flush()
        return profile
