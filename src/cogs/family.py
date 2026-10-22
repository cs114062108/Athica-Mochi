from __future__ import annotations

import discord
from discord.ext import commands, tasks
from discord import app_commands
from typing import Optional, Literal

import json

# Time counting
import time

# Gemini
from src.core.gemini_service import GeminiAI
from src.core.gemini_toolbox import GeminiToolbox

# Family
from src.core.services import spread_manager, family_manager
from src.utils import MemberData

# View
from src.interface import CodeEnterView, InteractDeferCodeEnterView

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
        
        # -- Start Background Tasks --
        self.save_groceries_task.start()
        self.save_notes_task.start()
    
    # --- Background tasks ---
    def cog_unload(self):
        # Stop the tasks if the Cog is unloaded to prevent memory leaks
        self.save_groceries_task.cancel()
        self.save_notes_task.cancel()
    
    @tasks.loop(minutes=5.0)
    async def save_groceries_task(self):
        # Check if grocery is updated
        if not family_manager.grocery_updated:
            return
        
        # Check if is on cloud
        if not IS_CLOUD:
            return
        
        Logger.info("Groceries updated, auto saving to spread:")
        
        saved = False
        succeed = False
        try:
            saved = await family_manager.save_all_grocery_to_spread()
            succeed = True
        except Exception as error:
            Logger.warning(f"Error saving grocery to spread: {error}")
            Logger.warning(f"{error.__class__.__name__}: {error}")
        
        if succeed:
            if saved:
                Logger.info("Grocery succeeded saved to spread!")
            else:
                Logger.info("Already up to date, nothing to be saved!")
        else:
            Logger.warning("Failed to save grocery to spread!")
    
    @save_groceries_task.before_loop
    async def before_save_groceries_task(self):
        # Very important: Wait until the bot is logged in before starting
        Logger.info("Grocery task waiting for ready!")
        await self.bot.wait_until_ready()
        Logger.info("Ready for grocery task!")
    
    @tasks.loop(minutes=5.0)
    async def save_notes_task(self):
        # Check if notes is updated
        if not family_manager.notes_updated:
            return
        
        # Check if is on cloud
        if not IS_CLOUD:
            return
        
        Logger.info("Notes updated, auto saving to spread:")
        
        saved = False
        succeed = False
        try:
            saved = await family_manager.save_all_notes_to_spread()
            succeed = True
        except Exception as error:
            Logger.warning(f"Error saving notes to spread: {error}")
            Logger.warning(f"{error.__class__.__name__}: {error}")
        
        if succeed:
            if saved:
                Logger.info("Notes succeeded saved to spread!")
            else:
                Logger.info("Already up to date, nothing to be saved!")
        else:
            Logger.warning("Failed to save notes to spread!")
    
    @save_notes_task.before_loop
    async def before_save_notes_task(self):
        # Very important: Wait until the bot is logged in before starting
        Logger.info("Notes task waiting for ready!")
        await self.bot.wait_until_ready()
        Logger.info("Ready for notes task!")
    
    # --- App commands --
    # -- Member --
    @helper.family_member_only
    @app_commands.command(name="add_family_member", description="Add a user to the family members")
    @app_commands.describe(user="The user you want to add as a family member", role="The role name of the family member")
    @app_commands.guild_only()
    @helper.maybe_guilds
    @helper.bot_in_guild()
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
        inviter_member_dat = family_manager.get_member_data_by_id(inviter.id)

        # Check if the user to add is already a member
        user_is_member = family_manager.check_member(user)
        if user_is_member:
            member_dat = family_manager.get_member_data_by_id(user.id)
            role_name = member_dat["role"]
            await interaction.followup.send(f"{user.mention} already has the family member role **{role_name}**!")
            return
        
        # Check if the member role already exists
        role_member = family_manager.get_role_member(role)
        if role_member:
            await interaction.followup.send(f"The role **{role}** is already owned by {role_member.mention}!")
            return

        # -- Code confirm --
        # Generate code and DM it
        code = family_manager.gen_code()
        if inviter_member_dat:
            inviter_role = inviter_member_dat["role"]
            text = f"Hi, member **{inviter_role}** of the family!" + '\n'
        else:
            text = f"Hi, my owner {inviter.display_name}!"
        await inviter.send(text)
        code_text = f"Here is the code:" + '\n'
        code_text += f"||```\n{code}\n```||"
        dm_message = await inviter.send(code_text)
        
        # Send code enter view
        timeout = 60
        Logger.info("[FAMILY INVITE] Sending view...")
        code_enter_view = InteractDeferCodeEnterView(interaction, code, inviter, timeout=timeout)
        msg_text = f"{inviter.mention}, please verify your action.\n"
        msg_text += f"Once added {user.mention} as a family member,\n"
        msg_text += f"## **it CANNOT be undone**!\n\n"
        msg_text += f"Enter the code I messaged you here in `{timeout}` seconds:"
        await code_enter_view.send(msg_text)
        Logger.info("[FAMILY INVITE] View sent!")
        
        # Wait for code
        await code_enter_view.wait() # wait until view is interacted or timeouted)
        if code_enter_view.granted:
            await interaction.channel.send("Permission confirmed!")
            Logger.info("[FAMILY INVITE] Permission confirmed")
            code_text = f"Code confirmed!" + '\n'
        else:
            await interaction.channel.send("Timeout! Bye!")
            Logger.info("[FAMILY INVITE] Timeout, bye!")
            await interaction.channel.send("Looks like you couldn't make up your mind yet!")
            Logger.info("[FAMILY INVITE] Code expired")
            code_text = f"Code expired!" + '\n'
        code_text += f"||```\n{code}\n```||"
        await dm_message.edit(content=code_text)
        
        if not code_enter_view.granted:
            return
        
        # Family Manager add member
        member_dat = await family_manager.add_member(interaction, user, role, inviter)

        output_text = f"{user.mention} "
        output_text += f"is added as the family member **{role}**:\n"
        member_dat_text = json.dumps(member_dat, indent=2, ensure_ascii=False)
        output_text += f"```json\n{member_dat_text}\n```"

        await interaction.channel.send(output_text)
    
    @helper.family_member_only
    @app_commands.command(name="check_family_member", description="Check if a user is a family member")
    @app_commands.describe(user="The user you want to check")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def check_family_member(self, interaction: discord.Interaction, user: discord.User):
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
        
        # Check if the user to check is a member
        user_is_member = family_manager.check_member(user)
        if user_is_member:
            member_dat = family_manager.get_member_data_by_id(user.id)
            role_name = member_dat["role"]
            output_text = f"Yes, {user.mention} has the family member role **{role_name}**:\n"
            member_dat_text = json.dumps(member_dat, indent=2, ensure_ascii=False)
            output_text += f"```json\n{member_dat_text}\n```"
            await interaction.followup.send(output_text)
        else:
            await interaction.followup.send(f"No, {user.mention} is not an family member!")

    @helper.family_member_only
    @app_commands.command(name="member_role_name_map", description="Get the mapping of member display names and roles")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def get_member_name_role_map(self, interaction: discord.Interaction):
        in_guild = interaction.guild is not None
        is_agent_channel = in_guild and family_manager.interact_in_agent_channel(interaction)
        ephemeral = in_guild and (not is_agent_channel)
        await interaction.response.defer(ephemeral=ephemeral)
        
        # Check owner or family member
        requester = interaction.user
        is_owner = await self.bot.is_owner(requester)
        is_member = family_manager.check_member(requester)
        if not (is_owner or is_member):
            await interaction.followup.send("No, you are not a family member or my owner!")
            return
        requester_member_dat = family_manager.get_member_data_by_id(requester.id)
        requester_role = requester_member_dat.get("role") or "Owner"

        # Get the member role name map
        member_role_name_map = family_manager.get_role_display_name_map()
        map_str = json.dumps(member_role_name_map, indent=2, ensure_ascii=False)
        output_text = f"{requester.mention}, member **{requester_role}** of the family, here is the family role display name map:"
        output_text += f"```json\n{map_str}\n```"
        await interaction.followup.send(output_text)
    
    # -- Groceries --
    @helper.family_member_only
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

        groceries_dict = family_manager.grocery_dict
        groceries_dict_text = json.dumps(groceries_dict, indent=2, ensure_ascii=False)
        output_text = "All groceries recorded by Gemini AI:\n"
        output_text += f"```json\n{groceries_dict_text}\n```"
        await interaction.followup.send(output_text)

    async def item_name_auto_complete(self, interaction: discord.Interaction, current: str):
        # Filter the list based on what the user has typed so far (current)
        return [
            app_commands.Choice(name=item_name, value=item_name)
            for item_name in family_manager.grocery_dict.keys() if current.lower() in item_name.lower()
        ][:25] # Always slice to 25!
    
    @helper.family_member_only
    @app_commands.command(name="add_grocery", description="Add or remove specific amount of a grocery item from the data")
    @app_commands.describe(item_name="The name of the item", amount="The amount of the item", unit="Optional, the unit of the item")
    @app_commands.autocomplete(item_name=item_name_auto_complete)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def add_grocery(self, interaction: discord.Interaction, item_name: str, amount: int,
                          unit: Optional[str] = None):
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
        
        update_time = str(interaction.created_at)
        member = interaction.user
        member_role = member.display_name
        if is_member:
            member_dat = family_manager.get_member_data_by_id(member.id)
            member_role = member_dat["role"]
        amount = float(amount) # To simulate that it is the AI Agent that added it
        succeed, final_amount = family_manager.add_or_use_item(item_name, amount, user_name=member_role, unit=unit)
        await interaction.followup.send(f"{'Succeeded' if succeed else 'Failed'}, the final amount of '{item_name}' is {final_amount}")
    
    @helper.family_member_only
    @app_commands.command(name="clear_grocery", description="Set the amount of a grocery data to zero")
    @app_commands.describe(item_name="The name of the item")
    @app_commands.autocomplete(item_name=item_name_auto_complete)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def clear_grocery(self, interaction: discord.Interaction, item_name: str):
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
        
        update_time = str(interaction.created_at)
        member = interaction.user
        member_role = member.display_name
        if is_member:
            member_dat = family_manager.get_member_data_by_id(member.id)
            member_role = member_dat["role"]
        
        succeed, prev_amount = family_manager.clear_item(item_name, user_name=member_role)
        if succeed:
            await interaction.followup.send(f"Succeeded, you ({member_role}) have cleared the previous {prev_amount} '{item_name}'")
        else:
            if prev_amount == -1:
                await interaction.followup.send(f"Failed, the item '{item_name}' does not exist!")
            else:
                await interaction.followup.send(f"Failed, the amount of '{item_name}' is already {prev_amount}!")
    
    @helper.family_member_only
    @app_commands.command(name="delete_grocery", description="Delete a grocery completely from the data")
    @app_commands.describe(item_name="The name of the item")
    @app_commands.autocomplete(item_name=item_name_auto_complete)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def delete_grocery(self, interaction: discord.Interaction, item_name: str):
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
        
        update_time = str(interaction.created_at)
        member = interaction.user
        member_role = member.display_name
        if is_member:
            member_dat = family_manager.get_member_data_by_id(member.id)
            member_role = member_dat["role"]
        
        succeed, prev_amount = family_manager.delete_item(item_name, user_name=member_role)
        if succeed:
            await interaction.followup.send(f"Succeeded, you ({member_role}) have removed the previous {prev_amount} '{item_name}' from the data!")
        else:
            await interaction.followup.send(f"Failed, the item '{item_name}' does not exist!")
    
    @helper.family_member_only
    @app_commands.command(name="save_groceries", description="Save all the groceries to spreadsheet")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def save_groceries_to_spread(self, interaction: discord.Interaction):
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
        
        saved = False
        succeed = False
        try:
            saved = await family_manager.save_all_grocery_to_spread()
            succeed = True
        except Exception as error:
            Logger.warning(f"Error saving grocery to spread: {error}")
            Logger.warning(f"{error.__class__.__name__}: {error}")
        
        if succeed:
            if saved:
                await interaction.followup.send("Grocery succeeded saved to spread!")
            else:
                await interaction.followup.send("Already up to date, nothing to be saved!")
        else:
            await interaction.followup.send("Failed to save grocery to spread!")
    
    @helper.family_member_only
    @app_commands.command(name="read_groceries_from_spread", description="Read the grocery datas stored in spreadsheet")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def read_groceries_from_spread(self, interaction: discord.Interaction):
        in_guild = interaction.guild is not None
        is_agent_channel = in_guild and family_manager.interact_in_agent_channel(interaction)
        ephemeral = in_guild and (not is_agent_channel)
        await interaction.response.defer(ephemeral=ephemeral)
        
        # Check owner or family member
        requester = interaction.user
        is_owner = await self.bot.is_owner(requester)
        is_member = family_manager.check_member(requester)
        if not (is_owner or is_member):
            await interaction.followup.send("No, you are not a family member or my owner!")
            return
        
        member_dat = family_manager.get_member_data_by_id(requester.id)
        member_role = member_dat["role"]
        
        # Get grocey data
        grocery_dats = await family_manager.read_all_grocery_from_spread()
        grocery_dats_text = json.dumps(grocery_dats, indent=2, ensure_ascii=False)
        
        output_text = f"{requester.mention}, member **{member_role}** of the family, here are the grocery datas stored in spreadsheet:\n"
        output_text += f"```json\n{grocery_dats_text}\n```"
        await interaction.followup.send(output_text)
    
    # -- Notes --
    @helper.family_member_only
    @app_commands.command(name="add_note", description="Add a note to the data")
    @app_commands.describe(content="The content of the note")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def add_note(self, interaction: discord.Interaction, content: str):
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
        
        update_time = str(interaction.created_at)
        member = interaction.user
        member_role = member.display_name
        if is_member:
            member_dat = family_manager.get_member_data_by_id(member.id)
            member_role = member_dat["role"]
        
        note = family_manager.add_note(name=member_role, content=content)
        note_str = json.dumps(note, indent=2, ensure_ascii=False)
        await interaction.followup.send(f"Added note:\n" + f"```json\n{note_str}\n```")
    
    @helper.family_member_only
    @app_commands.command(name="edit_last_note", description="Edit the last note written")
    @app_commands.describe(content="The content of the note")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def edit_last_note(self, interaction: discord.Interaction, content: str):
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
        
        update_time = str(interaction.created_at)
        member = interaction.user
        member_role = member.display_name
        if is_member:
            member_dat = family_manager.get_member_data_by_id(member.id)
            member_role = member_dat["role"]
        
        note = {"name": member_role, "content": content}
        note_str = json.dumps(note, indent=2, ensure_ascii=False)
        succeed, prev_note = family_manager.edit_last_note(name=member_role, content=content)
        prev_note_str = json.dumps(prev_note, indent=2, ensure_ascii=False) if prev_note else ""
        if succeed:
            await interaction.followup.send(
                f"Succeeded, you ({member_role}) have edited the previous last note" + "\n"
                f"* Previous:\n" + f"```json\n{prev_note_str}```" + "\n"
                f"* Current:\n" + f"```json\n{note_str}```"
            )
        else:
            if prev_note is None:
                await interaction.followup.send(f"Failed, there are no previous notes!")
            else:
                await interaction.followup.send(f"Failed, the last note is not updated!\n" + f"```json\n{note_str}```")
    
    @helper.family_member_only
    @app_commands.command(name="check_notes", description="Check all the notes written to the data")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def check_notes(self, interaction: discord.Interaction):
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

        notes = family_manager.notes
        notes_text = json.dumps(notes, indent=2, ensure_ascii=False)
        output_text = "All notes recorded by Gemini AI:\n"
        output_text += f"```json\n{notes_text}\n```"
        await interaction.followup.send(output_text)
    
    @helper.family_member_only
    @app_commands.command(name="save_notes", description="Save all the notes written in the data to spreadsheet")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def save_notes_to_spread(self, interaction: discord.Interaction):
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
        
        saved = False
        succeed = False
        try:
            saved = await family_manager.save_all_notes_to_spread()
            succeed = True
        except Exception as error:
            Logger.warning(f"Error saving notes to spread: {error}")
            Logger.warning(f"{error.__class__.__name__}: {error}")
        
        if succeed:
            if saved:
                await interaction.followup.send("Notes succeeded saved to spread!")
            else:
                await interaction.followup.send("Already up to date, nothing to be saved!")
        else:
            await interaction.followup.send("Failed to save notes to spread!")
    
    @helper.family_member_only
    @app_commands.command(name="read_notes_from_spread", description="Read all the notes written in the spreadsheet")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def read_notes_from_spread(self, interaction: discord.Interaction):
        in_guild = interaction.guild is not None
        is_agent_channel = in_guild and family_manager.interact_in_agent_channel(interaction)
        ephemeral = in_guild and (not is_agent_channel)
        await interaction.response.defer(ephemeral=ephemeral)
        
        # Check owner or family member
        requester = interaction.user
        is_owner = await self.bot.is_owner(requester)
        is_member = family_manager.check_member(requester)
        if not (is_owner or is_member):
            await interaction.followup.send("No, you are not a family member or my owner!")
            return
        
        member_dat = family_manager.get_member_data_by_id(requester.id)
        member_role = member_dat["role"]
        
        # Get grocey data
        notes_dat = await family_manager.read_all_notes_from_spread()
        notes_dat_text = json.dumps(notes_dat, indent=2, ensure_ascii=False)
        
        output_text = f"{requester.mention}, member **{member_role}** of the family, here are the notes written in spreadsheet:\n"
        output_text += f"```json\n{notes_dat_text}\n```"
        await interaction.followup.send(output_text)


async def setup(bot: commands.Bot):
    await bot.add_cog(FamilyCog(bot))
