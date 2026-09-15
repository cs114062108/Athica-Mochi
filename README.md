# Athica-Mochi
My First Discord Bot

This is a Discord bot developed specifically for a Computer Science freshman project, supporting various interactive modes.

## Core Features
- **Cross-environment dialogue**: Supports server channels, specific channel filtering, and direct messages (DMs).
- **Cog Modular Architecture**: Easy to extend functionality.
- **Slash Commands**: Supports modern slash commands.
- **Cloud-based detection**: Automatically detect the execution environment and start the Keep-alive server.

## Environment Settings
Please create a `.env` file and fill in the following information:
- `DISCORD_TOKEN`
- `DEVELOPMENT_SERVER_ID`
- `TARGET_CHANNEL_ID`
- `MESSAGE_SPREADSHEET_NAME`
- `MONSTER_SPREADSHEET_NAME`
- `GEMINI_SPREAD_SHEET_NAME`
- `FAMILY_SPREADSHEET_NAME`

Local test:
- `TEST_TOKEN`
- `GEMINI_API_LOCAL_KEY`
- `GEMINI_API_LOCAL_KEY_2`

## Cloud deployment
### Render
- Region: `Frankfurt (EU Central`
### UptimeRobot
- Monitoring frequency: Once every 10 minutes

## Executing method
1. Install Packages: `pip install -r requirements.txt`
2. Start the bot: `python mainbot.py`
