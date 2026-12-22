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

CURSOR = (
    "##         ",
    "#w#        ",
    "#ww#       ",
    "#www#      ",
    "#wwww#     ",
    "#wwwww#    ",
    "#wwwwww#   ",
    "#wwwwwww#  ",
    "#wwwwwwww# ",
    "#wwwww#### ",
    "#ww#ww#    ",
    "#w# #ww#   ",
    "##  #ww#   ",
    "     ##    ",
)

# To shoot
AIM = (
    "    ##    ",
    "   #ww#   ",
    " ###ww### ",
    " #      # ",
    "##  ##  ##",
    "#w  rr  w#",
    "#w  rr  w#",
    "##  ##  ##",
    " #      # ",
    " ###ww### ",
    "   #ww#   ",
    "    ##    ",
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

# Images of the items, with the colors that replace the default ones
INGOT = (
    "           ",
    "           ",
    "    #######",
    "   #hhhhhh#",
    "  #hmmmmm##",
    " #hmmmmm#m#",
    "########mm#",
    "#mmmmmm#m# ",
    "#mmmmmm## ",
    "########  ",
    "           ",
)
BUCKET = (
    "            ",
    "  ########  ",
    " #cccccccc# ",
    " ##########",
    " #hhmmmmmd# ",
    "  #hmmmmd#  ",
    "  #hmmmmd#  ",
    "  #hmmmmd#  ",
    "   #hmmd#   ",
    "   ######   ",
    "            ",
    "            ",
)
METAL = {"h": (240, 240, 245), "m": (195, 198, 205), "d": (140, 143, 150)}
WOOD = {"h": (170, 120, 70), "m": (134, 92, 48), "d": (96, 64, 32)}

ITEM_ICONS = {
    "STICK": (
        (
            "          ##",
            "         #h#",
            "        #hm#",
            "       #hm# ",
            "      #hm#  ",
            "     #hm#   ",
            "    #hm#    ",
            "   #hm#     ",
            "  #hm#      ",
            " #hm#       ",
            "#hm#        ",
            "###         ",
        ),
        WOOD,
    ),
    "COAL": (
        (
            "          ",
            "   ####   ",
            "  #hmmm## ",
            " #hmmdmm# ",
            "#mmmmmmhm#",
            "#mdmmhmmm#",
            "#mmmmmmdm#",
            " #mmdmmm# ",
            "  ######  ",
            "          ",
        ),
        {"h": (92, 92, 98), "m": (52, 52, 56), "d": (32, 32, 35)},
    ),
    "IRON": (INGOT, METAL),
    "GOLD": (INGOT, {"h": (255, 240, 130), "m": (240, 190, 50)}),
    "DIAMOND": (
        (
            "          ",
            "  ######  ",
            " #hhmmmm# ",
            "#hhmmmmmd#",
            "##########",
            " #hmmmmd# ",
            "  #hmmd#  ",
            "   #md#   ",
            "    ##    ",
            "          ",
        ),
        {"h": (215, 255, 252), "m": (100, 225, 220), "d": (50, 160, 165)},
    ),
    "SEEDS": (
        (
            "          ",
            "    ##    ",
            "   #hm#   ",
            "   #mm#   ",
            " ## ## ## ",
            "#hm#  #hm#",
            "#mm#  #mm#",
            " ## ## ## ",
            "   #hm#   ",
            "    ##    ",
        ),
        {"h": (150, 190, 80), "m": (96, 140, 50)},
    ),
    "WHEAT": (
        (
            "      h  h  ",
            "   h hmhhmh ",
            "  hmhhmhhmh ",
            "  hmhhmhhm  ",
            "  hmhhmhhm  ",
            "   hmhmhm   ",
            "    mmmm    ",
            "   ######   ",
            "    mddm    ",
            "   md  dm   ",
            "  md    dm  ",
            "            ",
        ),
        {"h": (244, 214, 104), "m": (212, 170, 62), "d": (160, 124, 44)},
    ),
    "BREAD": (
        (
            "            ",
            "            ",
            "        ### ",
            "      ##hhh#",
            "    ##hhmhm#",
            "  ##hhmhmmm#",
            " #hhmhmmmd# ",
            "#hmhmmmdd#  ",
            "#mmmmdd##   ",
            " #ddd##     ",
            "  ###       ",
            "            ",
        ),
        {"h": (228, 170, 88), "m": (190, 126, 54), "d": (140, 88, 36)},
    ),
    "BUCKET": (BUCKET, METAL | {"c": (90, 93, 100)}),
    "WATER_BUCKET": (BUCKET, METAL | {"c": (50, 110, 225)}),
    "BOW": (
        (
            "   #####    ",
            "  #hhhmm##  ",
            " #w###hmm#  ",
            " #w   ##mm# ",
            "  w     #m# ",
            "  w     #mm#",
            "  w     #mm#",
            "  w     #m# ",
            " #w   ##mm# ",
            " #w###hmm#  ",
            "  #hhhmm##  ",
            "   #####    ",
        ),
        WOOD,
    ),
    "ARROW": (
        (
            "        ####",
            "       #hhm#",
            "        #hm#",
            "       #b###",
            "      #b# ##",
            "     #b#    ",
            "    #b#     ",
            " # #b#      ",
            "#w#b#       ",
            "#wwb##      ",
            " #www#      ",
            "  ###       ",
        ),
        METAL,
    ),
}

# The bow in our hand, without its string, and an arrow. They look to the right
HELD_BOW = (
    "hhm      ",
    "  hmm    ",
    "    mm   ",
    "     mm  ",
    "      mm ",
    "      ccc",
    "      ccc",
    "      mm ",
    "     mm  ",
    "    mm   ",
    "  hmm    ",
    "hhm      ",
)
HELD_ARROW = (
    "ww          g  ",
    "bbbbbbbbbbbbggg",
    "ww          g  ",
)
HELD_COLORS = WOOD | {"c": (70, 44, 26)}  # Some leather where the hand is
