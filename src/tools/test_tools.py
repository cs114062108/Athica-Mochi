from __future__ import annotations

from src.mymodule import ExtensionEngine
from src.mymodule import ToolCog

from src.data.api import *
from src.utils import Logger
from src.core.services import spread_manager

cog = ToolCog("test_tool_cog")

@cog.tool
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


# -- Setup --
def setup(engine: ExtensionEngine):
    engine.add_cog(cog)


if __name__ == "__main__":
    cog.show()
    