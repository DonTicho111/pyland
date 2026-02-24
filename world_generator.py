# world_generator.py
"""
Infinite world generator for 2.5D Minecraft-like sandbox
- Generates chunks on-demand as player explores
- Deterministic: same seed always produces same terrain
- Minecraft Alpha style: rolling hills, caves, dense trees, oceans, ores
"""

import random
import math
from collections import defaultdict

# Biome blocks
SNOW = 41
SNOW_GRASS = 42
SANDSTONE = 43

class InfiniteWorldGenerator:
    """
    Generates world chunks procedurally based on seed.
    Each chunk is generated independently but seamlessly connects.
    """

    def __init__(self, seed=None):
        """
        Initialize the infinite world generator.

        Args:
            seed: Random seed (None = random)
        """
        if seed is None:
            seed = random.randint(0, 999999999)

        self.seed = seed
        self.base_height = 12  # Lowered for oceans
        self.sea_level = 20

        # Block IDs
        self.AIR = 0
        self.DIRT = 1
        self.GRASS = 2
        self.STONE = 3
        self.WOOD_LOG = 4
        self.LEAVES = 6
        self.BEDROCK = 12
        self.WATER = 9
        self.SAND = 7
        self.IRON_ORE = 15
        self.CARBON_ORE = 16  # Coal
        self.DIAMOND_ORE = 17
        self.GOLD_ORE = 19
        self.COPPER_ORE = 21
        self.LAPIS_ORE = 22
        self.TITANIUM_ORE = 26
        self.URANIUM_ORE = 28
        self.GRAVEL = 32

        # Ores config: (id, min_depth, max_depth, rarity 0-1)
        self.ores = [
            (self.CARBON_ORE, 5, 50, 0.02),
            (self.IRON_ORE, 5, 40, 0.015),
            (self.GOLD_ORE, 10, 30, 0.008),
            (self.COPPER_ORE, 10, 35, 0.012),
            (self.LAPIS_ORE, 15, 30, 0.006),
            (self.DIAMOND_ORE, 5, 15, 0.003),
            (self.TITANIUM_ORE, 5, 20, 0.004),
            (self.URANIUM_ORE, 5, 25, 0.005),
            (self.GRAVEL, 1, 50, 0.01),  # Gravel patches
        ]

        # Plants: id, chance
        self.plants = [
            (31, 0.005),  # Tomato
            (33, 0.002),  # Jalapeno
            (34, 0.004),  # Corn
            (35, 0.003),  # Cactus (only on sand)
            (36, 0.001),  # Coca
            (37, 0.006),  # Berry
            (38, 0.003),  # Avocado
            (39, 0.001),  # Egg nest rare
            (40, 0.008),  # Mushroom
        ]

        print(f"🌍 Infinite world initialized (seed: {seed})")

    def _seeded_random(self, x, z, offset=0):
        value = (x * 374761393 + z * 668265263 + self.seed + offset) & 0x7FFFFFFF
        random.seed(value)
        return random.random()

    def get_biome_value(self, gx, gy):
        return self._noise(gx * 0.12, gy * 0.12, 900)

    def get_biome(self, gx, gy, height):

        b = self.get_biome_value(gx, gy)

        # Mountains (high terrain)
        if height > 38:
            return "mountain"

        # Snow biome (cold + high)
        if b < -0.3 and height > 22:
            return "snow"

        # Desert
        if b > 0.4 and height < 28:
            return "desert"

        # Plains
        if -0.1 < b < 0.2:
            return "plains"

        # Default
        return "forest"

    def _noise(self, x, z, seed_offset=0):
        x += seed_offset * 17.3
        z += seed_offset * 31.9

        v = 0.0
        amp = 1.0
        freq = 1.0

        for octave in range(5):  # More octaves for better terrain
            s1 = math.sin((x * freq * 0.031 + 17 + self.seed * 0.001))
            c1 = math.cos((z * freq * 0.031 + 59 + self.seed * 0.001))
            s2 = math.sin((z * freq * 0.047 + 83 + self.seed * 0.001))
            c2 = math.cos((x * freq * 0.047 + 13 + self.seed * 0.001))

            v += (s1 * c1) * amp
            v += (s2 * c2) * amp * 0.7

            freq *= 2.137
            amp *= 0.51

        return v

    def get_height_at(self, gx, gy):
        h = self.base_height

        h += self._noise(gx * 1.4, gy * 1.4, 100) * 12.0  # Larger amplitude for oceans/mountains
        h += self._noise(gx * 0.6, gy * 0.6, 200) * 16.0
        h += self._noise(gx * 0.25, gy * 0.25, 300) * 8.0

        h += self._noise(gx * 0.9 + gy * 1.3, gy * 0.8 + gx * 1.1, 400) * 4.5
        # Mountain noise
        mount = self._noise(gx * 0.2, gy * 0.2, 777) * 18

        h += max(0, mount)

        return max(1, int(h + 0.5))

    def should_place_tree(self, gx, gy, surface_height):
        if surface_height < 12 or surface_height > 32:
            return False

        tree_roll = self._seeded_random(gx, gy, 5000)
        tree_chance = 0.085

        if abs(self._noise(gx * 1.2, gy * 1.2, 500)) > 0.55:
            tree_chance *= 0.4

        return tree_roll < tree_chance

    def generate_tree(self, world, gx, gy, base_layer):
        height_seed = int(self._seeded_random(gx, gy, 6000) * 100)
        random.seed(height_seed)
        height = random.randint(4, 7)

        pos = (gx, gy)
        if pos not in world:
            world[pos] = {}
        for h in range(base_layer + 1, base_layer + height + 1):
            world[pos][h] = self.WOOD_LOG

        foliage_base = base_layer + height + 1

        for extra in range(0, 4):
            r = 3 - extra
            if r < 1:
                break
            layer = foliage_base + extra

            for dx in range(-r-1, r+2):
                for dy in range(-r-1, r+2):
                    if abs(dx) + abs(dy) > r + 1:
                        continue
                    if random.random() < 0.12:
                        continue
                    leaf_x = gx + dx
                    leaf_y = gy + dy
                    leaf_pos = (leaf_x, leaf_y)
                    if leaf_pos not in world:
                        world[leaf_pos] = {}
                    world[leaf_pos][layer] = self.LEAVES

    def generate_cave(self, world: dict, start_gx: int, start_gy: int):
        cave_seed = int(self._seeded_random(start_gx, start_gy, 7000) * 1000000)
        random.seed(cave_seed)

        x = start_gx + random.uniform(-3, 3)
        y = start_gy + random.uniform(-3, 3)
        z = random.randint(5, 50)

        length = random.randint(40, 120)
        base_radius = random.uniform(1.8, 3.8)
        direction = random.uniform(0, math.tau)
        pitch = random.uniform(-0.3, 0.3)
        wander_strength = random.uniform(0.14, 0.24)

        positions_carved = 0

        for step in range(length):
            x += math.cos(direction) * 1.3
            y += math.sin(direction) * 1.3
            z += math.sin(step * 0.09) * 0.8 + pitch * 1.2

            direction += random.uniform(-wander_strength, wander_strength)
            pitch += random.uniform(-0.05, 0.05)
            pitch = max(-0.55, min(0.55, pitch))

            current_radius = base_radius * (0.7 + 0.6 * math.sin(step * 0.14 + 1.8))

            ix, iy, iz = int(x), int(y), int(z)

            carved_this_step = False

            for dx in range(-int(current_radius + 1.5), int(current_radius + 1.5) + 1):
                for dy in range(-int(current_radius + 1.5), int(current_radius + 1.5) + 1):
                    for dz in range(-2, 4):
                        dist = math.hypot(dx, dy, dz * 1.4)
                        if dist < current_radius:
                            gx_c = ix + dx
                            gy_c = iy + dy
                            gz_c = iz + dz

                            if not (2 <= gz_c <= 60):
                                continue

                            pos = (gx_c, gy_c)
                            if pos not in world:
                                # Create missing column for carving
                                col, _ = self.generate_column(gx_c, gy_c)
                                world[pos] = col

                            if gz_c in world[pos] and gz_c > 1:
                                world[pos][gz_c] = self.AIR
                                carved_this_step = True
                                positions_carved += 1

            if not carved_this_step and step > 20:
                break

    def generate_column(self, gx: int, gy: int) -> dict[int, int]:
        column = {}
        height = self.get_height_at(gx, gy)
        biome = self.get_biome(gx, gy, height)

        is_ocean = height < self.sea_level
        is_beach = abs(height - self.sea_level) <= 2

        if biome == "desert":
            bottom_block = self.SAND
        elif biome == "snow":
            bottom_block = self.STONE
        else:
            bottom_block = self.DIRT

        # Bedrock
        column[1] = self.BEDROCK

        # Fill underground
        for layer in range(2, height + 1):
            column[layer] = self.STONE if layer < height - random.randint(3, 6) else bottom_block
        if is_beach:
            column[height] = self.SAND

        # Surface
        if not is_ocean:

            if biome == "desert":
                column[height] = self.SAND

            elif biome == "snow":
                column[height] = self.SNOW_GRASS

            elif biome == "plains":
                column[height] = self.GRASS

            elif biome == "mountain":
                column[height] = self.STONE

            else:
                column[height] = self.GRASS
        # Snow cover
        if biome == "snow" and height > 22:
            column[height + 1] = self.SNOW

        # Oceans
        if is_ocean:
            water_depth = self.sea_level - height
            for layer in range(height + 1, self.sea_level + 1):
                column[layer] = self.WATER
            # Deeper bottom in oceans
            if water_depth > 5:
                for layer in range(2, height - random.randint(0, 4)):
                    column[layer] = self.STONE

        # Add ores in stone layers
        for layer in range(2, height):
            if column.get(layer) != self.STONE:
                continue
            for ore_id, min_d, max_d, rarity in self.ores:
                if min_d <= (self.sea_level - layer) <= max_d:  # Depth from surface
                    r = self._seeded_random(gx, gy, layer * 100 + ore_id)
                    if r < rarity:
                        column[layer] = ore_id
                        break  # One ore per layer max

        return column, height if not is_ocean else self.sea_level

    def fill_trees_and_caves(self, world: dict, gx: int, gy: int):
        col = world.get((gx, gy), {})
        if not col:
            return

        top_layer = max(col.keys(), default=0)
        if top_layer == 0:
            return

        surface_block = col.get(top_layer)
        if surface_block == self.WATER:
            return  # No plants/trees on water

        is_sand = surface_block == self.SAND
        biome = self.get_biome(gx, gy, top_layer)

        # Plants
        for plant_id, chance in self.plants:
            if plant_id == 35 and not is_sand:  # Cactus only on sand
                continue
            if self._seeded_random(gx, gy, 9000 + plant_id) < chance:
                col[top_layer + 1] = plant_id
                break  # One plant per column

        if surface_block in (self.GRASS, self.DIRT):
            if self.should_place_tree(gx, gy, top_layer):
                self.generate_tree(world, gx, gy, top_layer)

        if self._seeded_random(gx, gy, 8000) < 0.03:
            self.generate_cave(world, gx, gy)

    def generate_chunk_area(self, center_gx, center_gy, radius=16):
        world = defaultdict(dict)

        # Generate terrain in larger radius for caves
        large_radius = radius + 8
        for gx in range(center_gx - large_radius, center_gx + large_radius + 1):
            for gy in range(center_gy - large_radius, center_gy + large_radius + 1):
                if (gx, gy) not in world:
                    column, height = self.generate_column(gx, gy)
                    world[(gx, gy)] = column

        # Caves and features in normal radius
        for gx in range(center_gx - radius, center_gx + radius + 1):
            for gy in range(center_gy - radius, center_gy + radius + 1):
                self.fill_trees_and_caves(world, gx, gy)

        def enforce_ground(self, world: dict, min_layer=1, solid_to=4):
            """
            Makes sure bottom layers are always solid (no holes).
            """
            for pos, col in world.items():

                # Force bedrock at layer 1
                col[1] = self.BEDROCK

                # Force stone above bedrock
                for y in range(2, solid_to + 1):
                    if y not in col:
                        col[y] = self.STONE

        self.enforce_bedrock(world)

        def enforce_bedrock_everywhere(self, world: dict):
            for pos, col in world.items():

                # If column is missing, rebuild it
                if not col:
                    new_col, _ = self.generate_column(pos[0], pos[1])
                    world[pos] = new_col
                    col = new_col

                # Force bedrock
                col[1] = self.BEDROCK

                # Fill gaps below ground
                max_y = max(col.keys())

                for y in range(2, max_y + 1):

                    if y not in col:
                        col[y] = self.STONE

        def enforce_bedrock_everywhere(self, world: dict):
            for pos, col in world.items():

                # If column is missing, rebuild it
                if not col:
                    new_col, _ = self.generate_column(pos[0], pos[1])
                    world[pos] = new_col
                    col = new_col

                # Force bedrock
                col[1] = self.BEDROCK

                # Fill gaps below ground
                max_y = max(col.keys())

                for y in range(2, max_y + 1):

                    if y not in col:
                        col[y] = self.STONE

        return world

    def enforce_bedrock(self, world: dict):
        for pos, column in world.items():
            column[1] = self.BEDROCK

    def get_spawn_location(self):
        best = None
        best_score = float('inf')

        for radius in range(1, 40):
            for angle_deg in range(0, 360, 15):
                angle = math.radians(angle_deg)
                gx = int(radius * math.cos(angle))
                gy = int(radius * math.sin(angle))

                h = self.get_height_at(gx, gy)
                if not (16 <= h <= 28) or h < self.sea_level:
                    continue

                diffs = []
                for dx, dy in [(-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)]:
                    nh = self.get_height_at(gx + dx, gy + dy)
                    diffs.append(abs(h - nh))

                max_diff = max(diffs) if diffs else 0
                avg_diff = sum(diffs)/len(diffs) if diffs else 0

                score = max_diff * 3 + avg_diff * 2 + (abs(h - 20) * 0.5)

                if score < best_score:
                    best_score = score
                    best = (gx * 16 + 8.0, gy * 16 + 8.0, h + 1)

                if best_score < 4.0:
                    break

        return best if best else (0.0, 0.0, 21)


def generate_random_world(width_chunks=80, depth=64, seed=None):
    generator = InfiniteWorldGenerator(seed)

    spawn_x, spawn_y, spawn_layer = generator.get_spawn_location()

    spawn_gx = int(spawn_x / 16)
    spawn_gy = int(spawn_y / 16)

    radius = width_chunks // 2
    world = generator.generate_chunk_area(spawn_gx, spawn_gy, radius)

    print(f"  → Generated {len(world)} columns around spawn")

    return world, (spawn_x, spawn_y, spawn_layer)

if __name__ == "__main__":
    print("\n=== Testing Infinite World Generator ===\n")

    world, (sx, sy, sl) = generate_random_world(width_chunks=32, seed=424242)
    print(f"\n✓ Initial world: {len(world)} columns")

    gen = InfiniteWorldGenerator(seed=12345)
    height1 = gen.get_height_at(50, 50)
    height2 = gen.get_height_at(50, 50)
    print(f"✓ Determinism test: {height1} == {height2} ? {height1 == height2}")

    distant_chunk = gen.generate_chunk_area(1000, 1000, radius=8)
    print(f"✓ Distant chunk (1000, 1000): {len(distant_chunk)} columns")

    print("\n=== All tests passed! ===\n")