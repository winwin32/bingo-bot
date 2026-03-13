import discord
from discord import app_commands
from discord.ext import commands
import json
import os

bot = None  # will be assigned in setup(bot)

# ---------- Files ----------
BINGO_FILE = "bingo_details.json"
COMPLETED_FILE = "completed_tiles.json"
CHANGELOG_FILE = "changelog.json"

# ---------- Helper Functions ----------
def load_json(file_path):
    if not os.path.exists(file_path):
        return {}
    with open(file_path, "r") as f:
        return json.load(f)

def save_json(file_path, data):
    with open(file_path, "w") as f:
        json.dump(data, f, indent=4)

def load_bingo_details():
    with open(BINGO_FILE) as f:
        return json.load(f)

def save_bingo_details(data):
    with open(BINGO_FILE, "w") as f:
        json.dump(data, f, indent=4)

def load_completed():
    return load_json(COMPLETED_FILE)

def save_completed(data):
    save_json(COMPLETED_FILE, data)

def load_changelog():
    return load_json(CHANGELOG_FILE)

def save_changelog(data):
    save_json(CHANGELOG_FILE, data)

def add_to_changelog(entry):
    changelog = load_changelog()
    if not isinstance(changelog, list):
        changelog = []
    changelog.append(entry)
    save_changelog(changelog)

# ---------- Setup function ----------
def setup(passed_bot):
    global bot
    bot = passed_bot

    # Load bingo data dynamically
    bingo_data = load_bingo_details()
    global APPROVAL_CHANNEL_ID, AUDIT_LOG_CHANNEL_ID, TEAM_NAMES, TEAM_BOARDS, BINGO_TITLE
    APPROVAL_CHANNEL_ID = bingo_data["approval_channel"]
    AUDIT_LOG_CHANNEL_ID = bingo_data["audit_channel"]
    TEAM_NAMES = {
        "Team 1": bingo_data["team_1_name"],
        "Team 2": bingo_data["team_2_name"]
    }
    TEAM_BOARDS = {
        TEAM_NAMES["Team 1"]: bingo_data["team_1_board"],
        TEAM_NAMES["Team 2"]: bingo_data["team_2_board"]
    }
    BINGO_TITLE = bingo_data["bingo_name"]

    # Register commands
    register_commands()

# ---------- Tile Select ----------
class TileSelect(discord.ui.Select):
    def __init__(self, screenshot, requester, team_name):
        bingo_data = load_bingo_details()
        completed = load_completed().get(team_name, [])
        hidden_tiles = []
        if team_name == TEAM_NAMES["Team 1"]:
            hidden_tiles = bingo_data.get("team_1_hidden", [])
        elif team_name == TEAM_NAMES["Team 2"]:
            hidden_tiles = bingo_data.get("team_2_hidden", [])

        tiles = [tile for tile in TEAM_BOARDS[team_name] if tile not in completed and tile not in hidden_tiles]
        if not tiles:
            tiles = ["No available tiles"]

        options = [discord.SelectOption(label=tile, value=tile) for tile in tiles]

        super().__init__(placeholder="Select the bingo tile", min_values=1, max_values=1, options=options)
        self.screenshot = screenshot
        self.requester = requester
        self.team_name = team_name

    async def callback(self, interaction: discord.Interaction):
        tile = self.values[0]
        completed = load_completed().get(self.team_name, [])
        if tile in completed:
            await interaction.response.send_message(
                f"❌ Tile '{tile}' has already been completed for {self.team_name}.",
                ephemeral=True
            )
            return

        bingo_data = load_bingo_details()
        hidden_tiles = bingo_data.get("team_1_hidden" if self.team_name == TEAM_NAMES["Team 1"] else "team_2_hidden", [])
        if tile in hidden_tiles:
            await interaction.response.send_message(
                f"❌ Tile '{tile}' is currently hidden for {self.team_name}.",
                ephemeral=True
            )
            return

        await interaction.response.send_message(
            embed=discord.Embed(
                title="Confirm Submission",
                description=f"Tile: **{tile}**\nPress confirm to submit.",
                color=discord.Color.blue()
            ).set_image(url=self.screenshot.url),
            view=ConfirmSubmissionView(self.screenshot, self.requester, tile, self.team_name),
            ephemeral=True
        )

class TileSelectView(discord.ui.View):
    def __init__(self, screenshot, requester, team_name):
        super().__init__(timeout=60)
        self.add_item(TileSelect(screenshot, requester, team_name))

# ---------- Confirm Submission ----------
class ConfirmSubmissionView(discord.ui.View):
    def __init__(self, screenshot, requester, tile, team_name):
        super().__init__(timeout=60)
        self.screenshot = screenshot
        self.requester = requester
        self.tile = tile
        self.team_name = team_name

    @discord.ui.button(label="Confirm Submission", style=discord.ButtonStyle.success)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        member = interaction.guild.get_member(self.requester.id)
        if not discord.utils.get(member.roles, name=self.team_name):
            await interaction.response.send_message(
                f"❌ You must have the {self.team_name} role to submit.",
                ephemeral=True
            )
            return

        approval_channel = bot.get_channel(APPROVAL_CHANNEL_ID)
        embed = discord.Embed(
            title="Bingo Submission Request",
            description=f"Submitted by {interaction.user.mention}",
            color=discord.Color.orange()
        )
        embed.add_field(name="Team", value=self.team_name)
        embed.add_field(name="Tile", value=self.tile)
        embed.set_image(url=self.screenshot.url)

        await approval_channel.send(
            embed=embed,
            view=ApprovalView(self.requester, self.screenshot, self.team_name, self.tile)
        )

        await interaction.response.send_message("✅ Submission sent for approval.", ephemeral=True)
        self.stop()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.danger)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("❌ Submission cancelled.", ephemeral=True)
        self.stop()

