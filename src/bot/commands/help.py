import discord

from src.styles import STYLE


async def help_command(interaction: discord.Interaction):
    embed = discord.Embed(
        title="📚 Команди Guild Monitor",
        description="*Відповіді видно тільки вам*",
        color=STYLE.colors.INFO
    )

    commands = [
        ("`/check <ім'я> <сервер> [регіон]`", "🔍 Перевірити гравця"),
        ("`/stats [дні]`", "📊 Статистика"),
        ("`/recent [кількість]`", "📋 Останні інциденти"),
        ("`/status`", "📡 Статус бота"),
        ("`/forcecheck`", "🔄 Примусова перевірка (адмін)"),
        ("`/help`", "❓ Ця довідка"),
    ]

    for cmd, desc in commands:
        embed.add_field(name=cmd, value=desc, inline=False)

    embed.add_field(
        name="💡 Приклади /check",
        value="```\n/check Ygwoods Terokkar eu\n/check Thrall Tarren-Mill eu\n```",
        inline=False
    )

    embed.set_footer(text=STYLE.texts.FOOTER_SIMPLE)
    await interaction.response.send_message(embed=embed, ephemeral=True)
