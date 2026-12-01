from typing import Any, cast

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from module_admin.entity.do.user_do import SysUser
from plugins.ai.entity.do.ai_knowledge_do import AiKnowledgeDatasetMeta
from plugins.ai.entity.do.ai_model_do import AiModels


class AiKnowledgeDao:
    """AI 知识库权限与归属元数据数据库操作层。"""

    @classmethod
    async def get_meta_by_dataset_id(cls, db: AsyncSession, dataset_id: str) -> AiKnowledgeDatasetMeta | None:
        """
        按知识库ID获取归属元数据。

        :param db: 数据库会话对象
        :param dataset_id: 知识库ID
        :return: 归属元数据记录，不存在时为空值
        """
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
        """
        按知识库ID列表批量获取归属元数据。

        :param db: 数据库会话对象
        :param dataset_ids: 知识库ID列表
        :return: 以知识库ID为键的归属元数据字典
        """
        if not dataset_ids:
            return {}
        rows = (
            (await db.execute(select(AiKnowledgeDatasetMeta).where(AiKnowledgeDatasetMeta.dataset_id.in_(dataset_ids))))
            .scalars()
            .all()
        )
        return {str(row.dataset_id): row for row in rows}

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
        """
        写入或更新知识库的归属与可见范围元数据。

        :param db: 数据库会话对象
        :param dataset_id: 知识库ID
        :param owner_user_id: 归属用户主键
        :param owner_user_name: 归属用户名，超长时截断到 64 字符
        :param owner_is_admin: 归属用户是否为管理员
        :param visibility: 可见范围
        :param preserve_owner: 更新时是否保留原归属信息
        :return: 写入或更新后的归属元数据记录
        """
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
            # 实体类沿用旧版 Column 声明，实例属性静态类型为 Column[...]，无法直接收窄，故经 Any 赋值
            target = cast('Any', meta)
            if not preserve_owner:
                target.owner_user_id = owner_user_id
                target.owner_user_name = owner_user_name[:64]
                target.owner_is_admin = owner_is_admin
            target.visibility = visibility
        await db.flush()
        return meta

    @classmethod
    async def delete_meta_by_dataset_ids(cls, db: AsyncSession, dataset_ids: list[str]) -> None:
        """
        按知识库ID列表批量删除归属元数据。

        :param db: 数据库会话对象
        :param dataset_ids: 知识库ID列表
        """
        if not dataset_ids:
            return
        await db.execute(delete(AiKnowledgeDatasetMeta).where(AiKnowledgeDatasetMeta.dataset_id.in_(dataset_ids)))

    @classmethod
    async def get_user_display_map(cls, db: AsyncSession, user_ids: list[int]) -> dict[int, str]:
        """
        按用户主键列表查询用于展示的昵称或用户名。

        :param db: 数据库会话对象
        :param user_ids: 用户主键列表，空值会被过滤
        :return: 以用户主键为键的展示名称字典，缺失时回退为编号占位文本
        """
        unique_ids = sorted({uid for uid in user_ids if uid is not None})
        if not unique_ids:
            return {}
        rows = (
            await db.execute(
                select(SysUser.user_id, SysUser.nick_name, SysUser.user_name).where(SysUser.user_id.in_(unique_ids)),
            )
        ).all()
        return {row.user_id: (row.nick_name or row.user_name or f'用户#{row.user_id}') for row in rows}

    @classmethod
    async def list_enabled_embedding_models(cls, db: AsyncSession) -> list[AiModels]:
        """
        查询模型管理中已启用的嵌入模型列表（按排序号与主键升序）。

        :param db: 数据库会话对象
        :return: 已启用的嵌入模型列表
        """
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
        """
        查询模型管理中已启用的对话模型列表（排除 embedding/rerank/tts/asr）。

        :param db: 数据库会话对象
        :return: 已启用的对话模型列表
        """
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
