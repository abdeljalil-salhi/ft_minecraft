"""Small images of the HUD, written as text: each character is a pixel."""

from pygame import SRCALPHA, Surface, transform

HEART = (
    " ##   ## ",
    "#rr# #rr#",
    "#rwr#rrr#",
    "#rrrrrrr#",
    " #rrrrr# ",
    "  #rrr#  ",
    "   #r#   ",
    "    #    ",
)
# To dig
PICKAXE = (
    "            ",
    "   #####    ",
    "  #ggggg### ",
    "   ##ggggb# ",
    "     ##bgg# ",
    "     #bbgg# ",
    "    #bb#gg# ",
    "   #bb# #g# ",
    "  #bb#  #g# ",
    " #bb#   #g# ",
    " #b#     #  ",
    "  #         ",
)
# To place voxels
CUBE = (
    "    ww    ",
    "  wwwwww  ",
    "wwwwwwwwww",
    "ggwwwwwwdd",
    "ggggwwdddd",
    "gggggddddd",
    "gggggddddd",
    "gggggddddd",
    "  gggddd  ",
    "    gd    ",
)

COLORS = {
    "#": (22, 14, 14),
    "r": (222, 32, 38),
    "w": (245, 245, 245),
    "g": (185, 190, 198),
    "d": (120, 125, 135),
    "b": (140, 95, 50),
}


def create_icon(rows: tuple, scale: int, colors: dict = {}) -> Surface:
    """Returns the image, enlarged. `colors` replaces some of the default COLORS."""
    colors = COLORS | colors
    surface = Surface((max(map(len, rows)), len(rows)), SRCALPHA)
    for y, row in enumerate(rows):
        for x, character in enumerate(row):
            if character != " ":
                surface.set_at((x, y), colors[character])
    return transform.scale_by(surface, scale)
