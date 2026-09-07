import discord
from discord.ext import commands
from discord import app_commands
from discord import Interaction, SelectOption
from discord.ext.commands import has_permissions
from typing import Optional

# API
from src.data.api import *
# Logger
from src.utils import Logger
# Helper
from src.utils import helper

# View
from src.interface.ui_test import *

class UIcog(commands.Cog):
    bot: commands.Bot
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        
    # --- Slash Commands ---
    @app_commands.command(name="submission_button", description="BUTTonS test [UI]")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def submit_buttons(self, interaction: Interaction):
        view = SubmissionButtonsView(interaction, timeout=60)
        
        #callback_response = await interaction.response.send_message("You have two options:", view=view)
        #view.message = await interaction.channel.fetch_message(callback_response.message_id)
        #await view.send("You have two options:") # By me
        await interaction.response.send_message("You have two options:", view=view)
        
        # wait until view is interacted or timeouted
        await view.wait()
        
        # handle outside of view
        if view.value is None:
            Logger.info("View timeout, no buttons pressed")
            await interaction.followup.send("Buttons timeout, no button pressed")
        elif view.value: # True
            Logger.info("Button 1")
            await interaction.followup.send(f"Yay submitted")
        else: # False
            Logger.info("Button 2")
            await interaction.followup.send("Yayy you still submitted")
    
    @app_commands.command(name="submission_dropdown", description="Dropdown Test [UI]")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def submit_dropdown(self, interaction: Interaction):
        view = SubmissionDropdownView(interaction, timeout=60)
        await interaction.response.send_message("Do you want to submit:", view=view)
        #await view.send("Do you want to submit:")
    
    @app_commands.command(name="arrays_button", description="Buttons based on array test [UI]")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def array_buttons(self, interaction: Interaction, array_text: str):
        array = array_text.split()
        view = ArrayButtonsView(array, interaction, timeout=60)
        await interaction.response.send_message(f"You have {min(len(array), 25-1)} options:", view=view)
        #await view.send(f"You have {min(len(array), 25-1)} options:")
    
    @app_commands.command(name="page_arrays_button", description="Paginator buttons based on array test [UI]")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def page_array_buttons(self, interaction: Interaction, array_text: str):
        array = array_text.split()
        view = PaginatorView(array, interaction, timeout=60)
        await interaction.response.send_message(f"You have {len(array)} options:", view=view)
    
    @app_commands.command(name="url_button_test", description="Url button! [UI]")
    @app_commands.describe(content="message_content", label="The button label", url="A custom url")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def url_button(self, interaction: discord.Interaction, content: Optional[str] = None, label: Optional[str] = None, url: Optional[str] = None):
        view = UrlButtonView(interaction, label=label, url=url, timeout=None)
        msg_content = "This is the url button!"
        if content: msg_content = content
        await interaction.response.send_message(msg_content, view=view)
    
    @app_commands.command(name="embed_test", description="Embed demo! [UI]")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def embed_test(self, interaction: discord.Interaction):
        user = interaction.user
        embed = discord.Embed(title="I am a title", url="https://gemini.google.com/app", description="I am the discription", color=discord.Colour.blue())
        #icon_url = "https://yt3.ggpht.com/yti/ANjgQV8l16O6wlX2te4CuQpwuwd6Kel507yQ-3FstvwhJaDyHg=s88-c-k-c0x00ffffff-no-rj-mo"
        embed.set_author(name=user.display_name, url="https://gemini.google.com/app", icon_url=user.display_avatar)
        embed.set_thumbnail(url="https://www.gstatic.com/lamda/images/gemini_aurora_thumbnail_4g_e74822ff0ca4259beb718.png")
        embed.add_field(name="Field 1 title", value="Field 1 content", inline=False)
        embed.add_field(name="Field 2 title", value="Field 2 content", inline=True)
        embed.add_field(name="Field 3 title", value="Field 3 content", inline=True)
        embed.set_footer(text="This is the footer.")
        embed.set_image(url="https://klipy.com/gifs/limule")
        await interaction.response.send_message(embed=embed)
    
    
async def setup(bot: commands.Bot):
    await bot.add_cog(UIcog(bot))
    