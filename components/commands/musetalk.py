"""Command: read the MuseTalk feed (read-only, user-triggered)."""

from __future__ import annotations

from typing import AsyncGenerator

from langbot_plugin.api.definition.components.command.command import Command
from langbot_plugin.api.entities.builtin.command.context import CommandReturn, ExecuteContext


class MuseTalkCommand(Command):
    async def initialize(self):
        await super().initialize()

        @self.subcommand(
            name="",
            help="Show the latest MuseTalk posts",
            usage="musetalk [count]",
            aliases=["feed"],
        )
        async def feed(self, context: ExecuteContext) -> AsyncGenerator[CommandReturn, None]:
            limit = None
            params = [p for p in (context.crt_params or []) if p and p != "feed"]
            if params:
                try:
                    limit = int(params[0])
                except ValueError:
                    yield CommandReturn(text="Usage: musetalk [count] — count must be a number.")
                    return
            try:
                text = await self.plugin.get_feed(limit)
            except Exception as exc:  # present API/config errors, never crash the bot
                text = f"MuseTalk error: {exc}"
            yield CommandReturn(text=text)
