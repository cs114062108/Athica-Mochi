from __future__ import annotations

import discord
from discord.ext import commands, tasks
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
from src.core.services import history_manager, family_manager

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
        
        # -- Start Background Tasks --
        self.save_chat_histories_task.start()

    # --- Background tasks ---
    def cog_unload(self):
        # Stop the tasks if the Cog is unloaded to prevent memory leaks
        self.save_chat_histories_task.cancel()
    
    @tasks.loop(minutes=1.0)
    async def save_chat_histories_task(self):
        # Check if histories are updated
        if not history_manager.updated:
            return

        Logger.info("Chat Histories updated, auto saving to spread:")
        
        saved = False
        succeed = False
        try:
            saved = await history_manager.save_histories_to_spread()
            succeed = True
        except Exception as error:
            Logger.warning(f"Error saving chat histories to spread: {error}")
            Logger.warning(f"{error.__class__.__name__}: {error}")
        
        if succeed:
            if saved:
                Logger.info("Histories succeeded saved to spread!")
            else:
                Logger.info("Already up to date, nothing to be saved!")
        else:
            Logger.info("Failed to save histories to spread!")
    
    @save_chat_histories_task.before_loop
    async def before_save_chat_histories_task(self):
        # Very important: Wait until the bot is logged in before starting
        Logger.info("Chat histories saving task waiting for ready!")
        await self.bot.wait_until_ready()
        Logger.info("Ready for chat histories saving task!")
    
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

        # Check if bot mentioned
        bot_mentioned = False
        if not message.author.bot:
            if self.bot.user.mentioned_in(message):
                bot_mentioned = True
        
        # Call chat with AI
        in_dm = not message.guild
        in_agent_channel = family_manager.message_in_agent_channel(message)
        is_member = family_manager.check_member(message.author) or await self.bot.is_owner(message.author)
        not_prefix = not message.content.startswith('!')
        condition = (in_dm or in_agent_channel) and not_prefix
        if condition:
            if in_dm:
                if is_member: 
                    await self.call_chat(message)
            elif in_agent_channel and bot_mentioned:
                if is_member:
                    await self.call_chat(message)
                else:
                    await message.reply("Sorry, you are not an member of the family or my owner!")
            return
        
        # Original bot mention reply
        if bot_mentioned:
            await message.reply(f"{message.author.mention}, did you just call me?")

    # -- Helpers --
    async def call_chat(self, message: discord.Message):
        # Message should not be empty
        if not message.content:
            return
        
        user = message.author
        prompt = message.content
        
        # Strip bot mentions
        bot_mention = self.bot.user.mention
        mention_len = len(bot_mention)
        if prompt.startswith(bot_mention + ' '):
            prompt = prompt[mention_len+1:]
        elif prompt.startswith(bot_mention):
            prompt = prompt[mention_len:]
        if prompt == "":
            return
        
        async with message.channel.typing():
            response_text = await GeminiAI.get_response(user, prompt)
            response_text += f"\n\n-# Powered by `{GeminiAI.get_user_model_name(user.name)}`"
            await message.reply(response_text)
    
    # --- App commands ---
    # -- Agent Target Channel --
    @app_commands.command(name="set_agent_target_channel", description="Set a channel for the AI agent in your guild")
    @helper.maybe_guilds
    @app_commands.guild_only()
    @helper.bot_in_guild()
    async def set_agent_target_channel(self, interaction: discord.Interaction):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        # Check admin
        if not interaction.user.guild_permissions.administrator:
            await interaction.followup.send("You must be an admin to run this command", ephemeral=True) # sent only to the user
            return
        
        guild_id = interaction.guild_id
        channel_id = interaction.channel_id
        if not family_manager.agent_channel_id_map.get(guild_id):
            await family_manager.set_agent_target_channel(guild_id, channel_id)
            await interaction.followup.send("Now the AI agent will response message in this channel of the server!")
        else:
            await interaction.followup.send("Agent channel in this server has already been set!")
    
    @app_commands.command(name="check_agent_target_channel", description="Check if a channel in a server is the agent target channel")
    @app_commands.guild_only()
    @helper.maybe_guilds
    @helper.bot_in_guild()
    async def check_agent_target_channel(self, interaction: discord.Interaction):
        guild_id = interaction.guild_id
        channel_id = interaction.channel_id
        target_channel_id = family_manager.agent_channel_id_map.get(guild_id)
        if target_channel_id:
            if channel_id == target_channel_id:
                await interaction.response.send_message("Yes, this is the target agent channel of this server!")
            else:
                await interaction.response.send_message("No, this is not the target agent channel of this server!")
        else:
            await interaction.response.send_message("The agent target channel of the server has not been set yet!")
    
    # -- Set global model --
    async def model_auto_complete(self, interaction: discord.Interaction, current: str):
        # Filter the list based on what the user has typed so far (current)
        return [
            app_commands.Choice(name=model_name, value=model_name)
            for model_name in GeminiAI.model_names if current.lower() in model_name.lower()
        ][:25] # Always slice to 25!
    
    @helper.family_member_only
    @app_commands.command(name="set_global_model", description="Set the global model")
    @app_commands.describe(model_name="The name of the model")
    @app_commands.autocomplete(model_name=model_auto_complete)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    async def set_global_model(self, interaction: discord.Interaction, model_name: str):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        in_guild = interaction.guild is not None
        is_agent_channel = in_guild and family_manager.interact_in_agent_channel(interaction)
        ephemeral = in_guild and (not is_agent_channel)
        await interaction.response.defer(ephemeral=ephemeral)
        
        # Check member or owner
        requester = interaction.user
        is_owner = await self.bot.is_owner(requester)
        is_member = family_manager.check_member(requester) or is_owner
        if not(is_member):
            await interaction.followup.send(f"{requester.mention}, you have to be a family member or my owner to set global model!")
            return
        
        # Set global model
        prev_model_name = GeminiAI.model_name
        if prev_model_name == model_name:
            await interaction.followup.send(f"The current global model is already `{model_name}`!")
            return
        succeed = GeminiAI.set_global_model(model_name)
        if succeed:
            await GeminiAI.report_to_owner(f"The global model is switched from '{prev_model_name}' to '{model_name}'!")
            await interaction.followup.send(f"The global model is switched from `{prev_model_name}` to `{model_name}`!")
        else:
            await interaction.followup.send(f"There is no such model named `{model_name}`!")
    
    # -- Get chat history --
    @helper.family_member_only
    @app_commands.command(name="get_chat_history", description="Get chat history with Gemini AI as a file or text")
    @app_commands.describe(user="Target user to view history for", 
                           export_format="Choose export format: Readable Markdown text or JSON data")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def get_chat_history(self, interaction: discord.Interaction, 
                               user: Optional[discord.User] = None,
                               export_format: Literal["JSON", "Markdown (Readable)"] = "Markdown (Readable)"):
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
            #chat_history = GeminiAI.export_chat_history(target_user)
            chat_history = history_manager.get_chat_histories(target_user)
            chat_history_text = json.dumps(chat_history, indent=2, ensure_ascii=False)
            file_name = f"chat_history_{target_user.display_name}.json"
        else:
            #chat_history_text = GeminiAI.format_chat_history_readable(target_user)
            chat_history_text = history_manager.get_chat_history_readable(target_user)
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
            try:
                file_buffer = io.BytesIO(chat_history_text.encode('utf-8'))
                discord_file = discord.File(fp=file_buffer, filename=file_name)
                await interaction.followup.send(output_text, file=discord_file)
            except Exception:
                max_lenth = 20
                output_text += f"\n(File too large, only export the last {max_lenth} histories)"
                if chat_history:
                    chat_history = chat_history[-max_lenth:]
                file_buffer = io.BytesIO(chat_history_text.encode('utf-8'))
                discord_file = discord.File(fp=file_buffer, filename=file_name)
                await interaction.followup.send(output_text, file=discord_file)

    # -- Save chat histories to spread --
    @helper.family_member_only
    @app_commands.command(name="save_chat_histories", description="Save all the chat histories to spread")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def save_chat_histories(self, interaction: discord.Interaction):
        in_guild = interaction.guild is not None
        is_agent_channel = in_guild and family_manager.interact_in_agent_channel(interaction)
        ephemeral = in_guild and (not is_agent_channel)
        await interaction.response.defer(ephemeral=ephemeral)
        
        # Check owner or family member
        is_owner = await self.bot.is_owner(interaction.user)
        is_member = family_manager.check_member(interaction.user)
        if not (is_owner or is_member):
            await interaction.followup.send("No, you are not a family member or my owner!")
            return
        
        saved = False
        succeed = False
        try:
            saved = await history_manager.save_histories_to_spread()
            succeed = True
        except Exception as error:
            Logger.warning(f"Error saving histories to spread: {error}")
            Logger.warning(f"{error.__class__.__name__}: {error}")
        
        if succeed:
            if saved:
                await interaction.followup.send("Histories succeeded saved to spread!")
            else:
                await interaction.followup.send("Already up to date, nothing to be saved!")
        else:
            await interaction.followup.send("Failed to save histories to spread!")
    
    # -- Engage in chat --
    @app_commands.command(name="chat", description="Chat with Gemini AI")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def chat_slash(self, interaction: discord.Interaction, message: str):
        """Command to chat with the AI"""
        # Acknowledge the interaction first as AI might take time
        await interaction.response.defer()
        
        # Check member or owner
        requester = interaction.user
        is_owner = await self.bot.is_owner(requester)
        is_member = family_manager.check_member(requester) or is_owner
        is_checking_others = (user is not None) and (user != requester)
        if is_checking_others and not(is_member):
            await interaction.followup.send(f"{requester.mention}, you have to be a family member or my owner to engage in chat with the AI Agent!")
            return
        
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
        
        # Check member or owner
        requester = interaction.user
        is_owner = await self.bot.is_owner(requester)
        is_member = family_manager.check_member(requester) or is_owner
        is_checking_others = (user is not None) and (user != requester)
        if is_checking_others and not(is_member):
            await interaction.followup.send(f"{requester.mention}, you have to be a family member or my owner to engage in chat with the AI Agent!")
            return
        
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
    