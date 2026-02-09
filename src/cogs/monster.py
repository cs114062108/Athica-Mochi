import discord
from discord.ext import commands
from discord import app_commands
from discord import User, Member
from discord.ext.commands import Context
import random

# API
from src.data.api import *
# Logger
from src.utils import Logger
# Load
from src.utils import loader
# Resource
from src.core.services import resource_manager

# View
from src.interface import MonsterView

# Monster
from src.data.info import MonsterInfo
from src.utils import Monster

class MonsterCog(commands.Cog):
    """Monster cog"""
    bot: commands.Bot
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
    
    # --- Slash Commands ---
    @app_commands.command(name="summon_monster_random", description="Summon a random monster from local [monster]")
    @app_commands.guilds(*GUILDS)
    async def summon_monster_random(self, interaction: discord.Interaction):
        condition = await self.bot.is_owner(interaction.user)
        if not condition:
            await interaction.response.send_message("You are not my developer!")
            return
        
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer(ephemeral=True)
        
        image_paths = loader.list_image("monsters")
        image_choice = random.choice(image_paths)
        image_path = "monsters/" + image_choice
        
        try:
            image = loader.load_image(image_path)
            #image = resource_manager.get_image(image_path)
            
            index_str = image_choice.replace("sprite", "").replace(".png", "")
            index = int(index_str)
            monster = MonsterInfo.find_monster(index)
            monster_name = monster["name"]
            
            monster_view = MonsterView(monster, interaction)
            message = await interaction.channel.send("A random monster is summoned!", file=image, view=monster_view)
            monster_view.message = message
            
            #output = f"Sent image: {image_path}" + "\n" + f"Index: {index_str}"
            #await interaction.followup.send(output)
            await interaction.followup.send(f"The monster **{monster_name}** has been summoned")
            Logger.info(f"The monster '{monster_name}' has been summoned")
            
            #await interaction.channel.send("This is a monster!", delete_after=0.5)
        except Exception as error:
            Logger.warning(f"Error sending image '{image_path}': {error}")
            await interaction.followup.send(f"Error sending image or summoning monster: {image_path}")
        

async def setup(bot: commands.Bot):
    await bot.add_cog(MonsterCog(bot))
    