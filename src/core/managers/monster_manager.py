import os
import json
import random

import discord
from discord import Interaction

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
    spreadsheet_name: str | None
    
    def __init__(self, spread_manager: SpreadManager):
        self.spread_manager = spread_manager
        # Please ensure that the correct spreadsheet name is entered in the environmental variables or here.
        self.spreadsheet_name = MONSTER_SPREADSHEET_NAME
    
    def get_monster_by_index(self, index: int, wild: bool) -> Monster:
        monster = MonsterInfo.find_monster(index)
        monster["evolve_level"] = monster.get("evolve_level", -1)
        monster["evolve_index"] = monster.get("evolve_index", -1)
        monster["wild"] = 1 if wild else 0
        return monster
    
    # --- Spread Helpers ---
    async def get_or_create_worksheet(self, worksheet_name: str, headers: list[str]) -> Worksheet:
        """Get or create worksheet"""
        if not self.spread_manager.client:
            return None
        
        return await self.spread_manager.get_or_create_worksheet(self.spreadsheet_name, worksheet_name, headers)
    
    async def get_worksheet(self, worksheet_name: str) -> Worksheet | None:
        """Get worksheet"""
        if not self.spread_manager.client:
            return None
        
        return await self.spread_manager.get_worksheet(self.spreadsheet_name, worksheet_name)
    
    async def save_monster_to_worksheet(self, user_name: str, monster: Monster, interaction: Interaction) -> bool:
        # Prepare Monster
        Logger.info(f"Preparing monster {monster["name"]} info to save..")
        captured = 1 if IS_CLOUD else 0
        monster["captured"] = captured
        monster["guild"] = interaction.guild.name
        monster["guild_id"] = str(interaction.guild_id)
        monster["time"] = str(interaction.created_at)
        except_keys = ["sprite_path", "skills", "effects"]
        monster_row = [val for key, val in monster.items() if key not in except_keys]
        # Get Sheet
        Logger.info(f"Preparing user {user_name} monster sheet...")
        worksheet_name = str(user_name)
        headers = [key for key in monster.keys() if key not in except_keys]
        sheet = await self.get_or_create_worksheet(worksheet_name, headers)
        if not sheet:
            Logger.warning("Error getting sheet, can not save monster")
            return
        # Save
        Logger.info("Saving...")
        sheet.append_row(monster_row)
        Logger.info("Saved!")
    
    async def read_monsters_info(self, user_name: str) -> list[Monster]:
        sheet = await self.get_worksheet(user_name)
        if not sheet:
            return []
        Logger.info("Getting all monsters records...")
        monster_rows = sheet.get_all_records()
        Logger.info("Got all monster records")
        return monster_rows
