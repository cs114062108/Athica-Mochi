from __future__ import annotations

from typing import Callable, Coroutine, TYPE_CHECKING, Any
import asyncio
from collections import defaultdict

from src.data.api import *
from src.utils import Logger
from src.core.services import spread_manager

if TYPE_CHECKING:
    from src.core.bot_engine import BotEngine

ToolType = Callable[[Any], str] | Coroutine[Any, Any, str]

class Toolbox:
    tools: list[ToolType]
    tools_dict: dict[str, ToolType]
    bot: BotEngine

    # Test
    items_dict: defaultdict[str, int]
    
    def __init__(self, tools: list[ToolType]):
        self.tools = tools
        self.tools_dict = {}
        for tool in self.tools:
            self.tools_dict[tool.__name__] = tool

        # Test
        self.items_dict = defaultdict(lambda: 0)

    def add_or_use_item(self, item_name: str, amount: int) -> tuple[bool, int]:
        total_amount = self.items_dict[item_name]
        succeed = (amount <= total_amount) or (amount >= 0)

        if not succeed:
            return (succeed, amount)

        self.items_dict[item_name] += amount
        total_amount = self.items_dict[item_name]
        return (succeed, total_amount)
    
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


def store_to_spreadsheets(name: str, content: str) -> str:
    """Call this tool to store message to google spreadsheets.
    The function returns a message to tell it succeeds or not.
    
    Args:
        name (str): The user's name
        content (str): What the user want you to record
    
    Returns:
        out (str):
        The function will tell you the result. Make sure to tell the user the final amount of the item, and report the problem if something went wrong
    """
    Logger.info("[Gemini call tool] Tool called by gemini!")
    # Get worksheet
    spreadsheet_name = GEMINI_SPREADSHEET_NAME
    worksheet_name = "test-by-gemini"
    headers = ["Name", "Content"]
    worksheet = spread_manager.sync_get_or_create_worksheet(spreadsheet_name, worksheet_name, headers)
    # Store data
    row = [name, content]
    result = ""
    if worksheet:
        try:
            worksheet.append_row(row)
            result = f"Succeeded! You stored name:'{name}' content:'{content}'"
            Logger.info(result)
        except Exception as err:
            Logger.warning(f"Failed: {err}")
            result = str(err)
    else:
        result = "Sorry, spreadsheet not found!"
        Logger.info(f"Failed: {result}")
    return result

def record_groceries(item_name: str, amount: int) -> str:
    """Call this tool when the user want to record the amount of an item or grocery.
    You don't need to call this tool is the amount the add or use is zero.

    Args:
        item_name (str): The name of the grocery or item
        amout (int): The amout of the grocery or item, it can be a negative number, but it must be an integer

    Returns:
        out (str):
        The function will tell you the result. Make sure to report to the user if something went wrong.
    """
    succeeded, final_amount = GeminiToolbox.add_or_use_item(item_name, amount)
    if succeeded:
        if amount >= 0:
            result = f"You added {amount} '{item_name}' to the list!"
        else:
            result = f"You removed {amount} '{item_name}' from the list!"
        result += f" Now you have {final_amount} '{item_name}'!"
    else:
        result = f"Sorry, you don't have {amount} '{item_name}' to remove, you only have {final_amount}!"
    
    Logger.info(f"[Dummy Tool] {result}")
    return result

GeminiToolbox = Toolbox(tools=[store_to_spreadsheets, record_groceries])


if __name__ == "__main__":
    print(GeminiToolbox.tools)
    print(GeminiToolbox.tools_dict)
