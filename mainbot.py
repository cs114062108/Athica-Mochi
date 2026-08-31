import discord
from discord.ext import commands
from discord import app_commands
from discord.ext.commands import has_permissions, MissingPermissions, is_owner
import os
from discord import Member, User
from discord import Interaction

from typing import override, Any
import asyncio

# Web Server
from flask import Flask
from threading import Thread

# API
from src.data.api import *
# Logger
from src.utils import Logger
# Helper
from src.utils import send_error, send_error_ctx
from src.utils import helper

# Bot Engine
from src.core.bot_engine import BotEngine

# Set the intents of the bot (Intents)
# Make sure to enable these permissions in the Discord Developer Portal.
intents = discord.Intents.default()
intents.message_content = True  # Read message context
intents.members = True          # Handle member-related events
intents.dm_messages = True      # Handle private direct messages
intents.guilds = True

# Instantiate the bot engine
bot = BotEngine(intents=intents, guilds=GUILDS, guild=GUILD)

# --- Prefix commands ---
@bot.command()
@is_owner()
async def clear(ctx: commands.Context, bot_name: str):
    """Clear app commands from guilds (Developer only, run only once)"""
    # Check Developer
    condition = await bot.is_owner(ctx.author)
    if not condition:
        await ctx.message.reply("You have to be my developer to tell bot to remove app command!")
        return
    
    # Check bot name
    if bot_name != bot.user.name.split()[0]:
        await ctx.message.reply(f"Ohh, I am not {bot_name}!")
        return
    
    # Remove
    await bot.clear_app_commands(ctx)

@bot.command()
@is_owner()
async def sync(ctx: commands.Context, bot_name: str):
    """Sync app commands (Developer only)"""
    # Check Developer
    condition = await bot.is_owner(ctx.author)
    if not condition:
        await ctx.message.reply("You have to be my developer to tell bot to sync app command!")
        return
    
    # Check bot name
    if bot_name != bot.user.name.split()[0]:
        await ctx.message.reply(f"Ohh, I am not {bot_name}!")
        return
    
    # Sync
    await bot.sync_app_commands(ctx)

@bot.command()
async def cmd(ctx: commands.Context):
    """Command list for you"""
    await ctx.send("This is the command list for you")
    await ctx.send_help()

@bot.command()
@is_owner()
async def unload(ctx: commands.Context, extension: str, bot_name: str):
    """Unload cog file (Developer only)"""
    # Check Developer
    condition = await bot.is_owner(ctx.author)
    if not condition:
        await ctx.message.reply("You have to be my developer to unload cog files!")
        return
    
    # Check bot name
    if bot_name != bot.user.name.split()[0]:
        await ctx.message.reply(f"Ohh, I am not {bot_name}!")
        return
    
    await bot.unload_extension(f"src.cogs.{extension}")
    Logger.info(f"Unloading extention: {extension}")
    await ctx.send(f"Unloaded {extension} done.")
    await ctx.send_help()

@unload.error
async def unload_error(ctx: commands.Context, error: commands.CommandError):
    if isinstance(error, commands.MissingPermissions):
        await send_error_ctx(ctx, "You must be an admin to unload cog files!")
    elif isinstance(error, commands.CommandInvokeError):
        await send_error_ctx(ctx, "Such cog file has not been loaded")
    elif isinstance(error, commands.MissingRequiredArgument):
        await send_error_ctx(ctx, "Unload what?")
    else:
        await send_error_ctx(ctx, "WTF unload error!!!")

@bot.command()
@is_owner()
async def load(ctx: commands.Context, extension: str, bot_name: str):
    """load cog file (Developer only)"""
    # Check Developer
    condition = await bot.is_owner(ctx.author)
    if not condition:
        await ctx.message.reply("You have to be my developer to load cog files!")
        return
    
    # Check bot name
    if bot_name != bot.user.name.split()[0]:
        await ctx.message.reply(f"Ohh, I am not {bot_name}!")
        return
    
    await bot.load_extension(f"src.cogs.{extension}")
    Logger.info(f"Loading extention: {extension}")
    await ctx.send(f"Loaded {extension} done.")
    await ctx.send_help()

@load.error
async def load_error(ctx: commands.Context, error: commands.CommandError):
    if isinstance(error, commands.MissingPermissions):
        await send_error_ctx(ctx, "You must be an admin to load cog files!")
    else:
        await check_load_error(ctx, error)

@bot.command()
#@has_permissions(administrator=True) # check admin
async def reload(ctx: commands.Context, extension: str, bot_name: str):
    """Reload refresh cog file (Developer only)"""
    # Check Developer
    condition = await bot.is_owner(ctx.author)
    if not condition:
        await ctx.message.reply("You have to be my developer to reload cog files!")
        return
    
    # Check bot name
    if bot_name != bot.user.name.split()[0]:
        await ctx.message.reply(f"Ohh, I am not {bot_name}!")
        return
    
    await bot.reload_extension(f"src.cogs.{extension}")
    Logger.info(f"Reloading extention: {extension}")
    await ctx.send(f"Reloaded {extension} done.")
    await ctx.send_help(extension.capitalize())

