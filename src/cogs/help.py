import discord
from discord.ext import commands
from discord import app_commands

# Command Type
from typing import Union, Optional
from discord.app_commands import Command, AppCommand, ContextMenu, Group
CommandType = Union[Command, Group, ContextMenu, AppCommand]

# Use resource_manager to get app command ids
from src.core.services import resource_manager

# API
from src.data.api import *
# Logger
from src.utils import Logger
# Helper
from src.utils import helper

class Help(commands.Cog):
    bot: commands.Bot
    # commands
    cmd_ids: dict[str, str]
    all_commands: list[CommandType]
    categories: dict[str, list[str]]
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Used to cache remote command IDs, avoiding the need to crawl the API for every help request, thus avoiding rate limits
        self.cmd_ids: dict[str, str] = {}
        self.all_commands = []
        self.categories: dict[str, list[str]] = {}

    async def get_command_ids(self):
        """Fetch currently synced command IDs from resource_manager"""
        try:
            # fetch_commands will return a List[AppCommand]
            # Only these items have genuine IDs
            synced_commands = await resource_manager.get_app_commands()
            
            self.cmd_ids = {cmd.name: str(cmd.id) for cmd in synced_commands}
            Logger.info(f"Command id cache updated: {len(self.cmd_ids)} commands found.")
        except Exception as e:
            Logger.warning(f"Failed to fetch remote command IDs: {e}")
    
    async def get_command_categories(self):
        """Get command category cache"""
        """
        # If the cache is empty, fetch once first.
        if not self.cmd_ids:
            await self.get_command_ids()
        """
        if self.all_commands and self.categories:
            return
        
        # Get from resource_manager
        await self.get_command_ids()
        
        # 1. Retrieve all global commands
        # These are the commands synchronized to Discord via tree.sync()
        if not IS_CLOUD:
            #all_commands = self.bot.tree.get_commands(guild=GUILD)
            self.all_commands = self.bot.tree.get_commands()
        else:
            self.all_commands = self.bot.tree.get_commands()
        
        # 2. Create a dictionary to store the categorized commands: {Cog name: [command list]}
        self.categories: dict[str, list[str]] = {}

        for cmd in self.all_commands:
            # Get the name of Cog
            # cmd.binding usually points to a Cog instance.
            cog_name = "No category"
            if hasattr(cmd, "binding") and cmd.binding:
                cog_name: str = cmd.binding.__class__.__name__
                cog_name = cog_name.replace("Cog", "").replace("cog", "")
            
            # Try comparing IDs from the cache
            cmd_id = self.cmd_ids.get(cmd.name)
            
            # Formatted link syntax: </name:id>
            if cmd_id:
                # ID found successfully, displayed as a blue link
                cmd_mention = f"</{cmd.name}:{cmd_id}>"
            else:
                # ID not found (maybe it was just synced and hasn't been captured yet), showing as a regular code block.
                cmd_mention = f"`/{cmd.name}`"
                Logger.info(f"Failed to get ID of command {cmd.name}")
            
            if hasattr(cmd, "description"):
                cmd_entry = f"{cmd_mention}: {cmd.description}"
            else: # No description, may be context menu
                cmd_mention = f"`/{cmd.name}`"
                cmd_entry = f"{cmd_mention}: (no description available)"

            if cog_name not in self.categories:
                self.categories[cog_name] = []
            self.categories[cog_name].append(cmd_entry)
    
    async def cat_autocomplete(
        self, 
        interaction: discord.Interaction, 
        current: str
    ) -> list[app_commands.Choice[str]]:
        #cat_list = ["AppleCog", "BananaCog", "CarotCog", "DumplingCog", "EggCog", "FeastCog", "GrapeCog"]
        cat_list: list[str] = []
        
        # Get command cache
        if (not self.all_commands) or (not self.categories):
            await self.get_command_categories()
        
        for cat_name in self.categories:
            cat_list.append(cat_name)
        
        # Filter the list based on what the user has typed so far (current)
        return [
            app_commands.Choice(name=cat, value=cat)
            for cat in cat_list if current.lower() in cat.lower()
        ][:25] # Always slice to 25!
    
    @app_commands.command(name="help", description="List all app commands [help]")
    @app_commands.describe(category="The category of commands")
    @app_commands.autocomplete(category=cat_autocomplete)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def help(self, interaction: discord.Interaction, category: Optional[str] = None):
        """
        Displays categorized commands.
        If a command ID is in cache, it uses the clickable mention format </name:id>.
        """
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        # Establishing the Embed
        if category:
            partial = "part of "
        else:
            partial = ""
        embed = discord.Embed(
            title="📖 Robot Instruction Description Menu",
            description=f"The following are {partial}all of the currently registered forward slash commands, the system will update automatically:",
            color=0x3498db  # blue
        )

        bot_user = self.bot.user
        if bot_user.avatar:
            embed.set_thumbnail(url=self.bot.user.avatar.url)

        embed.set_author(name=bot_user.display_name, icon_url=bot_user.display_avatar)
        
        await self.get_command_categories()

        # Boom duh
        """
        for cat_name, cmd_list in categories.items():
            categories[cat_name] = cmd_list[:5]
        """
        
        cat_cmd_count = 0
        # 3. Add the categorized data to the Embed Field
        for cat_name, cmd_list in self.categories.items():
            # Filter category
            if category and (cat_name != category):
                continue
            
            if category:
                cat_cmd_count += len(cmd_list)
            
            embed.add_field(
                name=cat_name,
                value="\n".join(cmd_list),
                inline=False
            )
        
        cmd_count = len(self.all_commands)
        
        if category:
            count_text = f"{cat_cmd_count}/{cmd_count}"
        else:
            count_text = f"{cmd_count}"
        
        embed.set_footer(text=f"Requester: {interaction.user.display_name} | Total {count_text} commands", icon_url=interaction.user.display_avatar.url)

        await interaction.followup.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Help(bot))