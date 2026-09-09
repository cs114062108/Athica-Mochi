# Athica-Mochi
My First Discord Bot

This is a Discord bot developed specifically for a Computer Science freshman project, supporting various interactive modes.

## Core Features
- **跨環境對話**：支援伺服器頻道、特定頻道過濾以及個人私訊 (DM)。
- **Cog 模組化架構**：易於擴充功能。
- **Slash Commands**：支援現代化的斜線指令。
- **雲端偵測**：自動判斷執行環境並啟動 Keep-alive 伺服器。

## 環境設定
請建立 `.env` 檔案並填入以下資訊：
- `DISCORD_TOKEN`
- `DEVELOPMENT_SERVER_ID`
- `TARGET_CHANNEL_ID`
- `MESSAGE_SPREADSHEET_NAME`
- `MONSTER_SPREADSHEET_NAME`
- `GEMINI_SPREAD_SHEET_NAME`

## 雲端部署
### Render
- 地區：`Oregon (US West)`
### UptimeRobot
- 監控頻率：每`10分鐘`一次

## 執行方式
1. 安裝套件：`pip install -r requirements.txt`
2. 啟動機器人：`python main.py`
