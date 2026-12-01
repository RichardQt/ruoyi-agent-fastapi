from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from module_admin.entity.do.user_do import SysUser
from plugins.ai.entity.do.ai_knowledge_do import AiKnowledgeDatasetMeta
from plugins.ai.entity.do.ai_model_do import AiModels


class AiKnowledgeDao:
    """AI 知识库权限与归属元数据数据库操作层。"""

    @classmethod
    async def get_meta_by_dataset_id(cls, db: AsyncSession, dataset_id: str) -> AiKnowledgeDatasetMeta | None:
        return (
            (await db.execute(select(AiKnowledgeDatasetMeta).where(AiKnowledgeDatasetMeta.dataset_id == dataset_id)))
            .scalars()
            .first()
        )

    @classmethod
    async def list_meta_by_dataset_ids(
        cls,
        db: AsyncSession,
        dataset_ids: list[str],
    ) -> dict[str, AiKnowledgeDatasetMeta]:
        if not dataset_ids:
            return {}
        rows = (
            (await db.execute(select(AiKnowledgeDatasetMeta).where(AiKnowledgeDatasetMeta.dataset_id.in_(dataset_ids))))
            .scalars()
            .all()
        )
        return {row.dataset_id: row for row in rows}

    @classmethod
    async def upsert_meta(
        cls,
        db: AsyncSession,
        dataset_id: str,
        *,
        owner_user_id: int,
        owner_user_name: str,
        owner_is_admin: str,
        visibility: str,
        preserve_owner: bool = False,
    ) -> AiKnowledgeDatasetMeta:
        meta = await cls.get_meta_by_dataset_id(db, dataset_id)
        if meta is None:
            meta = AiKnowledgeDatasetMeta(
                dataset_id=dataset_id,
                owner_user_id=owner_user_id,
                owner_user_name=owner_user_name[:64],
                owner_is_admin=owner_is_admin,
                visibility=visibility,
            )
            db.add(meta)
        else:
            if not preserve_owner:
                meta.owner_user_id = owner_user_id
                meta.owner_user_name = owner_user_name[:64]
                meta.owner_is_admin = owner_is_admin
            meta.visibility = visibility
        await db.flush()
        return meta

    @classmethod
    async def delete_meta_by_dataset_ids(cls, db: AsyncSession, dataset_ids: list[str]) -> None:
        if not dataset_ids:
            return
        await db.execute(delete(AiKnowledgeDatasetMeta).where(AiKnowledgeDatasetMeta.dataset_id.in_(dataset_ids)))

    @classmethod
    async def get_user_display_map(cls, db: AsyncSession, user_ids: list[int]) -> dict[int, str]:
        unique_ids = sorted({uid for uid in user_ids if uid is not None})
        if not unique_ids:
            return {}
        rows = (
            await db.execute(
                select(SysUser.user_id, SysUser.nick_name, SysUser.user_name).where(SysUser.user_id.in_(unique_ids)),
            )
        ).all()
        return {
            row.user_id: (row.nick_name or row.user_name or f'用户#{row.user_id}')
            for row in rows
        }

    @classmethod
    async def list_enabled_embedding_models(cls, db: AsyncSession) -> list[AiModels]:
        """查询模型管理中已启用的嵌入模型列表（按排序号与主键升序）。"""
        rows = (
            (
                await db.execute(
                    select(AiModels)
                    .where(
                        AiModels.status == '0',
                        func.lower(AiModels.model_type) == 'embedding',
                    )
                    .order_by(AiModels.model_sort.asc(), AiModels.model_id.asc()),
                )
            )
            .scalars()
            .all()
        )
        return list(rows)

    @classmethod
    async def list_enabled_chat_models(cls, db: AsyncSession) -> list[AiModels]:
        """查询模型管理中已启用的对话模型列表（排除 embedding/rerank/tts/asr）。"""
        rows = (
            (
                await db.execute(
                    select(AiModels)
                    .where(
                        AiModels.status == '0',
                        or_(
                            AiModels.model_type.is_(None),
                            AiModels.model_type == '',
                            func.lower(AiModels.model_type) == 'chat',
                        ),
                    )
                    .order_by(AiModels.model_sort.asc(), AiModels.model_id.asc()),
                )
            )
            .scalars()
            .all()
        )
        return list(rows)
