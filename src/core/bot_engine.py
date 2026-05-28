import discord
from discord.ext import commands
import os
from typing import override

"""
For resource_manager to get bot's emojis, stickers, sounds
"""
from src.core.services import resource_manager

# API
from src.data.api import *
# Logger
from src.utils import Logger
# Helper
from src.utils.helper import send_error_ctx

class BotEngine(commands.Bot):
    # My guilds
    guild: discord.Object | None
    my_guilds: list[discord.Object]
    # For cogs
    initial_extensions: list[str]
    # Sync app commands
    syncing: bool = False
    synced: bool = False
    
    def __init__(self, intents: discord.Intents, guilds: list[discord.Object] | None, guild: discord.Object | None = None):
        super().__init__(command_prefix='!', intents=intents)
        
        # For resource_manager to get bot's emojis, stickers, sounds
        resource_manager.pass_bot(self)
        
        # My guilds
        self.guild = guild
        if guilds is not None:
            self.my_guilds = guilds
        else:
            self.my_guilds = []
        
        # cogs
        self.initial_extensions = []
        for filename in os.listdir("./src/cogs"):
            if filename.endswith(".py"):
                self.initial_extensions.append("src.cogs." + filename[:-3]) # import cogs like module
        print(self.initial_extensions)

    async def setup_hook(self):
        """Run when setting up"""
        # Load cogs
        Logger.info(f"Loading {len(self.initial_extensions)} cog files")
        count = 0
        for extension in self.initial_extensions:
            try:
                Logger.info(f"Loading extention: {extension}")
                await self.load_extension(extension)
                count += 1
            except Exception as e:
                Logger.warning(f"Error loading '{extension}' cog: {e}")
        Logger.info(f"Loaded {count}/{len(self.initial_extensions)} cog files")
        
    
    async def on_ready(self):
        """After the bot has connected to Discord"""
        # Preparing Presence
        ready = discord.Activity(type=discord.ActivityType.listening, name="On preparing...")
        await self.change_presence(status=discord.Status.do_not_disturb, activity=ready)
        
        # Load slash commands
        #await self.sync_app_commands()
        
        # Ready Presence
        Logger.info(f"Current log in user: {self.user.name} (ID: {self.user.id})")
        game = discord.Game("Visual Studio Code CodeBlocks DevC++ IDLE Integration")
        music = discord.Activity(type=discord.ActivityType.listening, name="Huntrix Golden Takedown")
        game_stream = discord.Streaming(name="Google Gemini Nano Banana", url="https://gemini.google.com/app")
        await self.change_presence(status=discord.Status.online, activity=game)
    
    # Clear app commands from guilds, only do this once
    async def clear_app_commands(self, ctx: commands.Context | None = None):
        """Clear app commands from guilds, only do this once"""
        if IS_CLOUD:
            if ctx: await ctx.send("Is on cloud, do nothing")
            Logger.info("Is on cloud, do nothing")
            return
        
        if ctx: await ctx.send(f"Clearing all app commands from {len(self.my_guilds)} guilds")
        Logger.info(f"Clearing all app commands from {len(self.my_guilds)} guilds")
        for guild in self.my_guilds:
            try:
                self.tree.clear_commands(guild=guild)
                await self.tree.sync(guild=guild)
            except Exception as err:
                Logger.warning("Error clearing command")
                Logger.warning(type(err))
                Logger.warning(str(err))
        if ctx: await ctx.send(f"Cleared all app commands from {len(self.my_guilds)} guilds")
        Logger.info(f"Cleared all app commands from {len(self.my_guilds)} guilds")
    
    async def sync_app_commands(self, ctx: commands.Context | None = None):
        if self.syncing:
            Logger.info("Already syncing!")
            if ctx: await ctx.send("Already syncing!")
            return
        
        if self.synced:
            Logger.info("Has already synced!")
            if ctx: await ctx.send("Has already synced!")
            return
        
        # Load slash commands
        try:
            # Preparing Presence
            ready = discord.Activity(type=discord.ActivityType.listening, name="Syncing app commands...")
            await self.change_presence(status=discord.Status.do_not_disturb, activity=ready)
            
            Logger.info("Try syncing... might take a while")
            if ctx: await ctx.send("Try syncing... might take a while")
            
            self.syncing = True
            
            test_global_on_local = True
            on_cloud = IS_CLOUD or test_global_on_local
            
            # sync
            if not on_cloud:
                Logger.info("Not on cloud, copy to guilds")
                local_count = 0
                for guild in self.my_guilds:
                    try:
                        Logger.info(f"Loading nonglobal slash commands to guild {guild.id}")
                        local_slash = await self.tree.sync(guild=guild)
                        Logger.info(f"Loaded {len(local_slash)} nonglobal slash commands to guild {guild.id}")
                        if local_count == 0:
                            local_count = len(local_slash)
                    except Exception as error:
                        Logger.warning(f"Error syncing slash commands to guild: {error}")
            else:
                if ctx: await ctx.send("Syncing to global...")
                Logger.info("On cloud, sync global slash commands")
                global_slash = await self.tree.sync()
                global_slash_cnt = len(global_slash)
                print("-----------------------------------------------")
                Logger.info(f"Synced all {global_slash_cnt} global slash commands")
                print("-----------------------------------------------")
            
            # list owner test
            print("Owner ids:")
            if self.owner_ids:
                for owner_id in self.owner_id:
                    print(owner_id)
            
            # copy global
            if not on_cloud:
                print("-----------------------------------------------")
                Logger.info("Not on cloud, copy global slash commands to guild")
                Logger.info(f"Copying all global slash commands to guild {self.guild.id}")
                self.tree.copy_global_to(guild=self.guild)
                global_slash = await self.tree.sync(guild=self.guild)
                global_shash_cnt = max(len(global_slash)-local_count, 0)
                print("-----------------------------------------------")
                Logger.info(f"Copied all {global_shash_cnt} global slash commands to guild {self.guild.id}")
                print("-----------------------------------------------")
            
            self.syncing = False
            self.synced = True
            
            if ctx: await ctx.send("Yay, synced!")
            
            # Call resource_manager
            Logger.info("App commands synced, call resource manager to fetch app commands")
            await resource_manager.fetch_app_commands()
        except Exception as e:
            Logger.warning(f"Error syncing slash commands: {e}")
        finally:
            # Ready Presence
            Logger.info(f"Current log in user: {self.user.name} (ID: {self.user.id})")
            game = discord.Game("Visual Studio Code CodeBlocks DevC++ IDLE Integration")
            await self.change_presence(status=discord.Status.online, activity=game)
           
    @override
    async def on_message(self, message: discord.Message):
        """當有新訊息發生時觸發"""
        in_guild = True
        
        # 排除機器人自己的訊息，避免無窮迴圈
        if message.author == self.user:
            return

        # 排除對方也為機器人
        if message.author.bot:
            return
        
        # 1. 判斷是否為個人私訊 (DM)
        if message.guild is None:
            Logger.info(f"Receives direct message from {message.author}: {message.content}")
            await message.author.send(f"Greetings {message.author.mention}! This is a reply in a personal chatroom!", delete_after=0.1)
            in_guild = False # 處理完私訊後結束，不跑後續邏輯
        
        # 2. 判斷是否為特定頻道 (Specific Channel)
        if message.channel.id == TARGET_CHANNEL_ID:
            Logger.info(f"Received message in target channel: {message.content}")
            await message.channel.send("Detected message in target channel")

        # 3. 判斷是否為伺服器中的一般訊息 (Server-wide)
        else:
            Logger.info(f"In guild [{message.guild.name}] channel [{message.channel.name}] received message from {message.author.display_name} {message.author}")
            Logger.info(message.content)
            # 這裡可以實作全伺服器通用的功能，例如關鍵字偵測
            if not message.author.bot:
                if "help" in message.content.lower() and not("!help" in message.content.lower()):
                    await message.reply("Do you need help? Try using !help or !cmd to see the list of commands.")
                
                if message.content.lower().startswith("hello"):
                    #await message.channel.send(f"Hi there, {message.author.display_name}!")
                    await message.reply(f"**Hi** *there*, {message.author.mention}!")
                    await message.channel.send(f"I am ||**{self.user.display_name}**||! Nice to meet you!")
            
        # 確保指令 (如 !hello) 仍能被正確執行
        if in_guild:
            await self.process_commands(message)
    
    # Pefix command error
    @override
    async def on_command_error(self, ctx: commands.Context, error: commands.errors.CommandError):
        """discord.py error handling"""
        if isinstance(error, commands.MissingPermissions):
            await send_error_ctx(ctx, "You don't have permission to run this command")
            Logger.info("CommandError handled: Missing permissions")
        elif isinstance(error, commands.NotOwner):
            await send_error_ctx(ctx, "You don't have permission to run this command, you are not my developer")
            Logger.info("CommandError handled: Not owner")
        elif isinstance(error, commands.errors.CommandNotFound):
            await send_error_ctx(ctx, str(error))
            Logger.info("CommandError handled: Command not found")
        elif isinstance(error, commands.MissingRequiredArgument):
            await send_error_ctx("Some arguments missing")
            Logger.info("CommandError handled: Missing required arguments")
        else:
            Logger.warning(type(error))
            Logger.warning(str(error))