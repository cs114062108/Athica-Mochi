import os
import json
import asyncio
import functools

# API
from src.data.api import *
# Load
from src.utils import loader
# Logger
from src.utils import Logger

# Google Spreadsheat
import gspread
from gspread import Spreadsheet, Worksheet
from google.oauth2.service_account import Credentials

class SpreadManager():
    scope: list[str]
    creds: Credentials | None
    client: gspread.Client | None
    
    def __init__(self):
        self.scope = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive"
        ]
        self.creds = None
        self.client = None
        
        # 初始化連線
        try:
            # 確保專案目錄下有 creds.json
            #self.creds = Credentials.from_service_account_file('creds.json', scopes=self.scope)
            
            # If json is already loaded
            if GOOGLE_SHEETS_CREDS_JSON:
                creds_json = GOOGLE_SHEETS_CREDS_JSON
                creds_dict = json.loads(creds_json)
            else:
                creds_dict = loader.load_data("creds.json", is_asset=False)
            #print(type(creds_dict))
            self.creds = Credentials.from_service_account_info(creds_dict, scopes=self.scope)
            self.client = gspread.authorize(self.creds)
            Logger.info("✅ Google Sheets API connected!")
        except Exception as e:
            Logger.warning(f"❌ Google Sheets API connect error: {e}")
    
    def get_spreadsheet(self, spreadsheet_name: str) -> Spreadsheet:
        """Get spreadsheet by name (sync)"""
        if not self.client:
            return None
        
        try:
            Logger.info(f"Getting spread '{spreadsheet_name}'")
            spread = self.client.open(spreadsheet_name)
            Logger.info(f"Got spread '{spreadsheet_name}'")
            return spread
        except gspread.exceptions.SpreadsheetNotFound:
            Logger.warning(f"❌ Cannot find spreadsheet:'{spreadsheet_name}'。請檢查名稱是否正確，且已分享權限給 Service Account。")
            return None
        except Exception as e:
            Logger.warning(f"❌ 開啟試算表時發生未知錯誤: {e}")
            return None
    
    def sync_creat_worksheet(self, spread: Spreadsheet, worksheet_name: str, headers: list[str]) -> Worksheet:
        new_sheet = spread.add_worksheet(title=worksheet_name, rows="1000", cols="26")
        new_sheet.append_row(headers)
        Logger.info(f"✅ Created new worksheet '{worksheet_name}' and added headers")
        return new_sheet
    
    async def run_blocking(self, func, *args):
        """輔助工具：將同步函式丟進線程池執行"""
        loop = asyncio.get_running_loop()
        # 使用 partial 固化參數，交給預設的 Executor 執行
        return await loop.run_in_executor(None, functools.partial(func, *args))
    
    # -- Get worksheet API --
    def sync_get_worksheet(self, spreadsheet_name: str, worksheet_name: str) -> Worksheet | None:
        """Get worksheet in spreadsheet (sync)"""
        if not self.client:
            return None

        spread = self.get_spreadsheet(spreadsheet_name)
        if not spread:
            return None

        try:
            # 嘗試取得以name命名的分頁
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
        
        spread = self.get_spreadsheet(spreadsheet_name)
        if not spread:
            return None

        try:
            # 嘗試取得以name命名的分頁
            return spread.worksheet(worksheet_name)
        except gspread.exceptions.WorksheetNotFound:
            # 若不存在，則建立新分頁並初始化欄位
            new_sheet = self.sync_creat_worksheet(spread, worksheet_name, headers)
            return new_sheet
    