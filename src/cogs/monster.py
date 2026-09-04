from __future__ import annotations

import discord
from discord.ext import commands, tasks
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
# Helper
from src.utils import helper
# Resource
from src.core.services import resource_manager

# View
from src.interface import MonsterView

# Monster
from src.data.info import BotInfo
from src.utils import Monster
from src.core.services import monster_manager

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
    
    # Bot Emojis
    bot_emojis: list[discord.Emoji]
    bot_emojis_got: bool
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        
        # -- Target Channel IDs --
        self.target_channel_id_map = monster_manager.target_channel_id_map
        Logger.info(f"target_channel_id_map = {self.target_channel_id_map}")
        
        # -- Guilds message count --
        self.guilds_message_count = {}
        # -- Start Background Tasks --
        self.wild_monster_task.start()
        # -- Bot Emojis --
        self.bot_emojis = []
        self.bot_emojis_got = False
    
    # --- Spread Helpers ---
    @staticmethod
    def sync_get_or_create_worksheet(worksheet_name: str, headers: list[str]) -> Worksheet:
        """Get or create a worksheet (sync)"""
        if not spread_manager.client:
            return None
        
        # Please ensure the correct spreadsheet name is entered in the environment variables or here.
        spreadsheet_name = MONSTER_SPREADSHEET_NAME
        
        return spread_manager.sync_get_or_create_worksheet(spreadsheet_name, worksheet_name, headers)
    
    @staticmethod
    async def get_or_create_worksheet(worksheet_name: str, headers: list[str]) -> Worksheet:
        """Get or create a worksheet"""
        if not spread_manager.client:
            return None
        
        # Please ensure the correct spreadsheet name is entered in the environment variables or here.
        spreadsheet_name = MONSTER_SPREADSHEET_NAME
        
        return await spread_manager.get_or_create_worksheet(spreadsheet_name, worksheet_name, headers)
    
    def sync_get_channel_work_sheet(self) -> Worksheet:
        worksheet_name = "target_channel_map"
        headers = ["guild_id", "channel_id"]
        return self.sync_get_or_create_worksheet(worksheet_name, headers)
    
    async def get_channel_work_sheet(self) -> Worksheet:
        worksheet_name = "target_channel_map"
        headers = ["guild_id", "channel_id"]
        return await self.get_or_create_worksheet(worksheet_name, headers)
    
    # --- Events ---
    @commands.Cog.listener()
    async def on_reaction_add(self, reaction: discord.Reaction, user: discord.User | discord.Member):
        # Check if in not in guild
        message = reaction.message
        if not reaction.message.guild:
            return
        # Check if made by bot
        if user == self.bot.user:
            return
        # Check if made by another bot
        if user.bot:
            return

        # -- Count messages in each guild --
        guild_id = message.guild.id
        # Check if the guild has monster target channel
        if guild_id in self.target_channel_id_map:
            Logger.info(f"Guild {guild_id} has monster target channel, count messages")
        else:
            Logger.info(f"Guild {guild_id} doesn't have monster target channel, ignore it")
            return
        self.guilds_message_count[guild_id] = self.guilds_message_count.get(guild_id, 0) + 1
        output = json.dumps(self.guilds_message_count, indent=2, ensure_ascii=False)
        print(output)
        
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
        
        # -- Count messages in each guild --
        guild_id = message.guild.id
        # Check if the guild has monster target channel
        if guild_id in self.target_channel_id_map:
            Logger.info(f"Guild {guild_id} has monster target channel, count messages")
        else:
            Logger.info(f"Guild {guild_id} doesn't have monster target channel, ignore it")
            return
        
        # Check if is prefix command (actually only check prefix)
        content = message.content
        if content.startswith('!') and len(content) >= 2:
            next_char = content[1]
            if (ord('A') <= next_char <= ord('Z')) or (ord('a') <= next_char <= ord('Z')):
                Logger.info("Message may be prefix command, don't count")
                return
        
        self.guilds_message_count[guild_id] = self.guilds_message_count.get(guild_id, 0) + 1
        output = json.dumps(self.guilds_message_count, indent=2, ensure_ascii=False)
        print(output)
    
    # --- Slash Commands ---
    @app_commands.command(name="monster_guilds_message_count_map", description="View monster guilds message count map (developer only) [monster]")
    @helper.maybe_guilds
    async def view_monster_guilds_message_count_map(self, interaction: discord.Interaction):
        # Check owner
        condition = await self.bot.is_owner(interaction.user)
        if not condition:
            await interaction.response.send_message(f"{interaction.user.mention} You are not my developer!")
            return
        
        msg_str = f"{interaction.user.mention} Developer, here is the monster guilds message count map:" + '\n'
        map_str = json.dumps(self.guilds_message_count, indent=2, ensure_ascii=False)
        msg_str += f"```\n{map_str}\n```"
        msg_str += f"Current guild id: `{interaction.guild_id}`"
        await interaction.response.send_message(msg_str, ephemeral=True)
    
    @app_commands.command(name="set_monster_target_channel", description="Set a channel for monster [monster]")
    @helper.maybe_guilds
    @app_commands.guild_only()
    @helper.bot_in_guild()
    async def set_monster_target_channel(self, interaction: discord.Interaction):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        # Check admin
        if not interaction.user.guild_permissions.administrator:
            await interaction.followup.send("You must be an admin to run this command", ephemeral=True) # sent only to the user
            return
        
        guild_id = interaction.guild_id
        channel_id = interaction.channel_id
        if not self.target_channel_id_map.get(guild_id):
            await monster_manager.set_monster_target_channel(guild_id, channel_id)
            self.target_channel_id_map = monster_manager.target_channel_id_map
            await interaction.followup.send("Now monsters will spawn in this channel of the server!")
        else:
            await interaction.followup.send("Monster channel in this server has already been set!")
    
    @app_commands.command(name="check_monster_target_channel", description="Check if a channel in a server is the monster target channel [monster]")
    @app_commands.guild_only()
    @helper.maybe_guilds
    @helper.bot_in_guild()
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
    @app_commands.guild_only()
    @helper.maybe_guilds
    @helper.bot_in_guild()
    async def summon_monster_random(self, interaction: discord.Interaction):
        # Check developer
        condition = await self.bot.is_owner(interaction.user)
        if not condition:
            await interaction.response.send_message("You are not my developer!")
            return
        
        # Not target channel
        if self.is_monster_target_channel(interaction):
            await interaction.response.send_message("You shall not summon monster in the wild monster target channel!")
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
    
    @app_commands.command(name="read_monsters_info", description="Read all your monsters info [monster]")
    @helper.maybe_guilds
    async def read_monsters_info(self, interaction: discord.Interaction):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        # Read monster info
        user = interaction.user
        monsters_info = await monster_manager.read_monsters_info(user.name)
        
        """
        last_three_monsters_info = monsters_info[:3]
        output = json.dumps(last_three_monsters_info, indent=2, ensure_ascii=False)
        await interaction.followup.send(f"{user.mention} Last three monsters info:" + f"```\n{output}\n```")
        """
        
        embed = discord.Embed(description="Your all monsters brief info:", color=discord.Colour.blue())
        embed.set_author(name=user.display_name, icon_url=user.display_avatar)
        # All monsters
        Logger.info("Getting emojis...")
        mons_emojis = []
        for monster in monsters_info:
            mons_emoji = await self.get_mons_emoji(monster)
            if mons_emoji: mons_emojis.append(f"{mons_emoji}")
        value = "".join(mons_emojis)
        Logger.info("Got emojis, adding field...")
        embed.add_field(name="__**All your monsters**__", value=value, inline=False)
        Logger.info("Field added")
        # Captured monsters
        Logger.info("Getting emojis...")
        mons_emojis = []
        for monster in monsters_info:
            if monster["captured"]:
                mons_emoji = await self.get_mons_emoji(monster)
                if mons_emoji: mons_emojis.append(f"{mons_emoji}")
        value = "".join(mons_emojis)
        Logger.info("Got emojis")
        embed.add_field(name="__**Your captured monsters**__", value=value, inline=False)
        # Wild monsters
        Logger.info("Getting emojis...")
        mons_emojis = []
        for monster in monsters_info:
            if (monster["captured"] and monster["wild"]) or (not(IS_CLOUD) and monster["wild"]):
                mons_emoji = await self.get_mons_emoji(monster)
                if mons_emoji: mons_emojis.append(f"{mons_emoji}")
        value = "".join(mons_emojis)
        Logger.info("Got emojis")
        embed.add_field(name="__**Your captured wild monsters**__", value=value, inline=False)
        # Footer
        embed.set_footer(text="Page.")
        await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="monsters_completion", description="Check out your monsters completion [monster]")
    @helper.maybe_guilds
    async def monsters_completion(self, interaction: discord.Interaction):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        # Read monster info
        user = interaction.user
        monsters_info = await monster_manager.read_monsters_info(user.name)
        
        embed = discord.Embed(color=discord.Colour.blue())
        embed.set_author(name=user.display_name, icon_url=user.display_avatar)
        # Your completetion
        your_mons_ids = []
        for monster in monsters_info:
            if monster["index"] not in your_mons_ids:
                your_mons_ids.append(monster["index"])
        your_mons_ids.sort()
        mons_emojis = []
        for mons_id in your_mons_ids:
            mons_emoji = await self.get_mons_emoji_by_index(mons_id)
            if mons_emoji: mons_emojis.append(f"{mons_emoji}")
        value = "".join(mons_emojis)
        embed.add_field(name="__**Your monsters collection**__", value=value, inline=False)
        # Missing monsters
        full_mons_ids = [i+1 for i in range(len(BotInfo.monsters)-1)]
        miss_mons_ids = [id for id in full_mons_ids if id not in your_mons_ids]
        mons_emojis = []
        for mons_id in miss_mons_ids:
            mons_emoji = await self.get_mons_emoji_by_index(mons_id)
            if mons_emoji: mons_emojis.append(f"{mons_emoji}")
        value = "".join(mons_emojis)
        embed.add_field(name="__**Missing monsters**__", value=value, inline=False)
        complete_rate = len(your_mons_ids) / len(full_mons_ids) * 100
        complete_rate = round(complete_rate, 1)
        embed.description = f"Your monster completion: **{complete_rate}%**"
        # Full completetion
        #full_mons_ids = [i+1 for i in range(len(BotInfo.monsters))]
        mons_emojis = []
        for mons_id in full_mons_ids:
            mons_emoji = await self.get_mons_emoji_by_index(mons_id)
            if mons_emoji: mons_emojis.append(f"{mons_emoji}")
        value = "".join(mons_emojis)
        embed.add_field(name="__**Full monsters**__", value=value, inline=False)
        # Send
        await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="get_bot_emoji", description="Get all of bot's emojis [monster]")
    @helper.maybe_guilds
    async def get_bot_emoji(self, interaction: Interaction):
        await interaction.response.send_message("Here are the bot's emos, if it has any")
        if not self.bot_emojis_got:
            Logger.info("Bot emojis not loaded, getting...")
            if not self.bot_emojis_got:
                self.bot_emojis = await resource_manager.get_bot_emojis()
            Logger.info("Got bot emojis")
            self.bot_emojis_got = True
        else:
            Logger.info("Bot emojis already got")
        #print(f"Bot emojis = {self.bot_emojis}")
        message = await interaction.channel.send("Bot emos")
        for emoji in self.bot_emojis:
            await message.add_reaction(emoji)
            #print(emoji.name, emoji.id)
    
    # --- Wild Monster Task ---
    def cog_unload(self):
        # Stop the task if the Cog is unloaded to prevent memory leaks
        self.wild_monster_task.cancel()

    @tasks.loop(minutes=5.0)
    async def wild_monster_task(self):
        #Logger.info("Try spawning a wild monster every 5 minutes!")
        # Spawn the wild monster if messsage of guild met expectations
        for guild_id, channel_id in self.target_channel_id_map.items():
            # Check guild message count
            guild_message_count = self.guilds_message_count.get(guild_id, 0)
            if guild_message_count >= 10 or (not(IS_CLOUD) and guild_message_count > 0):
                Logger.info("Try spawning a wild monster every 5 minutes!")
                Logger.info(f"Guild {guild_id} message count {guild_message_count} met expectations, try to spawn wild monster")
                Logger.info("Message count cleared")
                output = json.dumps(self.guilds_message_count, indent=2, ensure_ascii=False)
                print(output)
                # Get the target channel
                channel = self.bot.get_channel(channel_id)
                if channel:
                    Logger.info(f"Channel '{channel}' found, ready to spawn the wild monster")
                    # Spawn the wild monster
                    await self.summon_monster(channel)
                else:
                    Logger.info(f"Channel {channel_id} not found, maybe it doesn't exist anymore")
            
            # Reset message count no matter what
            self.guilds_message_count[guild_id] = 0
            return
    
    @wild_monster_task.before_loop
    async def before_my_task(self):
        # Very important: Wait until the bot is logged in before starting
        Logger.info("Task waiting for ready!")
        await self.bot.wait_until_ready()
        Logger.info("Ready for monster task!")
    
    # -- Summon Monster Helper --
    async def summon_monster(self, channel: discord.TextChannel, summoned: bool = False) -> bool:
        if not channel: return
        
        image_paths = loader.list_image("monsters")
        image_choice = random.choice(image_paths)
        image_path = "monsters/" + image_choice
        
        try:
            image = loader.load_image(image_path)
            #image = resource_manager.get_image(image_path)
            
            index_str = image_choice.replace("sprite", "").replace(".png", "")
            index = int(index_str)
            #monster = BotInfo.find_monster(index)
            wild = not summoned
            monster = monster_manager.get_monster_by_index(index, wild=wild)
            monster_name = monster["name"]
            
            monster_view = MonsterView(monster, channel=channel)
            if summoned:
                message: discord.Message = await channel.send("A random monster is summoned!", file=image, view=monster_view)
                Logger.info(f"The random monster '{monster_name}' has been summoned")
            else:
                message: discord.Message = await channel.send("A wild monster appeared!", file=image, view=monster_view)
                Logger.info(f"The wild monster '{monster_name}' appeared")
            monster_view.message = message
            
            return True
        except Exception as error:
            Logger.warning(f"Error sending image or summoning monster '{image_path}': {error}")
            #await interaction.followup.send(f"Error sending image or summoning monster: {image_path}")
        return False
    
    async def get_mons_emoji(self, monster: Monster):
        mons_emoji = None
        mons_emoji = await resource_manager.get_emoji(f"menusprite{monster["index"]}")
        return mons_emoji
    
    async def get_mons_emoji_by_index(self, monster_index: str):
        mons_emoji = None
        mons_emoji = await resource_manager.get_emoji(f"menusprite{monster_index}")
        return mons_emoji
    
    def is_monster_target_channel(self, interaction: Interaction) -> bool:
        guild_id = interaction.guild_id
        channel_id = interaction.channel_id
        target_channel_id = self.target_channel_id_map.get(guild_id)
        if target_channel_id:
            if channel_id == target_channel_id:
                return True
        return False
        

async def setup(bot: commands.Bot):
    await bot.add_cog(MonsterCog(bot))
    