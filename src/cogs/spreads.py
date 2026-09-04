import discord
from discord.ext import commands
from discord import app_commands
from discord import Interaction

import os
import json

# Google Spreadsheat
import gspread
from google.oauth2.service_account import Credentials

# API
from src.data.api import *
# Logger
from src.utils import Logger
# Load
from src.utils import loader
# Helper
from src.utils import send_error
from src.utils import helper
# Spreadsheat
from src.core.services import spread_manager

class StoreDataSheets(commands.Cog):
    bot: commands.Bot
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # --- Spread Helpers ---
    @staticmethod
    async def get_or_create_worksheet(guild_id: str) -> gspread.Worksheet:
        """Retrieve or create a worksheet based on the server ID."""
        if not spread_manager.client:
            return None
        
        # Please ensure the correct spreadsheet name is entered in the environment variables or here.
        spreadsheet_name = MESSAGE_SPREADSHEET_NAME
        headers = ["User_Name", "Time", "Content"]
        
        return await spread_manager.get_or_create_worksheet(spreadsheet_name, guild_id, headers)
    
    # --- Slash Commands ---
    @app_commands.command(name="save_data_to_spread", description="Store message data to spreadsheet [spreads]")
    @app_commands.describe(content="Message content to store")
    @app_commands.guild_only()
    @helper.maybe_guilds
    @helper.bot_in_guild()
    async def save_data(self, interaction: discord.Interaction, content: str):
        if not spread_manager.client:
            await interaction.response.send_message("❌ API not set, feature unavailable.", ephemeral=True)
            return
        
        try:
            # Acknowledge that a message should be sent later (ignore the default 3 seconds)
            await interaction.response.defer(ephemeral=True)
            
            # Enter your spreadsheet name or URL
            #sheet = self.client.open("your-spreadsheet-name").get_worksheet(0)
            #sheet = self.client.open("discord-bot-message-data").get_worksheet(0)
            guild_id = str(interaction.guild_id) if interaction.guild_id else str(interaction.user.id)
            sheet = await self.get_or_create_worksheet(guild_id)
            
            # Data to be stored: user id, user name, time, content
            row = [str(interaction.user), str(interaction.created_at), content]
            #sheet.append_row(row)
            await spread_manager.sheet_append_row(sheet, row)
            
            await interaction.followup.send(f"✅ Data stored to spreadsheet: `{content}`", ephemeral=True)
            Logger.info(f"Data stored to spreadsheet: '{content}'")
        except Exception as e:
            Logger.warning(f"Data storing failed: {e}")
            await interaction.followup.send("❌ Data storing failed, please check the Log", ephemeral=True)

    @app_commands.command(name="read_data_from_spread", description="Read data from spreadsheet [spreads]")
    @app_commands.guild_only()
    @helper.maybe_guilds
    @helper.bot_in_guild()
    async def read_data(self, interaction: discord.Interaction):
        if not spread_manager.client:
            await interaction.response.send_message("❌ API not set, feature unavailable.", ephemeral=True)
            return
        
        try:
            # Acknowledge that a message should be sent later (ignore the default 3 seconds)
            await interaction.response.defer()
            
            #sheet = self.client.open("your-spreadsheet-name").get_worksheet(0)
            #sheet = self.client.open("discord-bot-message-data").get_worksheet(0)
            guild_id = str(interaction.guild_id) if interaction.guild_id else str(interaction.user.id)
            sheet = await self.get_or_create_worksheet(guild_id)
            
            #rows = sheet.get_all_values()
            # This automatically converts the data into a dictionary format based on the column names in the first row.
            #rows = sheet.get_all_records()
            rows = await spread_manager.sheet_get_all_records(sheet)
            
            if not rows:
                await interaction.response.send_message("No recent data")
                return
            #print(f"rows = {rows}")
            data: list[dict[str, str]] = []
            msg_strs: list[str] = []
            user = interaction.user
            for row in rows:
                #data.append({"User": str(row[0]), "Time": str(row[1]), "Message": str(row[2])})
                if row["User_Name"] == user.name:
                    data.append(row)
                    content = row["Content"]
                    msg_strs.append(f"**{user.display_name}**: {content}")
            #print(f"data = {data}")
            
            output = json.dumps(data, indent=2, ensure_ascii=False)
            await interaction.followup.send("All stored data: \n" + f"```\n{output}\n```" + "\n")
            
            output = "\n".join(msg_strs)
            await interaction.channel.send(output)
            
            #last_row = data[-1]
            #Logger.info(f"📋 Last data: {last_row}")
            #await interaction.followup.send(f"📋 Last data: {last_row}")
        except Exception as e:
            Logger.warning(f"Read data failed: {e}")
            await interaction.followup.send("❌ Read data failed")


async def setup(bot: commands.Bot):
    await bot.add_cog(StoreDataSheets(bot))