@reload.error
async def reload_error(ctx: commands.Context, error: commands.CommandError):
    if isinstance(error, commands.MissingPermissions):
        await send_error_ctx(ctx, "You must be an admin to unload cog files!")
    else:
        await check_load_error(ctx, error)

@bot.command()
async def developer(ctx: commands.Context):
    """Says if user is the bot's developer"""
    condition = await bot.is_owner(ctx.author)
    if condition:
        await ctx.message.reply(f"{ctx.author.mention} Access granted, Developer!")
    else:
        await ctx.message.reply(f"{ctx.author.mention} You are NOT my developer!")

async def check_load_error(ctx: commands.Context, error: commands.CommandError):
    if isinstance(error, commands.CommandInvokeError):
        if "ExtensionNotFound" in str(error):
            await send_error_ctx(ctx, "No such cog file")
        elif "ExtensionFailed" in str(error):
            author = ctx.author
            await send_error_ctx(ctx, f"There may be a syntax or runtime error. Go check the cog file's code, {author.mention}")
        elif "ExtensionNotLoaded" in str(error): # reload
            await send_error_ctx(ctx, "Such cog file has not been loaded")
        elif "ExtensionAlreadyLoaded" in str(error):
            await send_error_ctx(ctx, "Such cog file is already loaded")
        else:
            await send_error_ctx(ctx, "WTF cog loading reloading INVOKE error!")
    elif isinstance(error, commands.MissingRequiredArgument):
        await send_error_ctx("Load what?")
    else:
        await send_error_ctx("WTF load error!!!")

# --- Slash Commands ---
"""
NOTE Discord: When started running slash commands, the bot must send a message by default in the chat by 3 seconds
"""
@bot.tree.command(name="say_main_hello", description="Say main hello to the world! {main}", guilds=GUILDS)
async def say_main(interaction: discord.Interaction):
    await interaction.response.send_message("Hello world by main slash command!")

@bot.tree.command(name="developer_eval", description="Developer only command {main}", guilds=GUILDS)
async def developer_eval_slash(interaction: discord.Interaction):
    condition = await bot.is_owner(interaction.user)
    if condition:
        await interaction.response.send_message(f"{interaction.user.mention} Access granted, Developer!", ephemeral=True)
    else:
        await interaction.response.send_message(f"{interaction.user.mention} You are not my developer!")

@bot.tree.command(name="set_default_color", description="Set the bot's default color, Developer only command {main}", guilds=GUILDS)
@app_commands.guild_only()
@helper.bot_in_guild()
async def set_default_color(interaction: discord.Interaction):
    condition = await bot.is_owner(interaction.user)
    if not condition:
        await interaction.response.send_message(f"{interaction.user.mention} You are not my developer!")
        return
    # Acknowledge that a message should be sent later (ignore the default 3 seconds)
    await interaction.response.defer(ephemeral=True)
    await set_default_role_color(interaction.guild, interaction)

# Slash command error
@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        msg_str = f"You need the following permissions: {error.missing_permissions}"
        await send_error(interaction, msg_str)
        Logger.info(msg_str)
    elif isinstance(error, app_commands.CommandOnCooldown):
        msg_str = f"Slow down! Try again in {error.retry_after:.2f}s."
        await send_error(interaction, msg_str)
        Logger.info(msg_str)
    elif isinstance(error, app_commands.CommandInvokeError):
        msg_str = "CommandInvokeError"
        await send_error(interaction, msg_str)
        Logger.info(msg_str)
        Logger.info(error)
    elif isinstance(error, helper.BotNotInGuildError):
        await send_error(interaction, error)
        Logger.warning(type(error))
        Logger.warning(error)
    else:
        # Log the error so you can see what went wrong in the console
        Logger.warning("Unhandled Slash Command Error:")
        Logger.warning(type(error))
        Logger.warning(str(error))
        await send_error(interaction, "An unexpected error occurred.")
        return
    Logger.info("Slash command error handled")


