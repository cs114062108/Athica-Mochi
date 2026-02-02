import discord

# --- Helper functions ---
async def send_error(interaction: discord.Interaction, msg_str: str):
    """Send slash command error message"""
    if interaction.response.is_done():
        await interaction.followup.send(msg_str, ephemeral=True)
    else:
        await interaction.response.send_message(msg_str, ephemeral=True)
