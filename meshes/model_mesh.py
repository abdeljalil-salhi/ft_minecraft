from random import Random
from typing import TYPE_CHECKING

from glm import mat4, vec2
from numpy import array
from pygame import Rect, Surface, image, transform

from objects.icons import (
    HELD_ARROW,
    HELD_BOW,
    HELD_COLORS,
    ITEM_ICONS,
    create_icon,
)
from objects.items import ITEM_IDS, get_key
from objects.texturing import (
    BED,
    CHEST,
    DOOR,
    FURNACE,
    FURNITURE_ROW,
    LIGHTS,
    WOOL,
    WOOL_ROW,
    is_plant,
)

if TYPE_CHECKING:
    from srcs.engine import Engine

PIXELS = 16  # Size of the texture of a voxel, in "big" pixels

SKIN, SHIRT, CUFF = (222, 174, 140), (32, 150, 160), (22, 112, 122)
ARM_LENGTH = 20  # Longer than the real one: its end must stay out of the screen
ARM = "arm"
BOW = "bow"  # Without its string, that moves
STRING = "string"
FLYING_ARROW = "arrow"
# An open chest, for each part (alone, or the left or right half of a large one)
CHEST_BOXES = ("chest_box_0", "chest_box_1", "chest_box_2")
CHEST_LIDS = ("chest_lid_0", "chest_lid_1", "chest_lid_2")
LID_ROWS, BOX_ROWS = 6, 10  # Of the 16 rows of the images of a chest

# For each axis: the 2 axes of its faces, and the side they are seen from
FACE_AXES = ((2, 1, -1), (0, 2, -1), (0, 1, 1))


