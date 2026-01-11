import pygame
import sys
import math
import random

pygame.init()
import pygame
import sys
import math
import random
from collections import defaultdict

draw_batches = defaultdict(list)

pygame.init()
max_render_layer = 10
# =========================
# Screen
# =========================
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("2.5D Sandbox - Realistic Textures & Trees")

DEPTH_SCALE_STEP = 0.04
MIN_DEPTH_SCALE = 0.55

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
base_cell_size = 15  # previously 30, now smaller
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
min_zoom = 6
CHUNK_SIZE_X = 8
CHUNK_SIZE_Y = 8
CHUNK_SIZE_Z = 8  # layers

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
manual_mode_timeout = 0.0          # seconds
MANUAL_MODE_PERSIST_TIME = 2.0     # how long manual mode stays active after last O/L press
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

toolbar_slot = 2  # start with grass
place_accumulator = destroy_accumulator = 0.0
font = pygame.font.SysFont("consolas", 24, bold=True)
JUMP_VELOCITY = 100
GRAVITY = 490
jumping = False
jump_start_layer = player_layer
apex_reached = False
render_cache = {}


# key = (block_id, angle_bucket, size_bucket, shadow_type)
def get_cached_surface(block_id, base_surf, angle, size):
    angle_bucket = int(angle // 5) * 5  # 5° steps
    size_bucket = int(size // 4) * 4  # 4px steps

    key = (block_id, angle_bucket, size_bucket)
    if key not in render_cache:
        scaled = pygame.transform.scale(
            base_surf, (size_bucket, size_bucket)
        )
        rotated = pygame.transform.rotate(scaled, angle_bucket)
        render_cache[key] = rotated

    return render_cache[key]


MIN_SELECTOR_RELATIVE = -2  # can place 2 layers below feet


# or -1 if you want stricter control
# or  0 if you want to prevent placing below feet at all
# =========================
# Helpers
# =========================\
def clamp_selector_layer(layer):
    """Ensure selector never goes too low relative to player feet"""
    min_allowed = player_layer + MIN_SELECTOR_RELATIVE
    max_allowed = MAX_LAYER
    return max(min_allowed, min(layer, max_allowed))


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
    """Return True if there is at least one adjacent block on the same layer or below."""
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ncol = layers.get((gx + dx, gy + dy))
        if ncol:
            for l in ncol:
                if l <= layer:  # same layer or lower
                    return True
    return False


# ... (all variables same)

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
    col = layers.get((gx, gy), {})
    for l in range(1, MAX_LAYER):
        has_block_above[(gx, gy, l)] = (l + 1) in col


def update_has_block_above():
    global has_block_above
    has_block_above = {}
    for (gx, gy), col in layers.items():
        occupied = set(col.keys())
        max_l = max(occupied) if occupied else 0
        for l in range(1, max_l + 2):  # Check up to one layer above the highest block
            has_block_above[(gx, gy, l)] = (l + 1) in occupied


# Call once after world generation
def get_snap_grid_size(distance):
    """Return snap grid size based on distance from player (in world units)."""
    if distance < 120:  # Very close: 1x1 precision
        return 1
    elif distance < 240:  # Medium: 2x2 chunks
        return 2
    elif distance < 400:  # Far: 4x4 chunks
        return 4
    else:  # Very far: 8x8 for fast building
        return 8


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
def get_candidates_under_mouse(mx, my, max_distance=18):
    """
    Return list of possible (gx, gy, layer) under mouse sorted by
    visual draw priority (closest → farthest in painter's order)
    """
    candidates = []

    # Very rough initial filter (speed)
    world_x, world_y = screen_to_world(mx, my)
    cell_x = int(world_x // base_cell_size)
    cell_y = int(world_y // base_cell_size)

    search_radius = max_distance  # tune this!

    for dx in range(-search_radius, search_radius + 1):
        for dy in range(-search_radius, search_radius + 1):
            gx = cell_x + dx
            gy = cell_y + dy

            col = layers.get((gx, gy), {})
            if not col:
                continue

            wx = gx * base_cell_size + base_cell_size / 2
            wy = gy * base_cell_size + base_cell_size / 2

            for layer in col:
                # Very rough frustum cull
                if layer > player_layer + 24:
                    continue

                sx, sy = world_to_screen(wx, wy, layer - current_visual_layer)

                # Distance in screen space from mouse
                screen_dist = math.hypot(sx - mx, sy - my)

                # Very important: smaller screen Y = closer to camera!
                visual_priority = (sy, screen_dist, -layer)  # y first, then distance, then layer tie-breaker

                candidates.append((visual_priority, gx, gy, layer, screen_dist))

    # Sort by visual draw order (what gets drawn last is on top)
    candidates.sort(key=lambda x: x[0])  # lexicographical on (sy, dist, -layer)

    # Return only the data part, best first
    return [(gx, gy, layer) for _, gx, gy, layer, _ in candidates]


# Then in main loop / event handling, instead of:
# hovered_gx = selector_gx
# hovered_gy = selector_gy
# hovered_layer = selector_layer - 1

# Do:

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

def update_selector():
    global selector_gx, selector_gy, selector_layer

    # Always update grid position from mouse

    mx, my = pygame.mouse.get_pos()

    # Get topmost visible block under mouse
    visible_hits = get_candidates_under_mouse(mx, my, max_distance=16)

    if visible_hits:
        # Most visible (drawn last = topmost)
        hovered_gx, hovered_gy, hovered_layer = visible_hits[0]

        # For selector preview placement we still want smart snapping
        # but destruction should follow hovered (visual top)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:  # left - destroy
            if hovered_layer is not None:
                col = layers.get((hovered_gx, hovered_gy), {})
                if col and hovered_layer in col:
                    del col[hovered_layer]
                    if not col:
                        del layers[(hovered_gx, hovered_gy)]
                    update_has_block_above()

    else:
        hovered_gx = hovered_gy = hovered_layer = None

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
pygame.draw.rect(water_surf, WATER_INDIGO, water_surf.get_rect())
for x in range(visual_size_base):
    for y in range(visual_size_base):
        wave = math.sin((x + y) * 0.3) * 20 + math.cos(x * 0.2) * 15
        r = clamp(WATER_INDIGO[0] + int(wave), 0, 255)
        g = clamp(WATER_INDIGO[1] + int(wave + 20), 0, 255)
        b = clamp(WATER_INDIGO[2] + int(wave + 40), 0, 255)
        water_surf.set_at((x, y), (r, g, b, 200))
add_noise(water_surf, WATER_INDIGO, 15)
pygame.draw.rect(water_surf, (20, 40, 100), water_surf.get_rect(), 2)

# Fallback
fallback_surf = pygame.Surface((visual_size_base, visual_size_base), pygame.SRCALPHA)
pygame.draw.rect(fallback_surf, (150, 150, 150), fallback_surf.get_rect())
pygame.draw.rect(fallback_surf, (100, 100, 100), fallback_surf.get_rect(), 2)

# Block ID map
block_surfaces = {
    2: grass_block_surf,
    4: wood_surf,
    5: brick_surf,
    6: leaves_surf,
    7: sand_surf,
    8: cyan_surf,
    9: water_surf,
}

# =========================
# World to Screen / Helpers
# =========================

# Block ID map
block_surfaces = {
    2: grass_block_surf,
    4: wood_surf,
    5: brick_surf,
    6: leaves_surf,
    7: sand_surf,
    8: cyan_surf,
    9: water_surf,
}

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


def calculate_clear_headroom():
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


def check_player_collision(nx, ny, foot_layer):
    for l in range(foot_layer, foot_layer + PLAYER_HEIGHT_LAYERS):
        if check_collision(nx, ny, l):
            return True
    return False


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
for gx in range(-20, 21):
    for gy in range(-15, 16):
        col = {}
        for layer in range(1, 11):  # layers 1 → 10
            col[layer] = 2  # grass block
        layers[(gx, gy)] = col

# Tree at (5, 3)
tree_gx, tree_gy = 5, 3
for h in range(2, 6):
    layers.setdefault((tree_gx, tree_gy), {})[h] = 4
for dx in range(-2, 3):
    for dy in range(-2, 3):
        if abs(dx) + abs(dy) <= 3:
            for h in range(5, 8):
                layers.setdefault((tree_gx + dx, tree_gy + dy), {})[h] = 6
for h in range(7, 9):
    layers.setdefault((tree_gx, tree_gy), {})[h] = 6
update_has_block_above()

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

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        if event.type == pygame.MOUSEWHEEL:
            zoom *= zoom_step if event.y > 0 else 1 / zoom_step
            zoom = clamp(zoom, min_zoom, max_zoom)

            # Add this:
            if pygame.key.get_mods() & pygame.KMOD_SHIFT:
                selector_layer = clamp(selector_layer + event.y, 1, MAX_LAYER)
            # Or without shift:
            # selector_layer = clamp(selector_layer + event.y, 1, MAX_LAYER)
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
        if event.type == pygame.KEYDOWN:
            # Selector move up/down


            if event.key == pygame.K_SPACE and can_jump:
                vertical_velocity = JUMP_VELOCITY
                jumping = True


                apex_reached = False
                jump_start_layer = player_layer
                can_jump = False
                coyote_timer = 0.0

    if keys[pygame.K_i]: camera_angle -= ROT_SPEED * dt
    if keys[pygame.K_p]: camera_angle += ROT_SPEED * dt
    # Reset key press flags when keys are released
    keys = pygame.key.get_pressed()
    # -------------------------
    # Selector move with hold (every frame)
    # -------------------------
    # =========================
    # Unified Selector Layer Control with O / L (manual)
    # - Down limited to player_layer - 4
    # - Hold to move repeatedly
    # =========================
    min_allowed_layer = max(1, player_layer - 4)

    # =========================
    # Selector layer control with O (up) and L (down) – HOLD SUPPORT
    # Minimum: player_layer - 4
    # =========================
    min_allowed = max(1, player_layer - 4)
    # ──────────────────────────────────────────────────────────────
    # O / L → Manual layer control (highest priority, no snapping override)
    # ──────────────────────────────────────────────────────────────

    o_just_pressed = keys[pygame.K_o] and not o_pressed
    l_just_pressed = keys[pygame.K_l] and not l_pressed

    if o_just_pressed or l_just_pressed:
        manual_selector_move = True
        manual_mode_timeout = MANUAL_MODE_PERSIST_TIME  # reset 2-second timer

    # Instant single step (most important!)
    if o_just_pressed:
        selector_layer += 1

    if l_just_pressed:
        selector_layer -= 1

    # Holding → smooth repeat after delay
    if keys[pygame.K_o] or keys[pygame.K_l]:
        selector_move_timer += dt

        if selector_move_timer >= 0.35:  # 0.35s
            if keys[pygame.K_o] and not keys[pygame.K_l]:
                selector_layer += 1
                selector_move_timer -= -0.8  # 0.08s → ~12/sec
            elif keys[pygame.K_l] and not keys[pygame.K_o]:
                selector_layer -= 1
                selector_move_timer -= 0.8
    else:
        selector_move_timer = 0.0

    # Reasonable clamp (never too far from player)
    selector_layer = max(player_layer - 4, min(selector_layer, player_layer + 20))

    # Update last state
    o_pressed = keys[pygame.K_o]
    l_pressed = keys[pygame.K_l]

    # Optional: return to auto-snapping after ~2 seconds inactivity
    if not keys[pygame.K_o] and not keys[pygame.K_l]:
        if manual_mode_timeout > 0:
            manual_mode_timeout -= dt
            if manual_mode_timeout <= 0:
                manual_selector_move = False

    # Also handle single press (KEYDOWN) for instant response

    mx, my = pygame.mouse.get_pos()
    update_selector_mouse_column_only()
    update_selector()
    # Sync hovered block to selector for destruction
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
        max_selector_layer = player_layer + 3
        if selector_layer > max_selector_layer:
            selector_layer = player_layer

    # Landing
    candidate_layers = []
    r = player_radius
    for gx in range(int((player_world_x - r) // base_cell_size), int((player_world_x + r) // base_cell_size) + 1):
        for gy in range(int((player_world_y - r) // base_cell_size), int((player_world_y + r) // base_cell_size) + 1):
            col = layers.get((gx, gy))
            if col:
                candidate_layers.extend([l for l in col.keys() if l < player_layer])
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
    headroom = calculate_clear_headroom()

    if headroom <= 1:
        target_zoom = 10.113
    elif headroom >= 20:
        target_zoom = 1.7
    else:
        t = (20 - headroom) / 19.0
        target_zoom = 1.7 + (10.113 - 1.7) * (t ** 1.8)

    ZOOM_LERP_SPEED = 6.0
    zoom += (target_zoom - zoom) * min(ZOOM_LERP_SPEED * dt, 1.0)
    zoom = clamp(zoom, min_zoom, max_zoom)

    if keys[pygame.K_LEFTBRACKET] and 2 <= toolbar_slot <= 9:
        place_accumulator += dt
        if place_accumulator >= PLACE_SPEED and selector_gx is not None:
            target_layer = selector_layer

            # Prevent placing inside player
            # Prevent placing inside player (jump-aware)
            player_gx = int(player_world_x // base_cell_size)
            player_gy = int(player_world_y // base_cell_size)

            placing_in_player = (
                    selector_gx == player_gx and
                    selector_gy == player_gy and
                    target_layer in range(player_layer, player_layer + PLAYER_HEIGHT_LAYERS)
            )

            # Allow one layer above while jumping
            if placing_in_player and not (jumping and target_layer == player_layer + 1):
                pass  # blocked
            else:
                if can_place_block(selector_gx, selector_gy, target_layer):
                    col = layers.setdefault((selector_gx, selector_gy), {})
                    if target_layer not in col:
                        col[target_layer] = toolbar_slot
                        update_has_block_above()

            player_gx = int(player_world_x // base_cell_size)
            player_gy = int(player_world_y // base_cell_size)
            if not (selector_gx == player_gx and
                    selector_gy == player_gy and
                    target_layer in range(player_layer, player_layer + PLAYER_HEIGHT_LAYERS)):

                # Floating prevention
                if can_place_block(selector_gx, selector_gy, target_layer):
                    col = layers.setdefault((selector_gx, selector_gy), {})
                    if target_layer not in col:
                        col[target_layer] = toolbar_slot
                        update_has_block_above()  # Refresh shadows

            place_accumulator = 0.0
    if keys[pygame.K_QUOTE]:
        destroy_accumulator += dt
        if destroy_accumulator >= DESTROY_SPEED and selector_gx is not None and selector_gy is not None:
            col = layers.get((selector_gx, selector_gy))
            if col:
                target_layer = selector_layer
                if target_layer in col:
                    del col[target_layer]
                    if not col:
                        del layers[(selector_gx, selector_gy)]
                    update_has_block_above()  # Refresh shadows
                    # Move selector down after destroying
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
    # Detect when sorting is actually needed
    if camera_angle != last_angle or player_layer != last_layer:
        blocks_need_resort = True
        last_angle = camera_angle
        last_layer = player_layer
    depth_buffer = [[float("inf")] * WIDTH for _ in range(HEIGHT)]

    # Rendering

    draw_batches.clear()

    screen.fill(BLACK)
    block_angle_deg = math.degrees(camera_angle)
    blocks_to_draw = []

    # Compute visible range around player
    cull_radius = (max(WIDTH, HEIGHT) / zoom) * 0.7
    gx_min = int((player_world_x - cull_radius) // base_cell_size)
    gx_max = int((player_world_x + cull_radius) // base_cell_size)
    gy_min = int((player_world_y - cull_radius) // base_cell_size)
    gy_max = int((player_world_y + cull_radius) // base_cell_size)

    # =========================
    # Dynamic Zoom-Based Vertical Culling
    # =========================
    # Calculate how many layers above the player's feet we are willing to render
    # At min_zoom (0.5) → allow up to 64 layers above player
    # At zoom >= 10   → allow 0 layers above player head (hide ceiling/overhead blocks)
    # Smooth interpolation in between

    MAX_LAYERS_ABOVE_AT_MIN_ZOOM = 64
    CULL_OVERHEAD_ZOOM_THRESHOLD = 3
    # Normalize zoom progress between min_zoom and threshold
    if zoom <= min_zoom:
        max_layers_above_player = MAX_LAYERS_ABOVE_AT_MIN_ZOOM
    elif zoom >= CULL_OVERHEAD_ZOOM_THRESHOLD:
        max_layers_above_player = 0  # Hide everything at/above head when very zoomed in
    else:
        # Linear interpolation from 64 down to 0 as zoom goes from min_zoom to 10
        t = (zoom - min_zoom) / (CULL_OVERHEAD_ZOOM_THRESHOLD - min_zoom)
        max_layers_above_player = MAX_LAYERS_ABOVE_AT_MIN_ZOOM * (1.0 - t)

    # Convert to absolute max renderable layer
    max_render_layer = player_layer + PLAYER_HEIGHT_LAYERS - 1 + int(max_layers_above_player)

    # Now collect blocks with zoom-aware culling
    for gx in range(gx_min, gx_max + 1):
        for gy in range(gy_min, gy_max + 1):
            col = layers.get((gx, gy))
            if not col:
                continue
            wx = gx * base_cell_size + base_cell_size / 2
            wy = gy * base_cell_size + base_cell_size / 2
            world_dist = math.hypot(wx - player_world_x, wy - player_world_y)

            for layer, block_id in col.items():
                if layer > max_render_layer:
                    continue

                # Track highest visible layer per column
                key = (gx, gy)
                if key not in visible_top_layer or layer > visible_top_layer[key]:
                    visible_top_layer[key] = layer
                    visible_top_layer.clear()

                # =======================================

                for stack_idx in range(4):
                    layer_offset = (layer - 1) + stack_idx * 0.25
                    sx, sy = world_to_screen(wx, wy, layer_offset)

                    layer_diff = abs(layer_offset - player_layer)
                    depth_scale = max(MIN_DEPTH_SCALE, 1.0 - layer_diff * DEPTH_SCALE_STEP)
                    scaled_visual_size = visual_size * depth_scale

                    half = scaled_visual_size / 2
                    if (sx + half < 0 or sx - half > WIDTH or
                            sy + half < 0 or sy - half > HEIGHT):
                        continue

                    rect = pygame.Rect(sx - half, sy - half, scaled_visual_size, scaled_visual_size)
                    depth_key = (layer + stack_idx * 0.25) * 1000 - world_dist
                    # Determine shadow type
                    shadow_type = None
                    if layer < 1:  # underground
                        shadow_type = 'underground'
                    elif any(l > layer for l in layers.get((gx, gy), {})):  # covered
                        shadow_type = 'covered'
                    elif layer == player_layer - 1:  # one layer below player feet
                        shadow_type = 'below_player'

                    base_surf = get_cached_surface(block_id, get_block_surface(block_id, layer, gx, gy),
                                                   block_angle_deg, scaled_visual_size, shadow_type)

                    base_surf = get_block_surface(block_id, layer, gx, gy)

                    blocks_to_draw.append((depth_key, base_surf, rect, scaled_visual_size))

    if blocks_need_resort:
        blocks_to_draw.sort(key=lambda x: x[0])
        blocks_need_resort = False

    # Draw them
    for _, base_surf, rect, scaled_visual_size in blocks_to_draw:
        scaled = pygame.transform.scale(base_surf, (int(scaled_visual_size), int(scaled_visual_size)))
        rotated = pygame.transform.rotate(scaled, block_angle_deg)
        rot_rect = rotated.get_rect(center=rect.center)
        screen.blit(rotated, rot_rect.topleft)
    # Selector - now drawn at the actual placement layer
    #    # Selector - drawn at the actual placement layer
    # Selector - drawn slightly above the block below for perfect visual feedback
    # Selector - drawn exactly where the new block will be placed
    # === GHOST BLOCK PREVIEW — Shows actual final placement position ===
    if selector_gx is not None:
        wx = selector_gx * base_cell_size + base_cell_size / 2
        wy = selector_gy * base_cell_size + base_cell_size / 2

        draw_layer_offset = selector_layer - 1 + selector_jump_offset
        # Update selector every frame

        sx, sy = world_to_screen(wx, wy, draw_layer_offset)

        layer_diff = abs(selector_layer - player_layer)
        depth_scale = max(MIN_DEPTH_SCALE, 1.0 - layer_diff * DEPTH_SCALE_STEP)
        sel_size = base_cell_size * zoom * 1.3 * depth_scale

        sel_rect = pygame.Rect(sx - sel_size / 2, sy - sel_size / 2, sel_size, sel_size)

        ghost_block = block_surfaces.get(toolbar_slot)
        if ghost_block:
            ghost_scaled = pygame.transform.scale(ghost_block, (int(sel_size), int(sel_size)))
            ghost = ghost_scaled.copy()

            # Final validity check (should always be valid due to logic above, but safe)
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

    # Player
    player_screen_radius = player_radius * zoom
    player_screen_y = player_center_y - player_visual_y_offset * zoom
    pygame.draw.circle(screen, WHITE, (player_center_x, player_screen_y), player_screen_radius)
    pygame.draw.circle(screen, BLACK, (player_center_x, player_screen_y), player_screen_radius, 3)

    # UI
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

    pygame.display.flip()

pygame.quit()
sys.exit()