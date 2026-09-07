import discord
from discord import app_commands
from discord.ext import commands

class ContextMenuCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        
        # 1. Define the ContextMenu object during initialization
        # Note: You must use app_commands.ContextMenu instead of decorators within a category
        # -- message --
        self.get_msg_id = app_commands.ContextMenu(
            name="Get message ID",
            callback=self.get_message_id_callback, # assign callback function
        )
        self.this_so_dian = app_commands.ContextMenu(
            name="Bot thinks this is dian",
            callback=self.bot_think_this_dian_callback,
        )
        # -- user --
        self.user_ctx_menu = app_commands.ContextMenu(
            name="See member join date time",
            callback=self.get_joined_date_callback, # assign callback function
        )
        self.get_user_avatar = app_commands.ContextMenu(
            name="Get user display avatar",
            callback=self.get_user_avatar_callback
        )
        
        # 2. Assign the DM context rules manually
        # -- message --
        self.get_msg_id.allowed_contexts = app_commands.AppCommandContext(guild=True, dm_channel=True, private_channel=True)
        # -- user --
        self.get_user_avatar.allowed_contexts = app_commands.AppCommandContext(guild=True, dm_channel=True, private_channel=True)
        
        # 3. Add them to the robot's command tree
        self.bot.tree.add_command(self.get_msg_id)
        self.bot.tree.add_command(self.user_ctx_menu)
        self.bot.tree.add_command(self.this_so_dian)
        self.bot.tree.add_command(self.get_user_avatar)

    # 3. Define the callback function (Note: the parameters here must correspond to the correct types)
    async def get_message_id_callback(self, interaction: discord.Interaction, message: discord.Message):
        await interaction.response.send_message(f"The ID of this message is:`{message.id}`")

    async def get_joined_date_callback(self, interaction: discord.Interaction, member: discord.Member):
        joined = member.joined_at.strftime("%Y/%m/%d %H:%M:%S") if member.joined_at else "UNKNOWN"
        guild = interaction.guild
        nick_str = ""
        if member.nick:
            nick_str = f", also known as *{member.nick},*"
        await interaction.response.send_message(f"**{member.display_name}**{nick_str} joined this server `{guild.name}` at:`{joined}`")

    async def bot_think_this_dian_callback(self, interaction: discord.Interaction, message: discord.Message):
        await message.add_reaction('🛐')
        await interaction.response.send_message("I have reacted 🛐 to the message", ephemeral=True)
    
    async def get_user_avatar_callback(self, interaction: discord.Interaction, member: discord.Member):
        await interaction.response.send_message(member.display_avatar)
    
    # 4. When Cog is removed, remember to also remove the command from the tree (optional, but recommended)
    async def cog_unload(self):
        self.bot.tree.remove_command(self.get_msg_id.name, type=self.get_msg_id.type)
        self.bot.tree.remove_command(self.user_ctx_menu.name, type=self.user_ctx_menu.type)
        self.bot.tree.remove_command(self.this_so_dian, type=self.this_so_dian.type)
        self.bot.tree.remove_command(self.get_user_avatar, type=self.get_user_avatar.type)

async def setup(bot: commands.Bot):
    await bot.add_cog(ContextMenuCog(bot))