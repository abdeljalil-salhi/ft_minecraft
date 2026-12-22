"""
Adds the block textures that are drawn by code to assets/textures.png.

Run it from the root of the project: python3 tools/make_textures.py
Each row of the image is a block, with 3 squares: bottom, sides, top.
The first 15 rows were drawn by hand and are never modified.
"""

from math import sin
from random import Random
from pygame import Rect, Surface, SRCALPHA, image, transform

PATH = "assets/textures.png"
HAND_DRAWN = 15
PIXELS = 16  # Size of a texture, in "big" pixels

atlas = image.load(PATH)
SIZE = atlas.get_width() // 3
rng = Random(42)  # Always the same textures


def noisy(color: tuple, strength: int = 14) -> Surface:
    """A square of the given color, with random variations of brightness."""
    surface = Surface((PIXELS, PIXELS), SRCALPHA)
    for x in range(PIXELS):
        for y in range(PIXELS):
            change = rng.randint(-strength, strength)
            surface.set_at((x, y), [min(max(c + change, 0), 255) for c in color])
    return surface


def existing(row: int, column: int) -> Surface:
    """One of the hand drawn textures, in its original resolution."""
    square = atlas.subsurface(Rect(column * SIZE, row * SIZE, SIZE, SIZE))
    return transform.scale(square, (PIXELS, PIXELS))


def recolor_green(surface: Surface, color: tuple) -> Surface:
    """Replaces the green pixels by another color, keeping their brightness."""
    for x in range(PIXELS):
        for y in range(PIXELS):
            r, g, b, a = surface.get_at((x, y))
            if g > r and g > b:
                surface.set_at((x, y), [min(int(c * g / 170), 255) for c in color] + [a])
    return surface


def grass(color: tuple) -> list[Surface]:
    return [existing(2, 0)] + [recolor_green(existing(2, i), color) for i in (1, 2)]


def wood(bark: tuple, marks: tuple) -> list[Surface]:
    """Vertical lines on the sides, and the rings of the hand drawn wood, darker."""
    side = noisy(bark, 8)
    for _ in range(14):
        x, y = rng.randrange(PIXELS), rng.randrange(PIXELS)
        for i in range(rng.randint(2, 5)):
            side.set_at((x, (y + i) % PIXELS), marks)
    rings = existing(7, 0)
    for i in range(PIXELS):
        for position in ((i, 0), (i, PIXELS - 1), (0, i), (PIXELS - 1, i)):
            rings.set_at(position, bark)
    return [rings, side, rings]


def cactus() -> list[Surface]:
    side = noisy((62, 124, 50), 8)
    for x in range(1, PIXELS, 4):
        for y in range(PIXELS):
            side.set_at((x, y), (38, 88, 34))
            if y % 4 == x % 3:
                side.set_at((x + 1, y), (225, 225, 190))
    top = noisy((96, 156, 74), 8)
    for i in range(PIXELS):
        for position in ((i, 0), (i, PIXELS - 1), (0, i), (PIXELS - 1, i)):
            top.set_at(position, (48, 100, 40))
    return [top, side, top]


def ore(color: tuple) -> list[Surface]:
    surface = existing(4, 1)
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
    return [existing(3, 0), existing(3, 1), top]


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


STEM = {"s": (62, 120, 40), "l": (80, 150, 52)}
FLOWER = ".pp. pccp pccp .pp. .s.. .sl. ls.. .s.. .s.."

BLOCKS = [
    [noisy((190, 98, 42))] * 3,  # Red sand
    [noisy((158, 84, 56), 7)] * 3,  # Terracotta
    [noisy((206, 164, 128), 7)] * 3,  # Light terracotta
    [noisy((104, 62, 46), 7)] * 3,  # Brown terracotta
    [noisy((72, 60, 48), 9)] * 3,  # Mud
    grass((92, 112, 58)),  # Swamp grass
    grass((196, 178, 84)),  # Dry grass
    grass((255, 255, 255)),  # Snowy grass
    cactus(),
    [noisy((132, 126, 122), 24)] * 3,  # Gravel
    ore((48, 48, 50)),  # Coal ore
    ore((214, 172, 142)),  # Iron ore
    ore((244, 206, 62)),  # Gold ore
    wood((70, 50, 32), (46, 32, 20)),  # Dark wood
    wood((214, 212, 204), (52, 50, 48)),  # Birch wood
    [noisy((38, 78, 44), 20)] * 3,  # Dark leaves
    [noisy((122, 160, 62), 24)] * 3,  # Birch leaves
    cobblestone(),
    bricks((128, 128, 130), (88, 88, 92), 8),  # Stone bricks
    bricks((156, 78, 60), (190, 180, 168), 4),  # Bricks
    farmland(),
    [existing(3, 0), noisy((150, 128, 88), 10), noisy((168, 144, 98), 12)],  # Path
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
]

result = Surface((SIZE * 3, SIZE * (HAND_DRAWN + len(BLOCKS))), SRCALPHA)
result.blit(atlas, (0, 0), Rect(0, 0, SIZE * 3, SIZE * HAND_DRAWN))
for row, faces in enumerate(BLOCKS, HAND_DRAWN):
    for column, face in enumerate(faces):
        result.blit(transform.scale(face, (SIZE, SIZE)), (column * SIZE, row * SIZE))
image.save(result, PATH)
print(f"{PATH}: {HAND_DRAWN + len(BLOCKS)} blocks")
