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
# Helper
from src.utils import helper

class Help(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # 用來快取遠端指令 ID，避免每次 help 都要去爬 API 導致 Rate Limit
        self.cmd_cache: dict[str, str] = {}

    async def get_command_ids(self):
        """Fetch currently synced command IDs from Discord API."""
        try:
            # fetch_commands will return a List[AppCommand]
            # Only these items have genuine IDs
            if not IS_CLOUD:
                # Fetching guild-specific commands
                synced_commands = await self.bot.tree.fetch_commands(guild=GUILD)
            else:
                # Fetching global commands
                synced_commands = await self.bot.tree.fetch_commands()
            self.cmd_cache = {cmd.name: str(cmd.id) for cmd in synced_commands}
            Logger.info(f"Command cache updated: {len(self.cmd_cache)} commands found.")
        except Exception as e:
            Logger.warning(f"Failed to fetch remote command IDs: {e}")
    
    @app_commands.command(name="help", description="List all app commands")
    #@app_commands.guilds(*GUILDS)
    @helper.maybe_guilds
    async def help(self, interaction: discord.Interaction):
        """
        Displays categorized commands.
        If a command ID is in cache, it uses the clickable mention format </name:id>.
        """
        # Acknowledge that a message should be sent later (ignore the default 3 seconds)
        await interaction.response.defer()
        
        # 建立基礎 Embed
        embed = discord.Embed(
            title="📖 Robot Instruction Description Menu",
            description="以下是目前所有已註冊的斜線指令，系統會自動更新：",
            color=0x3498db  # 藍色
        )

        bot_user = self.bot.user
        if bot_user.avatar:
            embed.set_thumbnail(url=self.bot.user.avatar.url)

        embed.set_author(name=bot_user.display_name, icon_url=bot_user.display_avatar)
        
        # 如果快取是空的，先抓一次
        if not self.cmd_cache:
            await self.get_command_ids()
        
        # 1. 取得所有全域指令
        # 這些是透過 tree.sync() 同步到 Discord 的指令
        #all_commands = self.bot.tree.get_commands()
        if not IS_CLOUD:
            all_commands = self.bot.tree.get_commands(guild=GUILD)
        else:
            all_commands = self.bot.tree.get_commands()
        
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
            """
            cmd_name = cmd.name
            cmd_id = cmd.id if hasattr(cmd, "id") else None
            cmd_mention = f"</{cmd_name}:{cmd_id}>" if cmd_id else f"`/{cmd_name}`"
            """
            
            # 嘗試從快取中比對 ID
            cmd_id = self.cmd_cache.get(cmd.name)
            
            # 格式化連結語法: </name:id>
            if cmd_id:
                # 成功找到 ID，顯示為藍色連結
                cmd_mention = f"</{cmd.name}:{cmd_id}>"
            else:
                # 找不到 ID (可能剛同步完還沒抓到)，顯示為普通程式碼區塊
                cmd_mention = f"`/{cmd.name}`"
            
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

        await interaction.followup.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Help(bot))