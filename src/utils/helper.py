"""The module of helper functions and decorators"""

import discord
from discord.ext import commands
from discord import app_commands

import asyncio
import functools

from src.data.api import *
from src.utils import Logger

# --- Helper functions ---
async def send_error(interaction: discord.Interaction, msg_str: str):
    """Send slash command error message"""
    try:
        if interaction.response.is_done():
            await interaction.followup.send(msg_str, ephemeral=True)
        else:
            await interaction.response.send_message(msg_str, ephemeral=True)
    except Exception:
        Logger.warning("Failed to send error message to Discord")
        
async def send_error_ctx(ctx: commands.Context, msg_str: str):
    """Send prefix command error message"""
    try:
        await ctx.send(msg_str)
    except Exception:
        Logger.warning("Failed to send error message to Discord")

async def run_blocking(func, *args):
    """輔助工具：將同步函式丟進線程池執行"""
    loop = asyncio.get_running_loop()
    # 使用 partial 固化參數，交給預設的 Executor 執行
    return await loop.run_in_executor(None, functools.partial(func, *args))

# --- Helper decorators ---
# 定義一個裝飾器輔助函式
if IS_CLOUD:
    # 雲端時，不加任何 guilds 限制 (讓它變回全域指令)
    Logger.info("On cloud, set app command guilds decorator to do nothing")
    def maybe_guilds(func):
        """
        雲端時，不加任何 guilds 限制 (讓它變回全域指令)
        本地時，限定在開發伺服器
        """
        return func 
else:
    # 本地時，限定在開發伺服器
    Logger.info("Not on cloud, has app command guilds decorator")
    maybe_guilds = app_commands.guilds(*GUILDS)

def disable_command(func):
    """Disable the app command"""
    return func
disable_command = app_commands.guilds(*[])

def handle_429(func):
    """
    自定義裝飾器：專門用來捕捉並處理 429 錯誤。
    可以套用在任何 async 函式上。
    """
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except discord.HTTPException as e:
            if e.status == 429:
                # 嘗試從回應標頭獲取等待時間，若無則預設 5 秒
                retry_after = e.response.headers.get("Retry-After", 5)
                Logger.warning(f"🛑 偵測到 429 Rate Limit！函式 {func.__name__} 觸發限制。")
                Logger.warning(f"建議等待時間：{retry_after} 秒。")
                
                # 這裡可以根據需求決定：是要直接報錯，還是自動等待後重試
                # 以下示範「自動等待並重試一次」
                await asyncio.sleep(float(retry_after))
                Logger.info(f"🔄 等待結束，正在重試 {func.__name__}...")
                return await func(*args, **kwargs)
            else:
                # 其他 HTTP 錯誤（如 403, 404）照常拋出
                raise e
    return wrapper

# --- All ---
__all__ = [
    "send_error",
    "send_error_ctx",
    "run_blocking",
    "maybe_guilds",
    "disable_command",
    "handle_429"
]
