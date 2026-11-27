from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from plugins.ai.entity.do.ai_agent_do import AiAgentModelBinding, AiAgentProfile


class AiAgentDao:
    """
    AI智能体数据库操作层
    """

    @classmethod
    async def get_binding_by_model_id(cls, db: AsyncSession, model_id: int) -> AiAgentModelBinding | None:
        """按模型ID获取凭证绑定。"""
        return (
            (await db.execute(select(AiAgentModelBinding).where(AiAgentModelBinding.model_id == model_id)))
            .scalars()
            .first()
        )

    @classmethod
    async def list_bindings(cls, db: AsyncSession) -> list[AiAgentModelBinding]:
        """获取全部凭证绑定。"""
        return list((await db.execute(select(AiAgentModelBinding))).scalars().all())

    @classmethod
    async def upsert_binding(cls, db: AsyncSession, values: dict) -> AiAgentModelBinding:
        """按模型ID写入或更新凭证绑定。"""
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
        """删除模型的凭证绑定。"""
        await db.execute(delete(AiAgentModelBinding).where(AiAgentModelBinding.model_id == model_id))

    @classmethod
    async def get_profile(cls, db: AsyncSession, user_id: int, agent_key: str = 'default') -> AiAgentProfile | None:
        """获取用户的默认智能体代理。"""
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
        values: dict,
        agent_key: str = 'default',
    ) -> AiAgentProfile:
        """写入或更新用户的默认智能体代理。"""
        profile = await cls.get_profile(db, user_id, agent_key)
        if profile is None:
            profile = AiAgentProfile(user_id=user_id, agent_key=agent_key, **values)
            db.add(profile)
        else:
            for key, value in values.items():
                setattr(profile, key, value)
        await db.flush()
        return profile
