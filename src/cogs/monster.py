import discord
from discord.ext import commands
from discord import app_commands
from discord import User, Member, Interaction
from discord.ext.commands import Context
import random
import json

# API
from src.data.api import *
# Logger
from src.utils import Logger
# Load
from src.utils import loader
# Resource
from src.core.services import resource_manager

# View
from src.interface import MonsterView

# Monster
from src.data.info import MonsterInfo
from src.utils import Monster

# Spreadsheet
from src.core.services import spread_manager
from gspread import Worksheet

class MonsterCog(commands.Cog):
    """Monster cog"""
    bot: commands.Bot
    
    # Target Channel IDs
    target_channel_id_map: dict[str, str]
    
    # Guilds message count
    guilds_message_count: dict[int, int]
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # -- Target Channel IDs --
        self.target_channel_id_map = {}
        sheet = self.get_channel_work_sheet()
        rows = sheet.get_all_records()
        for row in rows:
            key = row["guild_id"]
            val = row["channel_id"]
            self.target_channel_id_map[key] = val
        Logger.info(f"target_channel_id_map = {self.target_channel_id_map}")
        # -- Guilds message count --
        self.guilds_message_count = {}
    
    # --- Spread Helpers ---
    @staticmethod
    def get_or_create_worksheet(worksheet_name: str, headers: list[str]) -> Worksheet:
        """取得或建立工作表"""
        if not spread_manager.client:
            return None
        
        # 請確保在環境變數或這裡填入正確的試算表名稱
        spreadsheet_name = MONSTER_SPREADSHEET_NAME
        
        return spread_manager.get_or_create_worksheet(spreadsheet_name, worksheet_name, headers)
    
    def get_channel_work_sheet(self) -> Worksheet:
        worksheet_name = "target_channel_map"
        headers = ["guild_id", "channel_id"]
        return self.get_or_create_worksheet(worksheet_name, headers)
    
    # --- Events ---
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        # Check if in not in guild
        if not message.guild:
            return
        # Check if sent by bot
        if message.author == self.bot.user:
            return
        # Check if sent by another bot
        if message.author.bot:
            return
        
        # Count messages in each guild
        guild_id = message.guild.id
        self.guilds_message_count[guild_id] = self.guilds_message_count.get(guild_id, 0) + 1
        output = json.dumps(self.guilds_message_count, indent=2)
        print(output)
    
    # --- Slash Commands ---
    @app_commands.command(name="set_monster_target_channel", description="Set a channel for monster [monster]")
    @app_commands.guilds(*GUILDS)
    @app_commands.guild_only()
    async def set_monster_target_channel(self, interaction: discord.Interaction):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        guild_id = interaction.guild_id
        channel_id = interaction.channel_id
        if not self.target_channel_id_map.get(guild_id):
            sheet = self.get_channel_work_sheet()
            row = [str(guild_id), str(channel_id)]
            sheet.append_row(row)
            self.target_channel_id_map[guild_id] = channel_id
            await interaction.followup.send("Now monsters will spawn in this channel of the server")
        else:
            await interaction.followup.send("Monster channel in this server has already been set!")
    
    @app_commands.command(name="check_monster_target_channel", description="Check if a channel in a server is the monster target channel [monster]")
    @app_commands.guilds(*GUILDS)
    @app_commands.guild_only()
    async def check_monster_target_channel(self, interaction: discord.Interaction):
        guild_id = interaction.guild_id
        channel_id = interaction.channel_id
        target_channel_id = self.target_channel_id_map.get(guild_id)
        if target_channel_id:
            if channel_id == target_channel_id:
                await interaction.response.send_message("Yes, this is the target monster channel of this server!")
            else:
                await interaction.response.send_message("No, this is not the target monster channel of this server!")
        else:
            await interaction.response.send_message("The monster target channel of the server has not been set yet!")
    
    @app_commands.command(name="summon_monster_random", description="Summon a random monster from local [monster]")
    @app_commands.guilds(*GUILDS)
    @app_commands.guild_only()
    async def summon_monster_random(self, interaction: discord.Interaction):
        condition = await self.bot.is_owner(interaction.user)
        if not condition:
            await interaction.response.send_message("You are not my developer!")
            return
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer(ephemeral=True)
        
        channel = interaction.channel
        succeeded = await self.summon_monster(channel, summoned=True)
        if succeeded:
            #await interaction.followup.send(f"The monster **{monster_name}** has been summoned")
            await interaction.followup.send(f"The monster has been summoned")
        else:
            await interaction.followup.send(f"Error sending image or summoning monster")  
    
    # -- Summon Monster Helper  
    async def summon_monster(self, channel: discord.TextChannel, summoned: bool = False) -> bool:
        
        image_paths = loader.list_image("monsters")
        image_choice = random.choice(image_paths)
        image_path = "monsters/" + image_choice
        
        try:
            image = loader.load_image(image_path)
            #image = resource_manager.get_image(image_path)
            
            index_str = image_choice.replace("sprite", "").replace(".png", "")
            index = int(index_str)
            monster = MonsterInfo.find_monster(index)
            monster_name = monster["name"]
            
            monster_view = MonsterView(monster, channel=channel)
            if summoned:
                message = await channel.send("A random monster is summoned!", file=image, view=monster_view)
                Logger.info(f"The random monster '{monster_name}' has been summoned")
            else:
                message = await channel.send("A wild monster appeared!", file=image, view=monster_view)
                Logger.info(f"The wild monster '{monster_name}' appeared")
            monster_view.message = message
            
            return True
        except Exception as error:
            Logger.warning(f"Error sending image or summoning monster '{image_path}': {error}")
            #await interaction.followup.send(f"Error sending image or summoning monster: {image_path}")
        return False
        

async def setup(bot: commands.Bot):
    await bot.add_cog(MonsterCog(bot))
    