class ModelMesh:
    """
    Draws what is held in the hands. The models are made of colored squares, without any
    texture. Each one is centered on (0, 0, 0), and its unit is a pixel:
        - a voxel: a cube with the 16 x 16 pixels of its texture on each side
        - an item or a plant: its image, with a thickness of 1 pixel
        - the arm of the player, and the parts of the bow
    """

    def __init__(self, game: "Engine") -> None:
        self.context = game.context
        self.shader = game.shader.model
        self.atlas = image.load("assets/textures.png")
        self.vaos = {}  # Each model is built the first time that it's drawn

    def draw(
        self, model: int | str, matrix: mat4, light: vec2, red: float = 0.0
    ) -> None:
        """
        Args:
            model (int | str): Id of a voxel or an item, ARM, BOW...
            matrix (mat4): Places the model, relatively to the camera.
            light (vec2): Levels at its position (see `World.get_light`).
            red (float): 1 when hurt, -1 to be white instead.
        """
        if model not in self.vaos:
            vertices = self.context.buffer(array(self.build(model), dtype="f4"))
            self.vaos[model] = self.context.vertex_array(
                self.shader, [(vertices, "3f 3f 3f", "in_position", "in_normal", "in_color")]
            )
        self.shader["matrix_model"].write(matrix)
        self.shader["model_red"] = red
        # What shines has its own light
        self.shader["model_light"] = (1, 1) if model in LIGHTS else tuple(light)
        self.vaos[model].render()

    def build(self, model: int | str) -> list:
        if model == ARM:
            return self.build_arm()
        if model == BOW:
            return self.build_image(create_icon(HELD_BOW, 1, HELD_COLORS))
        if model == FLYING_ARROW:
            return self.build_image(create_icon(HELD_ARROW, 1))
        if model == STRING:
            return self.build_box((1, 1, 1), lambda *_: (236, 236, 236))
        if model in CHEST_BOXES:
            return self.build_chest(CHEST_BOXES.index(model), False)
        if model in CHEST_LIDS:
            return self.build_chest(CHEST_LIDS.index(model), True)
        if model in ITEM_IDS or model in (DOOR, BED):
            rows, colors = ITEM_ICONS[get_key(model)]
            return self.build_image(create_icon(rows, 1, colors))
        if is_plant(model):
            return self.build_image(self.get_texture(model, 1))
        return self.build_voxel(model)

    def get_texture(self, row: int, column: int) -> Surface:
        """
        The row is nearly always the id of the voxel. Column 0 is then its bottom, 1 its sides
        and 2 its top.
        """
        size = self.atlas.get_width() // 3
        square = Rect(column * size, row * size, size, size)
        return transform.scale(self.atlas.subsurface(square), (PIXELS, PIXELS))

    # ---------------------------------------------------------------- Shapes

    @staticmethod
    def add_square(vertices: list, corner: list, axis: int, side: int, color) -> None:
        """Adds a face of 1 x 1 pixel. `corner` is the one with the smallest position."""
        u, v, visible_side = FACE_AXES[axis]
        if side != visible_side:
            u, v = v, u  # Turns the face to the other side
        normal = [0, 0, 0]
        normal[axis] = side
        color = [c / 255 for c in color[:3]]
        for du, dv in ((0, 0), (1, 0), (1, 1), (0, 0), (1, 1), (0, 1)):
            position = list(corner)
            position[u] += du
            position[v] += dv
            vertices += [*position, *normal, *color]

    def build_box(self, size: tuple, get_color) -> list:
        """`get_color(axis, side, i, j)` gives the color of each pixel of each face."""
        vertices = []
        for axis, (u, v, _) in enumerate(FACE_AXES):
            for side in (-1, 1):
                for i in range(size[u]):
                    for j in range(size[v]):
                        corner = [-size[0] / 2, -size[1] / 2, -size[2] / 2]
                        corner[u] += i
                        corner[v] += j
                        corner[axis] = side * size[axis] / 2
                        color = get_color(axis, side, i, j)
                        self.add_square(vertices, corner, axis, side, color)
        return vertices

    def build_voxel(self, voxel_id: int) -> list:
        row = {WOOL: WOOL_ROW, FURNACE: FURNITURE_ROW + 3}.get(voxel_id, voxel_id)
        textures = [self.get_texture(row, column) for column in range(3)]
        side = textures[1]
        # These ones have a single front, and the same image on their other sides
        if voxel_id == CHEST:
            side = self.get_texture(CHEST + 1, 0)
        elif voxel_id == FURNACE:
            textures = [side, self.get_texture(FURNITURE_ROW + 2, 2), side]

        def get_color(axis: int, axis_side: int, i: int, j: int) -> tuple:
            if axis == 1:
                color = textures[2 if axis_side == 1 else 0].get_at((i, j))
            else:
                # Seen from the outside, 2 of the sides are reversed
                x = PIXELS - 1 - i if (axis == 0) == (axis_side == 1) else i
                texture = textures[1] if axis == 2 and axis_side == 1 else side
                color = texture.get_at((x, PIXELS - 1 - j))
            return color if color.a else (30, 40, 24)  # Holes between the leaves

        return self.build_box((PIXELS,) * 3, get_color)

    def build_chest(self, part: int, is_lid: bool) -> list:
        """The box or the lid of a chest, with its front at +Z."""
        # The same images as in `get_chest_tile` (see meshes/chunk_mesh_builder.py)
        front, back, side, top = (
            self.get_texture(CHEST + tile // 3, tile % 3)
            for tile in ((1, 4, 5)[part], (3, 7, 6)[part], 3, (2, 8, 9)[part])
        )
        last = PIXELS - 1
        # The inside has a border, but not between the 2 halves
        left_border = 0 if part == 2 else 1
        right_border = last if part == 1 else last - 1

        def get_color(axis: int, axis_side: int, i: int, j: int) -> tuple:
            if axis == 1:
                if is_lid and axis_side == 1:
                    return top.get_at((last - i, j))
                is_inside = left_border <= i <= right_border and 1 <= j < last
                return (34, 22, 12) if is_inside else (112, 78, 38)
            y = (LID_ROWS - 1 if is_lid else last) - j
            if axis == 0:
                return side.get_at((i, y))
            return front.get_at((i, y)) if axis_side == 1 else back.get_at((last - i, y))

        rows = LID_ROWS if is_lid else BOX_ROWS
        return self.build_box((PIXELS, rows, PIXELS), get_color)

    def build_arm(self) -> list:
        """The hand is at the bottom, and the sleeve covers the rest."""
        rng = Random(3)

        def get_color(axis: int, side: int, i: int, j: int) -> list:
            height = j if axis != 1 else (0 if side == -1 else ARM_LENGTH)
            color = SKIN if height < 5 else CUFF if height == 5 else SHIRT
            change = rng.randint(-8, 8)
            return [min(max(c + change, 0), 255) for c in color]

        return self.build_box((4, ARM_LENGTH, 4), get_color)

    def build_image(self, surface: Surface) -> list:
        """Each visible pixel of the image becomes a small cube."""
        width, height = surface.get_size()

        def is_visible(x: int, y: int) -> bool:
            if not (0 <= x < width and 0 <= y < height):
                return False
            return surface.get_at((x, y)).a > 0

        vertices = []
        for x in range(width):
            for y in range(height):
                if not is_visible(x, y):
                    continue
                color = surface.get_at((x, y))
                # In an image, y goes from top to bottom
                left, bottom = x - width / 2, height / 2 - 1 - y
                for side in (-1, 1):
                    corner = [left, bottom, side / 2]
                    self.add_square(vertices, corner, 2, side, color)
                    # The sides, only where there is no other pixel
                    if not is_visible(x + side, y):
                        corner = [left + (side == 1), bottom, -0.5]
                        self.add_square(vertices, corner, 0, side, color)
                    if not is_visible(x, y - side):
                        corner = [left, bottom + (side == 1), -0.5]
                        self.add_square(vertices, corner, 1, side, color)
        return vertices
