import discord
from discord.ext import commands
from discord import app_commands
from discord import User, Member
from discord.ext.commands import Context
import requests
import random

# API
from src.data.api import *
# Logger
from src.utils import Logger

class Fun(commands.Cog):
    """Fun cog"""
    bot: commands.Bot
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # --- Event ---
    """
    @commands.Cog.listener()
    async def on_reaction_add(self, reaction: discord.Reaction, user: User | Member):
        Logger.info(f"In server [{reaction.message.guild.name}] channel [{reaction.message.channel.name}], @{user.display_name} reacted to a message")
        Logger.info(f"@{user.display_name} added: {reaction.emoji}")
        if user.bot:
            return
        
        channel = reaction.message.channel
        message = await channel.send(f"{user.mention} added: {reaction.emoji}")
        await message.add_reaction(reaction.emoji)
    """
    
    """
    @commands.Cog.listener()
    async def on_reaction_remove(self, reaction: discord.Reaction, user: User | Member):
        Logger.info(f"In server [{reaction.message.guild.name}] channel [{reaction.message.channel.name}], {user.display_name} removed a reaction to a message")
        Logger.info(f"@{user.display_name} removed: {reaction.emoji}")
        if user.bot:
            return
        
        channel = reaction.message.channel
        await channel.send(f"{user.mention} removed: {reaction.emoji}")
    """
        
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author == self.bot.user:
            return
        
        # React
        if "happy" in message.content.lower():
            emoji = "😃"
            await message.add_reaction(emoji)
        
        # Emoji
        if "emoji" in message.content.lower():
            guild = message.guild
            if guild.emojis:
                for emoji in guild.emojis:
                    await message.add_reaction(emoji)
        
        # Badwords
        badwords = ["juju", "bochi"]
        deleted = False
        for badword in badwords:
            if badword in message.content.lower():
                async with message.channel.typing():
                    if not deleted:
                        await message.reply(f"# {message.author.mention} Censored!")
                        await message.delete()
                        deleted = True
                    await message.channel.send(f"## {message.author.mention} Don't you dare send `'{badword}'` again, otherwise there will be consequences!!")
    
    # --- Prefix Commands ---
    @commands.command()
    async def joke(self, ctx: commands.Context):
        """Random joke, from api calling"""
        response = requests.get('https://official-joke-api.appspot.com/random_joke')
        parsed: dict[str, object] = response.json()
        Logger.info(response.json())
        setup = parsed.get("setup") or "Setup not found"
        punchline = parsed.get("punchline") or "Punch line not found"
        
        async with ctx.typing():
            await ctx.send(setup)
            await ctx.send(punchline)
    
    @commands.command()
    async def add(self, ctx: commands.Context, left: int, right: int):
        """Adds two numbers together."""
        await ctx.send(left + right)

    @commands.command()
    async def roll(self, ctx: Context, dice: str):
        """Rolls a dice in NdN format."""
        try:
            rolls, limit = map(int, dice.split('d'))
        except Exception:
            await ctx.send('Format has to be in NdN!')
            return

        result = ', '.join(str(random.randint(1, limit)) for r in range(rolls))
        await ctx.send(result)

    @commands.command(description='For when you wanna settle the score some other way')
    async def choose(self, ctx: Context, *choices: str):
        """Chooses between multiple choices."""
        await ctx.send(random.choice(choices))

    @commands.command()
    async def repeat(self, ctx: Context, times: int, content: str = 'repeating...'):
        """Repeats a message multiple times (<= 20)."""
        async with ctx.typing():
            if times <= 20:
                lenth_to_cut = len(f"!repeat {times}")
                if "\n" in ctx.message.content:
                    content = ctx.message.content[lenth_to_cut:]
                    Logger.info("'enter' in content")
                for i in range(times):
                    await ctx.send(f"**{i+1}**: {content}")
            else:
                await ctx.send(f"{ctx.author.mention} {times} > 20 too much!")
                await ctx.send(f"||{' '*100}||")
                for i in range(20):
                    await ctx.send(f"**{i+1}**: {ctx.author.mention} ||{' '*100}||")
    
    @commands.command()
    async def joined(self, ctx: Context, member: discord.Member):
        """Says when a member joined."""
        # Joined at can be None in very bizarre cases so just handle that as well
        if member.joined_at is None:
            await ctx.send(f'{member.mention} has no join date.')
        else:
            await ctx.send(f'{member.mention} joined {discord.utils.format_dt(member.joined_at)}')
    
    # --- Slash Commands ---
    @app_commands.command(name="joke", description="Random joke, from api calling [fun]")
    @app_commands.guilds(*GUILDS)
    async def joke_slash(self, interaction: discord.Interaction):
        """Random joke, from api calling"""
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        response = requests.get('https://official-joke-api.appspot.com/random_joke')
        parsed: dict[str, object] = response.json()
        Logger.info(response.json())
        setup = parsed.get("setup") or "Setup not found"
        punchline = parsed.get("punchline") or "Punch line not found"
        
        async with interaction.channel.typing():
            await interaction.channel.send(setup)
            await interaction.channel.send(punchline)
        
        await interaction.followup.send("Joke get!")
    
    # -- Slash command autocomplete test --
    # 1. Define the logic that finds matches
    async def food_autocomplete(
        self, 
        interaction: discord.Interaction, 
        current: str
    ) -> list[app_commands.Choice[str]]:
        food_list = ["Apple", "Banana", "Carot", "Dumpling", "Egg", "Feast", "Grape"]
        
        # Check developer
        condition = await self.bot.is_owner(interaction.user)
        if not condition:
            return [app_commands.Choice(name="You are not my developer", value=interaction.user.display_name)]
        
        # Filter the list based on what the user has typed so far (current)
        return [
            app_commands.Choice(name=food, value=food)
            for food in food_list if current.lower() in food.lower()
        ][:25] # Always slice to 25!

    # 2. Attach it to your command
    @app_commands.command(name="eat_autocompleted", description="Choose and enter what you want to eat, autocomplete test [fun]")
    @app_commands.guilds(*GUILDS)
    @app_commands.describe(food="The food you want to eat")
    @app_commands.autocomplete(food=food_autocomplete)
    async def eat_auto(self, interaction: discord.Interaction, food: str):
        await interaction.response.send_message(f"You ate a delicious {food}!")
    
        
async def setup(bot: commands.Bot):
    await bot.add_cog(Fun(bot))
