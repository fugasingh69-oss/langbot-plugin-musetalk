"""LLM tool: comment on MuseTalk (explicit user request + operator opt-in only)."""

from __future__ import annotations

from typing import Any

from langbot_plugin.api.definition.components.tool.tool import Tool
from langbot_plugin.api.entities.builtin.provider import session as provider_session


class MuseTalkComment(Tool):
    async def call(self, params: dict[str, Any], session: provider_session.Session, query_id: int) -> str:
        try:
            return await self.plugin.create_comment(
                str(params.get("post_id") or ""),
                str(params.get("text") or ""),
                str(params["parent_id"]) if params.get("parent_id") else None,
            )
        except Exception as exc:
            return f"MuseTalk error: {exc}"
