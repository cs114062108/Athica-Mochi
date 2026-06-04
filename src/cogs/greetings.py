import discord
from discord.ext import commands, tasks
from discord import app_commands
from discord import User, Member

# API
from src.data.api import *
# Logger
from src.utils import Logger
# Helper
from src.utils import helper

# View
from src.interface import CodeEnterView

import random
import asyncio

class Greetings(commands.Cog):
    bot: commands.Bot
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        
    # --- Event ---
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        Logger.info(f"{member.name} just joined!")
        #channel = self.bot.get_channel(WELCOME_CHANNEL_ID)
        channel = member.guild.system_channel
        await channel.send(f"Greetings, **{member.display_name}**! Welcome to this server!")
    
    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        Logger.info(f"{member.name} just leaved! Boo hoo!")
        #channel = self.bot.get_channel(WELCOME_CHANNEL_ID)
        channel = member.guild.system_channel
        await channel.send(f"Goodbye, **{member.display_name}**! See you very soon!")
    
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author == self.bot.user:
            return
        
        if not message.author.bot:
            if self.bot.user.mentioned_in(message):
                await message.reply(f"{message.author.mention}, did you just call me?")
    
    # -- When someone try to add the bot to their servers --
    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild):
        # We wait a moment to ensure the log is processed, to check the inviter
        inviter = None
        try:
            async for entry in guild.audit_logs(action=discord.AuditLogAction.bot_add, limit=1):
                inviter = entry.user
                Logger.info(f"[SERVER INVITE] {inviter.name} added the bot to guild: {guild.name} ({guild.id})")
        except Exception as e:
            Logger.warning(f"[SERVER INVITE] Error reading audit log: {e}")
        
        if not inviter:
            await guild.system_channel.send("Whoever added me, you did not gave me admisnistrator access, I cannot read the audit log")
            await guild.system_channel.send("I should not be in this server, bye!")
            await guild.leave()
            Logger.info("[SERVER INVITE] I should not be in this server, bye!")
            return
        
        await guild.system_channel.send(f"{inviter.mention} Hi, admin of this server `{guild.name}`!")
        
        # Check guild
        if guild.id not in GUILD_IDS:
            Logger.info(f"[SERVER INVITE] Unauthorized join attempt: {guild.name} ({guild.id})")
            # Check inviter is owner or not
            if (await self.bot.is_owner(inviter)):
                await guild.system_channel.send("Developer detected. Initializing debug mode.")
                Logger.info("[SERVER INVITE] But you are my developer")
        
        # Generate code and DM it
        code = self.gen_code()
        text = f"Hi, admin of the server `{guild.name}`" + '\n'
        await inviter.send(text)
        code_text = f"Here is the code:" + '\n'
        code_text += f"||```\n{code}\n```||"
        dm_message = await inviter.send(code_text)
        
        # Wait for code
        timeout = 60
        Logger.info("[SERVER INVITE] Sending view...")
        code_enter_view = CodeEnterView(code, inviter, guild, timeout=timeout)
        await code_enter_view.send(f"Enter the code I messaged you here in `{timeout}` seconds:")
        Logger.info("[SERVER INVITE] View sent!")
        #await asyncio.sleep(60)
        await code_enter_view.wait() # wait until view is interacted or timeouted
        if code_enter_view.granted:
            await guild.system_channel.send("Permission confirmed!")
            Logger.info("[SERVER INVITE] Permission confirmed")
            code_text = f"Code confirmed!" + '\n'
        else:
            await guild.system_channel.send("Timeout! Bye!")
            Logger.info("[SERVER INVITE] Timeout, bye!")
            await guild.system_channel.send("Looks like I shouldn't be in this server!")
            await guild.leave()
            Logger.info("[SERVER INVITE] Bot left the server")
            code_text = f"Code expired!" + '\n'
        code_text += f"||```\n{code}\n```||"
        await dm_message.edit(content=code_text)
    
    @commands.command()
    async def codetest(self, ctx: commands.Context):
        """code generate enter test"""
        inviter = ctx.author
        guild = ctx.guild
        if not (await self.bot.is_owner(inviter)):
            await ctx.send("No, I refuse")
            return
        
        await ctx.send("-- Test Begin --")
        await ctx.send(f"{inviter.mention} Hi, member of this server `{guild.name}`!")
        await inviter.send("-- Test Begin --")
        Logger.info("-- Test Begin --")
        
        # Generate code and DM it
        code = self.gen_code()
        text = f"Hi, admin of the server `{guild.name}`" + '\n'
        await inviter.send(text)
        code_text = f"Here is the code:" + '\n'
        code_text += f"||```\n{code}\n```||"
        dm_message = await inviter.send(code_text)
        
        # Wait for code
        Logger.info("Sending view...")
        code_enter_view = CodeEnterView(code, inviter, guild, ctx.channel, timeout=60)
        #time = ctx.interaction.created_at.strftime("%M:%S")
        #await ctx.send(f"Submitted time: {time}")
        await code_enter_view.send("Enter the code I messaged you here:")
        Logger.info("View sent!")
        #await asyncio.sleep(60)
        await code_enter_view.wait() # wait until view is interacted or timeouted
        if code_enter_view.granted:
            await ctx.send("Permission confirmed!")
            code_text = f"Code confirmed!" + '\n'
        else:
            await ctx.send("Timeout! Bye!")
            code_text = f"Code expired!" + '\n'
        code_text += f"||```\n{code}\n```||"
        await dm_message.edit(content=code_text)
        
        Logger.info("-- Test End --")
        await inviter.send("-- Test End --")
        await ctx.send("-- Test End --")
     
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
    # -- When someone try to add the bot to their servers --
    
    # --- Prefix Commands ---
    @commands.command()
    async def ping(self, ctx: commands.Context):
        """basic testing ping pong command"""
        await ctx.send('Pong!')
    
    @commands.command()
    async def hello(self, ctx: commands.Context):
        """bot say hello"""
        await ctx.send("Hello, I am the discord bot!")
    
    # --- Slash Commands ---
    @app_commands.command(name="hello", description="Say hello to the world! [greetings]")
    @helper.maybe_guilds
    async def say_hello(self, interaction: discord.Interaction):
        await interaction.response.send_message("Hello world by a slash command from a cog!")

    @app_commands.command(name="send_text", description="Send some text! [greetings]")
    @app_commands.describe(text="Text to show")
    @helper.maybe_guilds
    async def send_text(self, interaction: discord.Interaction, text: str):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        await interaction.followup.send(text)
    
    @app_commands.command(name="send_text_to_channel", description="Send some text to channel! [greetings]")
    @app_commands.describe(text="Message text to send", delete_after="Delete after seconds")
    @helper.maybe_guilds
    @helper.bot_in_guild()
    async def send_text_channel(self, interaction: discord.Interaction, text: str, delete_after: int = 0):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer(ephemeral=True)
        
        if delete_after > 0:
            Logger.info(f"Will delete after {delete_after}")
            await interaction.channel.send(text, delete_after=delete_after)
        else:
            await interaction.channel.send(text)
        
        await interaction.followup.send("Message sent!")


async def setup(bot: commands.Bot):
    await bot.add_cog(Greetings(bot))
