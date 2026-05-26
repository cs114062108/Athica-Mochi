import discord
from discord import app_commands
from discord.ext import commands

class ContextMenuCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        
        # 1. 在初始化時定義 ContextMenu 物件
        # 注意：在類別內必須使用 app_commands.ContextMenu 而不是裝飾器
        
        # -- message --
        self.msg_ctx_menu = app_commands.ContextMenu(
            name="Get message ID",
            callback=self.get_message_id_callback, # 指定回呼函式
        )
        self.this_so_dian = app_commands.ContextMenu(
            name="Bot thinks this is dian",
            callback=self.bot_think_this_dian_callback,
        )
        # -- user --
        self.user_ctx_menu = app_commands.ContextMenu(
            name="See member join date time",
            callback=self.get_joined_date_callback, # 指定回呼函式
        )
        self.get_user_avatar = app_commands.ContextMenu(
            name="Get user display avatar",
            callback=self.get_user_avatar_callback
        )
        
        # 2. 將它們加入到機器人的指令樹中
        self.bot.tree.add_command(self.msg_ctx_menu)
        self.bot.tree.add_command(self.user_ctx_menu)
        self.bot.tree.add_command(self.this_so_dian)
        self.bot.tree.add_command(self.get_user_avatar)

    # 3. 定義回呼函式 (注意：這裡的參數必須正確對應類型)
    async def get_message_id_callback(self, interaction: discord.Interaction, message: discord.Message):
        await interaction.response.send_message(f"The ID of this message is:`{message.id}`", ephemeral=True)

    async def get_joined_date_callback(self, interaction: discord.Interaction, member: discord.Member):
        joined = member.joined_at.strftime("%Y/%m/%d %H:%M:%S") if member.joined_at else "UNKNOWN"
        await interaction.response.send_message(f"**{member.display_name}** joined the server at:`{joined}`")

    async def bot_think_this_dian_callback(self, interaction: discord.Interaction, message: discord.Message):
        await message.add_reaction('🛐')
        await interaction.response.send_message("I have reacted 🛐 to the message", ephemeral=True)
    
    async def get_user_avatar_callback(self, interaction: discord.Interaction, member: discord.Member):
        await interaction.response.send_message(member.display_avatar)
    
    # 4. 當 Cog 被移除時，記得也從樹中移除指令 (選用，但建議加上)
    async def cog_unload(self):
        self.bot.tree.remove_command(self.msg_ctx_menu.name, type=self.msg_ctx_menu.type)
        self.bot.tree.remove_command(self.user_ctx_menu.name, type=self.user_ctx_menu.type)
        self.bot.tree.remove_command(self.this_so_dian, type=self.this_so_dian.type)
        self.bot.tree.remove_command(self.get_user_avatar, type=self.get_user_avatar.type)

async def setup(bot: commands.Bot):
    await bot.add_cog(ContextMenuCog(bot))