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
    """Auxiliary tool: Add synchronized functions to a thread pool for execution."""
    loop = asyncio.get_running_loop()
    # Use partial fixed parameters to assign the task to a pre-defined Executor for execution.
    return await loop.run_in_executor(None, functools.partial(func, *args))

# --- Helper decorators ---
# Define a decorator helper function
if IS_CLOUD:
    # When in the cloud, do not add any guilds restrictions (make it revert to global commands).
    Logger.info("On cloud, set app command guilds decorator to do nothing")
    def maybe_guilds(func):
        """
        When in the cloud, do not add any guild restrictions (make it a global command)
        When local, it is limited to the development server
        """
        return func 
else:
    # When local, this is limited to the development server.
    Logger.info("Not on cloud, has app command guilds decorator")
    maybe_guilds = app_commands.guilds(*GUILDS)

def disable_command(func):
    """Disable the app command"""
    return func
disable_command = app_commands.guilds(*[])

def handle_429(func):
    """
    Custom decorator: Specifically designed to catch and handle 429 errors.
    It can be applied to any async function.
    """
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except discord.HTTPException as e:
            if e.status == 429:
                # Attempt to obtain the wait time from the response header; if not, default to 5 seconds.
                retry_after = e.response.headers.get("Retry-After", 5)
                Logger.warning(f"🛑 429 Rate Limit detected! Function {func.__name__} triggered the limit.")
                Logger.warning(f"Suggested waiting time: {retry_after} seconds.")
                
                # Here you can decide based on your needs: whether to report an error directly or automatically wait and then retry.
                # The following example demonstrates "automatically wait and retry once".
                await asyncio.sleep(float(retry_after))
                Logger.info(f"🔄 Waiting for completion, retrying {func.__name__}...")
                return await func(*args, **kwargs)
            else:
                # The following example demonstrates "automatically wait and retry once".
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
