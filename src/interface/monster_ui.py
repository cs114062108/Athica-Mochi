from __future__ import annotations
import discord

from discord import Interaction, SelectOption, Message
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

# -- Modal --
# 1. Define the Modal
class MonsterModal(ui.Modal, title="Catch this monster!"):
    # Define the text input field
    # label is the text above the box, placeholder is the ghost text inside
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
    
    async def on_submit(self, interaction: discord.Interaction):
        # This code runs when the user clicks "Submit"
        user = interaction.user
        
        name = self.answer.value.strip()
        if len(name) > 30:
            name = name[:30] + "..."
        
        await self.view.check_name_valid(interaction, name)
        """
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
    
    def __init__(self, monster: Monster, interact: Interaction, timeout: float | None = 60):
        super().__init__(interact, timeout)
        self.monster = monster
        self.name = self.monster["name"]
        self.caught = False
    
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
        cname = self.get_cname(name)
        response_str = ""
        # Check if caught
        if self.caught:
            response_str = "The monster has already been caught!"
            Logger.info(response_str)
            await interaction.response.send_message(f"{interaction.user.mention} {response_str}")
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
    
    @ui.button(label="Catch me!", style=discord.ButtonStyle.primary)
    async def open_modal(self, interaction: discord.Interaction, button: ui.Button):
        # Use send_modal to pop the window up!
        await interaction.response.send_modal(MonsterModal(self))
    
    @override
    async def on_timeout(self):
        await super().on_timeout()
        await self.interact.channel.send(f"Timeout! No one has caught this **{self.name}**!", delete_after=1)
        Logger.info(f"Timeout! No one has caught this '{self.name}'!")
    
    @override
    async def stop(self):
        self.clear_items()
        btn = ui.Button(label="Caught!", style=discord.ButtonStyle.primary)
        self.add_item(btn)
        await super().stop()
    