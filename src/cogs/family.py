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
from src.utils import MemberData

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
        is_member = family_manager.check_member(message.author) or await self.bot.is_owner(message.author)
        not_prefix = not message.content.startswith('!')
        condition = (in_dm or in_agent_channel) and not_prefix
        if condition:
            if is_member:
                await self.call_chat(message)
            elif in_agent_channel:
                await message.reply("Sorry, you are not an member of the family or my owner!")

    # -- Helpers --
    async def call_chat(self, message: discord.Message):
        # Message should not be empty
        if not message.content:
            return
        
        user = message.author
        prompt = message.content
        async with message.channel.typing():
            response_text = await GeminiAI.get_response(user, prompt)
            response_text += f"\n\n-# Powered by `{GeminiAI.get_user_model_name(user.name)}`"
            await message.reply(response_text)
    
    # --- App commands --
    @app_commands.command(name="add_family_member", description="Add a user to the family members")
    @app_commands.describe(user="The user you want to add as a family member", role="The role name of the family member")
    @helper.maybe_guilds
    async def add_family_member(self, interaction: discord.Interaction, user: discord.User, role: str):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()

        # Check bot
        if user.bot:
            await interaction.followup.send(f"{user.mention} is a bot. You cannot add a bot as a family member!")
            return
        
        # Check if inviter is member or owner
        inviter = interaction.user
        is_member = await self.bot.is_owner(inviter) or family_manager.check_member(inviter)
        if not is_member:
            await interaction.followup.send(f"{inviter.mention} You has to be a family member or my owner to add other members!")
            return

        user_is_member = family_manager.check_member(user)
        if user_is_member:
            member_dat = family_manager.get_member_data_by_id(user.id)
            role_name = member_dat["id"]
            await interaction.followup.send(f"{user.mention} is already has the family member role **{role_name}**!")
            return

        # Prepare member data
        member_dat = await family_manager.add_member(interaction, user, role)

        output_text = f"{user.mention} "
        output_text += f"is added as the family member **{role}**:\n"
        member_dat_text = json.dumps(member_dat, indent=2, ensure_ascii=False)
        output_text += f"```\n{member_dat_text}\n```"

        await interaction.followup.send(output_text)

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
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def check_groceries(self, interaction: discord.Interaction):
        in_guild = interaction.guild is not None
        is_agent_channel = in_guild and family_manager.interact_in_agent_channel(interaction)
        ephemeral = in_guild and (not is_agent_channel)
        await interaction.response.defer(ephemeral=ephemeral)

        # Check owner or family member
        is_owner = await self.bot.is_owner(interaction.user)
        is_member = family_manager.check_member(interaction.user)
        if not (is_owner or is_member):
            await interaction.followup.send("No, you are not a family member or my owner!")
            return

        groceries_dict = family_manager.items_dict
        groceries_dict_text = json.dumps(groceries_dict, indent=2, ensure_ascii=False)
        output_text = "All groceries recorded by Gemini AI:\n"
        output_text += f"```\n{groceries_dict_text}\n```"
        await interaction.followup.send(output_text)

    @app_commands.command(name="add_groceries", description="Add or remove grocery from the list")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def add_groceries(self, interaction: discord.Interaction, item_name: str, amout: int):
        in_guild = interaction.guild is not None
        is_agent_channel = in_guild and family_manager.interact_in_agent_channel(interaction)
        ephemeral = in_guild and (not is_agent_channel)
        await interaction.response.defer(ephemeral=ephemeral)

        # Check owner or family member
        is_owner = await self.bot.is_owner(interaction.user)
        is_member = family_manager.check_member(interaction.user)
        if not (is_owner or is_member):
            await interaction.followup.send("No, you are not a family member or my owner!")
            return

        succeed, final_amout = family_manager.add_or_use_item(item_name, amout)
        await interaction.followup.send(f"{'Succeeded' if succeed else 'Failed'}, the final amout of '{item_name}' is {final_amout}")


async def setup(bot: commands.Bot):
    await bot.add_cog(FamilyCog(bot))
