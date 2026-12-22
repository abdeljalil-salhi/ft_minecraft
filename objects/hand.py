from math import cos, pi, sin
from typing import TYPE_CHECKING

from glm import cross, inverse, length, mat3, mat4, normalize, rotate, scale, translate, vec3

from meshes.light import MAX_LIGHT
from meshes.model_mesh import (
    ARM,
    ARM_LENGTH,
    BOW,
    FLYING_ARROW,
    STRING,
    ModelMesh,
)
from objects.entities import SWING_TIME
from objects.items import ITEM_IDS, Item
from objects.tools import TOOLS
from objects.texturing import LIGHTS, is_plant

if TYPE_CHECKING:
    from srcs.engine import Engine

DRAW_TIME = 0.8  # Seconds to pull the string of the bow completely
SWITCH_TIME = 0.25  # The hand goes down and comes back with the new item

# Everything is relative to the eyes: X to the right, Y up, and -Z forward
ARM_PIXEL = 0.042
HAND, SHOULDER = vec3(0.42, -0.31, -1.02), vec3(0.80, -0.64, -0.60)
BOW_HAND, BOW_SHOULDER = vec3(0.32, -0.20, -1.05), vec3(0.76, -0.62, -0.62)
BOW_PIXEL = 0.045
BOW_TIP = 5.5  # Half of the height of the bow, in pixels
PULL = 5.0  # How far the string goes back, in pixels


