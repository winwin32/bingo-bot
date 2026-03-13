import os
import discord
from discord.ext import commands
from dotenv import load_dotenv
import bingo_bot_core  # our core logic

# Load environment variables
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")  # Bot token from env

# Create a single bot instance
intents = discord.Intents.default()
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)

# Initialize core with this bot
bingo_bot_core.setup(bot)

# Guild ID for instant slash command sync
GUILD_ID = 600888838906314773  # Replace with your server ID

@bot.event
async def on_ready():
    guild = discord.Object(id=GUILD_ID)
    await bot.tree.sync(guild=guild)  # Instant sync for testing
    print(f"Logged in as {bot.user} and commands synced to guild {GUILD_ID}")

bot.run(TOKEN)