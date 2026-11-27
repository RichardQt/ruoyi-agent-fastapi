# -*- coding: utf-8 -*-
"""Cross-owner resource sharing for platform-owned credentials and KBs."""
from agentscope.app.access import ResourceAccessPolicyBase, ResourceKind, ResourcePermission, ResourceRef
from agentscope.app.storage import StorageBase


class PlatformSharedResourcePolicy(ResourceAccessPolicyBase):
    """Share platform-owned credentials and knowledge bases read-only."""

    def __init__(self, platform_owner_id: str) -> None:
        self._owner = platform_owner_id

    async def list_accessible(
        self,
        viewer_id: str,
        kind: ResourceKind,
        storage: StorageBase,
    ) -> list[ResourceRef]:
        """Return platform resources visible to ``viewer_id``."""
        if viewer_id == self._owner:
            return []
        if kind is ResourceKind.CREDENTIAL:
            records = await storage.list_credentials(self._owner)
        elif kind is ResourceKind.KNOWLEDGE_BASE:
            records = await storage.list_knowledge_bases(self._owner)
        else:
            return []
        return [
            ResourceRef(
                kind=kind,
                owner_id=self._owner,
                resource_id=record.id,
                permission=ResourcePermission.READ,
            )
            for record in records
        ]
