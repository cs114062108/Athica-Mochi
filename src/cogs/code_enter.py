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
from src.interface import CodeEnterView, GuildCodeEnterView

import random
import asyncio

class CodeEnterCog(commands.Cog):
    bot: commands.Bot

    def __init__(self, bot: commands.Bot):
        self.bot = bot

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
        code_enter_view = GuildCodeEnterView(code, inviter, guild, timeout=timeout)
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
        code_enter_view = GuildCodeEnterView(code, inviter, guild, ctx.channel, timeout=60)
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


async def setup(bot: commands.Bot):
    await bot.add_cog(CodeEnterCog(bot))
