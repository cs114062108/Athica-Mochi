from __future__ import annotations
import discord
import os
from dotenv import load_dotenv

# Check environment: Detect if running on cloud
# 大多數雲端平台會自動設定一些變數，例如 Render 會設定 RENDER=true
# 我們也可以自己在雲端設定一個 ENV=production
IS_CLOUD = os.getenv('RENDER') == 'true' or os.getenv('ENV') == 'production'

# Load in environmental variables (stores Token)
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
if not IS_CLOUD:
    TEST_TOKEN = os.getenv("TEST_TOKEN")
    print("Not on cloud, load test token")
else:
    TEST_TOKEN = None

# Google Sheets creds json, spreadsheet names
GOOGLE_SHEETS_CREDS_JSON = os.getenv("GOOGLE_SHEETS_CREDS_JSON")
MESSAGE_SPREADSHEET_NAME = os.getenv("MESSAGE_SPREADSHEET_NAME")
MONSTER_SPREADSHEET_NAME = os.getenv("MONSTER_SPREADSHEET_NAME")

# Gemini AI Key
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Development server ID for slash commands
DEVELOPMENT_SERVER_ID = int(os.getenv("DEVELOPMENT_SERVER_ID"))
GUILD = discord.Object(id=DEVELOPMENT_SERVER_ID)

GUILD_IDS = [DEVELOPMENT_SERVER_ID]
GUILDS = [GUILD]

TEST_SERVER_ID = os.getenv("TEST_SERVER_ID")
if TEST_SERVER_ID:
    TEST_SERVER_ID = int(TEST_SERVER_ID)
    TEST_GUILD = discord.Object(id=TEST_SERVER_ID)
    GUILD_IDS.append(TEST_SERVER_ID)
    GUILDS.append(TEST_GUILD)
else:
    TEST_GUILD = None

# -- May be sensitive --
MY_GUILD_IDS: list[int] = []
MY_GUILDS: list[discord.Object] = []

MY_SERVER_ID = os.getenv("MY_SERVER_ID")
if MY_SERVER_ID:
    MY_SERVER_ID = int(MY_SERVER_ID)
    MY_GUILD = discord.Object(id=MY_SERVER_ID)
    MY_GUILD_IDS.append(MY_SERVER_ID)
    MY_GUILDS.append(MY_GUILD)
else:
    MY_GUILD = None

DU_SERVER_ID = os.getenv("DU_SERVER_ID")
if DU_SERVER_ID:
    DU_SERVER_ID = int(DU_SERVER_ID)
    DU_GUILD = discord.Object(id=DU_SERVER_ID)
    MY_GUILD_IDS.append(DU_SERVER_ID)
    MY_GUILDS.append(DU_GUILD)
else:
    DU_GUILD = None

CAT_SERVER_ID = os.getenv("CAT_SERVER_ID")
if CAT_SERVER_ID:
    CAT_SERVER_ID = int(CAT_SERVER_ID)
    CAT_GUILD = discord.Object(id=CAT_SERVER_ID)
    MY_GUILD_IDS.append(CAT_SERVER_ID)
    MY_GUILDS.append(CAT_GUILD)
else:
    CAT_GUILD = None

if MY_GUILDS:
    print(f"Before extend: {GUILD_IDS}")
    GUILD_IDS.extend(MY_GUILD_IDS)
    GUILDS.extend(MY_GUILDS)
    print(f"After extend: {GUILD_IDS}")

# -- Temp target channels --
# Define specific channel ID
TARGET_CHANNEL_ID = int(os.getenv("TARGET_CHANNEL_ID"))

# Welcome channel ID
if not IS_CLOUD:
    WELCOME_CHANNEL_ID = int(os.getenv("WELCOME_CHANNEL_ID"))
    print("Bot running on local")
else:
    WELCOME_CHANNEL_ID = None
    GUILDS: list[discord.Object] = [] # all commands sync to global
    print("Bot running on cloud")

# All for import
__all__ = [
    "IS_CLOUD",
    "TOKEN",
    "TEST_TOKEN",
    "GOOGLE_SHEETS_CREDS_JSON",
    "MESSAGE_SPREADSHEET_NAME",
    "MONSTER_SPREADSHEET_NAME",
    "GEMINI_API_KEY",
    "DEVELOPMENT_SERVER_ID",
    "GUILD",
    "TEST_SERVER_ID",
    "TEST_GUILD",
    "GUILD_IDS",
    "GUILDS",
    "TARGET_CHANNEL_ID",
    "WELCOME_CHANNEL_ID"
]
