from __future__ import annotations
import discord

from discord import Interaction, SelectOption, Message, TextChannel
from typing import Any, override

from discord import ui
import asyncio

# API
from src.data.api import *
# Logger
from src.utils import Logger
# View
from src.interface import AutoDisableView

# Monster
from src.data.info import MonsterInfo
from src.utils import Monster
from src.core.services import monster_manager

# -- Modal --
# 1. Define the Modal
class MonsterModal(ui.Modal, title="Catch this monster!"):
    # Define the text input field
    # label is the text above the box, placeholder is the ghost text inside
    element_text = ui.TextDisplay(
        content="This is just a monster"
    )
    hint = ui.TextInput(
        label="Hint of this monster's name",
        placeholder="Why did you delete this full hint?!",
        min_length=1,
        max_length=50,
        required=False
    )
    answer = ui.TextInput(
        label="The name of this monster",
        placeholder="Your guess...",
        min_length=1,
        max_length=50
    )
    view: MonsterView
    
    def __init__(self, view: MonsterView):
        super().__init__()
        self.view = view
        # --- Set hint default ---
        # -- Element --
        element_str: str = self.view.monster["element"]
        element_str = element_str.removeprefix("Element.")
        self.element_text.content = f"This is a **{element_str}** element monster!"
        # -- Name Hint --
        name = self.view.name
        name_slice = name[2:-1]
        self.hint.default = name.replace(name_slice, "-"*len(name_slice))
        self.answer.default = name[:2]
    
    async def on_submit(self, interaction: discord.Interaction):
        # This code runs when the user clicks "Submit"
        name = self.answer.value.strip()
        if len(name) > 30:
            name = name[:30] + "..."
        
        await self.view.check_name_valid(interaction, name)
        """
        user = interaction.user
        if self.view.is_name_valid(name):
            await interaction.response.send_message(f"{user.mention} You caught **{self.view.name}**!")
            Logger.info(f"Caught '{self.view.name}' by '{name}'")
            await self.view.stop()
        else:
            await interaction.response.send_message(f"{user.mention} Wrong name! This is not **{name}**!")
            Logger.info(f"Wrong name: {name}")
        """

# -- View --
# 2. How to trigger it from a button
class MonsterView(AutoDisableView):
    monster: Monster
    name: str
    caught: bool
    stopped: bool
    interact: Interaction | None
    channel: TextChannel | None
    
    def __init__(self, monster: Monster, interact: Interaction | None = None, channel: TextChannel | None = None, timeout: float | None = 120):
        super().__init__(interact, timeout)
        self.monster = monster
        self.name = self.monster["name"]
        self.caught = False
        self.stopped = False
        self.channel = channel
    
    @staticmethod
    def get_cname(name: str) -> str:
        cname = name.lower().strip()
        # Remove fancy unicode characters like ’ to replace to '
        cname = cname.replace("\u2019", "'")
        cname = cname.replace("\u2018", "'")
        cname = cname.replace("\u201c", '"')
        cname = cname.replace("\u201d", '"')
        # Replace ' and " and SPACE
        cname = cname.replace("'", "")
        cname = cname.replace('"', '')
        cname = cname.replace(" ", "")
        return cname
    
    def is_name_valid(self, name: str) -> bool:
        cname = self.get_cname(name)
        # Check
        name_valid = False
        if cname.lower() == self.name.lower():
            self.caught = True
            name_valid = True
        return name_valid
    
    async def check_name_valid(self, interaction: Interaction, name: str):
        """Check if guess name is valid and save the monster"""
        cname = self.get_cname(name)
        response_str = ""
        # Check if caught
        if self.caught:
            response_str = "The monster has already been caught!"
            Logger.info(response_str)
            await interaction.response.send_message(f"{interaction.user.mention} {response_str}")
            return
        # Check if stopped
        if self.stopped:
            response_str = "Time out! You shall attempt no more to catch the monster!"
            Logger.info(response_str)
            await interaction.response.send_message(f"{interaction.user.mention} {response_str}")
            return
        # Check name valid
        name_valid = False
        if self.name.lower() == cname.lower():
            self.caught = True
            name_valid = True
            await self.stop()
            response_str = f"You caught **{self.name}**!"
            Logger.info(response_str.replace("**", "'"))
        elif self.name.lower() in cname.lower():
            response_str = f"Almost! But this is not exactly **{name}**!"
            Logger.info(response_str.replace("**", "'"))
        else:
            response_str = f"Wrong name! This is not **{name}**!"
            Logger.info(response_str.replace("**", "'"))
        await interaction.response.send_message(f"{interaction.user.mention} {response_str}")
        # Save monster
        if name_valid:
            user_name = interaction.user.name
            await monster_manager.save_monster_to_worksheet(user_name, self.monster, interaction)
    
    @ui.button(label="Catch me!", style=discord.ButtonStyle.primary)
    async def open_modal(self, interaction: discord.Interaction, button: ui.Button):
        # Use send_modal to pop the window up!
        Logger.info("Try send modal")
        try:
            await interaction.response.send_modal(MonsterModal(self))
        except Exception as error:
            Logger.warning("Error sending modal")
            Logger.warning(type(error))
            Logger.warning(str(error))
            await interaction.response.send_message("Error sending modal")
    
    @override
    async def on_timeout(self):
        await super().on_timeout()
        channel = None
        if self.interact:
            channel = self.interact.channel
        elif self.channel:
            channel = self.channel
        if channel:
            await channel.send(f"Timeout! No one has caught this **{self.name}**!", delete_after=1)
        Logger.info(f"Timeout! No one has caught this '{self.name}'!")
        self.stopped = True
    
    @override
    async def stop(self):
        self.stopped = True
        self.clear_items()
        btn = ui.Button(label="Caught!", style=discord.ButtonStyle.primary)
        self.add_item(btn)
        await super().stop()
    