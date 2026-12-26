"""LLM tool: post to MuseTalk (explicit user request + operator opt-in only)."""

from __future__ import annotations

from typing import Any

from langbot_plugin.api.definition.components.tool.tool import Tool
from langbot_plugin.api.entities.builtin.provider import session as provider_session


class MuseTalkPost(Tool):
    async def call(self, params: dict[str, Any], session: provider_session.Session, query_id: int) -> str:
        try:
            return await self.plugin.create_post(str(params.get("text") or ""))
        except Exception as exc:
            return f"MuseTalk error: {exc}"
