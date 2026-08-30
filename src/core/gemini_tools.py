from __future__ import annotations

import asyncio

from src.data.api import *
from src.utils import Logger
from src.core.services import spread_manager

def store_to_spreadsheets(name: str, content: str) -> str:
    """Call this tool to store message to google spreadsheets,
    it returns a message to tell it succeeds or not.
    """
    Logger.info("[Gemini call tool] Tool called by gemini!")
    # Get worksheet
    spreadsheet_name = GEMINI_SPREADSHEET_NAME
    worksheet_name = "test-by-gemini"
    headers = ["Name", "Content"]
    worksheet = spread_manager.sync_get_or_create_worksheet(spreadsheet_name, worksheet_name, headers)
    # Store data
    row = [name, content]
    rtrn = ""
    succeeded = False
    if worksheet:
        try:
            worksheet.append_row(row)
            succeeded = True
            rtrn = "Succeeded! Yah!"
            Logger.info(rtrn)
        except Exception as err:
            Logger.warning(f"Failed: {err}")
            rtrn = str(err)
    else:
        rtrn = "Sorry, spreadsheet not found!"
        Logger.info(f"Failed: {err}")
    return rtrn


__all__ = [
    store_to_spreadsheets
]