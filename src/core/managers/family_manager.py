from __future__ import annotations

import json
from collections import defaultdict

import discord
from discord import Interaction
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

# Bot Info
from src.data.info import BotInfo

# Google Spreadsheat
import gspread
from gspread import Spreadsheet, Worksheet
from src.core.managers import SpreadManager

class FamilyManager():
    spread_manager: SpreadManager
    spreadsheet_name: str | None
    
    # Target Channel IDs
    agent_channel_id_map: dict[str, str]
    
    # Groceries
    items_dict: defaultdict[str, int]
    
    def __init__(self, spread_manager: SpreadManager):
        self.spread_manager = spread_manager
        # Please ensure that the correct spreadsheet name is entered in the environmental variables or here.
        self.spreadsheet_name = GEMINI_SPREADSHEET_NAME
        
        # Groceries
        self.items_dict = defaultdict(lambda: 0)
        
        # -- Target Channel IDs --
        self.agent_channel_id_map = {}
        self.setup()
    
    def setup(self):
        # -- Target Channel IDs --
        sheet = self.sync_get_channel_work_sheet()
        rows = sheet.get_all_records()
        for row in rows:
            key = row["guild_id"]
            val = row["channel_id"]
            self.agent_channel_id_map[key] = val
        Logger.info(f"agent_channel_id_map = {self.agent_channel_id_map}")
    
    async def pass_bot(self, bot: BotEngine):
        """Pass the bot to family_manager"""
        self.bot = bot
        if self.bot is not None:
            Logger.info(f"Bot {self.bot.__class__.__name__} passed to family_manager")
            #self.bot.get_user()
        else:
            Logger.warning("Error passing bot")
    
    # --- Groceries ---
    def add_or_use_item(self, item_name: str, amount: int) -> tuple[bool, int]:
        total_amount = self.items_dict[item_name]
        succeed = (amount <= total_amount) or (amount >= 0)

        if not succeed:
            return (succeed, amount)

        self.items_dict[item_name] += amount
        total_amount = self.items_dict[item_name]
        return (succeed, total_amount)
    
    # --- Agent channel ---
    async def set_agent_target_channel(self, guild_id: str, channel_id: str):
        if not self.agent_channel_id_map.get(guild_id):
            sheet = await self.get_channel_work_sheet()
            row = [str(guild_id), str(channel_id)]
            await self.spread_manager.sheet_append_row(sheet, row)
            self.agent_channel_id_map[guild_id] = channel_id
            Logger.info(f"Agent channel in guild {guild_id} has been set to {channel_id}")
        else:
            pass
    
    def message_in_agent_channel(self, message: discord.Message) -> bool:
        guild = message.guild
        if not guild:
            return False
        
        guild_id = guild.id
        channel = message.channel
        channel_id = channel.id
        
        agent_channel_id = self.agent_channel_id_map.get(guild_id)
        if agent_channel_id:
            if channel_id == agent_channel_id:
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
        worksheet_name = "agent_channel_map"
        headers = ["guild_id", "channel_id"]
        return self.sync_get_or_create_worksheet(worksheet_name, headers)
        
    async def get_channel_work_sheet(self) -> Worksheet:
        worksheet_name = "agent_channel_map"
        headers = ["guild_id", "channel_id"]
        return await self.get_or_create_worksheet(worksheet_name, headers)