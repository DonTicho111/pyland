from typing import Any

import pygame
import sys
import math
import random
import json
import os
import pygame
import sys
import math
import random
from collections import defaultdict
from world_generator import generate_random_world
draw_batches = defaultdict(list)

from entities_system import EntityManager






pygame.init()
max_render_layer = 6
# =========================
# Screen
# =========================
WIDTH, HEIGHT = 800, 800
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("2.5D Sandbox - Realistic Textures & Trees")

DEPTH_SCALE_STEP = 0.01
MIN_DEPTH_SCALE = 0.55
from world_generator import InfiniteWorldGenerator
from chunk_loader import DynamicChunkLoader

# Before main loop

# In main loop, after dt = clock.tick(60)
# Initialize entity manager
entity_manager = EntityManager()
# =========================
# Colors
# =========================
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GRASS_GREEN = (60, 180, 75)
DARK_GRASS = (40, 120, 50)
WOOD_BROWN = (139, 90, 43)
BRICK_RED = (180, 50, 40)
LEAF_GREEN = (34, 139, 34)
SAND_YELLOW = (194, 178, 128)
CYAN = (0, 180, 200)
WATER_INDIGO = (30, 60, 120)

# =========================
# World Settings
# =========================
base_cell_size = 16 # previously 30, now smaller
player_radius = 5  # keep proportion with block
visual_size_base = int(base_cell_size * 1.3)

base_speed = 0.2  # Fixed the %2 typo from original (was 1%2 == 1 anyway, but cleaner)
PLAYER_HEIGHT_LAYERS = 2
# =========================
# Block interaction speeds
# =========================
PLACE_SPEED = 0.25  # seconds per block placed (8 blocks/sec)
DESTROY_SPEED = 0.25  # seconds per block destroyed (10 blocks/sec)
# Near other constants (after PLAYER_HEIGHT_LAYERS etc.)
MIN_SELECTOR_RELATIVE = -2  # selector can never go below player_layer - 2
# =========================
# Zoom & Rotation (FOV ADJUSTED HERE)
# =========================
zoom = 3  # Default zoom set for ~60° horizontal FOV
zoom_step = 1.25
min_zoom = 1
CHUNK_SIZE_X = 8
CHUNK_SIZE_Y = 8
CHUNK_SIZE_Z = 8  # layers
BASE_PLAYER_VIS_SIZE = int(visual_size_base * (player_radius * 2 / base_cell_size))  # ~13px
# Allows wider view if needed
max_zoom = 100.0  # Allows closer zoom
camera_angle = 0.0
ROT_SPEED = math.radians(90)
o_pressed = False
l_pressed = False
selector_move_timer = 0.1  # counts time while holding O/L
SELECTOR_MOVE_INTERVAL = 0.5  # seconds per move
MIN_SELECTOR_LAYER = 3
MAX_SELECTOR_LAYER = 5
# =========================
# Variables
# =========================
player_layer = 12

prev_player_layer = player_layer

current_visual_layer = float(player_layer - 1)
VISUAL_LAYER_LERP_SPEED = 8.0
hovered_gx = hovered_gy = hovered_layer = None
selected_gx = selected_gy = selected_layer = selected_block_id = None
MAX_LAYER = 64
LAYER_PIXEL_HEIGHT = 8
player_center_x = WIDTH // 2
player_center_y = HEIGHT // 2
player_world_x = player_world_y = 0.0
player_visual_y_offset = 0.0
vertical_velocity = 0.0
can_jump = True
coyote_timer = 0.0
COYOTE_TIME = 0.1
selector_gx = 0
selector_gy = 0
selector_layer = 1
visible_top_layer = {}  # (gx, gy) -> highest rendered layer
selector_jump_offset = 0
# Add near other selector-related variables
selector_relative_offset = 0  # how many layers ABOVE player's feet the selector is
last_grounded_selector_layer = 1  # last known good selector layer when grounded
layers = {}
# chunks[(cx, cy, cz)] = {(lx, ly, lz): block_id}
chunks = {}

manual_selector_move = False
# Map data
world_dist = {}  # must be a dictionary
player_gx, player_gy = 0, 0  # player position

toolbar_slot = 2  # start with grass
place_accumulator = destroy_accumulator = 0.0
font = pygame.font.SysFont("consolas", 24, bold=True)
JUMP_VELOCITY = 100
GRAVITY = 490
jumping = False
jump_start_layer = player_layer
apex_reached = False
render_cache = {}
# How far around player we keep generated (in blocks)
LOAD_DISTANCE   = 48     # generate up to 48 blocks away
UNLOAD_DISTANCE = 80     # optional — unload beyond this (skip for now)

# Track last position where we checked loading
last_load_gx = 0
last_load_gy = 0
# Chunk loading/unloading
CHUNK_LOAD_RADIUS = 5      # load 5 chunks out (40 blocks view distance)
CHUNK_UNLOAD_RADIUS = 7    # unload beyond 7 chunks (56 blocks)
CHUNK_UPDATE_INTERVAL = 0.5  # seconds between checks
last_chunk_update = 0.0
# Near top — import the mob system
# At the top of planetb.py
import mobs
from constants import (
    WIDTH, HEIGHT, FPS,
    BLACK, WHITE, GRASS_GREEN, # ... all colors you use
    BASE_CELL_SIZE, VISUAL_SIZE_BASE, LAYER_PIXEL_HEIGHT, MAX_LAYER,
    PLAYER_RADIUS, PLAYER_HEIGHT_LAYERS, BASE_SPEED, JUMP_VELOCITY, GRAVITY,
    DEFAULT_ZOOM, ZOOM_STEP, MIN_ZOOM, MAX_ZOOM,
    DIRT, GRASS, STONE, # ... all block IDs you need
    COW, ZOMBIE, MOBS,
    PLACE_SPEED, DESTROY_SPEED, HIT_COOLDOWN, DEFAULT_PLAYER_HEALTH,
    # ... add any others you use
)
# Globals you still need
mobs = []
player_health = 20
last_hit_time = 0
spawn_timer = 0.0

# In main l
# Track loaded chunks for fast lookup
loaded_chunks = set()

# key = (block_id, angle_bucket, size_bucket, shadow_type)
def get_cached_surface(block_id, base_surf, angle_deg, target_size, shadow_type=None):
    # Bucket aggressively
    angle_bucket = round(angle_deg / 5) * 5     # 5° steps
    size_bucket  = round(target_size / 4) * 4   # 4px steps
    key = (block_id, angle_bucket, size_bucket, shadow_type or "none")

    if key not in render_cache:
        scaled = pygame.transform.smoothscale(base_surf, (size_bucket, size_bucket))
        rotated = pygame.transform.rotate(scaled, angle_bucket)
        if shadow_type:
            # apply shadow after rotation (cheaper than per-pixel)
            rotated = darken_surface(rotated, 0.4 if shadow_type == 'below_player' else 0.25)
        render_cache[key] = rotated

    return render_cache[key]
MIN_SELECTOR_RELATIVE = -2  # can place 2 layers below feet


# or -1 if you want stricter control
# or  0 if you want to prevent placing below feet at all
# =========================
# Helpers
# ========================
def screen_to_world_direction(mouse_x, mouse_y, player_world_x, player_world_y, player_layer, camera_angle, zoom):
    """
    Convert mouse screen position to a world direction vector.
    Returns (target_world_x, target_world_y, target_layer)
    """
    # Calculate direction in screen space
    dx = mouse_x - player_center_x
    dy = mouse_y - player_center_y

    # Convert to world space direction (undo camera rotation and zoom)
    # This gives us a direction vector, not an absolute position
    cos_area = math.cos(camera_angle)
    sin_area = math.sin(camera_angle)

    # Undo zoom
    dx /= zoom
    dy /= zoom

    # Undo rotation (rotate by -camera_angle)
    world_dx = dx * cos_area + dy * sin_area
    world_dy = -dx * sin_area + dy * cos_area

    # Normalize to get direction
    length = math.hypot(world_dx, world_dy)
    if length > 0:
        world_dx /= length
        world_dy /= length

    # Target is a fixed distance in that direction
    target_distance = 100  # Shoot 100 world units in that direction
    target_world_x = player_world_x + world_dx * target_distance
    target_world_y = player_world_y + world_dy * target_distance

    # Target layer: aim slightly above player layer for arc
    target_layer = player_layer + 2

    return target_world_x, target_world_y, target_layer
# Add these constants near your other rendering constants
SUBLayerS_PER_BLOCK = 4  # Your existing 4 sublayers
MAX_VISUAL_STRETCH = 2.0  # How much to stretch blocks above (2x height)
MAX_VISUAL_COMPRESS = 0.3  # How much to compress blocks below (30% height)
TRANSITION_LAYERS = 8  # Number of layers over which to transition


def get_layer_visual_height(layer, player_layer, base_height):
    """
    Calculate visual height for a block based on its layer relative to player.
    Above player: taller (decompressed sublayers)
    Below player: shorter (compressed sublayers)
    """
    layer_diff = layer - player_layer

    if layer_diff > 0:  # Above player
        # Smooth transition from normal to stretched
        t = min(1.0, layer_diff / TRANSITION_LAYERS)
        # Exponential curve for more dramatic effect
        stretch = 1.0 + (MAX_VISUAL_STRETCH - 1.0) * (t ** 1.5)
        return base_height * stretch

    elif layer_diff < 0:  # Below player
        # Smooth transition from normal to compressed
        t = min(1.0, abs(layer_diff) / TRANSITION_LAYERS)
        # Exponential curve for compression
        compress = 1.0 - (1.0 - MAX_VISUAL_COMPRESS) * (t ** 1.8)
        return base_height * max(MAX_VISUAL_COMPRESS, compress)

    else:  # Player's layer
        return base_height
def has_adjacent_empty(gx, gy, layer):
    """True if at least one of the 6 neighbors is air / out of bounds"""
    directions = [
        (0, 0, 1), (0, 0, -1),  # up/down
        (1, 0, 0), (-1, 0, 0),  # east/west
        (0, 1, 0), (0, -1, 0),  # south/north
    ]
    for dx, dy, dz in directions:
        nx = gx + dx
        ny = gy + dy
        nz = layer + dz

        # World boundary = air → counts as empty
        if nz < 1 or nz > MAX_LAYER:
            return True

        col = layers.get((nx, ny), {})
        if nz not in col:
            return True  # air

    return False


def has_adjacent_solid(gx, gy, layer):
    """True if at least one of the 6 neighbors has a solid block"""
    directions = [
        (0, 0, 1), (0, 0, -1),
        (1, 0, 0), (-1, 0, 0),
        (0, 1, 0), (0, -1, 0),
    ]
    for dx, dy, dz in directions:
        nx = gx + dx
        ny = gy + dy
        nz = layer + dz

        # Boundaries do **not** count as solid
        if nz < 1 or nz > MAX_LAYER:
            continue

        col = layers.get((nx, ny), {})
        if nz in col:
            return True

    return False


def is_position_selectable(gx, gy, layer):
    """
    The final rule you asked for:
    - Solid block → must be exposed (≥1 empty neighbor)
    - Empty space  → must be supported (≥1 solid neighbor)
    """
    col = layers.get((gx, gy), {})
    is_solid = layer in col

    if is_solid:
        return has_adjacent_empty(gx, gy, layer)
    else:
        return has_adjacent_solid(gx, gy, layer)
def update_headroom(dt):
    global zoom, auto_zoom_enabled, last_manual_zoom_time

    current_time = pygame.time.get_ticks() / 1000.0
    # Near the beginning of the rendering preparation (before collecting blocks)

    # ────────────────────────────────────────────────
    # HEADROOM-BASED CULLING OF LAYERS ABOVE PLAYER
    # ────────────────────────────────────────────────
    headroom = get_headroom_layers()

    # How many layers ABOVE the player's head we still draw

    max_layers_above_head = headroom
    player_head_layer = player_layer + PLAYER_HEIGHT_LAYERS - 1
    max_allowed_layer = player_head_layer + max_layers_above_head
def get_upper_fade_factor(layer, player_head_layer):
    layers_above = layer - player_head_layer
    if layers_above <= 0:
        return 1.0

    t = layers_above / 8   # fade faster (reach low opacity sooner)
    t = min(1.0, t)
    alpha = 1.0 - t ** 1.2       # stronger curve
    return max(0, alpha)         # never completely invisible (min ~8% opacity)        # never negative
# Add these globals near other UI/inventory variables (after font definition)
font_small = pygame.font.SysFont("consolas", 20, bold=True)

# Hotbar constants
HOTBAR_SLOTS = 9
HOTBAR_SLOT_WIDTH = 64
HOTBAR_SLOT_HEIGHT = 64
HOTBAR_PADDING = 8
HOTBAR_BG_HEIGHT = HOTBAR_SLOT_HEIGHT + 20  # extra for numbers
HOTBAR_WIDTH = HOTBAR_SLOTS * HOTBAR_SLOT_WIDTH + (HOTBAR_SLOTS + 1) * HOTBAR_PADDING
HOTBAR_X = (WIDTH - HOTBAR_WIDTH) // 2
HOTBAR_Y = HEIGHT - HOTBAR_BG_HEIGHT - 20
# New function: draw_hotbar() - add after draw_inventory()

