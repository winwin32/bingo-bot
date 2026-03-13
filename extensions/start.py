# bingo_extensions/team_tile_display.py
import discord
from discord.ext import commands
from discord import app_commands
import os


class TeamTileDisplay(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        from bingo_bot_core import load_bingo_details
        self.load_bingo_details = load_bingo_details


    # ---------- Navigation Buttons ----------

    class NavButton(discord.ui.Button):

        def __init__(self, team_name, direction):
            super().__init__(
                label=direction.capitalize(),
                style=discord.ButtonStyle.secondary
            )
            self.team_name = team_name
            self.direction = direction

        async def callback(self, interaction: discord.Interaction):

            from dungeon_engine import move, get_room

            move(self.team_name, self.direction)

            room = get_room(self.team_name)
            tile = room["tile"]

            image_file = f"/images/{tile}.png"

            if not os.path.exists(image_file):
                await interaction.response.send_message(
                    f"Moved **{self.direction}**, but tile image missing.",
                    ephemeral=True
                )
                return

            await interaction.response.send_message(
                content=f"**{self.team_name} moved {self.direction}!**\n\n"
                        f"You entered **{tile}**",
                file=discord.File(image_file),
                view=TeamTileDisplay.DungeonActionView(self.team_name)
            )


    class NavigationView(discord.ui.View):

        def __init__(self, team_name, moves):
            super().__init__(timeout=None)

            for direction in moves:
                self.add_item(TeamTileDisplay.NavButton(team_name, direction))


    # ---------- Action Buttons ----------

    class DungeonActionView(discord.ui.View):
        def __init__(self, team_name):
            super().__init__(timeout=None)
            self.team_name = team_name

        @discord.ui.button(label="Complete Room", style=discord.ButtonStyle.success)
        async def complete_room(self, interaction: discord.Interaction, button: discord.ui.Button):

            from dungeon_engine import complete_room, available_moves

            loot = complete_room(self.team_name)
            moves = available_moves(self.team_name, "complete")

            await interaction.response.send_message(
                f"🏆 **{self.team_name} cleared the room!**\n"
                f"Loot gained: **{loot}**\n\n"
                f"Choose a direction:",
                view=TeamTileDisplay.NavigationView(self.team_name, moves)
            )

        @discord.ui.button(label="Use Dynamite", style=discord.ButtonStyle.danger)
        async def dynamite(self, interaction: discord.Interaction, button: discord.ui.Button):

            from dungeon_engine import available_moves

            moves = available_moves(self.team_name, "dynamite")

            await interaction.response.send_message(
                f"💣 **{self.team_name} blasts open the walls!**\n"
                f"You can move anywhere nearby.",
                view=TeamTileDisplay.NavigationView(self.team_name, moves)
            )

        @discord.ui.button(label="Use Lockpick", style=discord.ButtonStyle.primary)
        async def lockpick(self, interaction: discord.Interaction, button: discord.ui.Button):

            from dungeon_engine import available_moves

            moves = available_moves(self.team_name, "lockpick")

            await interaction.response.send_message(
                f"🗝️ **{self.team_name} picks the locks nearby.**",
                view=TeamTileDisplay.NavigationView(self.team_name, moves)
            )

        @discord.ui.button(label="Use Lantern", style=discord.ButtonStyle.secondary)
        async def lantern(self, interaction: discord.Interaction, button: discord.ui.Button):

            await interaction.response.send_message(
                f"🏮 **{self.team_name} lights a lantern.**",
                ephemeral=True
            )


    # ---------- Team Select Dropdown ----------

    class TeamSelect(discord.ui.Select):
        def __init__(self, teams):
            options = [discord.SelectOption(label=name, value=name) for name in teams]

            super().__init__(
                placeholder="Select a team",
                min_values=1,
                max_values=1,
                options=options
            )

        async def callback(self, interaction: discord.Interaction):

            from dungeon_engine import generate_dungeon, initialize_team

            team_name = self.values[0]

            # Generate dungeon once
            tiles = [f"Tile {i}" for i in range(1, 65)]
            generate_dungeon(tiles)

            initialize_team(team_name)

            tile = "Tile 1"
            image_file = f"/images/{tile}.png"

            intro_text = (
                f"**Welcome {team_name}!**\n\n"
                "The dungeon awaits. Its creeping corridors are filled with danger and treasure.\n"
                "Will you claim glory here or be slain and forgotten?\n\n"
                "**Your first tile is:**\n"
                f"**{tile}**"
            )

            if not os.path.exists(image_file):
                await interaction.response.send_message(
                    "❌ Tile image not found.",
                    ephemeral=True
                )
                return

            await interaction.response.send_message(
                content=intro_text,
                file=discord.File(image_file),
                view=TeamTileDisplay.DungeonActionView(team_name)
            )


    # ---------- Dropdown View ----------

    class TeamSelectView(discord.ui.View):
        def __init__(self, teams):
            super().__init__(timeout=60)
            self.add_item(TeamTileDisplay.TeamSelect(teams))


    # ---------- Slash Command ----------

    @app_commands.command(name="start_bingo", description="Begin the dungeon bingo adventure")
    async def start_bingo(self, interaction: discord.Interaction):

        bingo_data = self.load_bingo_details()

        teams = [
            bingo_data["team_1_name"],
            bingo_data["team_2_name"]
        ]

        await interaction.response.send_message(
            "Select a team to begin the bingo:",
            view=TeamTileDisplay.TeamSelectView(teams),
            ephemeral=True
        )


async def setup(bot):
    await bot.add_cog(TeamTileDisplay(bot))