class Hand:
    """What we see of our own body: the arm, and the selected voxel or item."""

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.mesh = ModelMesh(game)
        self.item = 0  # The displayed one
        self.switch = 0.0  # Progress of the animation when it changes, from 1 to 0
        self.draw_time: float | None = None  # Since the string is pulled
        self.sway = vec3(0)  # The hand is a bit late when the camera turns
        self.previous_view = game.player.yaw, game.player.pitch

    def get_light(self) -> float:
        """Light that we carry, between 0 and 1."""
        return LIGHTS.get(self.item, 0) / MAX_LIGHT

    # ---------------------------------------------------------------- Bow

    def has_bow(self) -> bool:
        return self.game.inventory.get_selected_item() == Item.BOW.value

    @property
    def power(self) -> float:
        """How much the string is pulled, between 0 and 1."""
        if self.draw_time is None:
            return 0.0
        progress = min(self.draw_time / DRAW_TIME, 1)
        return 1 - (1 - progress) ** 2  # Fast, then slower: it gets harder to pull

    def pull_string(self) -> None:
        if self.game.inventory.count(Item.ARROW.value):
            self.draw_time = 0.0

    def cancel_shot(self) -> None:
        self.draw_time = None

    def release_string(self) -> None:
        if self.draw_time is None:
            return
        power, self.draw_time = self.power, None
        if self.game.inventory.remove(Item.ARROW.value, 1):
            player = self.game.player
            self.game.network.send(
                {"type": "shoot", "yaw": player.yaw, "pitch": player.pitch, "power": power}
            )
            self.game.mixer.play("bow", volume=0.4 + 0.3 * power)

    # ---------------------------------------------------------------- Animations

    def update(self) -> None:
        delta_time = min(self.game.delta_time * 0.001, 0.1)
        player = self.game.player

        item = self.game.inventory.get_selected_item()
        if item != self.item:
            self.item = item
            self.switch = 1.0
        self.switch = max(self.switch - delta_time / SWITCH_TIME, 0)

        if self.draw_time is not None:
            self.draw_time += delta_time
            if not self.has_bow() or self.game.has_cursor:
                self.cancel_shot()

        yaw, pitch = self.previous_view
        self.previous_view = player.yaw, player.pitch
        turn = vec3(yaw - player.yaw, pitch - player.pitch, 0) * 0.25
        self.sway = (self.sway + turn) * 0.0001**delta_time
        if length(self.sway) > 0.06:
            self.sway = normalize(self.sway) * 0.06

    def get_movement(self) -> mat4:
        """The movement of the arm and what it holds, together."""
        body = self.game.scene.entities.body  # Already has the rhythm of the steps
        # A steady hand to aim
        strength = 0.018 * body.walk_strength * (1 - 0.8 * self.power)
        if self.game.player.is_flying:
            strength = 0.0
        walk = vec3(cos(body.walk) * strength, -abs(sin(body.walk)) * strength, 0)
        matrix = translate(self.sway + walk - vec3(0, 0.55, 0) * self.switch**2)

        swing = sin((1 - self.game.scene.entities.swing / SWING_TIME) * pi)
        matrix = translate(matrix, vec3(-0.18, 0.14, -0.12) * swing)
        return rotate(matrix, -0.22 * swing, vec3(1, 0, 0))

    # ---------------------------------------------------------------- Drawing

    def render(self) -> None:
        player = self.game.player
        self.red = 1.0 if player.hurt_time > 0 else 0.0
        # The shader places everything around the camera, but we want to follow it
        self.camera = mat4(inverse(mat3(player.matrix_view)))
        movement = self.get_movement()

        if self.item == Item.BOW.value:
            # It comes in front of the eyes, and trembles a bit when completely pulled
            self.aim = min(self.power * 1.5, 1)
            tremble = 0.002 * sin(self.game.time * 45) if self.power > 0.95 else 0.0
            movement = translate(movement, vec3(-0.17 * self.aim + tremble, 0.05 * self.aim, 0))
            self.draw_arm(movement, BOW_HAND, BOW_SHOULDER)
            self.draw_bow(movement)
            return
        self.draw_arm(movement, HAND, SHOULDER)
        if not self.item:
            return
        if self.item in TOOLS:
            # The other end goes forward and to the left. The image is turned around the
            # end of its handle, that is in the hand
            matrix = translate(movement, HAND + vec3(-0.02, 0.02, 0.02))
            matrix = rotate(matrix, 2.2, vec3(0, 1, 0))
            pixel = 0.045
            matrix = translate(matrix, vec3(3.5, 3.5, 0) * pixel)
        elif self.item in ITEM_IDS or is_plant(self.item):
            # Flat: turned to see its image
            is_item = self.item in ITEM_IDS
            # The plants are at the bottom of their image
            matrix = translate(movement, HAND + vec3(-0.03, 0.15 if is_item else 0.18, 0))
            matrix = rotate(matrix, -0.55, vec3(0, 1, 0))
            matrix = rotate(matrix, 0.15, vec3(0, 0, 1))
            pixel = 0.025 if is_item else 0.021
        else:
            matrix = translate(movement, HAND + vec3(-0.04, 0.17, -0.02))
            matrix = rotate(matrix, 0.75, vec3(0, 1, 0))
            pixel = 0.21 / 16
        self.draw(self.item, scale(matrix, vec3(pixel)))

    def draw(self, model: int | str, matrix: mat4) -> None:
        light = self.game.scene.entities.body.light
        self.mesh.draw(model, self.camera * matrix, light, self.red)

    def draw_arm(self, movement: mat4, hand: vec3, shoulder: vec3) -> None:
        # The columns of a matrix are its axes. Y goes from the hand to the shoulder
        y = normalize(shoulder - hand)
        x = normalize(cross(y, vec3(0, 0, 1)))
        matrix = mat4(mat3(x, y, cross(x, y)))
        matrix[3].xyz = hand + y * ARM_PIXEL * (ARM_LENGTH / 2 - 1)
        self.draw(ARM, movement * scale(matrix, vec3(ARM_PIXEL)))

    def draw_line(self, movement: mat4, start: vec3, end: vec3, width: float) -> None:
        """Draws a thin box between 2 points."""
        y = end - start
        x = normalize(cross(y, vec3(0, 0, 1)))
        z = normalize(cross(x, y))
        matrix = mat4(mat3(x * width, y, z * width))
        matrix[3].xyz = (start + end) / 2
        self.draw(STRING, movement * matrix)

    def draw_bow(self, movement: mat4) -> None:
        # The image of the bow is seen from its side: turn it to shoot forward
        matrix = translate(movement, BOW_HAND)
        matrix = rotate(matrix, 0.25 * (1 - self.aim), vec3(0, 0, 1))
        matrix = rotate(matrix, 0.95 + 0.74 * self.aim, vec3(0, 1, 0))
        # The hand is on the leather
        matrix = translate(scale(matrix, vec3(BOW_PIXEL)), vec3(-3, 0, 0))
        self.draw(BOW, matrix)

        # The string goes from a tip to the arrow, then to the other tip
        middle = vec3(-4 - PULL * self.power, 2, 0)  # Just above the hand
        for side in (-1, 1):
            self.draw_line(matrix, vec3(-4, BOW_TIP * side, 0), middle, 0.35)
        if self.draw_time is not None:
            # Its center is 7 pixels after its end
            matrix = translate(matrix, middle + vec3(7, 0, 0))
            self.draw(FLYING_ARROW, scale(matrix, vec3(1, 0.5, 0.5)))
