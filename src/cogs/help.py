import discord
from discord.ext import commands
from discord import app_commands

# Command Type
from typing import Union
from discord.app_commands import Command, AppCommand, ContextMenu, Group
CommandType = Union[Command, Group, ContextMenu, AppCommand]

# API
from src.data.api import *
# Logger
from src.utils import Logger

class Help(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="help", description="List all app commands")
    #@app_commands.guilds(*GUILDS)
    async def help(self, interaction: discord.Interaction):
        """動態抓取所有斜線指令並分類顯示"""
        
        # 建立基礎 Embed
        embed = discord.Embed(
            title="🤖 機器人指令說明選單",
            description="以下是目前所有已註冊的斜線指令，系統會自動更新：",
            color=0x3498db  # 藍色
        )

        bot_user = self.bot.user
        if bot_user.avatar:
            embed.set_thumbnail(url=self.bot.user.avatar.url)

        embed.set_author(name=bot_user.display_name, icon_url=bot_user.display_avatar)
        
        # 1. 取得所有全域指令
        # 這些是透過 tree.sync() 同步到 Discord 的指令
        #all_commands = self.bot.tree.get_commands()
        if not IS_CLOUD:
            all_commands: list[CommandType] = self.bot.tree.get_commands(guild=GUILD)
        else:
            all_commands: list[CommandType] = self.bot.tree.get_commands()
        
        # 2. 建立一個字典來存放分類後的指令 {Cog名稱: [指令列表]}
        categories: dict[str, list[str]] = {}

        for cmd in all_commands:
            # 獲取 Cog 的名稱
            # cmd.binding 通常是指向 Cog 實例
            cog_name = "No category"
            if hasattr(cmd, "binding") and cmd.binding:
                cog_name: str = cmd.binding.__class__.__name__
                cog_name = cog_name.replace("Cog", "").replace("cog", "")
            
            # 格式化指令為可點擊連結語法: </name:id>
            # 如果抓不到 ID (例如尚未同步)，則回退到普通 Markdown
            cmd_name = cmd.name
            cmd_id = cmd.id if hasattr(cmd, "id") else None
            cmd_mention = f"</{cmd_name}:{cmd_id}>" if cmd_id else f"`/{cmd_name}`"
            cmd_entry = f"{cmd_mention}: {cmd.description}"

            if cog_name not in categories:
                categories[cog_name] = []
            
            categories[cog_name].append(cmd_entry)

        # Boom duh
        """
        for cat_name, cmd_list in categories.items():
            categories[cat_name] = cmd_list[:5]
        """
        
        # 3. 將分類後的資料加入 Embed Field
        for cat_name, cmd_list in categories.items():
            embed.add_field(
                name=cat_name,
                value="\n".join(cmd_list),
                inline=False
            )

        embed.set_footer(text=f"請求者: {interaction.user.display_name} | 總計 {len(all_commands)} 個指令", icon_url=interaction.user.display_avatar.url)

        await interaction.response.send_message(embed=embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(Help(bot))