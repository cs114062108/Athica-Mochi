import os
import json
import random

# API
from src.data.api import *
# Load
from src.utils import loader
# Logger
from src.utils import Logger

# Monster
from src.data.info import MonsterInfo
from src.utils import Monster

# Google Spreadsheat
import gspread
from gspread import Spreadsheet, Worksheet
from src.core.managers import SpreadManager

class MonsterManager():
    spread_manager: SpreadManager
    
    def __init__(self, spread_manager: SpreadManager):
        self.spread_manager = spread_manager
    
    # --- Spread Helpers ---
    def get_or_create_worksheet(self, worksheet_name: str, headers: list[str]) -> Worksheet:
        """取得或建立工作表"""
        if not self.spread_manager.client:
            return None
        
        # 請確保在環境變數或這裡填入正確的試算表名稱
        spreadsheet_name = MONSTER_SPREADSHEET_NAME
        
        return self.spread_manager.get_or_create_worksheet(spreadsheet_name, worksheet_name, headers)
    
    def save_monster_to_work_sheet(self, user_name: str, monster: Monster) -> bool:
        # Prepare Monster
        Logger.info(f"Preparing monster {monster["name"]} info to save..")
        captured = 1 if IS_CLOUD else 0
        except_keys = ["sprite_path", "skills", "effects"]
        monster["evolve_level"] = monster.get("evolve_level", -1)
        monster["evolve_index"] = monster.get("evolve_index", -1)
        monster["captured"] = captured
        monster_row = [val for key, val in monster.items() if key not in except_keys]
        # Get Sheet
        Logger.info(f"Preparing user {user_name} monster sheet...")
        worksheet_name = str(user_name)
        headers = [key for key in monster.keys() if key not in except_keys]
        sheet = self.get_or_create_worksheet(worksheet_name, headers)
        # Save
        Logger.info("Saving...")
        sheet.append_row(monster_row)
        Logger.info("Saved!")
