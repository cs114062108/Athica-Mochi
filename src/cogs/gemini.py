import discord
from discord.ext import commands
from discord import app_commands
from typing import Optional

import json

# Time counting
import time

# Gemini
from src.core.gemini_service import GeminiAI
from src.core.gemini_tools import GeminiToolbox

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

    # --- Events ---
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        """Use gemini API directly in chat in some condition"""
        # Not the bot itself
        if message.author == self.bot.user:
            return
        
        # Not another bot
        if message.author.bot:
            return

        in_dm = not message.guild
        not_prefix = not message.content.startswith('!')
        condition = in_dm and not_prefix
        if condition:
            await self.call_chat(message)

    # -- Helpers --
    async def call_chat(self, message: discord.Message):
        user = message.author
        prompt = message.content
        async with message.channel.typing():
            response_text = await GeminiAI.get_response(user, prompt)
            await message.reply(response_text)

    # --- App commands --
    @app_commands.command(name="check_groceries", description="Check all the groceries the AI recorded")
    @helper.maybe_guilds
    async def check_groceries(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=(interaction.guild is not None))

        # Check owner
        if not (await self.bot.is_owner(interaction.user)):
            await interaction.followup.send("No, you are not my owner!")
            return

        groceries_dict = GeminiToolbox.items_dict
        groceries_dict_text = json.dumps(groceries_dict, indent=2)
        output_text = "All groceries recorded by Gemini AI:\n"
        output_text += f"```\n{groceries_dict_text}\n```"
        await interaction.followup.send(output_text)

    @app_commands.command(name="add_groceries", description="Add or remove grocery from the list")
    @helper.maybe_guilds
    async def add_groceries(self, interaction: discord.Interaction, item_name: str, amout: int):
        await interaction.response.defer(ephemeral=(interaction.guild is not None))

        # Check owner
        if not (await self.bot.is_owner(interaction.user)):
            await interaction.followup.send("No, you are not my owner!")
            return

        succeed, final_amout = GeminiToolbox.add_or_use_item(item_name, amout)
        await interaction.followup.send(f"{'Succeeded' if succeed else 'Failed'}, the final amout of '{item_name}' is {final_amout}")

    @app_commands.command(name="chat", description="Chat with Gemini AI")
    @helper.maybe_guilds
    async def chat_slash(self, interaction: discord.Interaction, message: str):
        """Command to chat with the AI"""
        # Acknowledge the interaction first as AI might take time
        await interaction.response.defer()
        
        user_id = str(interaction.user.id)
        user = interaction.user
        response_text = await GeminiAI.get_response(user, message)
        
        # Handle Discord's 2000 character limit
        if len(response_text) > 2000:
            await interaction.followup.send(response_text[:1990] + "...")
        else:
            await interaction.followup.send(response_text)
    
    @app_commands.command(name="chat_stream", description="Engage in conversation with AI (typing effect supported)")
    @app_commands.describe(prompt="What you want to say to AI", image="Optional, upload an image to AI")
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
        
        embed.set_footer(text=f"Powered by {GeminiAI.get_user_model_name(user_id)}")
        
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
            
            final_embed.set_footer(text="Powered by Gemini 3 Flash")
            
            # Send final version without the cursor
            await interaction.edit_original_response(embed=final_embed)
            Logger.info(f"Stream finished for {interaction.user.name}")

        except Exception as e:
            Logger.error(f"Cog error during streaming: {e}")
            error_embed = discord.Embed(description=f"❌ Error: {str(e)}", color=discord.Color.red())
            await interaction.edit_original_response(embed=error_embed)

    @app_commands.command(name="reset_ai", description="Reset your AI chat history")
    @helper.maybe_guilds
    async def reset(self, interaction: discord.Interaction):
        """Command to clear session"""
        GeminiAI.clear_session(str(interaction.user.id))
        await interaction.response.send_message("🧹 Your chat history has been cleared!", ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(AICog(bot))