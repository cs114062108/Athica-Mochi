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
        channel = member.guild.system_channel
        await channel.send(f"Greetings, **{member.display_name}**! Welcome to this server!")
    
    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        Logger.info(f"{member.name} just leaved! Boo hoo!")
        channel = member.guild.system_channel
        await channel.send(f"Goodbye, **{member.display_name}**! See you very soon!")
    
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author == self.bot.user:
            return
        
        if not message.author.bot:
            if self.bot.user.mentioned_in(message):
                await message.reply(f"{message.author.mention}, did you just call me?")
    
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
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def say_hello(self, interaction: discord.Interaction):
        await interaction.response.send_message("Hello world by a slash command from a cog!")

    @app_commands.command(name="send_text", description="Send some text! [greetings]")
    @app_commands.describe(text="Text to show")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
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
