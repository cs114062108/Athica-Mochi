import discord
from discord.ext import commands
from discord.ext.commands import has_permissions, Context, CommandError, MissingPermissions
from discord.utils import get
from discord import User, Member

# API
from src.data.api import *
# Logger
from src.utils import Logger

class Admin(commands.Cog):
    bot: commands.Bot
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        
    # --- Prefix commands ---
    @commands.command()
    @has_permissions(kick_members=True) # Check if user has permision
    async def kick(self, ctx: Context, member: discord.Member, *, reason=None):
        """kick @member"""
        # Forbidden
        if member == self.bot.user:
            Logger.warning(f"Help! {ctx.author.name} tried to make me kick myself!")
            await ctx.message.reply(f"{ctx.author.mention} made me kick myself! Boo hoo!")
            await ctx.send(f"But I, {self.bot.user.mention}, will not fall for it, {ctx.author.mention}!")
            return
        if member == ctx.author:
            Logger.info(f"{ctx.author.name} tried to kick himself!")
            await ctx.message.reply(f"{ctx.author.mention}, what are you doing?! Don't kick yourself!")
            return
        
        # Not Developer
        condition = await self.bot.is_owner(member)
        if condition:
            Logger.info(f"{ctx.author.name} tried to kick my delevoper {member.display_name}!")
            await ctx.message.reply(f"{member.mention} is my delevoper, {ctx.author.mention}! Don't you dare kick him!")
            return
        
        await member.kick(reason=reason)
        Logger.info(f"User {member.name} has been kicked")
        await ctx.send(f"User {member.mention} has been kicked")

    @kick.error
    async def kick_error(self, ctx: Context, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("You don't have permission to kick people!")

    @commands.command()
    @has_permissions(ban_members=True) # Check if user has permision
    async def ban(self, ctx: Context, member: discord.Member, *, reason=None):
        """not tested, don't run"""
        # Forbidden
        if member == self.bot.user:
            return
        if member == ctx.author:
            return
        
        # Not Developer
        condition = await self.bot.is_owner(member)
        if condition:
            return
        
        await member.ban(reason=reason)
        print(f"User {member.name} has been banned")
        await ctx.send(f"User {member.mention} has been banned")

    @ban.error
    async def ban_error(self, ctx: Context, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("You don't have permission to ban people!")
            
    @commands.command()
    @has_permissions(administrator=True)
    async def unban(self, ctx: Context, member: discord.Member, *, reason=None):
        """not tested, don't run"""
        # Forbidden
        if member == self.bot.user:
            return
        if member == ctx.author:
            return
        
        # not being run for some reason
        banned_users = await ctx.guild.bans()
        print(f"banned_users: {banned_users}")
        member_name, member_discriminator = member.split("#")
        print(member_name)
        
        for ban_entry in banned_users:
            print(ban_entry)
            user: User = ban_entry.user
            
            if (user.name, user.discriminator) == (member_name, member_discriminator):
                await ctx.guild.unban(user)
                await ctx.send(f"Unbanned {user.mention}")
                return

    @unban.error
    async def unban_error(self, ctx: Context, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("You don't have permission to unban people!")
    
    @commands.command()
    @has_permissions(administrator=True)
    async def admin(self, ctx: Context, *, reason=None):
        """says if you are an admin"""
        await ctx.send("Yes you are an admin")
    
    @admin.error
    async def admin_error(self, ctx: Context, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("No! You are not an admin!")
    
        
async def setup(bot: commands.Bot):
    #await bot.add_cog(Admin(bot))
    Logger.info("Admin: Won't load the commands")
        