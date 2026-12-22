"""
Draws the textures of the players and monsters: assets/entities.png

Run it from the root of the project: python3 tools/make_entities.py
From top to bottom, for each kind: face, head, body, arm, leg (see objects/entities.py).
"""

from random import Random
from pygame import Rect, Surface, draw, image

SIZE = 16
rng = Random(7)


def noisy(color: tuple, strength: int = 9) -> Surface:
    surface = Surface((SIZE, SIZE))
    # 2x2 squares: 8 "big" pixels per side
    for x in range(0, SIZE, 2):
        for y in range(0, SIZE, 2):
            change = rng.randint(-strength, strength)
            shade = [min(max(c + change, 0), 255) for c in color]
            surface.fill(shade, Rect(x, y, 2, 2))
    return surface


def with_rectangles(surface: Surface, *rectangles: tuple) -> Surface:
    """Each rectangle is: color, x, y, width, height (in big pixels)."""
    for color, x, y, width, height in rectangles:
        draw.rect(surface, color, Rect(x * 2, y * 2, width * 2, height * 2))
    return surface


SKIN, HAIR, WHITE, BLACK = (222, 174, 140), (78, 50, 30), (245, 245, 245), (20, 20, 20)
SHIRT, CUFF = (32, 150, 160), (22, 112, 122)
TROUSERS, SHOES = (58, 62, 140), (80, 80, 84)
ROTTEN, OLD_SHIRT, OLD_TROUSERS = (92, 140, 78), (44, 120, 128), (62, 58, 116)
GREEN, ROBE = (84, 176, 76), (120, 84, 58)
BROWN, PINK, FLEECE = (92, 64, 46), (240, 166, 164), (232, 232, 228)

TEXTURES = [
    # Player
    with_rectangles(
        noisy(SKIN),
        (HAIR, 0, 0, 8, 2), (HAIR, 0, 2, 1, 1), (HAIR, 7, 2, 1, 1),
        (WHITE, 1, 4, 1, 1), ((60, 80, 170), 2, 4, 1, 1),
        ((60, 80, 170), 5, 4, 1, 1), (WHITE, 6, 4, 1, 1),
        ((150, 96, 78), 3, 6, 2, 1),
    ),
    with_rectangles(noisy(HAIR), (SKIN, 0, 6, 8, 2)),
    noisy(SHIRT),
    with_rectangles(noisy(SKIN), (SHIRT, 0, 0, 8, 5), (CUFF, 0, 5, 8, 1)),
    with_rectangles(noisy(TROUSERS), (SHOES, 0, 7, 8, 1)),
    # Zombie
    with_rectangles(
        noisy(ROTTEN),
        (BLACK, 1, 4, 2, 1), (BLACK, 5, 4, 2, 1), ((56, 92, 48), 3, 5, 2, 1),
    ),
    noisy(ROTTEN),
    noisy(OLD_SHIRT, 16),
    with_rectangles(noisy(ROTTEN), (OLD_SHIRT, 0, 0, 8, 3)),
    noisy(OLD_TROUSERS, 14),
    # Creeper
    with_rectangles(
        noisy(GREEN, 26),
        (BLACK, 1, 2, 2, 2), (BLACK, 5, 2, 2, 2),
        (BLACK, 3, 4, 2, 3), (BLACK, 2, 5, 1, 3), (BLACK, 5, 5, 1, 3),
    ),
    noisy(GREEN, 26),
    noisy(GREEN, 26),
    noisy(GREEN, 26),
    with_rectangles(noisy(GREEN, 26), ((40, 70, 40), 0, 7, 8, 1)),
    # Arrow: the feathers, the wood and the point
    with_rectangles(
        noisy((130, 90, 50)), (WHITE, 0, 0, 2, 8), ((170, 172, 180), 7, 0, 1, 8)
    ),
    # Each kind has 5 textures, but the arrow only needs one
    *[noisy((130, 90, 50)) for _ in range(4)],
    # Villager
    with_rectangles(
        noisy(SKIN),
        ((92, 60, 40), 1, 3, 6, 1), (WHITE, 1, 4, 1, 1), ((40, 120, 60), 2, 4, 1, 1),
        ((40, 120, 60), 5, 4, 1, 1), (WHITE, 6, 4, 1, 1), ((190, 136, 106), 3, 4, 2, 3),
    ),
    noisy(SKIN),
    with_rectangles(noisy(ROBE), ((86, 58, 40), 3, 0, 2, 8)),
    with_rectangles(noisy(ROBE), (SKIN, 0, 7, 8, 1)),
    with_rectangles(noisy(ROBE), (SHOES, 0, 7, 8, 1)),
    # Explosions: 2 for the fire, 3 for the smoke
    *[noisy((250, 170, 50), 45) for _ in range(2)],
    *[noisy((96, 94, 92), 16) for _ in range(3)],
    # Cow
    with_rectangles(
        noisy(BROWN),
        (WHITE, 3, 0, 2, 5), (BLACK, 1, 3, 1, 1), (WHITE, 2, 3, 1, 1),
        (WHITE, 5, 3, 1, 1), (BLACK, 6, 3, 1, 1),
        ((214, 190, 176), 1, 5, 6, 3), ((120, 90, 84), 2, 6, 1, 1), ((120, 90, 84), 5, 6, 1, 1),
    ),
    with_rectangles(noisy(BROWN), ((226, 222, 210), 0, 0, 1, 2), ((226, 222, 210), 7, 0, 1, 2)),
    with_rectangles(
        noisy(BROWN), (WHITE, 1, 1, 2, 3), (WHITE, 5, 0, 3, 2), (WHITE, 4, 5, 3, 2)
    ),
    noisy(BROWN),
    with_rectangles(noisy(BROWN), (WHITE, 0, 4, 8, 2), ((60, 50, 46), 0, 7, 8, 1)),
    # Pig
    with_rectangles(
        noisy(PINK),
        (BLACK, 0, 3, 1, 1), (WHITE, 1, 3, 1, 1), (WHITE, 6, 3, 1, 1), (BLACK, 7, 3, 1, 1),
        ((236, 134, 138), 2, 4, 4, 3), ((150, 70, 76), 2, 5, 1, 1), ((150, 70, 76), 5, 5, 1, 1),
    ),
    noisy(PINK),
    noisy(PINK),
    noisy(PINK),
    with_rectangles(noisy(PINK), ((150, 96, 92), 0, 7, 8, 1)),
    # Sheep
    with_rectangles(
        noisy((214, 178, 150)),
        (FLEECE, 0, 0, 8, 2), (BLACK, 0, 3, 1, 1), (WHITE, 1, 3, 1, 1),
        (WHITE, 6, 3, 1, 1), (BLACK, 7, 3, 1, 1), ((236, 150, 150), 3, 6, 2, 1),
    ),
    noisy(FLEECE, 12),
    noisy(FLEECE, 12),
    noisy(FLEECE, 12),
    with_rectangles(noisy((214, 178, 150)), (FLEECE, 0, 0, 8, 4)),
]

result = Surface((SIZE, SIZE * len(TEXTURES)))
for i, texture in enumerate(TEXTURES):
    result.blit(texture, (0, i * SIZE))
image.save(result, "assets/entities.png")
print(f"assets/entities.png: {len(TEXTURES)} textures")
