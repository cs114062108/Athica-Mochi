from __future__ import annotations
import discord

from discord import Interaction, SelectOption, Message
from typing import Any

from discord import ui
import asyncio

# API
from src.data.api import *
# Logger
from src.utils import Logger
# View
from src.interface import AutoDisableView

# -- Views --
class SubmissionButtonsView(AutoDisableView):
    value: bool | None
    
    def __init__(self, interact: Interaction, timeout: float | None = 180):
        #super().__init__(timeout=None) # make buttons never expire
        super().__init__(interact, timeout)
        self.value = None
    
    @ui.button(label="Submit", style=discord.ButtonStyle.red, emoji="🔝")
    async def submit(self, interaction: Interaction, button: discord.ui.Button):
        await interaction.response.send_message("Thank you for submitting", ephemeral=False)
        self.value = True
        #self.stop() # ui.View.stop() is not async
        await self.stop() # but AutoDisableView(ui.View).stop() is
    
    @ui.button(label="You should submit", style=discord.ButtonStyle.blurple, emoji="⬇️")
    async def shouldsubmit(self, interaction: Interaction, button: discord.ui.Button):
        await interaction.response.send_message("There is only one option and that is to submit", ephemeral=False)
        self.value = False
        #self.stop()
        await self.stop()
    

class SubmissionDropdown(ui.Select):
    def __init__(self):
        options: list[SelectOption] = [
            discord.SelectOption(label="Submit", value="0", description="Submit to the channel"),
            discord.SelectOption(label="DoSubmit", value="1", description="You have to Submit to the channel"),
            discord.SelectOption(label="MustSubmit", value="2", description="You MUST Submit to the channel")
        ]
        super().__init__(placeholder="Submit options:", min_values=1, max_values=1, options=options)
        
    async def callback(self, interaction: Interaction):
        # To Change placeholder to select
        selected_label = next(option.label for option in self.options if option.value == self.values[0])
        
        # Change to selected
        self.placeholder = f"Current: {selected_label}"
        Logger.info(self.placeholder)
        await interaction.response.edit_message(view=self.view)

        # Selected
        match (self.values[0]):
            case "0":
                await interaction.followup.send("Thank you for submitting")
            case "1":
                await interaction.followup.send("Thank you for double submitting")
            case "2":
                await interaction.followup.send("Thank you for triple submitting")
        
        # Wait 5 seconds and reset it
        #await asyncio.sleep(5)
        #self.placeholder = "Submit options:"
        #await interaction.edit_original_response(view=self.view)

class SubmissionDropdownView(AutoDisableView):
    def __init__(self, interact: Interaction, timeout: float | None = 180):
        super().__init__(interact, timeout)
        self.add_item(SubmissionDropdown())

       
class ArrayButtonsView(AutoDisableView):
    def __init__(self, items_list: tuple | list, interact: Interaction, timeout: float | None = 180):
        super().__init__(interact, timeout)
        
        count = 0
        for item_name in items_list:
            # Count
            count += 1
            if count >= 25:
                Logger.info(f"Lenth of array {len(items_list)} >= 25, exceeded items dropped.")
                return
            
            # Create a button instance for each item
            #label = f"Select {item_name}"
            label = f"[{item_name}]"
            
            button = discord.ui.Button(
                label=label,
                style=discord.ButtonStyle.primary,
                custom_id=item_name # Use this to identify which button was clicked
            )
            
            # Point the button's click event to our callback function
            button.callback = self.button_callback
            
            # Add the button to the view
            self.add_item(button) # Maximum 25-1=24 items

    async def button_callback(self, interaction: discord.Interaction):
        # Retrieve which button was clicked via the custom_id
        selected = interaction.data["custom_id"]
        print(interaction.data)
        await interaction.response.send_message(f"You picked: {selected}!")
    
