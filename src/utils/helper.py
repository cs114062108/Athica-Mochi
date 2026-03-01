import discord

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
