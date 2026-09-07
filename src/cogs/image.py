import discord
from discord.ext import commands
from discord import app_commands
from discord import User, Member
from discord.ext.commands import Context
import random
from typing import Optional

# API
from src.data.api import *
# Logger
from src.utils import Logger
# Load
from src.utils import loader
# Helper
from src.utils import helper
# Resource
from src.core.services import resource_manager

class Image(commands.Cog):
    """Image cog"""
    bot: commands.Bot
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # -- Image Path --
        self.cat_image_paths = loader.list_image("cat")
        
    # --- Event ---
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author == self.bot.user:
            return
        
        # Attachments
        if message.attachments and not(message.author.bot):
            for attachment in message.attachments:
                # Check if the content_type starts with 'image'
                if attachment.content_type:
                    Logger.info(f"Attachment detected, type: {attachment.content_type}")
                    if attachment.content_type.startswith('image'):
                        channel = message.channel
                        Logger.info(f"I see {message.author.display_name} uploaded an image: {attachment.filename}")
                        # Only repeat image in dm, or it is kind of annoying
                        if message.guild is None:
                            try:
                                #image_bytes = await attachment.read()
                                await channel.send(attachment.url)
                            except Exception as error:
                                Logger.warning(error)
                                await channel.send("Error!")
        
        # Stickers
        if message.stickers:
            await message.channel.send("Nice stickers!")
            Logger.info(f"User: {message.author.name} sent me stickers")
            for sticker in message.stickers:
                Logger.info(f"Sticker name: {sticker.name} | ID: {sticker.id} | format: {sticker.format}")
            sticker_id = 755244649655959615
            aff_sticker = self.bot.get_sticker(id=sticker_id)
            if not aff_sticker:
                sticker = await self.bot.fetch_sticker(sticker_id)
            if aff_sticker:
                await message.channel.send(stickers=[aff_sticker])
    
    # --- Slash Commands ---
    @app_commands.command(name="pass_image_test", description="Pass image test [Image]")
    @app_commands.describe(text="Text to pass", image="Image to pass (Optional)")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def pass_image_test(self, interaction: discord.Interaction, text: str,
                              image: Optional[discord.Attachment] = None):
        await interaction.response.defer(thinking=True)
        
        msg_str = f"**Text**: `{text}`\n"
        
        if image and hasattr(image, "url"):
            msg_str += f"**Image**: I see an attachment"
            if any(image.filename.lower().endswith(ext) for ext in ['png', 'jpg', 'jpeg', 'webp']):
                msg_str += ", and it is an image"
            else:
                msg_str += ", but it is not an image"
            msg_str += "\n"
            msg_str += image.url
        else:
            msg_str += f"**Image**: I don't see an attachment"
        
        await interaction.followup.send(msg_str)
    
    @app_commands.command(name="list_monster_images", description="List monster image files from local [image]")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def list_monster_slash(self, interaction: discord.Interaction):
        condition = await self.bot.is_owner(interaction.user)
        if not condition:
            await interaction.response.send_message("You are not my developer!")
            return
        
        await interaction.response.send_message("Developer, here are the list of the cat images:", ephemeral=True)
        image_tab = [f"  {image_name}" for image_name in loader.list_image("monsters")]
        image_name_tab = [f"  {image_name}" for image_name in loader.list_image_name("monsters")]
        note = "Monster images:"
        note_2 = "Monster images with only name:"
        output = f"{note}\n" + "\n".join(image_tab) + "\n"*2 + f"{note_2}\n" + "\n".join(image_name_tab)
        await interaction.followup.send(f"```\n{output}\n```", ephemeral=True)
    
    @app_commands.command(name="random_monster_image", description="Random monster image from local [image]")
    @helper.maybe_guilds
    @helper.bot_in_guild()
    async def random_monster_image(self, interaction: discord.Interaction):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        image_paths = loader.list_image("monsters")
        image_choice = random.choice(image_paths)
        image_path = "monsters/" + image_choice
        
        try:
            image = loader.load_image(image_path)
            #image = resource_manager.get_image(image_path)
            await interaction.channel.send("This is a random monster image!", file=image)
            
            index_str = image_choice.replace("sprite", "").replace(".png", "")
            output = f"Sent image: {image_path}" + "\n" + f"Index: {index_str}"
            await interaction.followup.send(output)
            
            await interaction.channel.send("This is a monster!", delete_after=0.5)
        except Exception as error:
            Logger.warning(f"Error sending image '{image_path}': {error}")
            await interaction.followup.send(f"Error sending image: {image_path}")
    
    @app_commands.command(name="list_cat_images", description="List cat image files from local [image]")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def list_cat_slash(self, interaction: discord.Interaction):
        condition = await self.bot.is_owner(interaction.user)
        if not condition:
            await interaction.response.send_message("You are not my developer!")
            return
        
        await interaction.response.send_message("Developer, here are the list of the cat images:", ephemeral=True)
        image_tab = [f"  {image_name}" for image_name in loader.list_image("cat")]
        image_name_tab = [f"  {image_name}" for image_name in loader.list_image_name("cat")]
        note = "Cat images:"
        note_2 = "Cat images with only name:"
        output = f"{note}\n" + "\n".join(image_tab) + "\n"*2 + f"{note_2}\n" + "\n".join(image_name_tab)
        await interaction.followup.send(f"```\n{output}\n```", ephemeral=True)
    
    @app_commands.command(name="random_cat_image", description="Random cat image from local [image]")
    @helper.maybe_guilds
    @helper.bot_in_guild()
    async def random_cat_image(self, interaction: discord.Interaction):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        image_paths = loader.list_image("cat")
        image_path = "cat/" + random.choice(image_paths)
        
        try:
            image = loader.load_image(image_path)
            #image = resource_manager.get_image(image_path)
            await interaction.channel.send(file=image)
            await interaction.followup.send(f"Sent image: {image_path}")
        except Exception as error:
            Logger.warning(f"Error sending image '{image_path}': {error}")
            await interaction.followup.send(f"Error sending image: {image_path}")
    
    async def cat_autocomplete(
        self, 
        interaction: discord.Interaction, 
        current: str
    ) -> list[app_commands.Choice[str]]:
        image_paths = self.cat_image_paths
        
        # Filter the list based on what the user has typed so far (current)
        return [
            app_commands.Choice(name=image_path, value=image_path)
            for image_path in image_paths if current.lower() in image_path.lower()
        ][:25] # Always slice to 25!
    
    @app_commands.command(name="cat_image", description="Random cat image from local [image]")
    @app_commands.describe(image_path="The food you want to eat")
    @app_commands.autocomplete(image_path=cat_autocomplete)
    @helper.maybe_guilds
    @helper.bot_in_guild()
    async def cat_image(self, interaction: discord.Interaction, image_path: str):
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        image_path = "cat/" + image_path
        
        try:
            image = loader.load_image(image_path)
            #image = resource_manager.get_image(image_path)
            await interaction.channel.send(file=image)
            await interaction.followup.send(f"Sent image: {image_path}")
        except Exception as error:
            Logger.warning(f"Error sending image '{image_path}': {error}")
            await interaction.followup.send(f"Error sending image: {image_path}")


async def setup(bot: commands.Bot):
    await bot.add_cog(Image(bot))
    