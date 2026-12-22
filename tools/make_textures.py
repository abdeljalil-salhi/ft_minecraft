"""
Draws the textures of the blocks: assets/textures.png

Run it from the root of the project: python3 tools/make_textures.py
Each row of the image is a block, with 3 squares: bottom, sides, top.
The TNT was drawn by hand, and is never modified.
"""

from math import hypot, sin
from random import Random
from pygame import Rect, Surface, SRCALPHA, image, transform

PATH = "assets/textures.png"
PIXELS = 16  # Size of a texture, in "big" pixels
SIZE = 128  # Size of a texture in the image

atlas = image.load(PATH)
rng = Random(42)  # Always the same textures


def noisy(color: tuple, strength: int = 14) -> Surface:
    """A square of the given color, with random variations of brightness."""
    surface = Surface((PIXELS, PIXELS), SRCALPHA)
    for x in range(PIXELS):
        for y in range(PIXELS):
            change = rng.randint(-strength, strength)
            surface.set_at((x, y), [min(max(c + change, 0), 255) for c in color])
    return surface


def draw_border(surface: Surface, color: tuple) -> None:
    for i in range(PIXELS):
        for position in ((i, 0), (i, PIXELS - 1), (0, i), (PIXELS - 1, i)):
            surface.set_at(position, color)


def shade(color: tuple, change: int) -> list:
    return [min(max(c + change, 0), 255) for c in color[:3]]


def sand() -> list[Surface]:
    """Some waves, as made by the wind."""
    surface = noisy((220, 203, 154), 7)
    for x in range(PIXELS):
        for y in (3, 8, 13):
            # A whole number of periods: it continues on the next voxel
            wave = (y + round(1.4 * sin(x * 3.1416 / 8 + y))) % PIXELS
            surface.set_at((x, wave), shade((204, 184, 132), rng.randint(-6, 6)))
    return [surface] * 3


def dirt() -> Surface:
    surface = noisy((122, 84, 56), 11)
    for _ in range(7):  # Some small stones
        x, y = rng.randrange(PIXELS), rng.randrange(PIXELS)
        surface.set_at((x, y), (150, 128, 108))
        surface.set_at(((x + 1) % PIXELS, y), (134, 110, 90))
        surface.set_at((x, (y + 1) % PIXELS), (88, 58, 38))
    return surface


def grass(color: tuple) -> list[Surface]:
    top = noisy(color, 12)
    for _ in range(26):  # Blades: light at the top, dark at the bottom
        x, y = rng.randrange(PIXELS), rng.randrange(PIXELS)
        top.set_at((x, y), shade(color, 26))
        top.set_at((x, (y + 1) % PIXELS), shade(color, -22))
    side = dirt()
    for x in range(PIXELS):
        height = rng.randint(3, 6)
        for y in range(height):
            change = -30 if y == height - 1 else rng.randint(-12, 12)
            side.set_at((x, y), shade(color, change))
    return [dirt(), side, top]


def stone() -> Surface:
    surface = noisy((126, 128, 134), 6)
    for _ in range(5):  # Cracks, with some light under them
        x, y = rng.randrange(PIXELS), rng.randrange(PIXELS)
        for _ in range(rng.randint(3, 6)):
            surface.set_at((x, y), (98, 100, 107))
            surface.set_at((x, (y + 1) % PIXELS), (146, 148, 154))
            x = (x + 1) % PIXELS
            y = (y + rng.choice((-1, 0, 0, 1))) % PIXELS
    return surface


def leaves(color: tuple) -> list[Surface]:
    """Many small leaves, the last ones being lighter because they are above."""
    surface = noisy(shade(color, -46), 8)
    count = 46
    for i in range(count):
        x, y = rng.randrange(PIXELS), rng.randrange(PIXELS)
        change = -34 + 56 * i // count
        for dx, dy, light in ((0, 0, 12), (1, 0, 0), (0, 1, 0), (1, 1, -14)):
            position = (x + dx) % PIXELS, (y + dy) % PIXELS
            surface.set_at(position, shade(color, change + light))
    return [surface] * 3


def wood(bark: tuple, marks: tuple, inside: tuple = (186, 146, 94)) -> list[Surface]:
    """Vertical lines on the sides, and round rings where it's cut."""
    side = noisy(bark, 8)
    for _ in range(14):
        x, y = rng.randrange(PIXELS), rng.randrange(PIXELS)
        for i in range(rng.randint(2, 5)):
            side.set_at((x, (y + i) % PIXELS), marks)
    rings = Surface((PIXELS, PIXELS), SRCALPHA)
    for x in range(PIXELS):
        for y in range(PIXELS):
            distance = hypot(x - 7.5, y - 7.5)
            change = -30 if int(distance) % 2 else 6
            rings.set_at((x, y), shade(inside, change + rng.randint(-5, 5)))
    draw_border(rings, bark)
    return [rings, side, rings]


