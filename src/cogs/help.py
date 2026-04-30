import discord
from discord.ext import commands
from discord import app_commands

# Command Type
from typing import Union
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
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Used to cache remote command IDs, avoiding the need to crawl the API for every help request, thus avoiding rate limits
        self.cmd_ids: dict[str, str] = {}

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
    
    @app_commands.command(name="help", description="List all app commands")
    @helper.maybe_guilds
    async def help(self, interaction: discord.Interaction):
        """
        Displays categorized commands.
        If a command ID is in cache, it uses the clickable mention format </name:id>.
        """
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        # Establishing the Embed
        embed = discord.Embed(
            title="📖 Robot Instruction Description Menu",
            description="以下是目前所有已註冊的斜線指令，系統會自動更新：",
            color=0x3498db  # blue
        )

        bot_user = self.bot.user
        if bot_user.avatar:
            embed.set_thumbnail(url=self.bot.user.avatar.url)

        embed.set_author(name=bot_user.display_name, icon_url=bot_user.display_avatar)
        
        """
        # If the cache is empty, fetch once first.
        if not self.cmd_ids:
            await self.get_command_ids()
        """
        # Get from resource_manager
        await self.get_command_ids()
        
        # 1. Retrieve all global commands
        # These are the commands synchronized to Discord via tree.sync()
        if not IS_CLOUD:
            all_commands = self.bot.tree.get_commands(guild=GUILD)
        else:
            all_commands = self.bot.tree.get_commands()
        
        # 2. Create a dictionary to store the categorized commands: {Cog name: [command list]}
        categories: dict[str, list[str]] = {}

        for cmd in all_commands:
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
            
            if hasattr(cmd, "description"):
                cmd_entry = f"{cmd_mention}: {cmd.description}"
            else:
                cmd_entry = f"{cmd_mention}: (no description available)"

            if cog_name not in categories:
                categories[cog_name] = []
            categories[cog_name].append(cmd_entry)

        # Boom duh
        """
        for cat_name, cmd_list in categories.items():
            categories[cat_name] = cmd_list[:5]
        """
        
        # 3. Add the categorized data to the Embed Field
        for cat_name, cmd_list in categories.items():
            embed.add_field(
                name=cat_name,
                value="\n".join(cmd_list),
                inline=False
            )

        embed.set_footer(text=f"請求者: {interaction.user.display_name} | 總計 {len(all_commands)} 個指令", icon_url=interaction.user.display_avatar.url)

        await interaction.followup.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Help(bot))