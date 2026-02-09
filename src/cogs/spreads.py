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

class StoreDataSheets(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.scope = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive"
        ]
        # 初始化連線
        try:
            # 確保專案目錄下有 creds.json
            #self.creds = Credentials.from_service_account_file('creds.json', scopes=self.scope)
            
            # If json is already loaded
            if GOOGLE_SHEETS_CREDS_JSON:
                creds_json = GOOGLE_SHEETS_CREDS_JSON
                creds_dict = json.load(creds_json)
            else:
                creds_dict = loader.load_data("creds.json", is_asset=False)
            print(type(creds_dict))
            self.creds = Credentials.from_service_account_info(creds_dict, scopes=self.scope)
            
            self.client = gspread.authorize(self.creds)
            Logger.info("✅ Google Sheets API connected!")
        except Exception as e:
            Logger.warning(f"❌ Google Sheets API connect error: {e}")

    # -- Helper --
    def get_or_create_worksheet(self, guild_id: str):
        """根據伺服器 ID 取得或建立工作表"""
        if not self.client:
            return None
        
        # 請確保在環境變數或這裡填入正確的試算表名稱
        #spreadsheet_name = str(MESSAGE_SPREADSHEET_NAME)
        spreadsheet_name = MESSAGE_SPREADSHEET_NAME
        try:
            spread = self.client.open(spreadsheet_name)
        except gspread.exceptions.SpreadsheetNotFound:
            Logger.warning(f"❌ 找不到試算表：'{spreadsheet_name}'。請檢查名稱是否正確，且已分享權限給 Service Account。")
            return None
        except Exception as e:
            Logger.warning(f"❌ 開啟試算表時發生未知錯誤: {e}")
            return None

        try:
            # 嘗試取得以伺服器 ID 命名的分頁
            return spread.worksheet(guild_id)
        except gspread.exceptions.WorksheetNotFound:
            # 若不存在，則建立新分頁並初始化欄位
            new_sheet = spread.add_worksheet(title=guild_id, rows="1000", cols="26")
            headers = ["User_Name", "Time", "Content"]
            new_sheet.append_row(headers)
            Logger.info(f"✅ 為伺服器 {guild_id} 建立了新分頁並寫入標題")
            return new_sheet
    
    # --- Slash Commands ---
    @app_commands.command(name="save_data_to_spread", description="Store message data to spreadsheet [spreads]")
    @app_commands.describe(content="Message content to store")
    @app_commands.guilds(*GUILDS)
    async def save_data(self, interaction: discord.Interaction, content: str):
        if not self.client:
            await interaction.response.send_message("❌ API not set, feature unavailable.", ephemeral=True)
            return
        
        try:
            # Acknowledge that a message should be sent later (ignore the default 3 seconds)
            await interaction.response.defer(ephemeral=True)
            
            # 填入你的試算表名稱或 URL
            #sheet = self.client.open("你的試算表名稱").get_worksheet(0)
            #sheet = self.client.open("discord-bot-message-data").get_worksheet(0)
            guild_id = str(interaction.guild_id) if interaction.guild_id else str(interaction.user.id)
            sheet = self.get_or_create_worksheet(guild_id)
            
            # 準備存入的資料：user id, user name, time, content
            row = [str(interaction.user), str(interaction.created_at), content]
            sheet.append_row(row)
            
            await interaction.followup.send(f"✅ Data stored to spreadsheet: `{content}`", ephemeral=True)
            Logger.info(f"Data stored to spreadsheet: '{content}'")
        except Exception as e:
            Logger.warning(f"Data storing failed: {e}")
            await interaction.followup.send("❌ Data storing failed, please check the Log", ephemeral=True)

    @app_commands.command(name="read_data_from_spread", description="Read data from spreadsheet [spreads]")
    @app_commands.guilds(*GUILDS)
    async def read_data_last_line(self, interaction: discord.Interaction):
        if not self.client:
            await interaction.response.send_message("❌ API not set, feature unavailable.", ephemeral=True)
            return
        
        try:
            # Acknowledge that a message should be sent later (ignore the default 3 seconds)
            await interaction.response.defer()
            
            #sheet = self.client.open("你的試算表名稱").get_worksheet(0)
            #sheet = self.client.open("discord-bot-message-data").get_worksheet(0)
            guild_id = str(interaction.guild_id) if interaction.guild_id else str(interaction.user.id)
            sheet = self.get_or_create_worksheet(guild_id)
            
            #rows = sheet.get_all_values()
            rows = sheet.get_all_records() # 這會自動根據第一行欄位名稱轉成字典格式
            if not rows:
                await interaction.response.send_message("No recent data")
                return
            print(f"rows = {rows}")
            data: list[dict[str, str]] = []
            for row in rows:
                #data.append({"User": str(row[0]), "Time": str(row[1]), "Message": str(row[2])})
                if row["User_Name"] == interaction.user.name:
                    data.append(row)
            print(f"data = {data}")
            
            output = json.dumps(data, indent=2)
            await interaction.followup.send("All stored data: \n" + f"```\n{output}\n```" + "\n", ephemeral=True)
            
            #last_row = data[-1]
            #Logger.info(f"📋 Last data: {last_row}")
            #await interaction.followup.send(f"📋 Last data: {last_row}")
        except Exception as e:
            Logger.warning(f"Read data failed: {e}")
            await interaction.followup.send("❌ Read data failed")


async def setup(bot: commands.Bot):
    await bot.add_cog(StoreDataSheets(bot))
