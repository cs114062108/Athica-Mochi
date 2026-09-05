from __future__ import annotations

import os
from typing import Callable, Coroutine, TYPE_CHECKING, Any
import asyncio
from collections import defaultdict

from src.mymodule import ExtensionEngine

from src.data.api import *
from src.utils import Logger
from src.core.services import spread_manager

if TYPE_CHECKING:
    from src.core.bot_engine import BotEngine

ToolType = Callable[[Any], str] | Coroutine[Any, Any, str]

class Toolbox(ExtensionEngine):
    # -- Tools --
    initial_extensions: list[str]
    tools: list[ToolType]
    tools_dict: dict[str, ToolType]
    
    # Bot
    bot: BotEngine
    
    def __init__(self, tools: list[ToolType] = []):
        super().__init__()
        
        # -- Tools --
        self.initial_extensions = []
        for filename in os.listdir("./src/tools"):
            if filename.endswith(".py"):
                self.initial_extensions.append("src.tools." + filename[:-3])
        Logger.info(f"Toolbox initial_extensions = {self.initial_extensions}")
        
        self.tools = tools
        
        Logger.info(f"Loading {len(self.initial_extensions)} tool files")
        count = 0
        for extension in self.initial_extensions:
            try:
                Logger.info(f"Loading tool extention: {extension}")
                self.load_extension(extension)
                count += 1
            except Exception as e:
                Logger.warning(f"Error loading '{extension}' tool: {e}")
        Logger.info(f"Loaded {count}/{len(self.initial_extensions)} tool files")
        
        self.tools_dict = {}
        for tool in self.tools:
            self.tools_dict[tool.__name__] = tool
        Logger.info(f"Found {len(self.tools)} tools: {self.tools_dict.keys()}")
    
    def pass_bot(self, bot: BotEngine):
        """Pass the bot to Gemini Toolbox"""
        self.bot = bot
        if self.bot is not None:
            Logger.info(f"Bot {self.bot.__class__.__name__} passed to Gemini Toolbox")
        else:
            Logger.warning("Error passing bot to Gemini Toolbox")
        
    async def report_to_owner(self, issue_text: str):
        if self.bot:
            await self.bot.send_to_owner(issue_text)

    async def process_func_tool(self, name: str, args: dict[str, object]) -> str:
        func = self.tools_dict.get(name)
        if func:
            if isinstance(func, Coroutine):
                Logger.info(f"Processing CORO tool '{name}'")
                return await func(**args)
            else:
                Logger.info(f"Processing tool '{name}'")
                return func(**args)
        Logger.warning(f"Tool named '{name}' not found")
        return f"Sorry, tool '{name}' not available or not found"

tools_to_get = []
GeminiToolbox = Toolbox(tools=tools_to_get)


if __name__ == "__main__":
    print()
    print("----- Test -----")
    print(GeminiToolbox.tools)
    print(GeminiToolbox.tools_dict)