def hand_drawn(row: int) -> list[Surface]:
    """Keeps a block as it already is in the image."""
    squares = [Rect(column * SIZE, row * SIZE, SIZE, SIZE) for column in range(3)]
    return [atlas.subsurface(square) for square in squares]


def planks(color: tuple) -> list[Surface]:
    """4 boards, with the lines of the wood and a nail at each end."""
    surface = Surface((PIXELS, PIXELS), SRCALPHA)
    for board in range(4):
        end = (board * 6 + 3) % PIXELS
        tone = rng.randint(-10, 10)
        for x in range(PIXELS):
            for row in range(4):
                change = tone + rng.randint(-4, 4) + (8 if row == 0 else 0)
                if row == 2 and (x + board * 5) % 7 < 4:
                    change -= 14
                if row == 3 or x == end:
                    change = -36
                surface.set_at((x, board * 4 + row), shade(color, change))
        for side in (-2, 2):
            surface.set_at(((end + side) % PIXELS, board * 4 + 1), (92, 72, 54))
    return [surface] * 3


def honeycomb() -> Surface:
    """Rows of cells, each one being moved by half a cell."""
    surface = Surface((PIXELS, PIXELS), SRCALPHA)
    for x in range(PIXELS):
        for y in range(PIXELS):
            row = y // 4
            cell = (x + (2 if row % 2 else 0)) % 4
            if y % 4 == 3 or cell == 3:
                color = (198, 128, 36)  # Wax
            else:
                full = (row * 7 + (x + (2 if row % 2 else 0)) // 4 % 4 * 3) % 5 < 2
                color = (250, 206, 84) if full else (232, 164, 46)
                color = shade(color, 16 if (cell, y % 4) == (0, 0) else 0)
            surface.set_at((x, y), shade(color, rng.randint(-5, 5)))
    return surface


def cactus() -> list[Surface]:
    side = noisy((62, 124, 50), 8)
    for x in range(1, PIXELS, 4):
        for y in range(PIXELS):
            side.set_at((x, y), (38, 88, 34))
            if y % 4 == x % 3:
                side.set_at((x + 1, y), (225, 225, 190))
    top = noisy((96, 156, 74), 8)
    draw_border(top, (48, 100, 40))
    return [top, side, top]


def ore(color: tuple) -> list[Surface]:
    surface = stone()
    for _ in range(9):
        x, y = rng.randint(1, PIXELS - 4), rng.randint(1, PIXELS - 3)
        for dx, dy in ((0, 0), (1, 0), (2, 0), (1, 1), (0, 1)):
            change = rng.randint(-25, 25)
            pixel = [min(max(c + change, 0), 255) for c in color]
            surface.set_at((x + dx, y + dy), pixel)
    return [surface] * 3


def plant(rows: str, colors: dict) -> list[Surface]:
    """Draws a small plant from text: a character is a pixel, '.' is transparent."""
    surface = Surface((PIXELS, PIXELS), SRCALPHA)
    lines = rows.split()
    for y, line in enumerate(lines):
        for x, character in enumerate(line):
            if character != ".":
                position = (x + (PIXELS - len(line)) // 2, y + PIXELS - len(lines))
                surface.set_at(position, colors[character])
    return [surface] * 3


def tall_grass() -> list[Surface]:
    surface = Surface((PIXELS, PIXELS), SRCALPHA)
    for x in range(1, PIXELS - 1):
        height = rng.randint(5, 13)
        for i in range(height):
            shade = 90 + i * 7
            surface.set_at((x, PIXELS - 1 - i), (shade // 2, shade, shade // 4))
    return [surface] * 3


def bricks(color: tuple, mortar: tuple, height: int) -> list[Surface]:
    """Rows of bricks, each one being moved by half a brick."""
    surface = noisy(color, 10)
    for y in range(PIXELS):
        for x in range(PIXELS):
            shift = 4 if (y // height) % 2 else 0
            if y % height == height - 1 or (x + shift) % 8 == 7:
                surface.set_at((x, y), mortar)
    return [surface] * 3


def cobblestone() -> list[Surface]:
    """Each pixel has the color of the closest point: it makes irregular stones."""
    points = [(rng.uniform(0, 16), rng.uniform(0, 16), rng.randint(96, 150)) for _ in range(14)]
    surface = Surface((PIXELS, PIXELS), SRCALPHA)
    for x in range(PIXELS):
        for y in range(PIXELS):
            distances = []
            for px, py, shade in points:
                # Continues on the other side, to not see the border between 2 voxels
                dx, dy = abs(px - x), abs(py - y)
                distance = min(dx, 16 - dx) ** 2 + min(dy, 16 - dy) ** 2
                distances.append((distance**0.5, shade))
            (first, shade), (second, _) = sorted(distances)[:2]
            if second - first < 0.8:
                shade = 72  # Between 2 stones
            surface.set_at((x, y), [shade + rng.randint(-6, 6)] * 3)
    return [surface] * 3


def farmland() -> list[Surface]:
    top = noisy((92, 62, 38), 8)
    for x in range(0, PIXELS, 4):
        for y in range(PIXELS):
            top.set_at((x, y), (62, 40, 24))
    return [dirt(), dirt(), top]


def hay() -> list[Surface]:
    side = noisy((206, 170, 58), 20)
    for x in range(PIXELS):
        for y in (3, 4, 11, 12):
            side.set_at((x, y), (150, 52, 36))
    return [noisy((196, 160, 60), 26), side, noisy((196, 160, 60), 26)]


def metal_block(color: tuple) -> list[Surface]:
    surface = noisy(color, 5)
    light = [min(c + 30, 255) for c in color]
    dark = [max(c - 50, 0) for c in color]
    for i in range(PIXELS):
        surface.set_at((i, 0), light)
        surface.set_at((0, i), light)
        surface.set_at((i, PIXELS - 1), dark)
        surface.set_at((PIXELS - 1, i), dark)
    return [surface] * 3


def wheat(height: int, color: tuple) -> list[Surface]:
    surface = Surface((PIXELS, PIXELS), SRCALPHA)
    for x in range(1, PIXELS, 2):
        for i in range(max(height + rng.randint(-2, 1), 1)):
            shade = 0.6 + 0.4 * i / height
            pixel = [int(c * shade) for c in color]
            surface.set_at((x, PIXELS - 1 - i), pixel)
            if i > height * 0.6 and x + 1 < PIXELS and i % 2:
                surface.set_at((x + 1, PIXELS - 1 - i), pixel)
    return [surface] * 3


def portal() -> list[Surface]:
    surface = Surface((PIXELS, PIXELS), SRCALPHA)
    for x in range(PIXELS):
        for y in range(PIXELS):
            wave = int(38 * sin(x * 0.8 + 2 * sin(y * 0.5)))
            surface.set_at((x, y), (120 + wave, 40, 200 + wave))
    return [surface] * 3


def torch() -> list[Surface]:
    """Only 2 pixels wide: the rest is transparent (see `add_torch`)."""
    side, end, bottom = (Surface((PIXELS, PIXELS), SRCALPHA) for _ in range(3))
    flame = [(255, 246, 190), (255, 206, 84)]
    stick = [(150, 112, 66), (118, 86, 50)]
    for x in (7, 8):
        for y in range(6, PIXELS):
            colors = flame if y < 8 else stick
            side.set_at((x, y), colors[(y if y < 8 else x + y // 3) % 2])
        for y in (7, 8):
            end.set_at((x, y), flame[0])
            bottom.set_at((x, y), stick[1])
    return [bottom, side, end]


def chest() -> list[list[Surface]]:
    """
    The 12 images of a chest, on 4 lines (see `get_chest_tile`). Without its border on the
    side where the 2 halves of a large chest touch each other.
    """
    dark, seam, metal = (58, 38, 18), (78, 52, 26), ((214, 214, 218), (150, 150, 156))
    left, right, top, bottom = "left", "right", "top", "bottom"
    last = PIXELS - 1

    def draw(joined: str = "", is_top: bool = False, latch: range = ()) -> Surface:
        surface = noisy((160, 112, 52), 7)
        for i in range(PIXELS):
            for y in (5, 10):  # Boards
                surface.set_at((i, y), (140, 96, 44))
            sides = {left: (0, i), right: (last, i), top: (i, 0), bottom: (i, last)}
            for side, position in sides.items():
                if side != joined:
                    surface.set_at(position, dark)
            if not is_top:
                surface.set_at((i, 5), dark)  # Between the lid and the box
                surface.set_at((i, 6), seam)
        for x in latch:
            for y in range(4, 9):
                surface.set_at((x, y), metal[y > 6])
        return surface

    small_top = draw(is_top=True)
    return [
        [small_top, draw(latch=range(7, 9)), small_top],
        [draw(), draw(right, latch=range(last, PIXELS)), draw(left, latch=range(1))],
        [draw(right), draw(left), draw(left, is_top=True)],
        [draw(side, is_top=True) for side in (right, top, bottom)],
    ]


def furniture() -> list[list[Surface]]:
    """
    The 12 images of the doors, the beds and the furnaces, on 4 lines (see
    `get_furniture_tile`). They are stretched if the face is not a square.
    """
    dark, light, clear = (74, 50, 24), (176, 130, 74), (0, 0, 0, 0)

    def door(is_top: bool, handle: int = None) -> Surface:
        surface = noisy((142, 98, 50), 6)
        draw_border(surface, dark)
        # The panels, or the windows at the top
        for left in (2, 9):
            for top, bottom in ((2, 7), (9, 14)):
                for x in range(left, left + 5):
                    for y in range(top, bottom):
                        is_edge = x in (left, left + 4) or y in (top, bottom - 1)
                        if is_edge:
                            surface.set_at((x, y), light if y == bottom - 1 else dark)
                        elif is_top and top == 2:
                            surface.set_at((x, y), clear)
        for i in range(PIXELS):  # The 2 halves continue each other
            if 0 < i < PIXELS - 1:
                surface.set_at((i, PIXELS - 1 if is_top else 0), (132, 90, 46))
        if handle is not None:
            for y in (2, 3):
                surface.set_at((handle, y), (206, 208, 214))
        return surface

    red, white, planks_color = (172, 38, 40), (232, 232, 230), (150, 108, 60)

    def bed_top(is_head: bool) -> Surface:
        surface = noisy(white if is_head else red, 6)
        for x in range(PIXELS):
            if is_head:
                for y in range(11, 16):  # The blanket is folded
                    color = (150, 30, 34) if y == 11 else red
                    surface.set_at((x, y), shade(color, rng.randint(-6, 6)))
                for y in (1, 7):
                    if 1 <= x <= 14:  # The pillow
                        surface.set_at((x, y), (198, 200, 206))
                if x in (1, 14):
                    for y in range(1, 8):
                        surface.set_at((x, y), (198, 200, 206))
            else:
                surface.set_at((x, 15), (138, 28, 32))
        return surface

    def bed_side(is_head: bool) -> Surface:
        surface = noisy(white if is_head else red, 6)
        for x in range(PIXELS):
            for y in range(9, 16):
                is_leg = x < 3 or x > 12
                color = planks_color if y < 13 else (118, 82, 44) if is_leg else (52, 36, 20)
                surface.set_at((x, y), shade(color, rng.randint(-6, 6)))
        return surface

    def furnace(is_front: bool = False, is_lit: bool = False) -> Surface:
        surface = noisy((124, 124, 126), 11)
        draw_border(surface, (84, 84, 88))
        if not is_front:
            return surface
        for x in range(3, 13):
            surface.set_at((x, 3), (62, 62, 66))  # Openings: the ores, then the fire
            surface.set_at((x, 4), (30, 30, 32))
            for y in range(8, 14):
                color = (62, 62, 66) if y == 8 or x in (3, 12) else (24, 22, 22)
                if is_lit and y > 8 and 3 < x < 12:
                    height = 13 - y + abs(x * 2 - 15) // 3 + rng.randint(-1, 1)
                    flames = ((255, 236, 130), (255, 176, 48), (232, 98, 24), (150, 44, 16))
                    color = flames[min(max(height, 0), 3)]
                surface.set_at((x, y), color)
        return surface

    edge = noisy((132, 90, 46), 6)
    return [
        [door(False, 2), door(False, 13), door(True)],
        [edge, bed_top(False), bed_top(True)],
        [bed_side(False), bed_side(True), furnace(is_front=True)],
        [furnace(is_front=True, is_lit=True), furnace(), furnace()],
    ]


STEM = {"s": (62, 120, 40), "l": (80, 150, 52)}
FLOWER = ".pp. pccp pccp .pp. .s.. .sl. ls.. .s.. .s.."

GOLD, DIAMOND = (246, 204, 74), (112, 232, 232)

BLOCKS = [
    [Surface((PIXELS, PIXELS), SRCALPHA)] * 3,  # Air
    sand(),
    grass((98, 164, 62)),
    [dirt()] * 3,
    [stone()] * 3,
    [noisy((240, 245, 252), 5)] * 3,  # Snow
    leaves((240, 164, 196)),  # Sakura leaves
    wood((104, 78, 50), (74, 54, 34)),
    hand_drawn(8),  # TNT
    planks((186, 142, 88)),
    ore(DIAMOND),  # Diamond ore
    leaves((92, 158, 58)),
    [planks((186, 142, 88))[0], honeycomb(), honeycomb()],  # Beehive
    leaves((150, 124, 56)),  # Oak leaves
    metal_block(GOLD),  # Gold block
    [noisy((190, 98, 42))] * 3,  # Red sand
    [noisy((158, 84, 56), 7)] * 3,  # Terracotta
    [noisy((206, 164, 128), 7)] * 3,  # Light terracotta
    [noisy((104, 62, 46), 7)] * 3,  # Brown terracotta
    [noisy((72, 60, 48), 9)] * 3,  # Mud
    grass((94, 116, 60)),  # Swamp grass
    grass((196, 178, 84)),  # Dry grass
    grass((236, 242, 250)),  # Snowy grass
    cactus(),
    [noisy((132, 126, 122), 24)] * 3,  # Gravel
    ore((48, 48, 50)),  # Coal ore
    ore((214, 172, 142)),  # Iron ore
    ore((244, 206, 62)),  # Gold ore
    wood((70, 50, 32), (46, 32, 20)),  # Dark wood
    wood((214, 212, 204), (52, 50, 48)),  # Birch wood
    leaves((58, 104, 62)),  # Dark leaves
    leaves((140, 178, 78)),  # Birch leaves
    cobblestone(),
    bricks((128, 128, 130), (88, 88, 92), 8),  # Stone bricks
    bricks((156, 78, 60), (190, 180, 168), 4),  # Bricks
    farmland(),
    [dirt(), noisy((150, 128, 88), 10), noisy((168, 144, 98), 12)],  # Path
    hay(),
    metal_block((214, 216, 222)),  # Iron block
    metal_block((104, 226, 220)),  # Diamond block
    [noisy((112, 46, 46), 22)] * 3,  # Netherrack
    [noisy((26, 20, 40), 9)] * 3,  # Obsidian
    [noisy((236, 188, 98), 36)] * 3,  # Glowstone
    [noisy((82, 64, 52), 12)] * 3,  # Soul sand
    # Water, then flowing water (the real texture is assets/water.png)
    *[[noisy((44, 98, 200), 8)] * 3 for _ in range(8)],
    tall_grass(),
    plant(FLOWER, {"p": (214, 44, 40), "c": (60, 20, 20), **STEM}),  # Red flower
    plant(FLOWER, {"p": (250, 218, 60), "c": (220, 150, 30), **STEM}),  # Yellow flower
    plant(FLOWER, {"p": (92, 128, 236), "c": (240, 240, 250), **STEM}),  # Blue flower
    plant(
        "..rrrr.. .rwrrrr. rrrrwrrr rwrrrrwr ...bb... ...bb... ...bb...",
        {"r": (200, 36, 32), "w": (240, 236, 226), "b": (226, 212, 186)},
    ),  # Red mushroom
    plant(
        "..tttt.. .tttttt. tttttttt ...bb... ...bb... ...bb...",
        {"t": (142, 104, 74), "b": (214, 200, 176)},
    ),  # Brown mushroom
    plant(
        "b.....b. .b..b.b. .bb..b.b ..bb.bb. b..bbb.. .b.bb... ..bbb... ...bb... ...bb...",
        {"b": (124, 86, 46)},
    ),  # Dead bush
    plant(
        "..gg.. .gGGg. gGgGgg gggGgg .gsgg. ..ss.. ..ss.. ..ss..",
        {"g": (70, 140, 50), "G": (110, 180, 70), "s": (110, 76, 42)},
    ),  # Sapling
    wheat(3, (90, 160, 50)),
    wheat(6, (110, 170, 50)),
    wheat(10, (160, 175, 60)),
    wheat(13, (222, 184, 70)),  # Ripe
    portal(),
    torch(),
    *chest(),
    *furniture(),
    [noisy((234, 234, 232), 9)] * 3,  # Wool
]

result = Surface((SIZE * 3, SIZE * len(BLOCKS)), SRCALPHA)
for row, faces in enumerate(BLOCKS):
    for column, face in enumerate(faces):
        result.blit(transform.scale(face, (SIZE, SIZE)), (column * SIZE, row * SIZE))
image.save(result, PATH)
print(f"{PATH}: {len(BLOCKS)} blocks")