# -- When someone try to add the bot to their servers --
"""
@bot.event
async def on_guild_join(guild: discord.Guild):
    # We wait a moment to ensure the log is processed, to check the inviter
    inviter = None
    try:
        async for entry in guild.audit_logs(action=discord.AuditLogAction.bot_add, limit=1):
            inviter = entry.user
            Logger.info(f"[SERVER INVITE] {inviter.name} added the bot to guild: {guild.name} ({guild.id})")
    except Exception as e:
        Logger.warning(f"[SERVER INVITE] Error reading audit log: {e}")
        await guild.system_channel.send("Whoever added me, you did not gave me admisnistrator access, I cannot read the audit log")
    
    if inviter:
        await guild.system_channel.send(f"{inviter.mention} Hi, admin of this server {guild.name}!")
    
    # Check guild
    if guild.id not in GUILD_IDS:
        Logger.info(f"[SERVER INVITE] Unauthorized join attempt: {guild.name} ({guild.id})")
        # Check inviter
        if (inviter is not None) and (await bot.is_owner(inviter)):
            await guild.system_channel.send("Developer detected. Initializing debug mode.")
            Logger.info("[SERVER INVITE] But you are my developer")
            
            # Set default role colour
            await set_default_role_color(guild)
        else:
            await guild.system_channel.send("I should not be in this server, bye!")
            await guild.leave()
            Logger.info("[SERVER INVITE] And you are NOT my developer, so I left")
"""

# Set default role color
async def set_default_role_color(guild: discord.Guild, interaction: discord.Interaction | None = None):
    # Get the bot's own member object in this specific server
    me = guild.me
    
    # Find the "Integrated Role" 
    # This is the role that shares the bot's name and is managed by the bot
    for role in guild.roles:
        if role.managed and role.name == me.name:
            try:
                # Set the color (e.g., Blurple or a custom Hex)
                await role.edit(colour=discord.Color.from_str("#BF75DF"), reason="Auto-color on join")
                Logger.info(f"Successfully colored my role in {guild.name}")
                if interaction:
                    await interaction.followup.send(f"Successfully colored my role in {guild.name}")
            except discord.Forbidden:
                Logger.info(f"I don't have permission to edit my role in {guild.name}")
                if interaction:
                    await interaction.followup.send(f"I don't have permission to edit my role in {guild.name}")
            break
    else:
        Logger.info(f"I did not found my role in {guild.name}")
        if interaction:
            await interaction.followup.send(f"I did not found my role in {guild.name}")

# --- Keep Alive Web Server ---
if IS_CLOUD:
    app = Flask('')
    
    @app.route('/')
    def home():
        return "The bot Athica Mochi is alive and running on Cloud!"

    def run_web():
        """
        # 雲端平台會提供 PORT 變數
        port = int(os.environ.get("PORT", 8080))
        app.run(host='0.0.0.0', port=port)
        """
        # Render 會自動注入 PORT 環境變數
        port = int(os.environ.get("PORT", 10000))
        # 必須使用 0.0.0.0 才能讓外部訪問
        app.run(host='0.0.0.0', port=port)

    def keep_alive():
        t = Thread(target=run_web)
        t.start()
        Logger.info("ℹ️ 偵測到雲端環境，已啟動 Keep-alive 網頁伺服器。")
else:
    def keep_alive():
        Logger.info("ℹ️ 偵測到本地環境，跳過 Keep-alive 伺服器。")
# ----------------------------

# -- Start the bot --
async def start_bot_with_retry(bot: BotEngine, token):
    """
    帶有重試機制的啟動函數，應對 429 Too Many Requests
    """
    retry_count = 0
    max_retries = 5
    backoff = [10, 30, 60, 120, 300] # 秒

    while retry_count < max_retries:
        try:
            await bot.start(token)
            break
        except discord.errors.HTTPException as e:
            if e.status == 429:
                wait_time = backoff[min(retry_count, len(backoff)-1)]
                Logger.warning(f"⚠️ 遭到 Discord 速率限制 (429)。嘗試更換 Region 或等待 {wait_time} 秒後重試...")
                try:
                    retry_after = e.response.headers.get("Retry-After")
                    retry_after = int(retry_after)
                    Logger.warning(f"Discord 建議等待秒數：{retry_after}")
                    await asyncio.sleep(retry_after)
                except Exception as e:
                    Logger.warning("Some error happend, failed to wait for recommended seconds")
                await asyncio.sleep(wait_time)
                retry_count += 1
            else:
                Logger.warning("Some other http exception")
  
# --- Run the bot ---
async def main():
    # 執行環境判斷後的行為
    keep_alive()
    
    if IS_CLOUD:
        Logger.info("On cloud, use bot token")
        token = TOKEN
    else:
        Logger.info("Not on cloud, use test token")
        token = TEST_TOKEN
        #token = TOKEN # Run main bot on local
    
    async with bot:
        #await bot.start(token) # Must be commented off
        await start_bot_with_retry(bot, token)

if __name__ == "__main__":
    if (TOKEN is not None) or (TEST_TOKEN is not None):
        #bot.run(TOKEN) # Must be commented off
        try:
            asyncio.run(main())
        except KeyboardInterrupt:
            Logger.info("The bot has been shut down! Bye!")
    else:
        Logger.error("錯誤：找不到 DISCORD_TOKEN。請檢查 .env 檔案。")
