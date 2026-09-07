import discord
from discord.ext import commands
from discord import app_commands
from discord import User, Member
from discord.ext.commands import Context
import random

# Get joke
import requests
import aiohttp

# API
from src.data.api import *
# Info
from src.data.info import BotInfo
# Logger
from src.utils import Logger
# Helper
from src.utils import helper

class Fun(commands.Cog):
    """Fun cog"""
    bot: commands.Bot
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # --- Event ---    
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
            if not guild:
                return
            if guild.emojis:
                for emoji in guild.emojis:
                    await message.add_reaction(emoji)
        
        # Badwords
        badwords = BotInfo.bad_words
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
    async def add(self, ctx: commands.Context, left: int, right: int):
        """Adds two numbers together."""
        await ctx.send(left + right)

    @commands.command()
    async def roll(self, ctx: Context, dice: str):
        """Rolls a dice in NdN format, N must be under 50."""
        try:
            rolls, limit = map(int, dice.split('d'))
            if rolls > 50:
                await ctx.send(f"rolls {rolls} > 50 too big!")
                rolls = 50
            if limit > 50:
                await ctx.send(f"Dice size {limit} > 50 too big!")
                limit = 50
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
    
    @commands.command()
    async def joke(self, ctx: commands.Context):
        """Random joke, from api calling"""
        setup, punchline = self.get_joke_sync()
        
        async with ctx.typing():
            await ctx.send(setup)
            await ctx.send(punchline)
    
    # -- Get joke helper --
    @staticmethod
    def get_joke_sync() -> tuple[str, str]:
        """synchronously return (setup, punchline)"""
        url = "https://official-joke-api.appspot.com/random_joke"
        response: requests.models.Response = requests.get(url)
        parsed: dict[str, str] = response.json()
        Logger.info(f"Successfully got joke: {parsed}")
        setup = parsed.get("setup") or "Setup not found"
        punchline = parsed.get("punchline") or "Punch line not found"
        return (setup, punchline)
    
    async def get_joke(self) -> tuple[str, str]:
        """asynchronously return (setup, punchline)"""
        url = "https://official-joke-api.appspot.com/random_joke"
        
        # Create a ClientSession to send requests
        # In actual development, it is recommended to store the session within the Bot instance for reuse, 
        # as this is more efficient.
        async with aiohttp.ClientSession() as session:
            try:
                # Sending an asynchronous GET request using `async with`
                async with session.get(url) as response:
                    # Check HTTP status code
                    if response.status == 200:
                        # Use `await` to parse JSON; this is also an asynchronous operation.
                        parsed: dict[str, str] = await response.json()
                        
                        Logger.info(f"Successfully asynchronously got joke: {parsed}")
                        
                        setup = parsed.get("setup") or "Setup not found"
                        punchline = parsed.get("punchline") or "Punch line not found"
                        
                        #return f"**{setup}**\n\n||{punchline}||" # Discord's lightning strike effect is used here to obscure the punchline of the joke.
                        return (setup, punchline)
                    else:
                        Logger.warning(f"❌ Unable to retrieve joke, error code: {response.status}")
                        return ("Failed when", "getting joke")
            except Exception as e:
                Logger.warning(f"An error occurred with the network request: {e}")
                return ("API connecting", "failed somehow")
    
    # --- Slash Commands ---
    @app_commands.command(name="joke", description="Random joke, from api calling [fun]")
    @helper.maybe_guilds
    @helper.bot_in_guild()
    async def joke_slash(self, interaction: discord.Interaction):
        """Random joke, from api calling"""
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        #setup, punchline = self.get_joke_sync()
        setup, punchline = await self.get_joke()
        
        async with interaction.channel.typing():
            await interaction.channel.send(setup)
            await interaction.channel.send(punchline)
        
        if ("failed" in setup.lower()) or ("failed" in punchline.lower()):
            await interaction.followup.send("Failed getting joke! ❌")
        else:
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
    @app_commands.describe(food="The food you want to eat")
    @app_commands.autocomplete(food=food_autocomplete)
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def eat_auto(self, interaction: discord.Interaction, food: str):
        await interaction.response.send_message(f"You ate a delicious {food}!")
    
        
async def setup(bot: commands.Bot):
    await bot.add_cog(Fun(bot))
