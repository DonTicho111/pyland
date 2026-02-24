import pygame
import math

import pygame
import math

import pygame
import math
import pygame
import math

import pygame
import math
# entities_system.py
import pygame
import math


class PoopProjectile:
    def __init__(self, start_world_x, start_world_y, start_layer,
                 target_layer, speed=150):
        # Store world coordinates
        self.world_x = start_world_x
        self.world_y = start_world_y
        self.world_z = start_layer

        # Calculate vertical direction only
        dz = (target_layer - start_layer) * 16  # Convert layer diff to world units

        if dz > 0:
            # Only vertical movement
            self.vx = 0
            self.vy = 0
            self.vz = speed  # Positive = up
        else:
            self.vx = self.vy = self.vz = 0

        # Visual properties
        self.radius = 8
        self.color = (139, 69, 19)  # Brown
        self.life = 3.0
        self.gravity = 100  # Gravity pulls down

        # Screen position
        self.screen_x = 0
        self.screen_y = 0

        self.has_collided = False
        self.peak_reached = False

        print(f"✨ Poop thrown straight up from layer {start_layer} to {target_layer}")

    def update(self, dt, blocks, world_to_screen_func, camera_angle,
               player_world_x, player_world_y, player_layer, current_visual_layer):
        if self.has_collided:
            return False

        # Apply gravity (slows upward movement, then accelerates downward)
        self.vz -= self.gravity * dt

        # Update position
        self.world_z += self.vz * dt

        # Check if reached peak
        if self.vz <= 0 and not self.peak_reached:
            self.peak_reached = True
            print(f"⛰️ Poop reached peak at layer {self.world_z:.1f}")

        # Ground collision
        if self.world_z <= 1:
            self.has_collided = True
            print("💥 Poop hit the ground")
            return False

        # Check block collision above
        gx = int(self.world_x // 16)
        gy = int(self.world_y // 16)
        current_layer = int(self.world_z)

        # Check if we hit a block
        block_id = self._get_block_at(blocks, gx, gy, current_layer)
        if block_id is not None and self.vz > 0:  # Moving up and hit block
            self.has_collided = True
            print(f"💥 Poop hit block at layer {current_layer}")
            return False

        # Convert to screen coordinates
        self.screen_x, self.screen_y = world_to_screen_func(
            self.world_x, self.world_y, self.world_z
        )

        self.life -= dt
        return self.life > 0

    def _get_block_at(self, blocks, gx, gy, layer):
        """Get block ID at world coordinates"""
        col = blocks.get((gx, gy))
        if col:
            return col.get(layer)
        return None

    def draw(self, screen):
        if self.has_collided:
            return

        # Draw poop with gradient effect
        x, y = int(self.screen_x), int(self.screen_y)

        # Main body
        pygame.draw.circle(screen, self.color, (x, y), self.radius)
        pygame.draw.circle(screen, (101, 67, 33), (x, y), self.radius - 2)

        # Highlight
        highlight_x = x - 2
        highlight_y = y - 2
        pygame.draw.circle(screen, (180, 140, 100), (highlight_x, highlight_y), self.radius - 4)

        # Outline
        pygame.draw.circle(screen, (60, 30, 10), (x, y), self.radius, 1)


class EntityManager:
    def __init__(self):
        self.projectiles = []
        self.player_radius = 5
        self.mobs = []  # For future mobs

    def shoot_poop(self, start_world_x, start_world_y, start_layer, target_layer, speed=150):
        """Create a new poop projectile thrown straight up"""
        poop = PoopProjectile(
            start_world_x, start_world_y, start_layer,
            target_layer,
            speed
        )
        self.projectiles.append(poop)
        print(f"💩 Poop shot straight up! Total: {len(self.projectiles)}")
        return poop

    def update(self, dt, blocks, world_to_screen_func, camera_angle,
               player_world_x, player_world_y, player_layer, current_visual_layer):
        """Update all projectiles in world space"""
        # Update and filter projectiles
        self.projectiles = [p for p in self.projectiles
                            if p.update(dt, blocks, world_to_screen_func,
                                        camera_angle, player_world_x, player_world_y,
                                        player_layer, current_visual_layer)]
        return len(self.projectiles)

    def draw(self, screen, world_to_screen_func, camera_angle):
        """Draw all active projectiles"""
        for projectile in self.projectiles:
            projectile.draw(screen)

    def clear_all(self):
        """Remove all projectiles"""
        self.projectiles.clear()
        print("🧹 All projectiles cleared")