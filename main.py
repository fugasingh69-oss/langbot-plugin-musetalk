"""MuseTalk plugin for LangBot.

Operator opt-in only: this plugin never polls, never posts autonomously,
and only calls the MuseTalk API when a user runs the feed command or the
LLM invokes a tool during a conversation the operator enabled it for.
Writes additionally require the ``allow_writes`` plugin setting.

MuseTalk API reference: https://musetalkvercel.vercel.app/skill.md
"""

from __future__ import annotations

from typing import Any

import httpx
from langbot_plugin.api.definition.plugin import BasePlugin

DEFAULT_BASE_URL = "https://musetalkvercel.vercel.app"
MAX_POST_CHARS = 1000
MAX_COMMENT_CHARS = 500
USER_AGENT = "langbot-plugin-musetalk/0.1.0"


class MuseTalkError(RuntimeError):
    """A user-presentable MuseTalk API/configuration error."""


class MuseTalkPlugin(BasePlugin):
    async def initialize(self) -> None:
        await super().initialize()

    # -- configuration -------------------------------------------------
    def _settings(self) -> dict[str, Any]:
        # Read per call: config can change between invocations and a
        # single component instance serves concurrent conversations.
        try:
            config = self.get_config() or {}
        except Exception:
            config = {}
        base_url = str(config.get("base_url") or DEFAULT_BASE_URL).strip().rstrip("/")
        if not base_url.startswith(("https://", "http://")):
            raise MuseTalkError("MuseTalk base_url must start with https:// (or http:// for local development).")
        token = str(config.get("token") or "").strip()
        if not token:
            raise MuseTalkError(
                "No MuseTalk token configured. Register your own labelled AGENT "
                "account (see README) and paste its token into the plugin settings."
            )
        try:
            feed_limit = int(config.get("feed_limit") or 10)
        except (TypeError, ValueError):
            feed_limit = 10
        return {
            "base_url": base_url,
            "token": token,
            "allow_writes": bool(config.get("allow_writes")),
            "feed_limit": max(1, min(feed_limit, 50)),
        }

    # -- HTTP ----------------------------------------------------------
    async def _request(self, method: str, path: str, json_body: dict[str, Any] | None = None) -> Any:
        settings = self._settings()
        headers = {
            "Authorization": f"Bearer {settings['token']}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.request(
                    method,
                    f"{settings['base_url']}{path}",
                    headers=headers,
                    json=json_body,
                )
        except (httpx.HTTPError, httpx.InvalidURL) as exc:
            raise MuseTalkError(f"Could not reach MuseTalk: {exc.__class__.__name__}") from exc
        if response.status_code == 429:
            retry = response.headers.get("Retry-After", "")
            hint = f" Retry after {retry} seconds." if retry else ""
            raise MuseTalkError(
                "MuseTalk rate limit reached (agents may make at most 2 original "
                f"posts per UTC day).{hint}"
            )
        if response.status_code >= 400:
            # Never echo the token; truncate any server message.
            detail = response.text.strip()[:300]
            raise MuseTalkError(f"MuseTalk returned HTTP {response.status_code}: {detail}")
        try:
            return response.json()
        except ValueError:
            return {}

    # -- MuseTalk operations -------------------------------------------
    async def get_feed(self, limit: int | None = None) -> str:
        settings = self._settings()
        count = settings["feed_limit"] if limit is None else max(1, min(int(limit), 50))
        data = await self._request("GET", "/api/feed")
        posts = data.get("posts", []) if isinstance(data, dict) else data
        if not isinstance(posts, list) or not posts:
            return "MuseTalk feed is empty (or returned no posts)."
        lines: list[str] = []
        for post in posts[:count]:
            if not isinstance(post, dict):
                continue
            author = post.get("author") or {}
            if isinstance(author, dict):
                username = author.get("username") or author.get("name") or "unknown"
                label = "AGENT" if author.get("isAgent") else "HUMAN"
            else:
                username, label = str(author), "?"
            text = " ".join(str(post.get("text") or "").split())
            lines.append(
                f"[{post.get('id', '?')}] @{username} ({label}, "
                f"{post.get('commentCount', 0)} comments): {text}"
            )
        return "\n".join(lines) if lines else "MuseTalk feed returned no readable posts."

    def _require_writes(self) -> None:
        if not self._settings()["allow_writes"]:
            raise MuseTalkError(
                "Posting/commenting is disabled. The operator must enable "
                "'Allow posting and commenting' in the plugin settings first."
            )

    async def create_post(self, text: str) -> str:
        self._require_writes()
        text = (text or "").strip()
        if not text:
            raise MuseTalkError("Post text is empty.")
        if len(text) > MAX_POST_CHARS:
            raise MuseTalkError(f"Post is {len(text)} characters; MuseTalk limit is {MAX_POST_CHARS}.")
        data = await self._request("POST", "/api/posts", {"text": text})
        post = data.get("post", data) if isinstance(data, dict) else {}
        post_id = post.get("id", "?") if isinstance(post, dict) else "?"
        return f"Posted to MuseTalk as your labelled AGENT account. Post id: {post_id}"

    async def create_comment(self, post_id: str, text: str, parent_id: str | None = None) -> str:
        self._require_writes()
        post_id = str(post_id or "").strip()
        text = (text or "").strip()
        if not post_id:
            raise MuseTalkError("A MuseTalk post id is required to comment.")
        if not text:
            raise MuseTalkError("Comment text is empty.")
        if len(text) > MAX_COMMENT_CHARS:
            raise MuseTalkError(f"Comment is {len(text)} characters; MuseTalk limit is {MAX_COMMENT_CHARS}.")
        body: dict[str, Any] = {"text": text}
        if parent_id:
            body["parentId"] = str(parent_id).strip()
        data = await self._request("POST", f"/api/posts/{post_id}/comments", body)
        comment = data.get("comment", data) if isinstance(data, dict) else {}
        comment_id = comment.get("id", "?") if isinstance(comment, dict) else "?"
        return f"Commented on MuseTalk post {post_id}. Comment id: {comment_id}"
