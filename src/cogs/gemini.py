from __future__ import annotations

import discord
from discord.ext import commands
from discord import app_commands
from typing import Optional, Literal

import json

# Export file
import io

# Time counting
import time

# Gemini
from src.core.gemini_service import GeminiAI
from src.core.gemini_toolbox import GeminiToolbox

# Save history to spreads
from src.core.services import spread_manager, family_manager

# API
from src.data.api import *
# Logger
from src.utils import Logger
# Helper
from src.utils import helper

class AICog(commands.Cog):
    bot: commands.Bot

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # --- App commands --
    @app_commands.command(name="get_chat_history", description="Get chat history with Gemini AI as a file or text")
    @app_commands.describe(user="Target user to view history for", 
                           export_format="Choose export format: JSON data or Readable Markdown text")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def get_chat_history(self, interaction: discord.Interaction, 
                               user: Optional[discord.User] = None,
                               export_format: Literal["JSON", "Markdown (Readable)"] = "JSON"):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        in_guild = interaction.guild is not None
        is_agent_channel = in_guild and family_manager.interact_in_agent_channel(interaction)
        ephemeral = in_guild and (not is_agent_channel)
        await interaction.response.defer(ephemeral=ephemeral)
        
        # Check bot
        requester = interaction.user
        target_user = user or requester
        if target_user.bot:
            await interaction.followup.send(f"{user.mention} is a bot. It won't have any chat history with the AI!")
            return
        
        # Check member or owner
        is_owner = await self.bot.is_owner(requester)
        is_member = family_manager.check_member(requester) or is_owner
        is_checking_others = (user is not None) and (user != requester)
        if is_checking_others and not(is_member):
            await interaction.followup.send(f"{requester.mention}, you have to be a family member or my owner to view other's chat history!")
            return
        
        # Deal with format
        if export_format == "JSON":
            chat_history = GeminiAI.export_chat_history(target_user)
            max_lenth = 20
            if chat_history:
                chat_history = chat_history[-max_lenth:]
            chat_history_text = json.dumps(chat_history, indent=2, ensure_ascii=False)
            file_name = f"chat_history_{target_user.display_name}.json"
        else:
            chat_history_text = GeminiAI.format_chat_history_readable(target_user)
            file_name = f"chat_history_{target_user.display_name}.md"
        
        # Check size to send directly as message or export as Discord file attachment
        if len(chat_history_text) <= 1800:
            output_text = f"This is the chat history for {target_user.mention}:\n"
            if export_format == "JSON":
                output_text += f"```json\n{chat_history_text}\n```"
            else:
                output_text += chat_history_text
            await interaction.followup.send(output_text)
        else:
            # Buffer for file attachment
            output_text = f"This is the chat history for {target_user.mention} (Exceeded character limit, export as attached file):"
            file_buffer = io.BytesIO(chat_history_text.encode('utf-8'))
            discord_file = discord.File(fp=file_buffer, filename=file_name)
            await interaction.followup.send(output_text, file=discord_file)
    
    @app_commands.command(name="chat", description="Chat with Gemini AI")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def chat_slash(self, interaction: discord.Interaction, message: str):
        """Command to chat with the AI"""
        # Acknowledge the interaction first as AI might take time
        await interaction.response.defer()
        
        user_id = str(interaction.user.id)
        user = interaction.user
        response_text = await GeminiAI.get_response(user, message)
        
        # Handle Discord's 2000 character limit
        model_text = f"\n\n-# Powered by `{GeminiAI.get_user_model_name(user.name)}`"
        if len(response_text) > 2000:
            await interaction.followup.send(response_text[:1990] + "..." + model_text)
        else:
            await interaction.followup.send(response_text + model_text)
    
    @app_commands.command(name="chat_stream", description="Engage in conversation with AI (typing effect supported)")
    @app_commands.describe(prompt="What you want to say to AI", image="Optional, upload an image to AI")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def chat_stream(self, interaction: discord.Interaction, prompt: str,
                          image: Optional[discord.Attachment] = None):
        """
        Main chat command. Dynamically updates the response message to simulate typing.
        """
        # Defer the interaction immediately to prevent timeout
        await interaction.response.defer(thinking=True)
        
        user = interaction.user
        Logger.info(f"AI Stream Request | User: {user.name} | Prompt: {prompt[:30]}...")

        # Setup the loading embed
        embed = discord.Embed(
            description="⏳ Thinking...",
            color=0x3498db
        )
        embed.set_author(name=f"{user.display_name}'s question", icon_url=user.display_avatar.url)
        if image:
            embed.set_image(url=image.url)
        # Properly formatted code block without causing parser errors
        prompt_preview = prompt[:1000]
        embed.add_field(
            name="❓ your question", 
            value=f"```\n{prompt_preview}\n```", 
            inline=False
        )
        
        embed.set_footer(text=f"Powered by {GeminiAI.get_user_model_name(user.name)}")
        
        # Initial message send
        await interaction.followup.send(embed=embed)

        full_text = ""
        last_update = time.time()
        # Update every 1.5 seconds to comply with Discord rate limits
        THROTTLE_DELAY = 1.5 

        try:
            # Consume chunks from the service generator
            user_id = str(interaction.user.id)
            user = interaction.user
            async for current_full_text in GeminiAI.get_streaming_response(user, prompt, image):
                full_text = current_full_text
                
                # Check if it's time to update the UI
                if time.time() - last_update > THROTTLE_DELAY:
                    # Show a cursor character for visual effect
                    embed.description = full_text[:4000] + " ▌"
                    await interaction.edit_original_response(embed=embed)
                    last_update = time.time()

            # Final update once streaming is finished
            if full_text == "":
                full_text = "(Empty)"
            
            final_embed = discord.Embed(
                title="✨ Gemini AI has completed its response.",
                description=full_text,
                color=0x2ecc71 # Green color for success
            )
            if image:
                final_embed.set_image(url=image.url)
            
            # Properly formatted code block without causing parser errors
            prompt_preview = prompt[:1000]
            final_embed.add_field(
                name="❓ your question", 
                value=f"```\n{prompt_preview}\n```", 
                inline=False
            )
            
            embed.set_footer(text=f"Powered by {GeminiAI.get_user_model_name(user.name)}")
            
            # Send final version without the cursor
            await interaction.edit_original_response(embed=final_embed)
            Logger.info(f"Stream finished for {interaction.user.name}")

        except Exception as e:
            Logger.error(f"Cog error during streaming: {e}")
            error_embed = discord.Embed(description=f"❌ Error: {str(e)}", color=discord.Color.red())
            await interaction.edit_original_response(embed=error_embed)

    @app_commands.command(name="reset_ai", description="Reset your AI chat history")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def reset(self, interaction: discord.Interaction):
        """Command to clear session"""
        GeminiAI.clear_session(str(interaction.user.id))
        await interaction.response.send_message("🧹 Your chat history has been cleared!", ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(AICog(bot))
    