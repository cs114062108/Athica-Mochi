from __future__ import annotations

import json
import random
from collections import defaultdict

import discord
from discord import User, Member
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

# Member Data
from src.utils import MemberData

# Bot Info
from src.data.info import BotInfo

# Google Spreadsheat
import gspread
from gspread import Spreadsheet, Worksheet
from src.core.managers import SpreadManager

class FamilyManager():
    spread_manager: SpreadManager
    spreadsheet_name: str | None

    # Bot
    bot: BotEngine | None
    
    # Target Channel IDs
    agent_channel_id_map: dict[str, str]
    
    # Groceries
    items_dict: defaultdict[str, int]

    # --- Family members ---
    family_members: list[User | Member]
    family_member_ids: list[int]
    family_member_names: list[str]
    family_member_datas: list[MemberData]
    family_member_data_map: dict[int, MemberData] # {ID, data}
    
    def __init__(self, spread_manager: SpreadManager):
        self.spread_manager = spread_manager
        # Please ensure that the correct spreadsheet name is entered in the environmental variables or here.
        self.spreadsheet_name = GEMINI_SPREADSHEET_NAME

        # Bot
        self.bot = None
        
        # Groceries
        self.items_dict = defaultdict(lambda: 0)

        # --- Family members ---
        self.family_members = []
        self.family_member_ids = []
        self.family_member_names = []
        self.family_member_datas = []
        self.family_member_data_map = {}
        
        # -- Target Channel IDs --
        self.agent_channel_id_map = {}
        self.setup()
    
    def setup(self):
        # -- Target Channel IDs --
        channel_sheet = self.sync_get_channel_work_sheet()
        channel_rows = channel_sheet.get_all_records()
        for row in channel_rows:
            key = row["guild_id"]
            val = row["channel_id"]
            self.agent_channel_id_map[key] = val
        Logger.info(f"agent_channel_id_map = {self.agent_channel_id_map}")

        # --- Member IDs ---
        member_sheet = self.sync_get_member_work_sheet()
        member_rows = member_sheet.get_all_records()
        self.family_member_datas = member_rows
        for member_dat in self.family_member_datas:
            member_id = member_dat["id"]
            member_name = member_dat["name"]
            self.family_member_ids.append(member_id)
            self.family_member_names.append(member_name)
            self.family_member_data_map[member_id] = member_dat
        Logger.info(f"Got {len(self.family_member_ids)} family member datas")
        Logger.info(f"Family member IDs: {self.family_member_ids}")
    
    async def pass_bot(self, bot: BotEngine):
        """Pass the bot to family_manager, and get the members"""
        self.bot = bot
        if self.bot is not None:
            Logger.info(f"Bot {self.bot.__class__.__name__} passed to family_manager")
            await self._get_members()
        else:
            Logger.warning("Error passing bot")

    async def _get_members(self):
        for member_id in self.family_member_ids:
            try:
                member = self.bot.get_user(member_id)
                if not member:
                    member = await self.bot.fetch_user(member_id)
                if member:
                    self.family_members.append(member)
                    if not self.bot.owner:
                        await self.bot.is_owner(member)
            except Exception as err:
                pass

        Logger.info(f"Successfully get {len(self.family_members)}/{len(self.family_member_ids)} member instances")

        for member in self.family_members:
            member_role = self.family_member_data_map[member.id]["role"]
            await member.send(f"Hi {member.mention}, member **{member_role}** of the family!")

    async def report_to_owner(self, issue_text: str):
        if self.bot:
            await self.bot.report_to_owner(issue_text)

    # --- Member Helpers ---
    def check_member(self, user: User | Member) -> bool:
        return user.id in self.family_member_ids

    async def send_to_members(self, msg_text: str):
        """Send to all the family members"""
        for member in self.family_members:
            await member.send(msg_text)

    async def add_member(self, interaction: Interaction, user: User | Member, role: str) -> MemberData | None:
        """Add member API"""
        if user.id in self.family_member_ids:
            return None

        # Prepare member data
        member_dat: MemberData = {}
        member_dat["id"] = user.id
        member_dat["name"] = user.name
        member_dat["role"] = role
        member_dat["display_name"] = user.display_name
        member_dat["joined_time"] = str(interaction.created_at)

        await self.send_to_members(f"User **{user.display_name}({user.name})** has joined to family as the role **{role}**! Welcome!")
        self.family_member_datas.append(member_dat)
        self.family_member_data_map[user.id] = member_dat
        self.family_member_ids.append(user.id)
        self.family_members.append(user)
        await user.send(f"Welcome to the family, {user.mention}! You have joined as the role **{role}**!")

        log_msg = f"User {user.display_name}({user.name}) has joined the family as the role {role}"
        Logger.info(log_msg)
        await self.report_to_owner(log_msg)

        # Save to spreadsheet
        member_dat_to_save = member_dat.copy()
        member_dat_to_save["id"] = str(member_dat_to_save["id"])
        member_row = [val for key, val in member_dat_to_save.items()]
        sheet = await self.get_member_work_sheet()
        if not sheet:
            warn_msg = f"Error getting member worksheet, cannot save member: {member_dat}"
            Logger.warning(warn_msg)
            await self.report_to_owner(warn_msg)
            return member_dat
        Logger.info(f"Got member worksheet, saving member {user.display_name}({user.name})...")
        await self.spread_manager.sheet_append_row(sheet, member_row)
        Logger.info("Saved!")

        return member_dat

    def get_member_data_by_id(self, id: int) -> MemberData | None:
        """
        for member_dat in self.family_member_datas:
            if member_dat["id"] == id:
                return member_dat.copy()
        """
        if id in self.family_member_data_map:
            member_dat = self.family_member_data_map[id]
            return member_dat.copy()
        return None
    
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
    
    def interact_in_agent_channel(self, interaction: discord.Interaction) -> bool:
        guild = interaction.guild
        if not guild:
            return False
        
        guild_id = guild.id
        channel = interaction.channel
        channel_id = channel.id
        
        agent_channel_id = self.agent_channel_id_map.get(guild_id)
        if agent_channel_id:
            if channel_id == agent_channel_id:
                return True
        return False

    # --- Generate code helper ---
    @staticmethod
    def gen_code() -> str:
        lenth = random.randint(30, 50)
        rands: list[int] = []
        
        for _ in range(lenth):
            rand = random.randint(33, 126)
            rands.append(rand)
        
        code = "".join([chr(r) for r in rands])
        
        Logger.info(f"[SERVER INVITE] Generated Code: {code}")
        return code
    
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

    def sync_get_member_work_sheet(self) -> Worksheet:
        worksheet_name = "family-members-data"
        headers = ["id", "name", "role", "display_name", "joined_time"]
        return self.sync_get_or_create_worksheet(worksheet_name, headers)
            
    async def get_member_work_sheet(self) -> Worksheet:
        worksheet_name = "family-members-data"
        headers = ["id", "name", "role", "display_name", "joined_time"]
        return await self.get_or_create_worksheet(worksheet_name, headers)
