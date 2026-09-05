from __future__ import annotations

import discord
from discord.ext import commands
from discord import app_commands
from typing import Optional

import json

# Time counting
import time

# Gemini
from src.core.gemini_service import GeminiAI
from src.core.gemini_toolbox import GeminiToolbox

# Family
from src.core.services import spread_manager, family_manager

# API
from src.data.api import *
# Logger
from src.utils import Logger
# Helper
from src.utils import helper

class FamilyCog(commands.Cog):
    bot: commands.Bot

    def __init__(self, bot: commands.Bot):
        self.bot = bot
    
    # --- Events ---
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        """Use gemini API directly in chat in some condition"""
        # Not the bot itself
        if message.author == self.bot.user:
            return
        
        # Not another bot
        if message.author.bot:
            return
        
        in_dm = not message.guild
        in_agent_channel = family_manager.message_in_agent_channel(message)
        not_prefix = not message.content.startswith('!')
        condition = (in_dm or in_agent_channel) and not_prefix
        if condition:
            await self.call_chat(message)

    # -- Helpers --
    async def call_chat(self, message: discord.Message):
        # Message should not be empty
        if not message.content:
            return
        
        user = message.author
        prompt = message.content
        user_id = str(user.id)
        async with message.channel.typing():
            response_text = await GeminiAI.get_response(user, prompt)
            response_text += f"\n\n-# Powered by `{GeminiAI.get_user_model_name(user_id)}`"
            await message.reply(response_text)
    
    # --- App commands --
    @app_commands.command(name="set_agent_target_channel", description="Set a channel for the AI agent in your guild")
    @helper.maybe_guilds
    @app_commands.guild_only()
    @helper.bot_in_guild()
    async def set_agent_target_channel(self, interaction: discord.Interaction):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        # Check admin
        if not interaction.user.guild_permissions.administrator:
            await interaction.followup.send("You must be an admin to run this command", ephemeral=True) # sent only to the user
            return
        
        guild_id = interaction.guild_id
        channel_id = interaction.channel_id
        if not family_manager.agent_channel_id_map.get(guild_id):
            await family_manager.set_agent_target_channel(guild_id, channel_id)
            await interaction.followup.send("Now the AI agent will response message in this channel of the server!")
        else:
            await interaction.followup.send("Agent channel in this server has already been set!")
    
    @app_commands.command(name="check_agent_target_channel", description="Check if a channel in a server is the agent target channel")
    @app_commands.guild_only()
    @helper.maybe_guilds
    @helper.bot_in_guild()
    async def check_agent_target_channel(self, interaction: discord.Interaction):
        guild_id = interaction.guild_id
        channel_id = interaction.channel_id
        target_channel_id = family_manager.agent_channel_id_map.get(guild_id)
        if target_channel_id:
            if channel_id == target_channel_id:
                await interaction.response.send_message("Yes, this is the target agent channel of this server!")
            else:
                await interaction.response.send_message("No, this is not the target agent channel of this server!")
        else:
            await interaction.response.send_message("The agent target channel of the server has not been set yet!")
    
    @app_commands.command(name="check_groceries", description="Check all the groceries the AI Agent recorded")
    @helper.maybe_guilds
    async def check_groceries(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=(interaction.guild is not None))

        # Check owner
        if not (await self.bot.is_owner(interaction.user)):
            await interaction.followup.send("No, you are not my owner!")
            return

        groceries_dict = family_manager.items_dict
        groceries_dict_text = json.dumps(groceries_dict, indent=2, ensure_ascii=False)
        output_text = "All groceries recorded by Gemini AI:\n"
        output_text += f"```\n{groceries_dict_text}\n```"
        await interaction.followup.send(output_text)

    @app_commands.command(name="add_groceries", description="Add or remove grocery from the list")
    @helper.maybe_guilds
    async def add_groceries(self, interaction: discord.Interaction, item_name: str, amout: int):
        await interaction.response.defer(ephemeral=(interaction.guild is not None))

        # Check owner
        if not (await self.bot.is_owner(interaction.user)):
            await interaction.followup.send("No, you are not my owner!")
            return

        succeed, final_amout = family_manager.add_or_use_item(item_name, amout)
        await interaction.followup.send(f"{'Succeeded' if succeed else 'Failed'}, the final amout of '{item_name}' is {final_amout}")


async def setup(bot: commands.Bot):
    await bot.add_cog(FamilyCog(bot))
