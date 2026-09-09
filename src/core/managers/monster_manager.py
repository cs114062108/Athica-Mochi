from __future__ import annotations

import os
import json
import random

import discord
from discord import Interaction

from discord.ext.commands import Bot
from discord.app_commands import AppCommand

# Bot
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from src.core.bot_engine import BotEngine

# API
from src.data.api import *
# Load
from src.utils import loader
# Logger
from src.utils import Logger

# Monster
from src.data.info import BotInfo
from src.utils import Monster

# Google Spreadsheat
import gspread
from gspread import Spreadsheet, Worksheet
from src.core.managers import SpreadManager

class MonsterManager():
    spread_manager: SpreadManager
    spreadsheet_name: str | None

    # Bot
    bot: BotEngine | None
    
    # Target Channel IDs
    target_channel_id_map: dict[str, str]
    
    def __init__(self, spread_manager: SpreadManager):
        self.spread_manager = spread_manager
        # Please ensure that the correct spreadsheet name is entered in the environmental variables or here.
        self.spreadsheet_name = MONSTER_SPREADSHEET_NAME

        # Bot
        self.bot = None
        
        # -- Target Channel IDs --
        self.target_channel_id_map = {}
        
    async def setup(self):
        # -- Target Channel IDs --
        sheet = await self.get_channel_work_sheet()
        rows = await self.spread_manager.sheet_get_all_records(sheet)
        for row in rows:
            key = row["guild_id"]
            val = row["channel_id"]
            self.target_channel_id_map[key] = val
        Logger.info(f"target_channel_id_map = {self.target_channel_id_map}")

    def pass_bot(self, bot: BotEngine):
        """Pass the bot to monster_manager"""
        self.bot = bot
        if self.bot is not None:
            Logger.info(f"Bot {self.bot.__class__.__name__} passed to monster_manager")
        else:
            Logger.warning("Error passing bot")

    async def report_to_owner(self, issue_text: str):
        if self.bot:
            await self.bot.report_to_owner(issue_text)
    
    def get_monster_by_index(self, index: int, wild: bool) -> Monster:
        monster = BotInfo.find_monster(index)
        monster["evolve_level"] = monster.get("evolve_level", -1)
        monster["evolve_index"] = monster.get("evolve_index", -1)
        monster["wild"] = 1 if wild else 0
        return monster

    def is_monster_target_channel(self, interaction: Interaction) -> bool:
        guild_id = interaction.guild_id
        channel_id = interaction.channel_id
        target_channel_id = self.target_channel_id_map.get(guild_id)
        if target_channel_id:
            if channel_id == target_channel_id:
                return True
        return False
    
    # --- Spread Helpers ---
    def sync_get_or_create_worksheet(self, worksheet_name: str, headers: list[str]) -> Worksheet:
        """Get or create a worksheet (sync)"""
        if not self.spread_manager.client:
            return None
        
        return self.spread_manager.sync_get_or_create_worksheet(self.spreadsheet_name, worksheet_name, headers)
    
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
    
    def sync_get_channel_work_sheet(self) -> Worksheet:
        worksheet_name = "target_channel_map"
        headers = ["guild_id", "channel_id"]
        return self.sync_get_or_create_worksheet(worksheet_name, headers)
        
    async def get_channel_work_sheet(self) -> Worksheet:
        worksheet_name = "target_channel_map"
        headers = ["guild_id", "channel_id"]
        return await self.get_or_create_worksheet(worksheet_name, headers)
    
    async def set_monster_target_channel(self, guild_id: str, channel_id: str):
        if not self.target_channel_id_map.get(guild_id):
            sheet = await self.get_channel_work_sheet()
            row = [str(guild_id), str(channel_id)]
            #sheet.append_row(row)
            await self.spread_manager.sheet_append_row(sheet, row)
            self.target_channel_id_map[guild_id] = channel_id
            Logger.info(f"Monster channel in guild {guild_id} has been set to {channel_id}")
        else:
            pass
    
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
            warn_msg = f"Error getting sheet [{user_name}], can not save monster"
            Logger.warning(warn_msg)
            await self.report_to_owner(warn_msg)
            return
        # Save
        Logger.info("Saving...")
        #sheet.append_row(monster_row)
        await self.spread_manager.sheet_append_row(sheet, monster_row)
        Logger.info("Saved!")
    
    async def read_monsters_info(self, user_name: str) -> list[Monster]:
        sheet = await self.get_worksheet(user_name)
        if not sheet:
            return []
        Logger.info("Getting all monsters records...")
        #monster_rows = sheet.get_all_records()
        monster_rows = await self.spread_manager.sheet_get_all_records(sheet)
        Logger.info("Got all monster records")
        return monster_rows
