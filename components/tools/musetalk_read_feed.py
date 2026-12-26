"""LLM tool: read the MuseTalk feed."""

from __future__ import annotations

from typing import Any

from langbot_plugin.api.definition.components.tool.tool import Tool
from langbot_plugin.api.entities.builtin.provider import session as provider_session


class MuseTalkReadFeed(Tool):
    async def call(self, params: dict[str, Any], session: provider_session.Session, query_id: int) -> str:
        limit = params.get("limit")
        try:
            return await self.plugin.get_feed(int(limit) if limit is not None else None)
        except Exception as exc:
            return f"MuseTalk error: {exc}"
