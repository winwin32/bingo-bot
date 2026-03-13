import json
import os
import random

STATE_FILE = "dungeon_state.json"
MAP_FILE = "dungeon_map.json"


def load_json(file):
    if not os.path.exists(file):
        return {}
    with open(file) as f:
        return json.load(f)


def save_json(file, data):
    with open(file, "w") as f:
        json.dump(data, f, indent=4)


def load_state():
    return load_json(STATE_FILE)


def save_state(data):
    save_json(STATE_FILE, data)


def load_map():
    return load_json(MAP_FILE)


# --------------------------
# Generate 8x8 dungeon
# --------------------------

def generate_dungeon(tiles):

    if len(tiles) != 64:
        raise ValueError("Dungeon requires exactly 64 tiles")

    random.shuffle(tiles)

    dungeon = {}

    index = 0

    for x in range(8):
        for y in range(8):

            tile = tiles[index]
            index += 1

            dungeon[f"{x},{y}"] = {
                "tile": tile,
                "loot": random.randint(1,5),
                "north": {"type": random.choice(["lock","debris"])} if y < 7 else None,
                "south": {"type": random.choice(["lock","debris"])} if y > 0 else None,
                "east": {"type": random.choice(["lock","debris"])} if x < 7 else None,
                "west": {"type": random.choice(["lock","debris"])} if x > 0 else None
            }

    save_json(MAP_FILE, dungeon)

    return dungeon


# --------------------------
# Initialize teams
# --------------------------

def initialize_team(team):

    state = load_state()

    state[team] = {
        "position": [0,0],
        "loot": 0,
        "completed_rooms": []
    }

    save_state(state)


# --------------------------
# Get current room
# --------------------------

def get_room(team):

    state = load_state()
    dungeon = load_map()

    x,y = state[team]["position"]

    return dungeon[f"{x},{y}"]


# --------------------------
# Complete room
# --------------------------

def complete_room(team):

    state = load_state()
    dungeon = load_map()

    x,y = state[team]["position"]

    key = f"{x},{y}"
    room = dungeon[key]

    loot = room["loot"]

    state[team]["loot"] += loot

    if key not in state[team]["completed_rooms"]:
        state[team]["completed_rooms"].append(key)

    save_state(state)

    return loot


# --------------------------
# Movement options
# --------------------------

def available_moves(team, action):

    dungeon = load_map()
    state = load_state()

    x,y = state[team]["position"]

    room = dungeon[f"{x},{y}"]

    moves = []

    for direction in ["north","south","east","west"]:

        door = room.get(direction)

        if not door:
            continue

        if action == "dynamite":
            moves.append(direction)

        elif action in ["complete","lockpick"]:
            if door["type"] == "lock":
                moves.append(direction)

    return moves


# --------------------------
# Move team
# --------------------------

def move(team, direction):

    state = load_state()

    x,y = state[team]["position"]

    if direction == "north":
        y += 1
    elif direction == "south":
        y -= 1
    elif direction == "east":
        x += 1
    elif direction == "west":
        x -= 1

    state[team]["position"] = [x,y]

    save_state(state)

    return x,y