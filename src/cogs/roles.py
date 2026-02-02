import discord
from discord.ext import commands
from discord import app_commands
from discord.ext.commands import has_permissions, Context, CommandError, MissingPermissions
from discord.utils import get
from discord import User, Member

from typing import Any
import json

# API
from src.data.api import *
# Logger
from src.utils import Logger

class Roles(commands.Cog):
    bot: commands.Bot
    colour_role_message_id: int | Any
    colour_role_message_id_map: dict[str, int | Any]
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        
        # Colour reaction role
        self.colour_role_message_id_map = {}
    
    # --- Prefix commands ---
    @commands.command(pass_context=True)
    @has_permissions(manage_roles=True)
    async def addRole(self, ctx: Context, user: discord.Member, *, role: discord.Role):
        """add @user with role"""
        # 1. Look for the role in the server's role list
        role_name = str(role)
        print(f"role_name = {role_name}")
        role = discord.utils.get(ctx.guild.roles, name=role_name)

        # 2. Check if it was found
        if role:
            await ctx.send(f"The role `{role_name}` already exists!")
        else:
            # 3. Create it if it doesn't exist
            role = await ctx.guild.create_role(name=role_name, colour=discord.Colour.blue(), reason="Bot create role test")
            await ctx.send(f"Created new role: {role.mention}")
        
        if role in user.roles:
            await ctx.send(f"{user.mention} already has the role {role.mention}")
        else:
            await user.add_roles(role)
            await ctx.send(f"Added {role.mention} to {user.mention}")
    
    @addRole.error
    async def addRole_err(self, ctx: Context, error: CommandError):
        if isinstance(error, MissingPermissions):
            await ctx.send("You do not have permissions to manage roles!")
        else:
            await self.check_role_err(ctx, error)
    
    @commands.command(pass_context=True)
    @has_permissions(manage_roles=True)
    async def rmRole(self, ctx: Context, user: discord.Member, *, role: discord.Role):
        """remove @user from role"""
        if role in user.roles:
            await user.remove_roles(role)
            await ctx.send(f"Removed {role.mention} from {user.mention}")
        else:
            await ctx.send(f"{user.mention} does not have the role {role.mention}")
    
    @rmRole.error
    async def rmRole_err(self, ctx: Context, error: CommandError):
        if isinstance(error, MissingPermissions):
            await ctx.send("You do not have permissions to manage roles!")
        else:
            await self.check_role_err(ctx, error)
    
    @commands.command(pass_context=True)
    @has_permissions(manage_roles=True)
    async def mkRole(self, ctx: Context, role_name: str):
        """make role"""
        # 1. Look for the role in the server's role list
        role = discord.utils.get(ctx.guild.roles, name=role_name)

        # 2. Check if it was found
        if role:
            await ctx.send(f"The role {role.mention} already exists!")
        else:
            # 3. Create it if it doesn't exist
            role = await ctx.guild.create_role(name=role_name, colour=discord.Colour.blue(), reason="Bot create role test")
            await ctx.send(f"Created new role: {role.mention}")
    
    @mkRole.error
    async def mkRole_err(self, ctx: Context, error: CommandError):
        if isinstance(error, MissingPermissions):
            await ctx.send("You do not have permissions to manage roles!")
        else:
            await self.check_role_err(ctx, error)
    
    # Prefix command Helper
    async def check_role_err(self, ctx: Context, error: CommandError):
        if isinstance(error, commands.CommandInvokeError):
            if "Forbidden" in str(error):
                await ctx.send("This role is forbidden!")
            else:
                await ctx.send("Command invoke error")
        elif isinstance(error, commands.MemberNotFound):
            await ctx.send(str(error))
        elif isinstance(error, commands.RoleNotFound):
            await ctx.send(str(error))
        else:
            await ctx.send("Command WTF error")
    
    # --- Slash Commands and events and fucntions for colour reaction role ---
    # -- Slash command --
    @app_commands.command(name="colour_role_msg_map", description="Create a message that lets users pick a colour role, bot developer only [roles]")
    @app_commands.guilds(*GUILDS)
    async def colour_role_msg_map(self, interaction: discord.Interaction):
        condition = await self.bot.is_owner(interaction.user)
        if not condition:
            await interaction.response.send_message(f"{interaction.user.mention} You are not my developer!")
            return
        await interaction.response.send_message(f"{interaction.user.mention} Developer, here is the colour role message id map:", ephemeral=True)
        map_str = json.dumps(self.colour_role_message_id_map, indent=2)
        await interaction.followup.send(f"```\n{map_str}\n```", ephemeral=True)
    
    @app_commands.command(name="colour_roles", description="Create a message that lets users pick a colour role, server admin only [roles]")
    @app_commands.guilds(*GUILDS)
    async def colour_roles(self, interaction: discord.Interaction):
        # Check guild
        guild_id = interaction.guild_id
        if guild_id is None:
            await interaction.response.send_message("You may not be in a server, you must be in a server to run this command")
            return
        
        # Check admin
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("You must be an admin to run this command", ephemeral=True) # sent only to the user
            return
        
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer(ephemeral=True)
        
        description = (
            "React to this message to get your color role!\n\n"
            "❤️ Red\n"
            "💙 Blue\n"
            "💚 Green\n"
            "💛 Yellow\n"
            "🧡 Orange\n"
        )
        
        embed = discord.Embed(title="Pick your colour!", description=description, color=discord.Colour.blurple())
        message = await interaction.channel.send(embed=embed)
        
        emojis = ["❤️", "💙", "💚", "💛", "🧡"]
        
        for emoji in emojis:
            await message.add_reaction(emoji)
        
        self.colour_role_message_id_map[guild_id] = message.id
        
        await interaction.followup.send("Colour role message created!", ephemeral=True)
    
    # -- Events --
    @commands.Cog.listener("on_reaction_add")
    async def on_reaction_add(self, reaction: discord.Reaction, user: User | Member):
        Logger.info(f"In server [{reaction.message.guild.name}] channel [{reaction.message.channel.name}], {user.display_name} reacted to a message")
        Logger.info(f"@{user.display_name} added: {reaction.emoji}")
        if user.bot:
            return
        
        emoji = reaction.emoji
        guild = reaction.message.guild
        channel = reaction.message.channel
        if emoji not in guild.emojis:
            await channel.send("I can't access that emoji")
            return
        
        roled = await self.colour_role_add_remove(reaction, user, add_remove=1)
        
        if not roled:
            channel = reaction.message.channel
            message = await channel.send(f"{user.mention} added: {reaction.emoji}")
            await message.add_reaction(reaction.emoji)
    
    @commands.Cog.listener("on_reaction_remove")
    async def on_reaction_remove(self, reaction: discord.Reaction, user: User | Member):
        Logger.info(f"In server [{reaction.message.guild.name}] channel [{reaction.message.channel.name}], {user.display_name} removed a reaction to a message")
        Logger.info(f"@{user.display_name} removed: {reaction.emoji}")
        if user.bot:
            return
        
        emoji = reaction.emoji
        guild = reaction.message.guild
        channel = reaction.message.channel
        if emoji not in guild.emojis:
            await channel.send("I can't access that emoji")
            return
        
        roled = await self.colour_role_add_remove(reaction, user, add_remove=0)
        
        if not roled:
            channel = reaction.message.channel
            await channel.send(f"{user.mention} removed: {reaction.emoji}")
    
    # -- Function --
    async def colour_role_add_remove(self, reaction: discord.Reaction, user: User | Member, add_remove: int = 0) -> bool:
        """0 for remove, else add"""
        role_corresponded = False
        
        # Check guild
        guild = reaction.message.guild
        if not guild:
            return
        guild_id = guild.id
        
        # Get role name
        emoji = str(reaction.emoji)
        reaction_role_map = {
            "❤️": "Red",
            "💙": "Blue",
            "💚": "Green",
            "💛": "Yellow",
            "🧡": "Orange"
        }
        
        # Get role colour
        role_colour_map = {"Red": "#E91E63",
                           "Blue": "#3498DB",
                           "Green": "#2ECC71",
                           "Yellow": "#F1C40F",
                           "Orange": "#E67E22"}
        
        
        
        if emoji in reaction_role_map:
            role_corresponded = True
            
            # Check reacted message
            colour_role_message_id = self.colour_role_message_id_map.get(guild_id)
            if colour_role_message_id is None:
                return
            if reaction.message.id != colour_role_message_id:
                await reaction.message.channel.send("Sorry, not this message now")
                return
            
            role_name = reaction_role_map[emoji]
            colour_name = role_colour_map.get(role_name)
            if not colour_name:
                Logger.warning("Map key error")
                reaction.message.channel.send("Color error")
                return
            colour = discord.Colour.from_str(colour_name)
            role = discord.utils.get(guild.roles, name=role_name, colour=colour)
            
            # Create it if it doesn't exist
            if not role:
                Logger.info(f"Role '{role_name}' does not exist, or colour not right, try making it")
                await reaction.message.channel.send(f"Role `{role_name}` does not exist, or colour not right, try making it")
                
                role = await reaction.message.guild.create_role(name=role_name, colour=colour, reason="For colour role")
                await reaction.message.channel.send(f"Created new role: {role.mention}")
                Logger.info(f"Created new role: {role_name}")
            
            if role and user:
                if add_remove: # else add
                    if not role in user.roles:
                        await user.add_roles(role)
                        Logger.info(f"Assigned {role_name} to {user}")
                        await reaction.message.channel.send(f"Assigned {role.mention} to {user.mention}")
                    else:
                        Logger.info(f"{user} already have {role_name}")
                        await reaction.message.channel.send(f"{user.mention} already have {role.mention}")
                else: # 0 for remove
                    if role in user.roles:
                        await user.remove_roles(role)
                        Logger.info(f"Removed {role_name} from {user}")
                        await reaction.message.channel.send(f"Removed {role.mention} from {user.mention}")
                    else:
                        Logger.info(f"{user} does not have {role_name}")
                        await reaction.message.channel.send(f"{user.mention} does not have {role.mention}")
            else:
                await reaction.message.channel.send(f"Sorry, role `{role_name}` does not exists")
        
        return role_corresponded
    
    
async def setup(bot: commands.Bot):
    await bot.add_cog(Roles(bot))
    