# ---------- Approval ----------
class ApprovalView(discord.ui.View):
    def __init__(self, requester, screenshot, team_name, tile):
        super().__init__(timeout=None)
        self.requester = requester
        self.screenshot = screenshot
        self.team_name = team_name
        self.tile = tile

    @discord.ui.button(label="Approve", style=discord.ButtonStyle.success)
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):
        member = interaction.guild.get_member(interaction.user.id)
        if not discord.utils.get(member.roles, name="Councilor"):
            await interaction.response.send_message("❌ Only Councilors can approve submissions.", ephemeral=True)
            return

        completed = load_completed()
        if self.team_name not in completed:
            completed[self.team_name] = []
        if self.tile not in completed[self.team_name]:
            completed[self.team_name].append(self.tile)
        save_completed(completed)

        add_to_changelog({
            "timestamp": str(discord.utils.utcnow()),
            "action": "approved",
            "team": self.team_name,
            "tile": self.tile,
            "submitted_by": str(self.requester),
            "submitted_id": self.requester.id
        })

        audit_channel = bot.get_channel(AUDIT_LOG_CHANNEL_ID)
        embed = discord.Embed(
            title="✅ Tile Completed",
            description=f"{self.team_name} completed **{self.tile}**",
            color=discord.Color.green()
        )
        embed.add_field(name="Submitted by", value=self.requester.mention)
        embed.set_image(url=self.screenshot.url)
        if audit_channel:
            await audit_channel.send(embed=embed)

        await interaction.response.defer()
        await interaction.message.delete()

    @discord.ui.button(label="Deny", style=discord.ButtonStyle.danger)
    async def deny(self, interaction: discord.Interaction, button: discord.ui.Button):
        add_to_changelog({
            "timestamp": str(discord.utils.utcnow()),
            "action": "denied",
            "team": self.team_name,
            "tile": self.tile,
            "submitted_by": str(self.requester),
            "submitted_id": self.requester.id
        })
        embed = discord.Embed(
            title="❌ Submission Denied",
            description=f"{self.requester.mention}'s submission was denied.",
            color=discord.Color.red()
        )
        audit_channel = bot.get_channel(AUDIT_LOG_CHANNEL_ID)
        if audit_channel:
            await audit_channel.send(embed=embed)

        await interaction.response.defer()
        await interaction.message.delete()

# ---------- Register Commands ----------
def register_commands():
    # Bingo submission
    @bot.tree.command(name="bingo_submission", description=f"Submit a bingo tile completion for **{BINGO_TITLE}**")
    @app_commands.describe(screenshot="Upload screenshot proof")
    async def bingo_submission(interaction: discord.Interaction, screenshot: discord.Attachment):
        if not screenshot.content_type or not screenshot.content_type.startswith("image/"):
            await interaction.response.send_message("❌ Please upload a valid image.", ephemeral=True)
            return

        member = interaction.guild.get_member(interaction.user.id)
        team_name = None
        for name in TEAM_NAMES.values():
            if discord.utils.get(member.roles, name=name):
                team_name = name
                break
        if not team_name:
            await interaction.response.send_message("❌ You must have a team role to submit.", ephemeral=True)
            return

        await interaction.response.send_message(
            "Select the bingo tile you completed:",
            view=TileSelectView(screenshot, interaction.user, team_name),
            ephemeral=True
        )

    # Councilor toggle tiles
    @bot.tree.command(name="toggle_tiles", description="Hide or reveal bingo tiles for a team (Councilor only)")
    @app_commands.describe(team="Select the team", tiles="Comma-separated list of tiles", hide="Hide or reveal these tiles")
    async def toggle_tiles(interaction: discord.Interaction, team: str, tiles: str, hide: bool):
        member = interaction.guild.get_member(interaction.user.id)
        if not discord.utils.get(member.roles, name="Councilor"):
            await interaction.response.send_message("❌ You do not have permission to toggle tiles.", ephemeral=True)
            return

        if team not in TEAM_NAMES.values():
            await interaction.response.send_message(f"❌ Invalid team. Must be one of: {', '.join(TEAM_NAMES.values())}", ephemeral=True)
            return

        tile_list = [tile.strip() for tile in tiles.split(",")]

        bingo_data = load_bingo_details()
        hidden_key = "team_1_hidden" if team == TEAM_NAMES["Team 1"] else "team_2_hidden"
        current_hidden = bingo_data.get(hidden_key, [])

        if hide:
            for tile in tile_list:
                if tile not in current_hidden:
                    current_hidden.append(tile)
            bingo_data[hidden_key] = current_hidden
            save_bingo_details(bingo_data)
            await interaction.response.send_message(f"✅ Tiles hidden for {team}: {', '.join(tile_list)}", ephemeral=True)
        else:
            bingo_data[hidden_key] = [t for t in current_hidden if t not in tile_list]
            save_bingo_details(bingo_data)
            await interaction.response.send_message(f"✅ Tiles revealed for {team}: {', '.join(tile_list)}", ephemeral=True)