from __future__ import annotations

import os
import json
import asyncio
import functools

from typing import Sequence

# API
from src.data.api import *
# Load
from src.utils import loader
# Helper
from src.utils import helper
# Logger
from src.utils import Logger

# Google Spreadsheat
import gspread
from gspread import Spreadsheet, Worksheet
from gspread.worksheet import JSONResponse
from google.oauth2.service_account import Credentials

class SpreadManager():
    scope: list[str]
    creds: Credentials | None
    client: gspread.Client | None
    # Spreads cache
    spreads: dict[str, Spreadsheet]
    
    def __init__(self):
        self.scope = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive"
        ]
        self.creds = None
        self.client = None

        # Spreads cache
        self.spreads = {}
        
        # Initialize connection
        try:
            # Ensure that creds.json exists in the project directory
            #self.creds = Credentials.from_service_account_file('creds.json', scopes=self.scope)
            
            # If json is already loaded
            if GOOGLE_SHEETS_CREDS_JSON:
                creds_json = GOOGLE_SHEETS_CREDS_JSON
                creds_dict = json.loads(creds_json)
            else:
                creds_dict = loader.load_data("creds.json", is_asset=False)
            
            self.creds = Credentials.from_service_account_info(creds_dict, scopes=self.scope)
            self.client = gspread.authorize(self.creds)
            Logger.info("✅ Google Sheets API connected!")
        except Exception as e:
            Logger.warning(f"❌ Google Sheets API connect error: {e}")

    @staticmethod
    async def run_blocking(func, *args):
        """Auxiliary tool: Add synchronized functions to a thread pool for execution."""
        loop = asyncio.get_running_loop()
        # Use partial fixed parameters to assign the task to a pre-defined Executor for execution.
        return await loop.run_in_executor(None, functools.partial(func, *args))
    
    def get_spreadsheet(self, spreadsheet_name: str) -> Spreadsheet:
        """Get spreadsheet by name (sync)"""
        if not self.client:
            return None

        if spreadsheet_name in self.spreads:
            return self.spreads[spreadsheet_name]
        
        try:
            Logger.info(f"Getting spread '{spreadsheet_name}'")
            spread = self.client.open(spreadsheet_name)
            Logger.info(f"Got spread '{spreadsheet_name}'")
            self.spreads[spreadsheet_name] = spread
            return spread
        except gspread.exceptions.SpreadsheetNotFound:
            Logger.warning(f"❌ Cannot find spreadsheet:'{spreadsheet_name}'. Please check that the name is correct and that permissions have been shared with the Service Account.")
            return None
        except Exception as e:
            Logger.warning(f"❌ An unknown error occurred while opening the spreadsheet: {e}")
            return None
    
    def sync_creat_worksheet(self, spread: Spreadsheet, worksheet_name: str, headers: list[str]) -> Worksheet:
        new_sheet = spread.add_worksheet(title=worksheet_name, rows="1000", cols="26")
        new_sheet.append_row(headers)
        Logger.info(f"✅ Created new worksheet '{worksheet_name}' and added headers")
        return new_sheet
    
    # -- Get worksheet API --
    def sync_get_worksheet(self, spreadsheet_name: str, worksheet_name: str) -> Worksheet | None:
        """Get worksheet in spreadsheet (sync)"""
        if not self.client:
            return None

        spread = self.get_spreadsheet(spreadsheet_name)
        if not spread:
            return None

        try:
            # Try to retrieve the worksheet named after 'name'
            Logger.info(f"Getting worksheet '{worksheet_name}' from spread '{spreadsheet_name}'")
            worksheet = spread.worksheet(worksheet_name)
            Logger.info(f"Got worksheet '{worksheet_name}' from spread '{spreadsheet_name}'")
            return worksheet
        except gspread.exceptions.WorksheetNotFound:
            Logger.warning(f"Worksheet named {worksheet_name} not found")

    async def get_worksheet(self, spreadsheet_name: str, worksheet_name: str) -> Worksheet | None:
        """Get worksheet in spreadsheet (async)"""
        return await self.run_blocking(self.sync_get_worksheet, spreadsheet_name, worksheet_name)
    
    async def get_or_create_worksheet(self, spreadsheet_name: str, worksheet_name: str, headers: list[str]) -> Worksheet | None:
        """Get or create worksheet in spreadsheet (async)"""
        return await self.run_blocking(self.sync_get_or_create_worksheet, spreadsheet_name, worksheet_name, headers)
        
    def sync_get_or_create_worksheet(self, spreadsheet_name: str, worksheet_name: str, headers: list[str]) -> Worksheet | None:
        """Get or create worksheet in spreadsheet (sync)"""
        if not self.client:
            return None
        
        Logger.info(f"Getting worksheet '{worksheet_name}' from spread '{spreadsheet_name}'")
        spread = self.get_spreadsheet(spreadsheet_name)
        if not spread:
            Logger.warning(f"Failed getting worksheet '{worksheet_name} from spread '{spreadsheet_name}''")
            return None
        Logger.info(f"Got worksheet '{worksheet_name}' from spread '{spreadsheet_name}'")

        try:
            # Try to retrieve the worksheet named after 'name'
            return spread.worksheet(worksheet_name)
        except gspread.exceptions.WorksheetNotFound:
            # If it does not exist, create a new worksheet and initialize the fields.
            new_sheet = self.sync_creat_worksheet(spread, worksheet_name, headers)
            return new_sheet
    
    def sync_sheet_append_row(self, sheet: Worksheet, values: Sequence[str | int | float]) -> JSONResponse:
        return sheet.append_row(values)
    
    async def sheet_append_row(self, sheet: Worksheet, values: Sequence[str | int | float]) -> JSONResponse:
        """Sheet append row asynchronously"""
        return await self.run_blocking(self.sync_sheet_append_row, sheet, values)
    
    def sync_sheet_get_all_records(self, sheet: Worksheet) -> list[dict[str, int | float | str]]:
        return sheet.get_all_records()
    
    async def sheet_get_all_records(self, sheet: Worksheet) -> list[dict[str, int | float | str]]:
        return await self.run_blocking(self.sync_sheet_get_all_records, sheet)
    