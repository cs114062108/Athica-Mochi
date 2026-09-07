import discord
from discord.ext import commands
from discord import app_commands
from discord.ext.commands import has_permissions, Context, CommandError, MissingPermissions
from discord.utils import get
from discord import User, Member

# Eval
import inspect
import io
import textwrap
import traceback
from contextlib import redirect_stdout

# Warning Detect
import warnings

# API
from src.data.api import *
# Logger
from src.utils import Logger
# Helper
from src.utils import helper

class Eval(commands.Cog):
    bot: commands.Bot
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
    
    # --- App commands ---
    @app_commands.command(name="eval", description="Evaluates an expression")
    @app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
    @helper.maybe_guilds
    async def eval_slash(self, interaction: discord.Interaction, expr: str):
        await interaction.response.defer()
        
        try:
            result = eval(expr)
            await interaction.followup.send(f"`{expr}` = `{result}`")
        except Exception as err:
            await interaction.followup.send(f"{err.__class__.__name__}: {err}")
    
    # --- Prefix commands ---
    @commands.command(name="eval")
    async def _eval(self, ctx: commands.Context, *, expr: str):
        """Evaluates an expression
        
        Args:
            expr (str): The expression you want to evaluate
        """
        try:
            result = eval(expr)
            await ctx.send(result)
        except Exception as err:
            await ctx.send(f"{err.__class__.__name__}: {err}")
    
    @commands.is_owner()
    @commands.command(name="exec")
    async def _exec(self, ctx: commands.Context, *, body: str):
        """Executes python code"""
        env = {
            'ctx': ctx,
            'bot': self.bot,
            'channel': ctx.channel,
            'author': ctx.author,
            'guild': ctx.guild,
            'message': ctx.message,
            'source': inspect.getsource
        }

        def cleanup_code(content: str):
            """Automatically removes code blocks from the code."""
            # remove ```py\n```
            if content.startswith('```') and content.endswith('```'):
                return '\n'.join(content.split('\n')[1:-1])

            # remove `foo`
            return content.strip('` \n')

        env.update(globals())

        body = cleanup_code(body)
        stdout = io.StringIO()
        err = warn = out = None

        to_compile = f'async def func():\n{textwrap.indent(body, "  ")}'

        def paginate(text: str):
            '''Simple generator that paginates text.'''
            last = 0
            pages = []
            for curr in range(0, len(text)):
                if curr % 1980 == 0:
                    pages.append(text[last:curr])
                    last = curr
                    appd_index = curr
            if appd_index != len(text)-1:
                pages.append(text[last:curr])
            return list(filter(lambda a: a != '', pages))
        
        try:
            exec(to_compile, env)
        except Exception as e:
            err = await ctx.send(f'```\n{e.__class__.__name__}: {e}\n```')
            return await ctx.message.add_reaction('\u2049')

        func = env['func']
        try:
            # This tells Python: "Treat RuntimeWarnings as actual Errors"
            with warnings.catch_warnings(record=True) as w:
                with redirect_stdout(stdout):
                    ret = await func()
                
                # Deal with warning
                if len(w) > 0:
                    warning = w[-1]
                    warning_type = warning.category.__name__ if warning.category else "No Category"
                    Logger.info(f"{warning_type}: {warning.message}")
                    warn = await ctx.send(f"```\n{warning_type}: {warning.message}\n```")
                    
        except Exception as e:
            value = stdout.getvalue()
            err = await ctx.send(f'```\n{value}{traceback.format_exc()}\n```')
        else:
            if not warn:
                value = stdout.getvalue()
                if ret is None:
                    if value:
                        try:
                            out = await ctx.send(f'```\n{value}\n```')
                        except:
                            paginated_text = paginate(value)
                            for page in paginated_text:
                                if page == paginated_text[-1]:
                                    out = await ctx.send(f'```\n{page}\n```')
                                    break
                                await ctx.send(f'```\n{page}\n```')
                else:
                    try:
                        out = await ctx.send(f'```\n{value}{ret}\n```')
                    except:
                        paginated_text = paginate(f"{value}{ret}")
                        for page in paginated_text:
                            if page == paginated_text[-1]:
                                out = await ctx.send(f'```\n{page}\n```')
                                break
                            await ctx.send(f'```\n{page}\n```')

        if out:
            await ctx.message.add_reaction('\u2705')  # check
        elif warn:
            await ctx.message.add_reaction('\u270A')  # fist
        elif err:
            await ctx.message.add_reaction('\u2049')  # x
        else:
            await ctx.message.add_reaction('\u2705')
    
    @_exec.error
    async def _exec_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.NotOwner):
            await ctx.send(f"{ctx.author.mention} You are not my owner or developer!")
            Logger.info(f"{ctx.author.display_name} {ctx.author.name} is not the bot's owner or developer!")
        else:
            await ctx.send("Oops, some error not handled!")
            Logger.warning("Command !exec error not handled:")
            Logger.warning(type(error))
            Logger.warning(str(error))
           
            
async def setup(bot: commands.Bot):
    await bot.add_cog(Eval(bot))
