from collections import defaultdict
from typing import TYPE_CHECKING
from pygame import (
    K_LSHIFT,
    K_RSHIFT,
    K_SPACE,
    MOUSEBUTTONDOWN,
    MOUSEBUTTONUP,
    K_z,
    K_w,
    K_a,
    K_s,
    K_d,
    K_q,
    K_e,
    key,
    mouse,
)
from glm import cos, dvec3, length, normalize, sin
from settings import (
    CHUNK_SIZE,
    EYE_HEIGHT,
    FLY_MULTIPLIER,
    GO_THROUGH,
    GRAVITY,
    JUMP_SPEED,
    MAX_FALL_SPEED,
    MOUSE_SENSITIVITY,
    PLAYER_HEIGHT,
    PLAYER_WIDTH,
    SINK_SPEED,
    SPRINT_MULTIPLIER,
    SWIM_MULTIPLIER,
    SWIM_UP_SPEED,
    WALK_SPEED,
    WORLD_HEIGHT,
)

from objects.entities import SWING_TIME
from srcs.camera import Camera
from srcs.physics import get_ground

if TYPE_CHECKING:
    from srcs.engine import Engine

SPRINT_FOOD = 5  # Needed to run


class Player(Camera):
    """
    A player controller class derived from the Camera class.

    Handles player-specific input (keyboard and mouse) to update camera position
    and orientation in a voxel-based world. Also interacts with the voxel world
    through mouse clicks (placing/removing blocks or switching modes).

    Attributes:
        game (Engine): Reference to the main game engine.
    """

    def __init__(self, game: "Engine") -> None:
        """
        Puts the player where it was the last time, or at the start of the world.

        Args:
            game (Engine): Game engine instance for accessing world and delta time.
        """
        self.game = game
        self.window_x, self.window_y = game.get_window_resolution()
        x, z = game.network.spawn  # Where a new or dead player appears
        self.spawn = dvec3(x + 0.5, WORLD_HEIGHT * CHUNK_SIZE, z + 0.5)
        super().__init__(dvec3(self.spawn), -90, 0, self.window_x / self.window_y)
        self.set_fov(game.options.fov)

        self.is_flying = False
        self.is_on_ground = False
        self.fall_speed = 0.0  # In voxels per second, negative when jumping
        self.is_swimming = False  # The body is in the water
        self.is_underwater = False  # The eyes are in the water

        self.health = 20  # Decided by the server
        self.food = 20
        self.step_distance = 0.0  # Since the last sound of a step
        self.hurt_time = 0.0  # Remaining time of the red screen
        self.is_waiting_ground = False  # See `respawn`
        self.is_sleeping = False  # Decided by the server

        # Continue where the player was the last time
        saved = game.network.saved_player
        self.has_saved_position = bool(saved.get("position"))
        if self.has_saved_position:
            self.position = dvec3(*saved["position"])
            self.yaw, self.pitch = saved["yaw"], saved["pitch"]

    def on_init(self) -> None:
        """
        Should be called once at the start of the game.
        Used to check for collision in Camera level.
        """
        self.world = self.game.scene.world
        if not self.has_saved_position:
            self.move_to_ground()

    def update(self) -> None:
        """
        Update the player's state based on input events and call camera update logic.
        Should be called every frame.
        """
        previous_position = dvec3(self.position)
        self.keyboard_events()
        self.play_steps(length(self.position - previous_position))
        self.mouse_events()
        was_swimming = self.is_swimming
        self.is_swimming = self.is_in_water(PLAYER_HEIGHT * 0.4)
        if self.is_swimming and not was_swimming and self.fall_speed > 5:
            self.game.mixer.play("splash")
        self.is_underwater = self.is_in_water(EYE_HEIGHT)
        super().update()

    def play_steps(self, distance: float) -> None:
        """Plays the sound of a step, or of a swimming movement, every few voxels."""
        if self.is_flying or not (self.is_on_ground or self.is_swimming):
            return
        self.step_distance += distance
        if self.step_distance > (2.4 if self.is_swimming else 1.9):
            self.step_distance = 0.0
            voxel_id = get_ground(self.world, self.position, PLAYER_WIDTH)
            self.game.mixer.play_step(voxel_id, is_in_water=self.is_swimming)

    def handle_mouse_events(self, event) -> None:
        """
        Handle mouse button press events for interacting with the voxel world.

        Args:
            event: Pygame mouse event.
        """
        hand = self.game.scene.hand
        if self.is_sleeping:
            return
        if event.type == MOUSEBUTTONUP and event.button == 1:
            hand.release_string()
            self.game.scene.world.voxel_handler.stop_digging()
        elif event.type == MOUSEBUTTONDOWN and event.button == 3 and self.use_voxel():
            pass  # Whatever is in the hand
        elif event.type == MOUSEBUTTONDOWN and event.button in (1, 3) and hand.has_bow():
            if event.button == 1:
                hand.pull_string()  # The arrow is shot when the button is released
            else:
                hand.cancel_shot()
        elif event.type == MOUSEBUTTONDOWN:
            voxel_handler = self.game.scene.world.voxel_handler
            if event.button == 1:  # Left-click: attack, place or remove voxel
                self.swing()
                self.game.mixer.play("swing", volume=0.5)
                target = self.game.scene.entities.get_target()
                if target:
                    self.game.network.send({"type": "attack", "id": target.id})
                else:
                    voxel_handler.set_voxel()
            elif event.button == 3:  # Right-click: light TNT, or switch the mode
                if not voxel_handler.light_tnt():
                    voxel_handler.switch_interaction_mode()
            elif event.button in (4, 5):  # Wheel: change the selected slot
                inventory = self.game.inventory
                step = 1 if event.button == 5 else -1
                inventory.select_slot(inventory.selected_slot + step)

    def swing(self) -> None:
        """Moves the arm, to dig or attack. The other players see it too."""
        self.game.scene.entities.swing = SWING_TIME
        self.game.network.send({"type": "swing"})

    def use_voxel(self) -> bool:
        """Opens what is in front of us. Not when aiming: a right click cancels the shot."""
        if self.game.scene.hand.draw_time is not None:
            return False
        return self.game.scene.world.voxel_handler.use_voxel()

    def mouse_events(self) -> None:
        """
        Handle mouse movement for adjusting the player's camera rotation.
        Re-centers the mouse to the screen after reading input.
        """
        if not self.game.has_cursor:
            mouse_dx, mouse_dy = mouse.get_rel()
            sensitivity = MOUSE_SENSITIVITY * self.game.options.sensitivity / 100
            if mouse_dx:
                self.rotate_yaw(delta_x=mouse_dx * sensitivity)
            if mouse_dy:
                self.rotate_pitch(delta_y=mouse_dy * sensitivity)

            # Reset mouse position to center of screen for continuous input
            mouse.set_pos(self.window_x * 0.5, self.window_y * 0.5)

    def get_wanted_direction(self, key_state) -> dvec3:
        """
        Direction asked by the player with the keyboard: a vector of length 1, or 0 if
        no key is pressed. Going diagonally is not faster than going straight.
        """
        qwerty = self.game.options.qwerty
        # (W or Z depending on layout) and S
        forward = key_state[K_w if qwerty else K_z] - key_state[K_s]
        # D and (A or Q depending on layout)
        right = key_state[K_d] - key_state[K_a if qwerty else K_q]

        if self.is_flying:
            # Upward (E or space) and downward (Q or A depending on layout)
            up = (key_state[K_e] or key_state[K_SPACE]) - key_state[
                K_q if qwerty else K_a
            ]
            direction = (
                dvec3(self.forward) * forward
                + dvec3(self.right) * right
                + dvec3(0, up, 0)
            )
        else:
            # Looking up or down must not change the walking speed: only use the yaw
            direction = (
                dvec3(cos(self.yaw), 0, sin(self.yaw)) * forward
                + dvec3(self.right) * right
            )

        return normalize(direction) if length(direction) > 0 else direction

    def keyboard_events(self) -> None:
        """
        Handle keyboard input to move the player based on current key states.
        Supports walking, sprinting, jumping, flying, and QWERTY/AZERTY layouts.
        """
        # In seconds, limited to not make a huge move after a freeze
        delta_time = min(self.game.delta_time * 0.001, 0.1)
        self.hurt_time = max(self.hurt_time - delta_time, 0.0)
        key_state = key.get_pressed()
        if self.game.has_cursor:
            key_state = defaultdict(bool)  # As if no key was pressed

        if self.is_sleeping:
            if any(key_state[k] for k in (K_SPACE, K_w, K_a, K_s, K_d, K_z, K_q)):
                self.game.network.send({"type": "wake"})
            key_state = defaultdict(bool)

        speed = WALK_SPEED
        # Too hungry to run
        can_sprint = self.is_flying or self.food > SPRINT_FOOD
        if (key_state[K_LSHIFT] or key_state[K_RSHIFT]) and can_sprint:
            speed *= SPRINT_MULTIPLIER
        if self.is_flying:
            speed *= FLY_MULTIPLIER

        elif self.is_swimming:
            speed *= SWIM_MULTIPLIER

        movement = self.get_wanted_direction(key_state) * speed * delta_time

        if self.is_flying:
            self.move(movement)
            return

        # Without the ground's voxels, the player would fall through it
        if not self.world.is_loaded(self.position):
            return
        if self.is_waiting_ground:
            self.move_to_ground()

        # Never stay inside of a voxel: go up until there is enough space
        if not self.is_position_valid(self.position) and not GO_THROUGH:
            self.position.y += min(5.0 * delta_time, 1.0)
            self.fall_speed = 0.0
            return

        if self.is_swimming:
            self.swim(movement, key_state[K_SPACE], delta_time)
            return

        if key_state[K_SPACE] and self.is_on_ground:
            self.fall_speed = -JUMP_SPEED

        # The speed changes during the frame: use its average, to always jump at the
        # same height whatever the FPS
        new_fall_speed = min(self.fall_speed + GRAVITY * delta_time, MAX_FALL_SPEED)
        movement.y = -(self.fall_speed + new_fall_speed) / 2 * delta_time
        self.fall_speed = new_fall_speed

        is_blocked_y = self.move(movement)[1]
        self.is_on_ground = is_blocked_y and movement.y < 0
        if is_blocked_y:
            self.fall_speed = 0.0

    def swim(self, movement: dvec3, is_going_up: bool, delta_time: float) -> None:
        """
        In the water, the player sinks slowly, and goes up when space is pressed.
        Looking down while moving forward is enough to dive.
        """
        wanted_speed = -SWIM_UP_SPEED if is_going_up else SINK_SPEED
        if length(movement) > 0 and not is_going_up:
            wanted_speed -= self.forward.y * SWIM_UP_SPEED

        # The water slows down the changes of speed, like when jumping into it
        self.fall_speed += (wanted_speed - self.fall_speed) * min(6.0 * delta_time, 1.0)
        movement.y = -self.fall_speed * delta_time

        is_blocked = self.move(movement)
        self.is_on_ground = is_blocked[1] and movement.y < 0
        if is_blocked[1]:
            self.fall_speed = 0.0
        if is_going_up and (is_blocked[0] or is_blocked[2]):
            # Against the shore: jump out of the water
            self.fall_speed = -JUMP_SPEED

    def toggle_flying(self) -> None:
        self.is_flying = not self.is_flying
        self.is_on_ground = False
        self.fall_speed = 0.0

    def respawn(self, bed: list | None) -> None:
        """
        After dying: goes back to the bed, or to the start of the world. The chunks may not be
        loaded yet.
        """
        self.position = dvec3(*bed) if bed else dvec3(self.spawn)
        self.is_flying = False
        self.fall_speed = 0.0
        self.is_waiting_ground = not bed

    def teleport(self, position: list) -> None:
        """After going through a portal. The server made some space there."""
        self.position = dvec3(*position)
        self.is_flying = False
        self.fall_speed = 0.0
        self.game.mixer.play("portal", volume=0.7)

    def move_to_ground(self) -> None:
        """Puts the player on the highest voxel under or above its position."""
        self.is_waiting_ground = False
        self.position.y = WORLD_HEIGHT * CHUNK_SIZE
        while self.position.y > 0 and self.is_position_valid(self.position):
            self.position.y -= 1
        if not self.is_position_valid(self.position):
            self.position.y += 1