def draw_hotbar():
    # Semi-transparent background
    bg_rect = pygame.Rect(HOTBAR_X, HOTBAR_Y, HOTBAR_WIDTH, HOTBAR_BG_HEIGHT)
    bg_surf = pygame.Surface(bg_rect.size, pygame.SRCALPHA)
    bg_surf.fill((0, 0, 0, 160))  # Dark semi-transparent
    pygame.draw.rect(bg_surf, (60, 60, 60, 255), (0, 0, HOTBAR_WIDTH, HOTBAR_BG_HEIGHT), 4)
    screen.blit(bg_surf, bg_rect.topleft)

    # Draw each slot
    for slot_idx in range(1, HOTBAR_SLOTS + 1):
        slot_x = HOTBAR_X + HOTBAR_PADDING + (slot_idx - 1) * (HOTBAR_SLOT_WIDTH + HOTBAR_PADDING)
        slot_y = HOTBAR_Y + 8
        slot_rect = pygame.Rect(slot_x, slot_y, HOTBAR_SLOT_WIDTH, HOTBAR_SLOT_HEIGHT)

        # Block texture
        block_surf = block_surfaces.get(slot_idx, fallback_surf)
        icon = pygame.transform.smoothscale(block_surf, (HOTBAR_SLOT_WIDTH - 12, HOTBAR_SLOT_HEIGHT - 12))
        screen.blit(icon, (slot_x + 6, slot_y + 6))

        # Border (gold highlight if selected)
        if slot_idx == toolbar_slot:
            border_color = (255, 215, 0, 255)  # Gold
            pygame.draw.rect(screen, border_color, slot_rect.inflate(8, 8), 4)
            pygame.draw.rect(screen, (255, 255, 255, 200), slot_rect.inflate(12, 12), 2)
        else:
            pygame.draw.rect(screen, (120, 120, 120, 200), slot_rect, 3)

        # Slot number label
        num_surf = font_small.render(str(slot_idx), True, WHITE)
        num_rect = num_surf.get_rect(center=(slot_x + HOTBAR_SLOT_WIDTH // 2, HOTBAR_Y + HOTBAR_BG_HEIGHT - 8))
        screen.blit(num_surf, num_rect)
# Inventory state
inventory_open = False
INVENTORY_ROWS = 5          # was 3
INVENTORY_COLS = 5          # was 3 (or keep 4 if you prefer wider)
INVENTORY_CELL_SIZE = 64
INVENTORY_PADDING = 20
# Add near the inventory globals
inventory_hovered_row = -1   # -1 = no hover
inventory_hovered_col = -1
# Near: INVENTORY_ROWS = 5, INVENTORY_COLS = 5, etc.
global inventory_cursor_row, inventory_cursor_col
inventory_cursor_row = 0
inventory_cursor_col = 0
# List of placeable block IDs (expand as you add more)
available_blocks = [1,2,3,4,5,6,7,8,9,10,11,12,13,14]
def draw_inventory():
    if not inventory_open:
        return

    # Semi-transparent black background (centered window)
    win_w = INVENTORY_COLS * INVENTORY_CELL_SIZE + 2 * INVENTORY_PADDING
    win_h = INVENTORY_ROWS * INVENTORY_CELL_SIZE + 2 * INVENTORY_PADDING
    win_x = (WIDTH - win_w) // 2
    win_y = (HEIGHT - win_h) // 2

    overlay = pygame.Surface((win_w, win_h), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 180))  # black + 70% opacity
    pygame.draw.rect(overlay, (80, 80, 80, 220), (0, 0, win_w, win_h), 4)  # light border

    screen.blit(overlay, (win_x, win_y))

    # Draw grid of blocks
    block_list = available_blocks
    idx = 0
    for row in range(INVENTORY_ROWS):
        for col in range(INVENTORY_COLS):
            if idx >= len(available_blocks):
                break

            block_id = available_blocks[idx]
            surf = block_surfaces.get(block_id, fallback_surf)
            icon = pygame.transform.smoothscale(surf, (INVENTORY_CELL_SIZE - 8, INVENTORY_CELL_SIZE - 8))

            ix = win_x + INVENTORY_PADDING + col * INVENTORY_CELL_SIZE + 4
            iy = win_y + INVENTORY_PADDING + row * INVENTORY_CELL_SIZE + 4

            screen.blit(icon, (ix, iy))

            # ─── Highlight current cursor position ───────────────────
            if row == inventory_cursor_row and col == inventory_cursor_col:
                # Gold / bright highlight for selected slot
                pygame.draw.rect(screen, (255, 215, 0, 180),  # gold with alpha
                                 (ix - 4, iy - 4, INVENTORY_CELL_SIZE + 8, INVENTORY_CELL_SIZE + 8), 4)
                pygame.draw.rect(screen, (255, 255, 255, 120),
                                 (ix - 6, iy - 6, INVENTORY_CELL_SIZE + 12, INVENTORY_CELL_SIZE + 12), 2)

            # Optional: also show which one is the active toolbar_slot
            elif block_id == toolbar_slot:
                pygame.draw.rect(screen, (80, 220, 255, 140),  # cyan-ish for current equipped
                                 (ix - 3, iy - 3, INVENTORY_CELL_SIZE + 6, INVENTORY_CELL_SIZE + 6), 3)

            idx += 1
import tkinter as tk
from tkinter import simpledialog, filedialog
from tkinter import Tk, simpledialog, filedialog
# ---------------- SAVE MAP -----------s-----
# ────────────────────────────────────────────────
# SAVE WORLD
# ────────────────────────────────────────────────
def save_map_gui():
    root = Tk()
    root.withdraw()  # hide empty tkinter window

    world_name = simpledialog.askstring("Save World", "Enter world name (no extension):")
    if not world_name:
        print("Save cancelled.")
        return

    filename = f"{world_name}.json"

    # Prepare data
    data = {
        "player_x": player_world_x,
        "player_y": player_world_y,
        "player_layer": player_layer,
        "blocks": {}
    }

    # Flatten layers dictionary into string keys
    for (gx, gy), column in layers.items():
        for layer, block_id in column.items():
            key = f"{gx},{gy},{layer}"
            data["blocks"][key] = block_id

    try:
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        print(f"World saved to: {filename}")
    except Exception as e:
        print(f"Save failed: {e}")
def is_solid_block(block_id):
    if block_id is None:
        return False  # air = not solid
    # Water and potentially other future non-solid blocks
    NON_SOLID_IDS = {9}          # water
    # You can later add: glass? leaves? tall grass? etc.
    # NON_SOLID_IDS = {9, 6, 10}  # water + leaves + glass example
    return block_id not in NON_SOLID_IDS

# ────────────────────────────────────────────────
# LOAD WORLD
# ────────────────────────────────────────────────
def load_map_gui():
    root = Tk()
    root.withdraw()

    filename = filedialog.askopenfilename(
        title="Load World",
        filetypes=[("JSON files", "*.json")],
        defaultextension=".json"
    )

    if not filename:
        print("Load cancelled.")
        return

    try:
        with open(filename, "r", encoding="utf-8") as f:
            data = json.load(f)

        global player_world_x, player_world_y, player_layer, layers

        # Restore player
        player_world_x = float(data.get("player_x", 0.0))
        player_world_y = float(data.get("player_y", 0.0))
        player_layer   = int(data.get("player_layer", 12))

        # Clear current world
        layers.clear()

        # Restore blocks
        blocks_data = data.get("blocks", {})
        for key_str, block_id in blocks_data.items():
            try:
                gx, gy, layer = map(int, key_str.split(","))
                layers.setdefault((gx, gy), {})[layer] = int(block_id)
            except (ValueError, TypeError):
                print(f"Skipping invalid block key: {key_str}")

        print(f"World loaded from: {filename}")
        print(f" → Player at ({player_world_x:.1f}, {player_world_y:.1f})  layer {player_layer}")
        print(f" → {len(blocks_data)} blocks restored")

    except Exception as e:
        print(f"Load failed: {e}")
import json
import tkinter as tk
from tkinter import simpledialog, filedialog

# make sure this exists at the top
world_dist = {}  # your world data dictionary
player_gx, player_gy = 0, 0
import json
import tkinter as tk
from tkinter import simpledialog, filedialog

world_dist = {}  # {(x, y): block_id}
player_gx, player_gy = 0, 0
import json
import pygame
import tkinter as tk
from tkinter import simpledialog



MIN_ZOOM_OPEN_SKY    = 1.4     # most zoomed out you can ever be (wide view)
MAX_ZOOM_CEILING     = 11.0    # very tight when almost no headroom

# Helper: returns layers of clear space above player's head

auto_zoom_enabled = True          # becomes False after manual wheel zoom
last_manual_zoom_time = 0         # timestamp
MANUAL_ZOOM_COOLDOWN = 8.0        # seconds — after this time auto-zoom can re-enable
# Near globals
auto_zoom_enabled = True
last_manual_zoom_time = 0
MANUAL_ZOOM_COOLDOWN = 7.0          # seconds
EMERGENCY_HEADROOM_THRESHOLD = 1   # if headroom ≤ this → force auto-zoom back fast


def get_headroom_layers():
    """
    How many EMPTY layers are there between the top of the player's head
    and the nearest solid block directly above in the same column.
    Returns large number (999) if completely open.
    """
    player_gx = int(player_world_x // base_cell_size)
    player_gy = int(player_world_y // base_cell_size)
    head_layer = player_layer + PLAYER_HEIGHT_LAYERS - 1  # top of player's head

    col = layers.get((player_gx, player_gy), {})

    # Find the lowest block that is ABOVE the head
    above_head_solid = [
        layer for layer in col
        if layer > head_layer and is_solid_block(col[layer])
    ]

    if not above_head_solid:
        return 6 # open (or water above → treat as open)

    nearest_ceiling = min(above_head_solid)
    empty_layers = nearest_ceiling - head_layer - 1
    return max(0, empty_layers)


# =========================
# DYNAMIC RENDER BOX BASED ON ZOOM
# =========================
def calculate_render_box_radius():
    """
    Returns the render box radius based on current zoom:
    - zoom <= 1: radius = 32 (64x64x64 box)
    - zoom >= 10: radius = 3 (6x6x6 box)
    - Linear interpolation between these values
    """
    MIN_ZOOM_FOR_MAX_RADIUS = 1.0
    MAX_ZOOM_FOR_MIN_RADIUS = 10.0
    MAX_RADIUS = 32  # 64x64x64 total
    MIN_RADIUS = 3  # 6x6x6 total

    if zoom <= MIN_ZOOM_FOR_MAX_RADIUS:
        return MAX_RADIUS
    elif zoom >= MAX_ZOOM_FOR_MIN_RADIUS:
        return MIN_RADIUS
    else:
        t = (zoom - MIN_ZOOM_FOR_MAX_RADIUS) / (MAX_ZOOM_FOR_MIN_RADIUS - MIN_ZOOM_FOR_MAX_RADIUS)
        radius = MAX_RADIUS - t * (MAX_RADIUS - MIN_RADIUS)
        return int(radius)


def get_screen_point_100px_above_player():
    """
    Returns screen coordinates (sx, sy) that are exactly 100 pixels above
    the center of the player circle (in current screen orientation / zoom / rotation)
    """
    # Player center on screen
    player_screen_x = player_center_x
    player_screen_y = player_center_y - player_visual_y_offset * zoom  # accounts for jump/fall offset

    # Move 100 pixels straight up on screen (negative Y = up)
    target_sx = player_screen_x
    target_sy = player_screen_y -70

    return target_sx, target_sy

def snap_selector_100px_above_player():
    global selector_gx, selector_gy, selector_layer

    gx = int(player_world_x // base_cell_size)
    gy = int(player_world_y // base_cell_size)

    selector_gx = gx
    selector_gy = gy

    col = layers.get((gx, gy), {})

    if col:
        selector_layer = max(col.keys()) + 1
    else:
        selector_layer = player_layer + 1

    selector_layer = max(player_layer - 3, min(selector_layer, MAX_LAYER))
def has_adjacent_empty(gx, gy, layer):
    """Returns True if the block at (gx,gy,layer) has at least one empty neighbor (6 dirs)"""
    directions = [
        (0, 0, 1), (0, 0, -1),   # up / down
        (1, 0, 0), (-1, 0, 0),   # east / west
        (0, 1, 0), (0, -1, 0)    # south / north
    ]
    for dx, dy, dz in directions:
        nx, ny, nz = gx + dx, gy + dy, layer + dz
        # World boundary counts as "empty" for exposure
        if nz < 1 or nz > MAX_LAYER:
            return True
        col = layers.get((nx, ny), {})
        if nz not in col:
            return True  # air = empty
    return False


def has_adjacent_solid(gx, gy, layer):
    """Returns True if the empty space at (gx,gy,layer) has at least one solid neighbor (6 dirs)"""
    directions = [
        (0, 0, 1), (0, 0, -1),
        (1, 0, 0), (-1, 0, 0),
        (0, 1, 0), (0, -1, 0)
    ]
    for dx, dy, dz in directions:
        nx, ny, nz = gx + dx, gy + dy, layer + dz
        if nz < 1 or nz > MAX_LAYER:
            continue  # boundary doesn't count as solid
        col = layers.get((nx, ny), {})
        if nz in col:
            return True  # solid block found
    return False


def is_position_selectable(gx, gy, layer):
    """
    Returns True if this position is valid for the selector:
    - If solid → must have ≥1 empty neighbor (exposed)
    - If empty → must have ≥1 solid neighbor (supported/adjacent)
    """
    col = layers.get((gx, gy), {})
    is_solid = layer in col

    if is_solid:
        return has_adjacent_empty(gx, gy, layer)
    else:
        return has_adjacent_solid(gx, gy, layer)


# Instead of directly blitting rotated surfaces,
# use this function to draw with depth testing
def draw_with_depth(surface, dest_rect, depth_value):
    """
    Draws surface to screen only where depth_value is closer than current depth_buffer value
    """
    sw, sh = surface.get_size()
    sx, sy = dest_rect.topleft

    for x in range(sw):
        px = sx + x
        if px < 0 or px >= WIDTH:
            continue

        for y in range(sh):
            py = sy + y
            if py < 0 or py >= HEIGHT:
                continue

            # Get alpha from the surface
            color = surface.get_at((x, y))
            if color.a == 0:
                continue

            # Only draw if this pixel is closer than what's already there
            if depth_value < depth_buffer[py][px]:
                depth_buffer[py][px] = depth_value
                screen.set_at((px, py), color)


# Now change how you draw blocks and player
# Example for a block:

def get_actual_headroom():
    """
    Returns how many empty layers are above player's head until hitting a block
    or reaching world ceiling.
    Returns large number (like 999) if completely open sky.
    """
    player_gx = int(player_world_x // base_cell_size)
    player_gy = int(player_world_y // base_cell_size)
    head_layer = player_layer + PLAYER_HEIGHT_LAYERS - 1  # top of head

    for check_layer in range(head_layer + 1, MAX_LAYER + 1):
        col = layers.get((player_gx, player_gy), {})
        if check_layer in col:
            return check_layer - head_layer - 1  # how many empty layers between head & ceiling block

    return 6  # open sky → very large clearance
def is_block_exposed(gx, gy, layer):
    # A block is visible if AT LEAST ONE of these 6 neighbors is air (missing or None)

    directions = [
        (0,  0,  1),   # up
        (0,  0, -1),   # down
        (1,  0,  0),   # +x
        (-1, 0,  0),   # -x
        (0,  1,  0),   # +y
        (0, -1,  0),   # -y
    ]

    for dx, dy, dz in directions:
        nx, ny, nl = gx + dx, gy + dy, layer + dz
        if nl < 1 or nl > MAX_LAYER:
            return True   # touching world boundary → exposed

        col = layers.get((nx, ny), {})
        if nl not in col:
            return True   # air → exposed

    return False          # all 6 directions have solid block → hidden
exposed_blocks = set()

def rect_visible(rect):
    return rect.right > 0 and rect.left < WIDTH and rect.bottom > 0 and rect.top < HEIGHT

MAX_FLOAT_SHADOW_GAP = 10    # how far shadow reaches down
MAX_FLOAT_SHADOW_DARK = 0.3  # max darkness under floating blocks

def get_floating_shadow_factor(gx, gy, layer):
    """
    Shadow depends on distance to nearest block ABOVE in same column.
    0.0 = no shadow
    """
    col = layers.get((gx, gy))
    if not col:
        return 0.0

    above = [l for l in col.keys() if l > layer]
    if not above:
        return 0.0

    nearest_above = min(above)
    gap = nearest_above - layer - 1  # empty blocks between

    if gap < 0:
        return 0.0

    # Close = dark, far = light
    t = 1.0 - (gap / MAX_FLOAT_SHADOW_GAP)
    t = max(0.0, min(1.0, t))

    # Non-linear falloff (important for realism)
    t = t ** 1.6

    return t * MAX_FLOAT_SHADOW_DARK

def clamp_selector_layer(layer):
    """Ensure selector never goes too low relative to player feet"""
    min_allowed = player_layer + MIN_SELECTOR_RELATIVE
    max_allowed = MAX_LAYER
    return max(min_allowed, min(layer, max_allowed))


# =========================
# NEW: Progressive shadow function (add after clamp function)
# =========================
def get_progressive_shadow_factor(block_layer: int, player_layer: int) -> float:
    """
    Returns a darkness multiplier (0.0 = no change, 1.0 = almost black)
    for blocks below the player's feet.

    Result:
      • Same layer or above → 0.0  (full brightness)
      • 1 layer below      → very light shadow
      • 8+ layers below    → nearly black (perfect for deep mines)
    """
    layers_below = player_layer - block_layer

    if layers_below <= 0:
        return 0.0

    # Smooth curve: starts subtle, gets dramatically darker the deeper you go
    t = layers_below / 8.0
    t = min(1.0, t)

    # Exponential falloff feels natural underground
    darkness = t ** 1.8

    # Max darkness ~80% (never pure black so you can still see structure)
    return darkness * 0.80

# =========================
# CHANGED: In the rendering section, replace the block collection loop
# =========================
# Find this section (around line 1300) and replace it:

# Collect blocks with 4 stacks per layer
# =========================
# HARD VISIBLE LAYER WINDOW
# =========================
# Only layers that can project pixels into the screen

layers_per_screen = int((HEIGHT / zoom) / LAYER_PIXEL_HEIGHT) + 2

min_visible_layer = int(current_visual_layer - layers_per_screen)
max_visible_layer = int(current_visual_layer + layers_per_screen)

min_visible_layer = max(1, min_visible_layer)
max_visible_layer = min(MAX_LAYER, max_visible_layer)

def blit_with_depth(surface, rect, depth):
    """Draw surface pixel-by-pixel with depth testing."""
    sw, sh = surface.get_size()
    sx0, sy0 = rect.topleft

    for x in range(sw):
        px = sx0 + x
        if px < 0 or px >= WIDTH:
            continue

        for y in range(sh):
            py = sy0 + y
            if py < 0 or py >= HEIGHT:
                continue

            alpha = surface.get_at((x, y)).a
            if alpha == 0:
                continue

            if depth < depth_buffer[py][px]:
                depth_buffer[py][px] = depth
                screen.set_at((px, py), surface.get_at((x, y)))


def rebuild_layers_from_chunks():
    layers.clear()
    for (cx, cy, cz), chunk in chunks.items():
        for (lx, ly, lz), block_id in chunk.items():
            gx = cx * CHUNK_SIZE_X + lx
            gy = cy * CHUNK_SIZE_Y + ly
            layer = cz * CHUNK_SIZE_Z + lz
            layers.setdefault((gx, gy), {})[layer] = block_id


def world_to_chunk(gx, gy, layer):
    cx = gx // CHUNK_SIZE_X
    cy = gy // CHUNK_SIZE_Y
    cz = layer // CHUNK_SIZE_Z

    lx = gx % CHUNK_SIZE_X
    ly = gy % CHUNK_SIZE_Y
    lz = layer % CHUNK_SIZE_Z

    return (cx, cy, cz), (lx, ly, lz)


def get_block(gx, gy, layer):
    chunk_key, local = world_to_chunk(gx, gy, layer)
    chunk = chunks.get(chunk_key)
    if not chunk:
        return None
    return chunk.get(local)


def set_block(gx, gy, layer, block_id):
    chunk_key, local = world_to_chunk(gx, gy, layer)
    chunk = chunks.setdefault(chunk_key, {})
    chunk[local] = block_id


def remove_block(gx, gy, layer):
    chunk_key, local = world_to_chunk(gx, gy, layer)
    chunk = chunks.get(chunk_key)
    if not chunk:
        return
    chunk.pop(local, None)
    if not chunk:
        del chunks[chunk_key]


def screen_to_world_at_layer(mx, my, layer):
    dx = (mx - player_center_x) / zoom
    dy = (my - player_center_y) / zoom

    # undo layer vertical offset (this is the missing piece)
    dy += (layer - current_visual_layer) * LAYER_PIXEL_HEIGHT

    ca, sa = math.cos(camera_angle), math.sin(camera_angle)
    wx = dx * ca - dy * sa
    wy = dx * sa + dy * ca
    return player_world_x + wx, player_world_y + wy


def update_selector_mouse_column_only():
    global selector_gx, selector_gy

    mx, my = pygame.mouse.get_pos()
    wx, wy = screen_to_world(mx, my)

    selector_gx = int(wx // base_cell_size)
    selector_gy = int(wy // base_cell_size)

def can_place_block(gx, gy, layer):
    col = layers.get((gx, gy), {})

    # ❌ cannot place into occupied layer
    if layer in col:
        return False

    # ✅ block below
    if layer > 1 and (layer - 1) in col:
        return True

    # ✅ block above (allows filling downward)
    if (layer + 1) in col:
        return True

    # ✅ side support
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ncol = layers.get((gx + dx, gy + dy))
        if not ncol:
            continue
        for l in ncol:
            if l <= layer:
                return True

    return False


def get_cached_surface(block_id, base_surf, angle, size, shadow_type=None):
    """
    Returns a pre-scaled, rotated, optionally shadowed surface.
    shadow_type: None | 'covered' | 'underground' | 'below_player'
    """
    angle_bucket = int(angle // 5) * 5  # 5° steps
    size_bucket = int(size // 4) * 4  # 4px steps
    key = (block_id, angle_bucket, size_bucket, shadow_type)

    if key not in render_cache:
        surf = base_surf.copy()

        # Apply shadow if needed
        if shadow_type == 'covered':
            surf = shadowed_block_surfaces.get(block_id, surf)
        elif shadow_type == 'underground':
            surf = underground_shadowed_surfaces.get(block_id, surf)
        elif shadow_type == 'below_player':
            surf = darken_surface(surf, 0.4)  # 40% dark gray

        scaled = pygame.transform.scale(surf, (size_bucket, size_bucket))
        rotated = pygame.transform.rotate(scaled, angle_bucket)
        render_cache[key] = rotated

    return render_cache[key]


def try_move_with_step(nx, ny, foot_layer):
    """
    Try to move the player to (nx, ny) with collision.
    Auto-climb 1-layer-high blocks if possible.
    Returns (new_x, new_y, new_foot_layer)
    """
    new_x, new_y = player_world_x, player_world_y
    new_layer = foot_layer

    # --- Move X ---
    if not check_player_collision(nx, player_world_y, foot_layer):
        new_x = nx
    elif not check_player_collision(nx, player_world_y, foot_layer + 1):
        new_x = nx
        new_layer += 1

    # --- Move Y ---
    if not check_player_collision(new_x, ny, foot_layer):
        new_y = ny
    elif not check_player_collision(new_x, ny, foot_layer + 1):
        new_y = ny
        new_layer += 1

    return new_x, new_y, new_layer


# =========================
# NEW: Smart Snapping Logic
# =========================

# =========================
# NEW: Pre-compute "has block above" for efficient shadow decisions
# =========================
# This is computed once at startup and updated only when placing/destroying blocks.
# For simplicity in this small world, we recompute it fully after every change.
def update_has_block_above_column(gx, gy):
    for gx, gy, layer in exposed_blocks:
        block_id = layers[(gx, gy)][layer]

        sx, sy = world_to_screen(gx * base_cell_size,
                                 gy * base_cell_size,
                                 layer)

        surf = get_block_surface(block_id, layer, gx, gy).copy()

        # 🔥 90% transparent
        surf.set_alpha(25)

        screen.blit(surf, (sx, sy))


def update_has_block_above():
    global has_block_above
    has_block_above = {}
    for (gx, gy), col in layers.items():  # loop over all grid positions
        for layer, block_id in col.items():  # loop over all layers at this grid position

            # --- HIDDEN BLOCK CHECK ---
            # Get the column (all layers at this position)
            col = layers.get((gx, gy), {})
            # If there is any block above this layer, skip rendering
            if any(l > layer for l in col):
                continue
            # --- END HIDDEN BLOCK CHECK ---

            # Convert world coords to screen coords
            sx, sy = world_to_screen(gx, gy, layer)

            # Skip off-screen blocks
            # ─── NEW: Skip water blocks overlapping player ───
            block_rect = pygame.Rect(sx - half, sy - half, scaled_visual_size, scaled_visual_size)
            if block_id == 9:  # WATER
                if player_rect.colliderect(block_rect):
                    continue  # Hide water under player

            # Your existing culls (exposed, visible, etc.)
            if not rect_visible(block_rect):
                continue
            # ... rest unchanged

            # Draw the block
            surf = get_block_surface(block_id, layer, gx, gy)
            screen.blit(surf, (sx, sy))





# =========================
# Updated Selector Update Function
# =========================

def fake_soft_blur(surf, blur_amount=3):
    if blur_amount <= 1:
        return surf
    w, h = surf.get_size()
    small = pygame.transform.smoothscale(surf, (w // blur_amount, h // blur_amount))
    return pygame.transform.smoothscale(small, (w, h))


def apply_fog(base_surf, depth_factor):
    # depth_factor: 0.0 (close) to 1.0+ (far)
    fogged = base_surf.copy()

    # Brightness reduction
    fog_amount = min(1.0, depth_factor * 1.2)
    darken = int(255 * fog_amount * 0.6)  # up to ~60% darker
    overlay = pygame.Surface(fogged.get_size(), pygame.SRCALPHA)
    overlay.fill((darken, darken, darken + 30))  # slight blue tint for atmosphere
    fogged.blit(overlay, (0, 0), special_flags=pygame.BLEND_RGB_SUB)

    # Optional subtle desaturation
    if fog_amount > 0.3:
        gray_overlay = pygame.Surface(fogged.get_size(), pygame.SRCALPHA)
        gray_overlay.fill((128, 128, 128, int(255 * fog_amount * 0.2)))
        fogged.blit(gray_overlay, (0, 0), special_flags=pygame.BLEND_RGB_MULT)

    return fogged


def darken_surface(surf, factor):
    """Return a darkened copy of surf. factor: 0.0 (no change) to 1.0 (black)."""
    dark_surf = surf.copy()
    dark_overlay = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    dark_amount = int(255 * factor)
    dark_overlay.fill((0, 0, 0, dark_amount))
    dark_surf.blit(dark_overlay, (0, 0))
    return dark_surf


def fade_surface(surf, factor):
    """Return a faded copy of surf. factor: 0.0 (opaque) to 1.0 (fully transparent)."""
    faded = surf.copy()
    alpha = max(0, int(255 * (1.0 - factor)))
    faded.set_alpha(alpha)
    return faded


def update_selector_for_player_movement():
    """Snap selector to appropriate layer based on player movement."""
    global selector_layer, manual_selector_move

    # Respect manual movement
    if manual_selector_move:
        return

    # Base: column under mouse
    update_selector_mouse_column_only()

    # Start with player's current layer
    target_layer = player_layer

    # Jumping/falling adjustment
    if jumping:
        target_layer = player_layer + 1
    elif vertical_velocity < 0:
        target_layer = player_layer + PLAYER_HEIGHT_LAYERS

    # If there is a block at target_layer in that column, snap above it
    col = layers.get((selector_gx, selector_gy), {})
    if col:
        max_col_layer = max(col.keys())
        if target_layer <= max_col_layer:
            target_layer = max_col_layer + 1

    # Clamp selector: allow some flexibility below player for downward placement
    min_layer_allowed = max(1, player_layer - 4)
    selector_layer = clamp(target_layer, min_layer_allowed, MAX_LAYER)


def get_candidate_layers(gx, gy):
    layers_set = set()

    if get_block(gx, gy, layer) is not None:

        for l in col:
            layers_set.add(l)  # existing block
            layers_set.add(l + 1)  # space above
            layers_set.add(l - 1)  # space below

    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ncol = layers.get((gx + dx, gy + dy))
        if ncol:
            for l in ncol:
                layers_set.add(l)

    return [l for l in layers_set if 1 <= l <= MAX_LAYER]


def ray_hit_score(sx, sy, mx, my):
    # Smaller distance + lower screen Y = closer to camera
    return (sy, (mx - sx) ** 2 + (my - sy) ** 2)


def is_adjacent_same_layer(gx, gy, layer):
    """Return True if there is at least one solid block adjacent (N/S/E/W) on the same layer."""
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ncol = layers.get((gx + dx, gy + dy))
        if ncol and layer in ncol:
            return True
    return False


def clamp(v, lo, hi):
    return max(lo, min(v, hi))


# =========================
# Block Templates (Pre-rendered textures)
# =========================
visual_size_base = int(base_cell_size * 1.3)


def add_noise(surf, base_color, intensity=15):
    for x in range(surf.get_width()):
        for y in range(surf.get_height()):
            color = surf.get_at((x, y))
            if color.a > 0:
                noise = random.randint(-intensity, intensity)
                r = clamp(color.r + noise, 0, 255)
                g = clamp(color.g + noise, 0, 255)
                b = clamp(color.b + noise, 0, 255)
                surf.set_at((x, y), (r, g, b, color.a))

def update_selector_from_mouse():
    """
    Core: selector always follows mouse cursor position
    Layer is auto-chosen as "on top of whatever is already in that column"
    """
    global selector_gx, selector_gy, selector_layer

    # 1. Mouse → world coordinates
    mx, my = pygame.mouse.get_pos()
    wx, wy = screen_to_world(mx, my)

    # 2. Snap to grid
    selector_gx = int(wx // base_cell_size)
    selector_gy = int(wy // base_cell_size)

    # 3. Auto-choose layer: always try to place on top of existing stack
    col = layers.get((selector_gx, selector_gy), {})

    if col:
        # Column has something → place right above the highest block
        selector_layer = max(col.keys()) + 1
    else:
        # Empty column → sensible default relative to player height
        selector_layer = player_layer + 1   # ← most intuitive in most games

    # Optional safety clamps
    selector_layer = max(1, min(selector_layer, MAX_LAYER))
    selector_layer = max(player_layer + MIN_SELECTOR_RELATIVE, selector_layer)


def update_selector():
    """
    Main selector update — call this every frame
    """
    if inventory_open:
        return  # don't move selector while inventory is open

    if manual_selector_move:
        # Player is using O/L keys → respect manual layer, but still follow mouse horizontally
        mx, my = pygame.mouse.get_pos()
        wx, wy = screen_to_world(mx, my)
        selector_gx = int(wx // base_cell_size)
        selector_gy = int(wy // base_cell_size)
        # layer stays where player manually set it
    else:
        # Normal mode: full mouse following + auto layer
        update_selector_from_mouse()

def add_noise(surf, base_color, intensity=15):
    for x in range(surf.get_width()):
        for y in range(surf.get_height()):
            color = surf.get_at((x, y))
            if color.a > 0:
                noise = random.randint(-intensity, intensity)
                r = clamp(color.r + noise, 0, 255)
                g = clamp(color.g + noise, 0, 255)
                b = clamp(color.b + noise, 0, 255)
                surf.set_at((x, y), (r, g, b, color.a))


# Grass - Pure top-down lush grass
grass_block_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(grass_block_surf, GRASS_GREEN, grass_block_surf.get_rect())

# Add grass blades/tufts
for _ in range(120):
    x = random.randint(0, visual_size_base - 1)
    y = random.randint(0, visual_size_base - 1)
    length = random.randint(6, 14)
    darkness = random.randint(20, 50)
    for i in range(length):
        cy = y + i
        if cy >= visual_size_base:
            break
        color = (max(0, GRASS_GREEN[0] - darkness),
                 max(0, GRASS_GREEN[1] - darkness + 10),
                 max(0, GRASS_GREEN[2] - darkness))
        grass_block_surf.set_at((x, cy), color)
        if random.random() < 0.3:
            grass_block_surf.set_at((x - 1, cy), color)
            grass_block_surf.set_at((x + 1, cy), color)

add_noise(grass_block_surf, GRASS_GREEN, 15)
pygame.draw.rect(grass_block_surf, DARK_GRASS, grass_block_surf.get_rect(), 2)

# Wood - Top-down wood planks
wood_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(wood_surf, WOOD_BROWN, wood_surf.get_rect())
for i in range(0, visual_size_base, 8):
    pygame.draw.line(wood_surf, (100, 60, 20), (i, 0), (i + 12, visual_size_base), 4)
    pygame.draw.line(wood_surf, (180, 120, 60), (i + 2, 0), (i + 14, visual_size_base), 2)
add_noise(wood_surf, WOOD_BROWN, 18)
pygame.draw.rect(wood_surf, (90, 50, 20), wood_surf.get_rect(), 2)

# Brick - Top-down brick pattern
brick_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(brick_surf, BRICK_RED, brick_surf.get_rect())
brick_size = visual_size_base // 5
for row in range(6):
    offset = (brick_size // 2) if row % 2 else 0
    for col in range(offset, visual_size_base, brick_size * 2):
        rect = (col, row * brick_size, brick_size - 6, brick_size // 2 - 4)
        pygame.draw.rect(brick_surf, (140, 40, 30), rect)
        pygame.draw.rect(brick_surf, (200, 80, 60), rect, 2)
add_noise(brick_surf, BRICK_RED, 12)
pygame.draw.rect(brick_surf, (100, 20, 20), brick_surf.get_rect(), 2)

# Leaves - Dense top-down foliage
leaves_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(leaves_surf, LEAF_GREEN, leaves_surf.get_rect())
for _ in range(80):
    cx = random.randint(6, visual_size_base - 6)
    cy = random.randint(6, visual_size_base - 6)
    radius = random.randint(6, 14)
    pygame.draw.circle(leaves_surf, (20, 100, 20), (cx, cy), radius)
    pygame.draw.circle(leaves_surf, (40, 160, 40), (cx, cy), radius - 3)
add_noise(leaves_surf, LEAF_GREEN, 30)
pygame.draw.rect(leaves_surf, (20, 100, 20), leaves_surf.get_rect(), 3)

# Sand - Top-down sandy surface
sand_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(sand_surf, SAND_YELLOW, sand_surf.get_rect())
for _ in range(200):
    x = random.randint(0, visual_size_base - 1)
    y = random.randint(0, visual_size_base - 1)
    grain = random.randint(10, 40)
    color = (min(255, SAND_YELLOW[0] + grain),
             min(255, SAND_YELLOW[1] + grain // 2),
             max(0, SAND_YELLOW[2] - grain))
    sand_surf.set_at((x, y), color)
add_noise(sand_surf, SAND_YELLOW, 20)
pygame.draw.rect(sand_surf, (150, 130, 80), sand_surf.get_rect(), 2)

# Cyan block - Solid colored top
cyan_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(cyan_surf, CYAN, cyan_surf.get_rect())
for _ in range(40):
    x = random.randint(0, visual_size_base - 1)
    y = random.randint(0, visual_size_base - 1)
    noise = random.randint(-20, 20)
    color = (clamp(CYAN[0] + noise, 0, 255), clamp(CYAN[1] + noise, 0, 255), clamp(CYAN[2] + noise, 0, 255))
    cyan_surf.set_at((x, y), color)
pygame.draw.rect(cyan_surf, (0, 140, 160), cyan_surf.get_rect(), 3)

# Water - Rippled top-down water
water_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)

# Make water more transparent with alpha channel
water_alpha = 50  # Lower = more transparent (was 200)
pygame.draw.rect(water_surf, (*WATER_INDIGO, water_alpha), water_surf.get_rect())

for x in range(visual_size_base):
    for y in range(visual_size_base):
        wave = math.sin((x + y) * 0.3) * 20 + math.cos(x * 0.2) * 15
        r = clamp(WATER_INDIGO[0] + int(wave), 0, 255)
        g = clamp(WATER_INDIGO[1] + int(wave + 20), 0, 255)
        b = clamp(WATER_INDIGO[2] + int(wave + 40), 0, 255)
        # Use same alpha for each pixel
        water_surf.set_at((x, y), (r, g, b, water_alpha))

add_noise(water_surf, WATER_INDIGO, 15)
pygame.draw.rect(water_surf, (20, 40, 100, water_alpha), water_surf.get_rect(), 2)

# Fallback
fallback_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(fallback_surf, (150, 150, 150), fallback_surf.get_rect())
pygame.draw.rect(fallback_surf, (100, 100, 100), fallback_surf.get_rect(), 2)
# Dirt - Top-down earthy texture
dirt_block_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(dirt_block_surf, (120, 85, 50), dirt_block_surf.get_rect())

for _ in range(150):
    x = random.randint(0, visual_size_base - 1)
    y = random.randint(0, visual_size_base - 1)
    noise = random.randint(-25, 25)
    r = clamp(120 + noise, 0, 255)
    g = clamp(85 + noise, 0, 255)
    b = clamp(50 + noise, 0, 255)
    dirt_block_surf.set_at((x, y), (r, g, b))

pygame.draw.rect(dirt_block_surf, (90, 60, 30), dirt_block_surf.get_rect(), 2)
# Stone - Rough gray rock
stone_block_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(stone_block_surf, (140, 140, 140), stone_block_surf.get_rect())

for _ in range(200):
    x = random.randint(0, visual_size_base - 1)
    y = random.randint(0, visual_size_base - 1)
    noise = random.randint(-35, 35)
    v = clamp(140 + noise, 80, 200)
    stone_block_surf.set_at((x, y), (v, v, v))

# Crack lines
for _ in range(6):
    x1 = random.randint(0, visual_size_base)
    y1 = random.randint(0, visual_size_base)
    x2 = x1 + random.randint(-20, 20)
    y2 = y1 + random.randint(-20, 20)
    pygame.draw.line(stone_block_surf, (90, 90, 90), (x1, y1), (x2, y2), 2)

pygame.draw.rect(stone_block_surf, (100, 100, 100), stone_block_surf.get_rect(), 2)
# ─── Glass ────────────────────────────────────────────────
glass_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(glass_surf, (180, 220, 255, 90), glass_surf.get_rect())  # light cyan-blue tint
# Subtle shine / edges
pygame.draw.rect(glass_surf, (220, 240, 255, 160), glass_surf.get_rect(), 3)
for i in range(0, visual_size_base, 12):
    pygame.draw.line(glass_surf, (200, 230, 255, 100), (i, 0), (i+visual_size_base, visual_size_base), 1)
    pygame.draw.line(glass_surf, (200, 230, 255, 100), (0, i), (visual_size_base, i+visual_size_base), 1)
add_noise(glass_surf, (180,220,255), intensity=8)  # very light noise

# ─── Wood Planks ──────────────────────────────────────────
wood_planks_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(wood_planks_surf, (180, 140, 90), wood_planks_surf.get_rect())
for i in range(0, visual_size_base, 10):
    # horizontal planks
    shade = random.choice([160, 170, 190])
    pygame.draw.rect(wood_planks_surf, (shade, shade-20, 60),
                     (0, i, visual_size_base, 10))
    pygame.draw.line(wood_planks_surf, (140, 100, 50), (0, i+5), (visual_size_base, i+5), 1)
add_noise(wood_planks_surf, (180,140,90), 12)
pygame.draw.rect(wood_planks_surf, (140, 100, 50), wood_planks_surf.get_rect(), 3)

# ─── Bedrock ──────────────────────────────────────────────
bedrock_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(bedrock_surf, (40, 40, 55), bedrock_surf.get_rect())
for _ in range(220):
    x = random.randint(0, visual_size_base-1)
    y = random.randint(0, visual_size_base-1)
    v = random.randint(30, 70)
    bedrock_surf.set_at((x,y), (v, v, v+10))
pygame.draw.rect(bedrock_surf, (20, 20, 30), bedrock_surf.get_rect(), 4)

# ─── Dark Stone ───────────────────────────────────────────
dark_stone_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(dark_stone_surf, (90, 90, 100), dark_stone_surf.get_rect())
for _ in range(180):
    x = random.randint(0, visual_size_base-1)
    y = random.randint(0, visual_size_base-1)
    v = random.randint(70, 110)
    dark_stone_surf.set_at((x,y), (v, v, v+5))
# Cracks
for _ in range(5):
    x1,y1 = random.randint(0,visual_size_base), random.randint(0,visual_size_base)
    x2,y2 = x1 + random.randint(-30,30), y1 + random.randint(-30,30)
    pygame.draw.line(dark_stone_surf, (60,60,70), (x1,y1), (x2,y2), 2)
pygame.draw.rect(dark_stone_surf, (60,60,70), dark_stone_surf.get_rect(), 3)

# Cobblestone
cobblestone_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(cobblestone_surf, (110, 115, 120), cobblestone_surf.get_rect())

# Noise / grains
for _ in range(160):
    x = random.randint(0, visual_size_base - 1)
    y = random.randint(0, visual_size_base - 1)
    v = random.randint(95, 135)
    cobblestone_surf.set_at((x, y), (v, v, v + 10))

# Only draw circles if block is big enough
if visual_size_base >= 48:
    for _ in range(6):
        cx = random.randint(20, visual_size_base - 20)
        cy = random.randint(20, visual_size_base - 20)
        r = random.randint(12, 22)
        pygame.draw.circle(cobblestone_surf, (90, 95, 100), (cx, cy), r)
        pygame.draw.circle(cobblestone_surf, (130, 135, 140), (cx, cy), r - 4, 2)

pygame.draw.rect(cobblestone_surf, (80, 85, 90), cobblestone_surf.get_rect(), 3)
# ─── Wood Log (top-down cross-section) ────────────────────
wood_log_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(wood_log_surf, (160, 110, 70), wood_log_surf.get_rect())
# Annual rings
center = visual_size_base // 2
for r in range(6, visual_size_base//2 - 4, 5):
    pygame.draw.circle(wood_log_surf, (140, 90, 50), (center, center), r, 2)
pygame.draw.circle(wood_log_surf, (130, 80, 40), (center, center), 4)  # dark heart
add_noise(wood_log_surf, (160,110,70), 18)
pygame.draw.rect(wood_log_surf, (120, 80, 40), wood_log_surf.get_rect(), 3)
# Block ID map
# Block ID map - updated with new blocks
block_surfaces = {
    1:  dirt_block_surf,        # Dirt
    2:  grass_block_surf,       # Grass
    3:  stone_block_surf,       # Stone
    4:  wood_log_surf,          # Wood Log (updated from plain wood)
    5:  brick_surf,             # Brick
    6:  leaves_surf,            # Leaves
    7:  sand_surf,              # Sand
    8:  cyan_surf,              # Cyan / concrete-like
    9:  water_surf,             # Water
    10: glass_surf,             # Glass (semi-transparent)
    11: wood_planks_surf,       # Wood Planks
    12: bedrock_surf,           # Bedrock
    13: dark_stone_surf,        # Dark Stone
    14: cobblestone_surf,       # Cobblestone
}

# Block IDs (expand the list)
DIRT        = 1
GRASS       = 2
STONE       = 3
WOOD_LOG    = 4     # was wood, now log
BRICK       = 5
LEAVES      = 6
SAND        = 7
CYAN        = 8
WATER       = 9
GLASS       = 10    # ← new
WOOD_PLANKS = 11    # ← new
BEDROCK     = 12    # ← new
DARK_STONE  = 13    # ← new
COBBLESTONE = 14    # ← new

# ────────────────────────────────────────────────────────────────
# FIX: Ensure visual_size_base is large enough for details
# (prevents random.randint crashes when size is tiny)
# ────────────────────────────────────────────────────────────────

# Helper: safe random coord with margin (crash-proof)
def safe_coord(min_val=8, margin=25):
    upper = max(min_val, visual_size_base - margin)
    return random.randint(min_val, upper)

# ─── NEW ORES & BLOCKS ────────────────────────────────────────────────
# ────────────────────────────────────────────────────────────────
# NEW BLOCKS – MATCHING OLD STYLE (base fill + noise + dark border)
# ────────────────────────────────────────────────────────────────

# Iron Ore (15) – gray base + orange/green metallic flecks
iron_ore_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(iron_ore_surf, (115, 115, 125), iron_ore_surf.get_rect())
for _ in range(70):
    x = random.randint(0, visual_size_base-1)
    y = random.randint(0, visual_size_base-1)
    color = random.choice([(255, 160, 0), (0, 160, 0)])
    iron_ore_surf.set_at((x, y), color)
add_noise(iron_ore_surf, (115, 115, 125), 20)
pygame.draw.rect(iron_ore_surf, (70, 70, 80), iron_ore_surf.get_rect(), 3)

# Coal / Carbon Ore (16) – very dark gray + black chunks
coal_ore_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(coal_ore_surf, (45, 45, 50), coal_ore_surf.get_rect())
for _ in range(100):
    x = random.randint(0, visual_size_base-1)
    y = random.randint(0, visual_size_base-1)
    coal_ore_surf.set_at((x, y), (20, 20, 25))
add_noise(coal_ore_surf, (45, 45, 50), 25)
pygame.draw.rect(coal_ore_surf, (25, 25, 30), coal_ore_surf.get_rect(), 3)

# Diamond Ore (17) – gray + sparse bright blue crystals
diamond_ore_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(diamond_ore_surf, (95, 100, 115), diamond_ore_surf.get_rect())
for _ in range(40):
    x = random.randint(0, visual_size_base-1)
    y = random.randint(0, visual_size_base-1)
    diamond_ore_surf.set_at((x, y), (0, 180, 255))
add_noise(diamond_ore_surf, (95, 100, 115), 18)
pygame.draw.rect(diamond_ore_surf, (60, 65, 80), diamond_ore_surf.get_rect(), 3)

# Gold Ore (19) – yellowish gray + gold specks
gold_ore_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(gold_ore_surf, (145, 135, 95), gold_ore_surf.get_rect())
for _ in range(60):
    x = random.randint(0, visual_size_base-1)
    y = random.randint(0, visual_size_base-1)
    gold_ore_surf.set_at((x, y), (255, 215, 0))
add_noise(gold_ore_surf, (145, 135, 95), 22)
pygame.draw.rect(gold_ore_surf, (100, 90, 50), gold_ore_surf.get_rect(), 3)

# Copper Ore (21) – reddish-brown gray + orange flecks
copper_ore_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(copper_ore_surf, (135, 95, 75), copper_ore_surf.get_rect())
for _ in range(80):
    x = random.randint(0, visual_size_base-1)
    y = random.randint(0, visual_size_base-1)
    copper_ore_surf.set_at((x, y), (200, 120, 60))
add_noise(copper_ore_surf, (135, 95, 75), 20)
pygame.draw.rect(copper_ore_surf, (90, 60, 40), copper_ore_surf.get_rect(), 3)

# Lapis Lazuli Ore (22) – blue-gray + deep blue specks
lapis_ore_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(lapis_ore_surf, (75, 85, 145), lapis_ore_surf.get_rect())
for _ in range(60):
    x = random.randint(0, visual_size_base-1)
    y = random.randint(0, visual_size_base-1)
    lapis_ore_surf.set_at((x, y), (40, 80, 220))
add_noise(lapis_ore_surf, (75, 85, 145), 18)
pygame.draw.rect(lapis_ore_surf, (45, 55, 105), lapis_ore_surf.get_rect(), 3)

# Salt Block (23) – pale gray-white, sandy grain
salt_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(salt_surf, (225, 225, 235), salt_surf.get_rect())
for _ in range(200):
    x = random.randint(0, visual_size_base-1)
    y = random.randint(0, visual_size_base-1)
    v = random.randint(200, 245)
    salt_surf.set_at((x, y), (v, v, v+5))
add_noise(salt_surf, (225, 225, 235), 15)
pygame.draw.rect(salt_surf, (180, 180, 190), salt_surf.get_rect(), 2)

# Torch (20) – brown stick + simple orange top
torch_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(torch_surf, (130, 80, 40), (visual_size_base//2 - 8, 6, 16, visual_size_base - 12))  # stick
pygame.draw.rect(torch_surf, (255, 180, 60), (visual_size_base//2 - 10, 4, 20, 16))  # flame base
pygame.draw.rect(torch_surf, (255, 220, 100), (visual_size_base//2 - 6, 8, 12, 10))  # bright center
add_noise(torch_surf, (130, 80, 40), 18)
pygame.draw.rect(torch_surf, (90, 50, 20), torch_surf.get_rect(), 3)

# Obsidian (25) – very dark purple + subtle cracks
obsidian_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(obsidian_surf, (35, 15, 55), obsidian_surf.get_rect())
for _ in range(15):
    x1 = random.randint(0, visual_size_base)
    y1 = random.randint(0, visual_size_base)
    x2 = x1 + random.randint(-35, 35)
    y2 = y1 + random.randint(-35, 35)
    pygame.draw.line(obsidian_surf, (60, 30, 90), (x1,y1), (x2,y2), 3)
add_noise(obsidian_surf, (35, 15, 55), 35)
pygame.draw.rect(obsidian_surf, (20, 5, 35), obsidian_surf.get_rect(), 3)

# Titanium Ore (26) – dark gray + bright white/silver specks
titanium_ore_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(titanium_ore_surf, (75, 80, 90), titanium_ore_surf.get_rect())
for _ in range(50):
    x = random.randint(0, visual_size_base-1)
    y = random.randint(0, visual_size_base-1)
    titanium_ore_surf.set_at((x, y), (220, 225, 255))
add_noise(titanium_ore_surf, (75, 80, 90), 25)
pygame.draw.rect(titanium_ore_surf, (45, 50, 60), titanium_ore_surf.get_rect(), 3)

# Uranium Ore (28) – muted green-gray + yellowish-green spots
uranium_ore_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(uranium_ore_surf, (95, 115, 85), uranium_ore_surf.get_rect())
for _ in range(70):
    x = random.randint(0, visual_size_base-1)
    y = random.randint(0, visual_size_base-1)
    uranium_ore_surf.set_at((x, y), (180, 240, 100))
add_noise(uranium_ore_surf, (95, 115, 85), 30)
pygame.draw.rect(uranium_ore_surf, (65, 85, 55), uranium_ore_surf.get_rect(), 3)

# Magma Block (30) – black + red/orange crack lines
magma_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(magma_surf, (15, 10, 10), magma_surf.get_rect())
for _ in range(20):
    x1 = random.randint(0, visual_size_base)
    y1 = random.randint(0, visual_size_base)
    x2 = x1 + random.randint(-30, 30)
    y2 = y1 + random.randint(-30, 30)
    color = random.choice([(255, 80, 0), (255, 140, 0)])
    pygame.draw.line(magma_surf, color, (x1,y1), (x2,y2), random.randint(4, 8))
add_noise(magma_surf, (15, 10, 10), 40)
pygame.draw.rect(magma_surf, (5, 0, 0), magma_surf.get_rect(), 3)

# Tomato Plant (31) – green base + red fruit spots
tomato_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(tomato_surf, (35, 130, 35), tomato_surf.get_rect())
for _ in range(6):
    x = random.randint(0, visual_size_base-1)
    y = random.randint(0, visual_size_base-1)
    pygame.draw.circle(tomato_surf, (210, 40, 40), (x, y), random.randint(10, 18))
add_noise(tomato_surf, (35, 130, 35), 22)
pygame.draw.rect(tomato_surf, (20, 90, 20), tomato_surf.get_rect(), 3)

# Gravel (32) – gray + dark/light pebble noise
gravel_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(gravel_surf, (125, 125, 135), gravel_surf.get_rect())
for _ in range(300):
    x = random.randint(0, visual_size_base-1)
    y = random.randint(0, visual_size_base-1)
    v = random.randint(90, 160)
    gravel_surf.set_at((x, y), (v, v, v))
add_noise(gravel_surf, (125, 125, 135), 35)
pygame.draw.rect(gravel_surf, (90, 90, 100), gravel_surf.get_rect(), 3)

# Jalapeno (33) – green base + red tip accent
jalapeno_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(jalapeno_surf, (45, 170, 45), jalapeno_surf.get_rect())
pygame.draw.polygon(jalapeno_surf, (220, 50, 50), [
    (visual_size_base//2, 10),
    (visual_size_base//2 - 16, visual_size_base - 14),
    (visual_size_base//2 + 16, visual_size_base - 14)
])
add_noise(jalapeno_surf, (45, 170, 45), 20)
pygame.draw.rect(jalapeno_surf, (25, 110, 25), jalapeno_surf.get_rect(), 3)

# ─── UPDATE block_surfaces ────────────────────────────────────────────────
block_surfaces.update({
    15: iron_ore_surf,
    16: coal_ore_surf,
    17: diamond_ore_surf,
    19: gold_ore_surf,
    21: copper_ore_surf,
    22: lapis_ore_surf,
    23: salt_surf,
    20: torch_surf,
    25: obsidian_surf,
    26: titanium_ore_surf,
    28: uranium_ore_surf,
    30: magma_surf,
    31: tomato_surf,
    32: gravel_surf,
    33: jalapeno_surf,
    # Add corn, cactus, coca, berry, avocado, egg_nest, mushroom_top the same way...
    # Example:
    # 34: corn_surf,
    # 39: egg_nest_surf,
    # 40: mushroom_top_surf,
})


print("All new blocks and textures loaded successfully!")
# =========================
# World to Screen / Helpers
# =========================
def rebuild_exposed_blocks():
    exposed_blocks.clear()

    player_gx = int(player_world_x // base_cell_size)
    player_gy = int(player_world_y // base_cell_size)




    for gx in range(player_gx - 2, player_gx + 3):

        for gy in range(player_gy - 2, player_gy + 3):
            col = layers.get((gx, gy))
            if not col:
                continue

            for layer in range(player_layer - 2, player_layer + 3):
                if layer in col and is_block_exposed(gx, gy, layer):
                    exposed_blocks.add((gx, gy, layer))

# Block ID map


# =========================
# SHADOWED TEXTURES – IMPROVED WITH UNDERGROUND SHADING
# =========================

shadowed_block_surfaces = {}  # For blocks covered from above (trees, roofs)
underground_shadowed_surfaces = {}  # For buried blocks (below layer 1)


def create_covered_shadow(base_surf):
    """Subtle shadow for blocks under something (trees, buildings)"""
    shadowed = base_surf.copy()
    w, h = shadowed.get_size()
    overlay = pygame.Surface((w, h), pygame.SRCALPHA)

    center_x = w // 2
    center_y = h // 2
    max_dist = math.hypot(center_x, center_y)

    for x in range(w):
        for y in range(h):
            dist = math.hypot(x - center_x, y - center_y)
            factor = 1.0 - (dist / max_dist)  # stronger in center
            alpha = int(80 * factor) + 30  # 30–110 range
            overlay.set_at((x, y), (0, 0, 0, alpha))

    # Slight blue tint for cool shade
    tint = pygame.Surface((w, h), pygame.SRCALPHA)
    tint.fill((0, 0, 20, 40))
    overlay.blit(tint, (0, 0))

    shadowed.blit(overlay, (0, 0))
    return shadowed


def create_underground_shadow(base_surf):
    """Very dark gray shadow for buried blocks"""
    shadowed = base_surf.copy()
    w, h = shadowed.get_size()
    overlay = pygame.Surface((w, h), pygame.SRCALPHA)

    # Strong uniform dark gray
    overlay.fill((20, 20, 30, 180))  # Very dark, slightly blue-gray

    # Optional: slight center darkening
    center_x = w // 2
    center_y = h // 2
    max_dist = math.hypot(center_x, center_y)
    for x in range(w):
        for y in range(h):
            dist = math.hypot(x - center_x, y - center_y)
            factor = 1.0 - (dist / max_dist)
            extra_alpha = int(50 * factor)
            current = overlay.get_at((x, y))
            overlay.set_at((x, y), (current[0], current[1], current[2], min(255, current[3] + extra_alpha)))

    shadowed.blit(overlay, (0, 0))
    return shadowed


# Generate both versions
for block_id, surf in block_surfaces.items():
    shadowed_block_surfaces[block_id] = create_covered_shadow(surf)
    underground_shadowed_surfaces[block_id] = create_underground_shadow(surf)


def get_block_surface(block_id, layer, gx, gy):
    """Return appropriate texture based on context."""
    col = layers.get((gx, gy), {})
    has_above = any(l > layer for l in col.keys()) if col else False

    if layer < 1:  # Below ground level
        return underground_shadowed_surfaces.get(block_id, fallback_surf)
    elif has_above:  # Covered from above, but still at/above ground
        return shadowed_block_surfaces.get(block_id, shadowed_block_surfaces.get(2, fallback_surf))
    else:
        return block_surfaces.get(block_id, fallback_surf)


def world_to_screen(wx, wy, layer_offset=0):
    dx = wx - player_world_x
    dy = wy - player_world_y
    ca, sa = math.cos(-camera_angle), math.sin(-camera_angle)
    rx = dx * ca - dy * sa
    ry = dx * sa + dy * ca
    rx *= zoom
    ry *= zoom
    relative_layer = layer_offset - current_visual_layer
    ry -= relative_layer * LAYER_PIXEL_HEIGHT * zoom
    return player_center_x + rx, player_center_y + ry


# =========================
# Collision & Selector
# =========================\


def calculate_clear_headroom() -> int | Any:
    """Count how many empty layers are directly above the player's head until a block or max layer."""
    player_gx = int(player_world_x // base_cell_size)
    player_gy = int(player_world_y // base_cell_size)
    head_layer = player_layer + PLAYER_HEIGHT_LAYERS - 1  # Top of player's head

    clear_count = 0
    for check_layer in range(head_layer + 1, MAX_LAYER + 1):
        col = layers.get((player_gx, player_gy))
        if col and check_layer in col:
            break  # Stop: there's a solid block floating above
        clear_count += 1

    return clear_count


def check_collision(nx, ny, check_layer):
    radius = player_radius
    gx_min = int((nx - radius) // base_cell_size)
    gx_max = int((nx + radius) // base_cell_size)
    gy_min = int((ny - radius) // base_cell_size)
    gy_max = int((ny + radius) // base_cell_size)
    for gx in range(gx_min, gx_max + 1):
        for gy in range(gy_min, gy_max + 1):
            col = layers.get((gx, gy))
            if col and check_layer in col:
                bx = gx * base_cell_size
                by = gy * base_cell_size
                closest_x = clamp(nx, bx, bx + base_cell_size)
                closest_y = clamp(ny, by, by + base_cell_size)
                dist_sq = (nx - closest_x) ** 2 + (ny - closest_y) ** 2
                if dist_sq < radius * radius:
                    return True
    return False


# ─────────────── SIMPLE: Option 2 ─ Single Circle Hitbox ───────────────────────
# Player collides ONLY at player_layer (foot level). Walks under EVERYTHING.
def check_single_layer_collision(nx, ny, layer):
    radius = player_radius
    gx_min = int((nx - radius) // base_cell_size)
    gx_max = int((nx + radius) // base_cell_size)
    gy_min = int((ny - radius) // base_cell_size)
    gy_max = int((ny + radius) // base_cell_size)

    for gx in range(gx_min, gx_max + 1):
        for gy in range(gy_min, gy_max + 1):
            block_id = layers.get((gx, gy), {}).get(layer)
            if block_id is not None and is_solid_block(block_id):
                bx = gx * base_cell_size
                by = gy * base_cell_size
                closest_x = max(bx, min(nx, bx + base_cell_size))
                closest_y = max(by, min(ny, by + base_cell_size))
                dist_sq = (nx - closest_x)**2 + (ny - closest_y)**2
                if dist_sq < radius**2:
                    return True
    return False
def check_player_collision(nx, ny, foot_layer):
    radius = player_radius
    gx_min = int((nx - radius) // base_cell_size)
    gx_max = int((nx + radius) // base_cell_size)
    gy_min = int((ny - radius) // base_cell_size)
    gy_max = int((ny + radius) // base_cell_size)

    for gx in range(gx_min, gx_max + 1):
        for gy in range(gy_min, gy_max + 1):
            col = layers.get((gx, gy), {})
            for offset in range(PLAYER_HEIGHT_LAYERS):  # check feet + head layers
                check_l = foot_layer + offset
                block_id = col.get(check_l)
                if block_id is not None and is_solid_block(block_id):
                    # only solid blocks block movement
                    bx = gx * base_cell_size
                    by = gy * base_cell_size
                    closest_x = max(bx, min(nx, bx + base_cell_size))
                    closest_y = max(by, min(ny, by + base_cell_size))
                    dist_sq = (nx - closest_x)**2 + (ny - closest_y)**2
                    if dist_sq < radius * radius:
                        return True  # collision with solid
    return False
# ─── Movement stays EXACTLY the same as your current code ──────────────────────
# (just uses the new single-layer check_player_collision)
# Jump/landing/gravity also unchanged

def screen_to_world(mx, my):
    dx = (mx - player_center_x) / zoom
    dy = (my - player_center_y) / zoom
    ca, sa = math.cos(camera_angle), math.sin(camera_angle)
    wx = dx * ca - dy * sa
    wy = dx * sa + dy * ca
    return player_world_x + wx, player_world_y + wy


# =========================
# World Generation + Tree
# =========================

# =========================
# World Generation (10 grass layers)
# =========================


###### random world generation

# Instead of your for gx in range(-20,21): ... tree at (5,3)...
generator = InfiniteWorldGenerator(seed=123456789)   # or your seed

spawn_x, spawn_y, spawn_layer = generator.get_spawn_location()
player_world_x = spawn_x
player_world_y = spawn_y
player_layer    = spawn_layer + 50

# Generate initial visible area (smaller than full load distance)
initial_radius = 32
for gx in range(int(spawn_x // 16) - initial_radius, int(spawn_x // 16) + initial_radius + 1):
    for gy in range(int(spawn_y // 16) - initial_radius, int(spawn_y // 16) + initial_radius + 1):
        if (gx, gy) not in layers:
            column, _ = generator.generate_column(gx, gy)
            layers[(gx, gy)] = column
            generator.fill_trees_and_caves(layers, gx, gy)

print(f"Initial area generated: {len(layers)} columns")
# =========================
# Main Loop
# =========================
clock = pygame.time.Clock()
running = True

while running:
    last_angle = camera_angle
    last_layer = player_layer
    blocks_need_resort = True

    dt = clock.tick(60) / 1000.0

    visual_size = base_cell_size * zoom * 1.3
    keys = pygame.key.get_pressed()
    MOBS
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        # In main loop — MOUSEWHEEL handling (replace existing one)

        # In MOUSEWHEEL event:
        if event.type == pygame.MOUSEWHEEL:
            zoom_delta = zoom_step if event.y > 0 else 1 / zoom_step
            zoom *= zoom_delta
            zoom = clamp(zoom, min_zoom, max_zoom)

            # Manual action → start cooldown
            last_manual_zoom_time = pygame.time.get_ticks() / 1000.0
            auto_zoom_enabled = False  # disable auto temporarily
        # In main loop — after physics/movement, before rendering:
        # Example key bindings
        if keys[pygame.K_F5]:
            save_map_gui()  # F5 to save

        if keys[pygame.K_F9]:
            load_map_gui()  # F9 to load
        # In event loop (inside for event in pygame.event.get(): ), add to existing KEYDOWN block:
        if event.type == pygame.KEYDOWN:

            # Hotbar navigation: I (left) / P (right)

            # Existing 1-9 handling stays the same
            if pygame.K_1 <= event.key <= pygame.K_9:
                toolbar_slot = event.key - pygame.K_0
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_e:
                inventory_open = not inventory_open
                if inventory_open:
                    # Snap cursor to current toolbar_slot if possible
                    block_list = available_blocks
                    if toolbar_slot in block_list:
                        idx = block_list.index(toolbar_slot)
                        inventory_cursor_row = idx // INVENTORY_COLS
                        inventory_cursor_col = idx % INVENTORY_COLS
                    else:
                        inventory_cursor_row = 0
                        inventory_cursor_col = 0
                # ... rest of your ESC handling etc.

        # Handle inventory clicks
        if event.type == pygame.MOUSEBUTTONDOWN and inventory_open and event.button == 1:  # left click

            mx, my = event.pos

            win_w = INVENTORY_COLS * INVENTORY_CELL_SIZE + 2 * INVENTORY_PADDING
            win_h = INVENTORY_ROWS * INVENTORY_CELL_SIZE + 2 * INVENTORY_PADDING
            win_x = (WIDTH - win_w) // 2
            win_y = (HEIGHT - win_h) // 2

            # Check if click is inside inventory window
            if win_x <= mx <= win_x + win_w and win_y <= my <= win_y + win_h:
                # Convert mouse pos to grid cell
                rel_x = mx - (win_x + INVENTORY_PADDING)
                rel_y = my - (win_y + INVENTORY_PADDING)

                col = rel_x // INVENTORY_CELL_SIZE
                row = rel_y // INVENTORY_CELL_SIZE

                if 0 <= col < INVENTORY_COLS and 0 <= row < INVENTORY_ROWS:
                    idx = row * INVENTORY_COLS + col
                    if idx < len(available_blocks):
                        selected_id = available_blocks[idx]
                        toolbar_slot = selected_id   # ← this changes your current block!
                        print(f"Selected block: {selected_id}")
        if event.type == pygame.KEYDOWN and pygame.K_1 <= event.key <= pygame.K_9:
            toolbar_slot = event.key - pygame.K_0
        if event.type == pygame.MOUSEWHEEL:
            # Always attempt to pick the block below current selector position
            if selector_gx is not None and selector_gy is not None:
                col = layers.get((selector_gx, selector_gy), {})
                target_layer = selector_layer - 1  # block below where we would place
                if target_layer >= 1 and target_layer in col:
                    block_id = col[target_layer]
                    if block_id in block_surfaces:
                        toolbar_slot = block_id
                # If no block below, try the current hovered block (fallback)
                elif hovered_layer is not None:
                    col_hover = layers.get((hovered_gx, hovered_gy), {})
                    if hovered_layer in col_hover:
                        block_id = col_hover[hovered_layer]
                        if block_id in block_surfaces:
                            toolbar_slot = block_id

        if event.type == pygame.MOUSEBUTTONDOWN:
            # Get the exact mouse position at the time of click
            mx, my = event.pos

            # Update the selector/hover based on the exact click position
            # This ensures we pick the block you're actually clicking on
            update_selector_mouse_column_only()
            # Right after update_selector()
            hovered_gx = selector_gx
            hovered_gy = selector_gy
            hovered_layer = selector_layer - 1  # target the block BELOW the selector

            if event.button == 1:  # Left click — your existing selection logic (optional, keep if you use it)
                if hovered_layer is not None and hovered_gx is not None and hovered_gy is not None:
                    col = layers.get((hovered_gx, hovered_gy))
                    selected_gx = hovered_gx
                    selected_gy = hovered_gy
                    selected_layer = hovered_layer
                    selected_block_id = col.get(hovered_layer) if col else None
                else:
                    selected_gx = selected_gy = selected_layer = selected_block_id = None
            elif event.button == 3:  # Right click — PICK BLOCK from under selector
                if selector_gx is not None and selector_gy is not None:
                    col = layers.get((selector_gx, selector_gy), {})

                    # Try to pick the block directly BELOW the current selector layer
                    target_layer = selector_layer - 1
                    if target_layer >= 1 and target_layer in col:
                        block_id = col[target_layer]
                        if block_id in block_surfaces:
                            toolbar_slot = block_id
                            # Optional: Keep selector at current height for continued building
                            # selector_layer remains unchanged
                    else:
                        # Fallback: if no block below, pick the hovered block (if any)
                        if hovered_layer is not None:
                            col_hover = layers.get((hovered_gx, hovered_gy), {})
                            if hovered_layer in col_hover:
                                block_id = col_hover[hovered_layer]
                                if block_id in block_surfaces:
                                    toolbar_slot = block_id
                                    # Move selector on top of picked block
                                    selector_layer = hovered_layer + 1
                                    selector_layer = clamp(selector_layer, 1, MAX_LAYER)
        entity_manager.player_radius = player_radius  # Use your existing player_radius constant

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RIGHTBRACKET:  # ] key
                # Get mouse screen position
                mouse_screen_x, mouse_screen_y = pygame.mouse.get_pos()

                # Convert mouse screen position to world position at target layer
                # You'll need a screen_to_world function that takes a target layer
                target_world_x, target_world_y = screen_to_world_at_layer(
                    mouse_screen_x, mouse_screen_y, player_layer + 5  # Target slightly above player
                )

                # Shoot from player position in world space
                entity_manager.shoot_poop(
                    player_world_x,  # Start X
                    player_world_y,  # Start Y
                    player_layer + 1,  # Start layer (slightly above player feet)
                    target_world_x,  # Target X
                    target_world_y,  # Target Y
                    player_layer + 5,  # Target layer (adjust as needed)
                    speed=250  # Speed in world units per second
                )
            # Selector move up/down
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_o:
                    selector_layer = clamp(selector_layer + 1, 1, MAX_LAYER)
                    manual_selector_move = True
                elif event.key == pygame.K_l:
                    selector_layer = clamp(selector_layer - 1, 1, MAX_LAYER)
                    manual_selector_move = True

        if event.type == pygame.KEYDOWN:
            if inventory_open:
                # ─── Inventory keyboard navigation ──────────────────────────────
                # ─── New requested controls ──────────────────────────────
                if event.key == pygame.K_o:  # O = up
                    inventory_cursor_row = max(0, inventory_cursor_row - 1)
                    moved = True

                elif event.key == pygame.K_l:  # L = down
                    max_row = (len(available_blocks) - 1) // INVENTORY_COLS
                    inventory_cursor_row = min(max_row, inventory_cursor_row + 1)
                    moved = True

                elif event.key == pygame.K_i:  # I = left
                    inventory_cursor_col = max(0, inventory_cursor_col - 1)
                    moved = True

                elif event.key == pygame.K_p:  # P = right
                    max_col = min(INVENTORY_COLS - 1,
                                  (len(available_blocks) - 1 - inventory_cursor_row * INVENTORY_COLS) // 1)
                    inventory_cursor_col = min(max_col, inventory_cursor_col + 1)
                    moved = True
                # Confirm selection with [
                elif event.key == pygame.K_LEFTBRACKET:
                    idx = inventory_cursor_row * INVENTORY_COLS + inventory_cursor_col
                    if idx < len(available_blocks):
                        selected_id = available_blocks[idx]
                        toolbar_slot = selected_id
                        print(f"Inventory → selected block ID {selected_id}")
                        inventory_open = False  # close inventory
            if event.key == pygame.K_SPACE and can_jump:
                vertical_velocity = JUMP_VELOCITY
                jumping = True
                apex_reached = False
                jump_start_layer = player_layer
                can_jump = False
                coyote_timer = 0.0

            # =========================
            # Camera rotation - smooth when held
            # =========================


            # =========================
            # Selector layer control with O (up) and L (down)
            # =========================

    if keys[pygame.K_i]:
        camera_angle -= ROT_SPEED * dt
        rebuild_exposed_blocks()
    if keys[pygame.K_p]:
        camera_angle += ROT_SPEED * dt
        rebuild_exposed_blocks()
    o_just_pressed = keys[pygame.K_o] and not o_pressed
    l_just_pressed = keys[pygame.K_l] and not l_pressed

    # Instant move on first press
    if o_just_pressed:
        selector_layer += 0
        manual_selector_move = True
    if l_just_pressed:
        selector_layer -= 0
        manual_selector_move = True

    # Hold to repeat
    if keys[pygame.K_o] or keys[pygame.K_l]:
        selector_move_timer += dt
        if selector_move_timer >= 0.30:  # 0.35s delay before repeat
            if keys[pygame.K_o] and not keys[pygame.K_l]:
                selector_layer += 1
                selector_move_timer -= 0.30  # 0.08s between repeats
                manual_selector_move = True
            elif keys[pygame.K_l] and not keys[pygame.K_o]:
                selector_layer -= 1
                selector_move_timer -= 0.30
                manual_selector_move = True
    else:
        selector_move_timer = 0

    # Clamp selector layer
    selector_layer = max(player_layer - 4, min(selector_layer, player_layer + 20))

    # Update key states for next frame
    o_pressed = keys[pygame.K_o]
    l_pressed = keys[pygame.K_l]
    if not inventory_open:
        mx, my = pygame.mouse.get_pos()
        update_selector_mouse_column_only()
        hovered_gx = selector_gx
        hovered_gy = selector_gy
        hovered_layer = selector_layer - 1

    # movement
    # movement
    mxv = myv = 0
    if keys[pygame.K_d]: mxv += 1
    if keys[pygame.K_a]: mxv -= 1
    if keys[pygame.K_s]: myv += 1
    if keys[pygame.K_w]: myv -= 1

    if math.hypot(mxv, myv) > 0:
        mxv /= math.hypot(mxv, myv)
        myv /= math.hypot(mxv, myv)

    # === SNEAK: Hold Left Shift to move at 50% speed ===
    speed_multiplier = 0.5 if keys[pygame.K_LSHIFT] else 1.0
    speed = base_speed * dt * 200 * speed_multiplier

    ca, sa = math.cos(camera_angle), math.sin(camera_angle)
    dx = (mxv * ca - myv * sa) * speed
    dy = (mxv * sa + myv * ca) * speed

    # Intended movement
    intended_x = player_world_x + dx
    intended_y = player_world_y + dy
    foot_layer = player_layer
    if player_layer != prev_player_layer:
        if not manual_selector_move:
            # Keep selector at same relative height above player
            delta = selector_layer - prev_player_layer
            selector_layer = player_layer + delta

        prev_player_layer = player_layer

    # --- AXIS-ALIGNED MOVEMENT ---
    # Move X first
    new_x = intended_x
    if check_player_collision(new_x, player_world_y, foot_layer):
        # Try step up if blocked and one layer higher is free
        if not check_player_collision(new_x, player_world_y, foot_layer + 1):
            player_layer += 1
        else:
            new_x = player_world_x  # cancel X movement

    # Move Y next
    new_y = intended_y

    if check_player_collision(player_world_x, new_y, foot_layer):
        if not check_player_collision(player_world_x, new_y, foot_layer + 1):
            player_layer += 1
        else:
            new_y = player_world_y  # cancel Y movement

    player_world_x = new_x
    player_world_y = new_y
    update_selector()  # ← this is the key line

    # Jump physics
    vertical_velocity -= GRAVITY * dt
    player_visual_y_offset += vertical_velocity * dt
    # =========================
    # Selector jump offset
    # =========================
    # =========================
    # Selector jump snapping
    # =========================

    if jumping:
        # Temporarily snap selector to one layer above player's feet
        if selector_layer < player_layer + 1:
            selector_layer = player_layer + 1
            manual_selector_move = True  # ensures player can place blocks
    else:
        # If player is not jumping, clamp selector normally
        max_selector_layer = player_layer + 4
        if selector_layer > max_selector_layer:
            selector_layer = player_layer + 4

    # Landing
    # Landing - FIXED VERSION
    candidate_layers = []
    r = player_radius
    for gx in range(int((player_world_x - r) // base_cell_size), int((player_world_x + r) // base_cell_size) + 1):
        for gy in range(int((player_world_y - r) // base_cell_size), int((player_world_y + r) // base_cell_size) + 1):
            col = layers.get((gx, gy))
            if col:  # Check if col exists (not None)
                for layer in col:  # Now safe to iterate
                    if layer >= player_layer:
                        continue  # only look below feet

                    block_id = col[layer]
                    if is_solid_block(block_id):
                        candidate_layers.append(layer)

    ground = max(candidate_layers, default=0) if candidate_layers else 0

    if player_visual_y_offset <= 0 and vertical_velocity <= 0:
        new_foot = ground + 1
        if new_foot < player_layer:
            if not check_player_collision(player_world_x, player_world_y, new_foot):
                player_layer = new_foot
                player_visual_y_offset = 0.0
                vertical_velocity = 0.0
                can_jump = True
                jumping = False
        else:
            player_visual_y_offset = 0.0
            vertical_velocity = 0.0
            can_jump = True
            jumping = False

    if not can_jump:
        coyote_timer += dt
        if coyote_timer > COYOTE_TIME:
            can_jump = False
    else:
        coyote_timer = 0.0
    # =========================
    # Sync selector when player changes layer
    # =========================

    # Visual lerp
    # Visual lerp
    target_visual_layer = player_layer - 1.0
    lerp_amount = min(VISUAL_LAYER_LERP_SPEED * dt, 1.0)
    current_visual_layer += (target_visual_layer - current_visual_layer) * lerp_amount

    # === AUTO ZOOM BASED ON OVERHEAD CLEARANCE ===
    # === AUTO ZOOM BASED ON OVERHEAD CLEARANCE ===

    # Replace your current auto-zoom calculation with this improved version
    # ─── Add near player_visual_y_offset update ──────────────────────
    player_head_layer = player_layer + PLAYER_HEIGHT_LAYERS - 1
    # In main loop — after movement & physics
    # ────────────────────────────────────────────────
    # Calculate max allowed layer based on headroom above player
    # (this must run EVERY frame, before collecting blocks to draw)
    # ────────────────────────────────────────────────
    headroom = get_headroom_layers()

    max_layers_above_head = headroom  # block right on top → hide everything above

    player_head_layer = player_layer + PLAYER_HEIGHT_LAYERS - 1
    max_allowed_layer = player_head_layer + max_layers_above_head
    rebuild_exposed_blocks()
    if keys[pygame.K_LEFTBRACKET] :
        # Place (left mouse held)
        if pygame.mouse.get_pressed()[0]:
            place_accumulator += dt
            if place_accumulator >= PLACE_SPEED:
                if is_block_exposed(selector_gx, selector_gy, selector_layer):
                    col = layers.setdefault((selector_gx, selector_gy), {})
                    if selector_layer not in col:
                        col[selector_layer] = toolbar_slot
                        # update shadows etc.
                    if selector_layer not in col:
                        col[selector_layer] = toolbar_slot
                        # update_has_block_above() if you still use it
                place_accumulator = 0.0

        # Destroy (right mouse held)
        if pygame.mouse.get_pressed()[2]:  # right click = mine
            col = layers.get((selector_gx, selector_gy), {})
            target_layer = selector_layer  # or -1 depending on your targeting

            if target_layer in col:
                if is_block_exposed(selector_gx, selector_gy, target_layer):
                    del col[target_layer]
                    if not col:
                        layers.pop((selector_gx, selector_gy), None)
                    # update shadows, particles, sound...
                else:
                    # optional feedback: "too deep / enclosed"
                    pass
                    # update_has_block_above()
                destroy_accumulator = 0.0
        place_accumulator += dt
        if place_accumulator >= PLACE_SPEED and selector_gx is not None:
            target_layer = selector_layer

            player_gx = int(player_world_x // base_cell_size)
            player_gy = int(player_world_y // base_cell_size)

            placing_in_player = (
                    selector_gx == player_gx and
                    selector_gy == player_gy and
                    target_layer in range(player_layer, player_layer + PLAYER_HEIGHT_LAYERS)
            )

            if placing_in_player and not (jumping and target_layer == player_layer + 1):
                pass  # blocked - inside player
            elif is_position_selectable(selector_gx, selector_gy, target_layer):
                # ← only place if selectable
                if can_place_block(selector_gx, selector_gy, target_layer):
                    col = layers.setdefault((selector_gx, selector_gy), {})
                    if target_layer not in col:
                        col[target_layer] = toolbar_slot
                        # update_has_block_above() or rebuild_exposed_blocks()
            place_accumulator = 0.0
    if keys[pygame.K_QUOTE]:
        destroy_accumulator += dt
        if destroy_accumulator >= DESTROY_SPEED and selector_gx is not None and selector_gy is not None:
            col = layers.get((selector_gx, selector_gy), {})
            target_layer = selector_layer  # adjust if needed

            if col and target_layer in col:
                if is_position_selectable(selector_gx, selector_gy, target_layer):
                    del col[target_layer]
                    if not col:
                        layers.pop((selector_gx, selector_gy), None)
                    rebuild_exposed_blocks()  # important after change
                    # optional: drop item, play sound...
                # else: silently ignore, or add feedback later
            destroy_accumulator = 0.0
    else:
        destroy_accumulator = 0.0
    # =========================
    # Selector vertical limits (jump-aware)
    # =========================
    if jumping or not can_jump:
        max_selector_layer = player_layer + 1

    else:
        max_selector_layer = player_layer
    # After player moves and player_layer is updated
    update_selector_for_player_movement()
    # In your main loop, after movement and physics but before rendering:

    # Update entity manager with all required parameters
    # In your main loop, after movement and physics, find this section:

    # ... your existing code ...
    # After player movement and before rendering

    # Update entity manager with all required parameters
    # In your main loop, after movement and physics:
    # You should already have this somewhere in your main loop:
    current_visual_layer = float(player_layer - 1)  # or your lerp calculation


    # Then your rendering code continues...
    # blocks_to_draw = []
    # etc...]

    # Then proceed with rendering
    # ...
    # Detect when sorting is actually needed
    if camera_angle != last_angle or player_layer != last_layer:
        blocks_need_resort = True
        last_angle = camera_angle
        last_layer = player_layer
    depth_buffer = [[float("inf")] * WIDTH for _ in range(HEIGHT)]
    # ───────────────────────────────────────
    # Infinite world loading
    # ───────────────────────────────────────

    player_gx = int(player_world_x // base_cell_size)
    player_gy = int(player_world_y // base_cell_size)

    # Only re-check loading every ~8–16 blocks of movement (saves CPU)
    distance_moved = math.hypot(player_gx - last_load_gx, player_gy - last_load_gy)
    if distance_moved > 12:  # or every 0.4 seconds, etc.

        print(f"Loading new area around ({player_gx}, {player_gy})")

        # Generate missing columns in a square around player
        for gx in range(player_gx - LOAD_DISTANCE, player_gx + LOAD_DISTANCE + 1):
            for gy in range(player_gy - LOAD_DISTANCE, player_gy + LOAD_DISTANCE + 1):
                key = (gx, gy)
                if key not in layers or not layers[key]:  # missing or empty
                    column, height = generator.generate_column(gx, gy)
                    layers[key] = column

                    # Add trees & caves (only once!)
                    generator.fill_trees_and_caves(layers, gx, gy)

        last_load_gx = player_gx
        last_load_gy = player_gy
    # Rendering
    # Near top of rendering preparation

    draw_batches.clear()

    screen.fill(BLACK)

    depth_buffer = [[float('inf')] * WIDTH for _ in range(HEIGHT)]
    block_angle_deg = math.degrees(camera_angle)

    blocks_to_draw = []
    # ─── Put this right before collecting blocks to draw ──────────────────────

    # How many layers we're willing to show in each direction at current zoom
    # ────────────────────────────────────────────────────────────────
    # At low zoom (wide view) → show many layers up & down
    # At high zoom (close-up) → show very few layers up & down

    BASE_VISIBLE_LAYERS = 32  # how many layers total at min_zoom
    ZOOM_FOR_FULL_CULL = 12.0  # at this zoom and above → almost no extra layers

    # How many extra layers beyond the player's feet/head we allow
    visible_range_factor = BASE_VISIBLE_LAYERS / max(zoom, 1.0)

    # Symmetric range above and below player center
    max_layers_from_player = int(visible_range_factor * 0.75)  # slightly less than total to keep performance

    # Final visible layer window
    min_render_layer = player_layer - max_layers_from_player
    max_render_layer = player_layer + PLAYER_HEIGHT_LAYERS - 1 + max_layers_from_player

    # Hard clamps (never show below bedrock or way above world top)
    min_render_layer = max(1, min_render_layer)
    max_render_layer = min(MAX_LAYER, max_render_layer)

    #print(f"Zoom: {zoom:.2f} | Rendering layers {min_render_layer} → {max_render_layer}")  # ← debug, remove later
    # Compute visible range around player


    # =========================
    # Dynamic Zoom-Based Vertical Culling
    # =========================
    # Calculate how many layers above the player's feet we are willing to render
    # At min_zoom (0.5) → allow up to 64 layers above player
    # At zoom >= 10   → allow 0 layers above player head (hide ceiling/overhead blocks)
    # Smooth interpolation in between

    MAX_LAYERS_ABOVE_AT_MIN_ZOOM = 8
    CULL_OVERHEAD_ZOOM_THRESHOLD = 10
    # Normalize zoom progress between min_zoom and threshold
    if zoom <= min_zoom:
        max_layers_above_player = MAX_LAYERS_ABOVE_AT_MIN_ZOOM
    elif 3 > zoom >= 2:
        max_layers_above_player = 8  # Hide everything at/above head when very zoomed in
    elif 4 > zoom >= 3:
        max_layers_above_player = 6
        # Hide everything at/above head when very zoomed in
    elif 7 > zoom >= 4:
        max_layers_above_player = 4  # Hide everything at/above head when very zoomed in
    elif 9 > zoom >= 7:
        max_layers_above_player = 2 # Hide everything at/above head when very zoomed in
    # Hide everything at/above head when very zoomed in
    elif 11 > zoom >= 9:
        max_layers_above_player = 0
    # Hide everything at/above head when very zoomed in
    # Hide everything at/above head when very zoomed in
    elif zoom >= 11:
        max_layers_above_player = 0  # Hide everything at/above head when very zoomed in

    else:
        # Linear interpolation from 64 down to 0 as zoom goes from min_zoom to 10
        t = (zoom - min_zoom) / (CULL_OVERHEAD_ZOOM_THRESHOLD - min_zoom)


        max_layers_above_player = MAX_LAYERS_ABOVE_AT_MIN_ZOOM * (1.0 - t)

    # Convert to absolute max renderable layer
    max_render_layer = player_layer + PLAYER_HEIGHT_LAYERS - 1 + int(max_layers_above_player)
    player_layer_offset = (player_layer) + (player_visual_y_offset / LAYER_PIXEL_HEIGHT)

    # Player depth key (same formula as blocks: higher layer = higher key = drawn later/front)
    player_distance = 0.0  # player to self
    player_depth_key = player_layer_offset * 1000 - player_distance

    # Player screen center (already matches world_to_screen at its layer_offset)
    # Player screen center (you probably already have this)
    player_sx = player_center_x
    player_sy = player_center_y - player_visual_y_offset * zoom

    # ────────────────────────────────────────────────────────────────
    # NEW: Calculate player screen rectangle for overlap testing
    # ────────────────────────────────────────────────────────────────
    # Reuse the same depth scaling logic that the player uses when drawn
    player_layer_offset = player_layer + (player_visual_y_offset / LAYER_PIXEL_HEIGHT)
    player_layer_diff = abs(player_layer_offset - player_layer)
    player_depth_scale = max(MIN_DEPTH_SCALE, 1.0 - player_layer_diff * DEPTH_SCALE_STEP)

    player_screen_radius = player_radius * zoom * player_depth_scale * 1.2
    # Player diameter on screen (same formula as player drawing)
    player_screen_diam = player_radius * 2 * zoom * player_depth_scale

    # Create rectangle centered on player screen position
    player_rect = pygame.Rect(
        player_sx - player_screen_diam / 2,
        player_sy - player_screen_diam / 2,
        player_screen_diam,
        player_screen_diam
    )

    # Final player square side length (diameter = 2 * player_radius * zoom * depth_scale)
    player_scaled_vis_size = (player_radius * 2 * zoom) * player_depth_scale

    # In your main loop, after zoom is updated, calculate the current box radius:

    # Calculate current render box radius based on zoom
    # Inside your main loop, after zoom is updated:

    # Calculate render box radius based on current zoom
    # Inside your main loop, after zoom is updated:

    # =========================
    # SMOOTH RENDER BOX BASED ON ZOOM
    # =========================

    # Define zoom range and corresponding box radii
    MIN_ZOOM = 1.0
    MAX_ZOOM = 10.0
    MAX_RADIUS = 18  # At min zoom (zoomed out)
    MIN_RADIUS = 3  # At max zoom (zoomed in)

    # Calculate box radius based on current zoom using logarithmic interpolation
    if zoom <= MIN_ZOOM:
        BOX_RADIUS = MAX_RADIUS
    elif zoom >= MAX_ZOOM:
        BOX_RADIUS = MIN_RADIUS
    else:
        # Logarithmic interpolation
        # Map zoom to log scale
        log_min = math.log(MIN_ZOOM)
        log_max = math.log(MAX_ZOOM)
        log_current = math.log(zoom)

        # Normalize between 0 and 1 on log scale
        t = (log_current - log_min) / (log_max - log_min)

        # Inverse lerp on linear scale
        BOX_RADIUS = int(MAX_RADIUS - t * (MAX_RADIUS - MIN_RADIUS))

    # Ensure minimum radius
    BOX_RADIUS = max(MIN_RADIUS, BOX_RADIUS)

    # Now use BOX_RADIUS directly
    # Calculate player's grid position
    player_gx = int(player_world_x // base_cell_size)
    player_gy = int(player_world_y // base_cell_size)
    player_foot_layer = player_layer

    # Define the dynamic box boundaries (ONLY culling used)
    min_gx = player_gx - BOX_RADIUS
    max_gx = player_gx + BOX_RADIUS
    min_gy = player_gy - BOX_RADIUS
    max_gy = player_gy + BOX_RADIUS
    min_layer = player_foot_layer - BOX_RADIUS
    max_layer = player_foot_layer + BOX_RADIUS

    # Clamp to world boundaries
    min_layer = max(1, min_layer)
    max_layer = min(MAX_LAYER, max_layer)

    # Set render bounds to exactly match the box (no extra culling)
    gx_min = min_gx
    gx_max = max_gx
    gy_min = min_gy
    gy_max = max_gy
    # Clamp to world boundaries

    # Update culling radius to match the box

    # Now collect blocks with zoom-aware culling
    for gx in range(gx_min, gx_max + 1):
        if gx < min_gx or gx > max_gx:
            continue
        for gy in range(gy_min, gy_max + 1):
            if gy < min_gy or gy > max_gy:
                continue

            col = layers.get((gx, gy), {})


            wx = gx * base_cell_size + base_cell_size / 2.0
            wy = gy * base_cell_size + base_cell_size / 2.0
            distance_to_player = math.hypot(wx - player_world_x, wy - player_world_y)
            player_head_layer = player_layer + PLAYER_HEIGHT_LAYERS - 1
            headroom = get_headroom_layers()

            # The highest layer we are allowed to draw
            max_drawable_layer = player_head_layer + headroom

            for layer, block_id in col.items():
                if layer < min_layer or layer > max_layer:
                    continue
                #if layer > max_drawable_layer:
                #    continue

                #if layer > max_allowed_layer:
                #    continue
                if not (min_render_layer - 2 <= layer <= max_render_layer):
                    continue
                player_gx = int(player_world_x // base_cell_size)
                player_gy = int(player_world_y // base_cell_size)
                player_foot_layer = player_layer

                is_near_player = (
                        abs(gx - player_gx) <= 2 and
                        abs(gy - player_gy) <= 2 and
                        abs(layer - player_foot_layer) <= 2
                )

                if not is_block_exposed(gx, gy, layer) and not is_near_player:
                    continue

                # Calculate center once per block (very safe)
                wx = gx * base_cell_size + base_cell_size / 2.0
                wy = gy * base_cell_size + base_cell_size / 2.0
                distance_to_player = math.hypot(wx - player_world_x, wy - player_world_y)

                for stack_idx in range(4):
                    layer_offset = (layer - 1) + stack_idx * 0.25
                    sx, sy = world_to_screen(wx, wy, layer_offset)
                    # ...
                    layer_diff = abs(layer_offset - player_layer)
                    depth_scale = max(MIN_DEPTH_SCALE, 1.0 - layer_diff * DEPTH_SCALE_STEP)
                    scaled_visual_size = visual_size * depth_scale

                    half = scaled_visual_size / 2
                    if (sx + half < 0 or sx - half > WIDTH or
                            sy + half < 0 or sy - half > HEIGHT):
                        continue

                    rect = pygame.Rect(sx - half, sy - half, scaled_visual_size, scaled_visual_size)
                    depth_key = (layer + stack_idx * 0.25) * 1000 - distance_to_player
                    # Inside the block loop, right after creating 'rect':
                    block_center_x = sx
                    block_center_y = sy
                    block_screen_radius = scaled_visual_size / 2

                    dist = math.hypot(block_center_x - player_sx, block_center_y - player_sy)

                    #if dist < (player_screen_radius + block_screen_radius) and layer > player_layer:
                    #    continue  # circles overlap → skip this block
                    # Get base surface
                    # Get base surface
                    # ─── Start with clean copy ─────────────────────────────────────
                    # ─── Start with clean copy ─────────────────────────────────────
                    base_surf = block_surfaces.get(block_id, fallback_surf).copy()

                    # ─── A. Below feet: progressive darkening ──────────────────────
                    if layer < player_layer:


                        darkness = min(0.8, (player_layer - layer) / 4.0) ** 2.8
                        base_surf = darken_surface(base_surf, darkness)

                    # ─── B. Semi-transparency for blocks ABOVE head (no elif!) ──────
                    player_head_layer = player_layer + PLAYER_HEIGHT_LAYERS - 1
                    fade_mult = get_upper_fade_factor(layer, player_head_layer)


                    # ─── C. Floating / covered shadow ──────────────────────────────
                    float_shadow = get_floating_shadow_factor(gx, gy, layer)
                    if float_shadow > 0:
                        base_surf = darken_surface(base_surf, float_shadow)

                    # Optional: still apply covered shadow texture if you want
                    # has_above = any(l > layer for l in col.keys() if l != layer)
                    # if has_above:
                    #     base_surf = shadowed_block_surfaces.get(block_id, base_surf)


                    # Optional: still apply your 'covered' shadow texture if wanted
                    # has_above = any(l > layer for l in col.keys() if l != layer)
                    # if has_above:
                    #     base_surf = shadowed_block_surfaces.get(block_id, base_surf)

                    blocks_to_draw.append((depth_key, base_surf, rect, scaled_visual_size, block_angle_deg))
    # After updating other game logic, update entities

    # In your rendering section, after drawing blocks but before UI:
    # Draw all entities

   # Player – body + head as two separate stacked parts
    # ────────────────────────────────────────────────────────────────
    # SINGLE CIRCLE PLAYER – with proper depth & occlusion
    # ────────────────────────────────────────────────────────────────

    # Sort ALL blocks + player: ascending depth_key = back-to-front
    # After sorting — front-to-back now (highest depth_key first)
    drawn_regions = []  # list of Rects that are already covered

    final_draw_list = []


    # ────────────────────────────────────────────────────────────────
    # PLAYER – single circle, placed in the SAME sorted draw list as blocks
    #         → automatically occluded by closer/higher-layer blocks
    # ────────────────────────────────────────────────────────────────
    player_layer_offset = player_layer + (player_visual_y_offset / LAYER_PIXEL_HEIGHT)

    # Use SAME multiplier and consistent bias
    player_depth_key = player_layer_offset * 1000 + 600 # +1200 = in front of same-layer blocks

    player_sx = player_center_x
    player_sy = player_center_y - player_visual_y_offset * zoom

    layer_diff = abs(player_layer_offset - current_visual_layer)
    depth_scale = max(MIN_DEPTH_SCALE, 1.0 - layer_diff * DEPTH_SCALE_STEP)

    vis_radius = player_radius * zoom * depth_scale
    vis_diam = vis_radius * 2

    player_surf = pygame.Surface((int(vis_diam + 4), int(vis_diam + 4)), pygame.SRCALPHA)
    cx = int(vis_diam / 2) + 2
    cy = int(vis_diam / 2) + 2

    pygame.draw.circle(player_surf, (180, 60, 60), (cx, cy), int(vis_radius))
    pygame.draw.circle(player_surf, (220, 100, 100), (cx, cy), int(vis_radius * 0.68))
    pygame.draw.circle(player_surf, (0, 0, 0), (cx, cy), int(vis_radius), 2)

    player_rect = pygame.Rect(
        player_sx - vis_radius - 2,
        player_sy - vis_radius - 2,
        vis_diam + 4,
        vis_diam + 4
    )

    blocks_to_draw.append((player_depth_key, player_surf, player_rect, vis_diam + 4 , 0.0))
    blocks_to_draw.sort(key=lambda x: x[0])
    entity_manager.update(
        dt,  # Delta time
        layers,  # Block dictionary for collision
        world_to_screen,  # Function to convert world to screen coords
        camera_angle,  # Current camera angle
        player_world_x,  # Player world X position
        player_world_y,  # Player world Y position
        player_layer,  # Current player layer
        current_visual_layer  # Current visual layer for rendering
    )
    # Draw ALL in sorted order
    for depth_key, base_surf, rect, scaled_vis_size, angle_deg in blocks_to_draw:

        scaled = pygame.transform.scale(base_surf, (int(scaled_vis_size), int(scaled_vis_size)))
        rotated = pygame.transform.rotate(scaled, angle_deg)
        rot_rect = rotated.get_rect(center=rect.center)

        screen.blit(rotated, rot_rect.topleft)

        # Remember this region as covered
        drawn_regions.append(rot_rect.inflate(2, 2))  # slight padding to handle rotation edges

        #final_draw_list.append(item)  # optional — if you need the list later

    # Selector - now drawn at the actual placement layer
    #    # Selector - drawn at the actual placement layer
    # Selector - drawn slightly above the block below for perfect visual feedback
    # Selector - drawn exactly where the new block will be placed
    # === GHOST BLOCK PREVIEW — Shows actual final placement position ===
    if selector_gx is not None:
        wx = selector_gx * base_cell_size + base_cell_size / 2
        wy = selector_gy * base_cell_size + base_cell_size / 2

        draw_layer_offset = selector_layer - 1 + selector_jump_offset
        sx, sy = world_to_screen(wx, wy, draw_layer_offset)

        layer_diff = abs(selector_layer - player_layer)
        depth_scale = max(MIN_DEPTH_SCALE, 1.0 - layer_diff * DEPTH_SCALE_STEP)
        sel_size = base_cell_size * zoom * 1.3 * depth_scale

        sel_rect = pygame.Rect(sx - sel_size / 2, sy - sel_size / 2, sel_size, sel_size)

        ghost_block = block_surfaces.get(toolbar_slot)
        if ghost_block:
            # ────────────────────────────────────────────────
            #  ←←←  REPLACE THIS WHOLE GHOST BLOCK SECTION  ←←←
            # ────────────────────────────────────────────────

            target_layer = selector_layer  # ← most common choice
            if not is_position_selectable(selector_gx, selector_gy, target_layer):
                # Show faint red ghost + red outline
                ghost_scaled = pygame.transform.scale(ghost_block, (int(sel_size), int(sel_size)))
                ghost = ghost_scaled.copy()
                ghost.set_alpha(60)

                overlay = pygame.Surface(ghost.get_size(), pygame.SRCALPHA)
                overlay.fill((220, 40, 40, 140))  # red invalid tint
                ghost.blit(overlay, (0, 0))

                rotated = pygame.transform.rotate(ghost, block_angle_deg)
                rot_rect = rotated.get_rect(center=sel_rect.center)
                screen.blit(rotated, rot_rect.topleft)

            else:
                # Valid position → draw normal ghost
                ghost_scaled = pygame.transform.scale(ghost_block, (int(sel_size), int(sel_size)))
                ghost = ghost_scaled.copy()

                is_valid = True
                if selector_layer in layers.get((selector_gx, selector_gy), {}):
                    is_valid = False
                if check_player_collision(player_world_x, player_world_y, selector_layer):
                    is_valid = False

                if is_valid:
                    ghost.set_alpha(180)
                else:
                    overlay = pygame.Surface(ghost.get_size(), pygame.SRCALPHA)
                    overlay.fill((255, 60, 60, 130))
                    ghost.blit(overlay, (0, 0))
                    ghost.set_alpha(220)

                rotated = pygame.transform.rotate(ghost, block_angle_deg)
                rot_rect = rotated.get_rect(center=sel_rect.center)
                screen.blit(rotated, rot_rect.topleft)

                if is_valid:
                    outline = pygame.Surface((int(sel_size + 10), int(sel_size + 10)), pygame.SRCALPHA)
                    pygame.draw.rect(outline, (255, 255, 255, 100), outline.get_rect(), 5)
                    outline_rot = pygame.transform.rotate(outline, block_angle_deg)
                    outline_rect = outline_rot.get_rect(center=sel_rect.center)
                    screen.blit(outline_rot, outline_rect.topleft)
    # Jump shadow
    if player_visual_y_offset > 4:
        sx, sy = world_to_screen(player_world_x, player_world_y, player_layer - 1)
        peak_height = (JUMP_VELOCITY ** 2) / (2 * GRAVITY)
        height_ratio = clamp(player_visual_y_offset / peak_height, 0.0, 1.0)
        shadow_radius = int(player_radius * 1.8 * zoom * (1.0 - height_ratio * 0.7))
        alpha = max(30, int(180 * (1.0 - height_ratio * 0.8)))
        if shadow_radius > 3:
            shadow = pygame.Surface((shadow_radius * 2, shadow_radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(shadow, (0, 0, 0, alpha), (shadow_radius, shadow_radius), shadow_radius)
            shadow_rect = shadow.get_rect(center=(sx, sy + 6 * zoom))
            screen.blit(shadow, shadow_rect.topleft)

    # =========================
    # Draw Entities
    # =========================
    entity_manager.draw(screen, world_to_screen, camera_angle)

    # UI
    angle_deg = int(math.degrees(camera_angle) % 360)
    texts = [
        f"Player L: {player_layer} | Place L: {selector_layer} | Block: {toolbar_slot} | Zoom: {zoom:.2f}x | Angle: {angle_deg}°",
        f"Hovered: ({hovered_gx},{hovered_gy}) L{hovered_layer}" if hovered_layer else "No hover",
    ]    # UI
    angle_deg = int(math.degrees(camera_angle) % 360)
    texts = [
        f"Player L: {player_layer} | Place L: {selector_layer} | Block: {toolbar_slot} | Zoom: {zoom:.2f}x | Angle: {angle_deg}°",
        f"Hovered: ({hovered_gx},{hovered_gy}) L{hovered_layer}" if hovered_layer else "No hover",
    ]
    for i, text in enumerate(texts):
        shadow = font.render(text, True, BLACK)
        txt = font.render(text, True, WHITE)
        screen.blit(shadow, (12, 10 + i * 30 + 2))
        screen.blit(txt, (10, 10 + i * 30))
    draw_inventory()
    draw_hotbar()

    # UI text (you already have this)
    # ...
    pygame.display.flip()

pygame.quit()
sys.exit()