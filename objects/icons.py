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
# How much we have eaten
FOOD = (
    "   ###   ",
    "  #hmm#  ",
    " #hmmmm# ",
    " #mmmmd# ",
    " #mmmdd# ",
    "  #mdd## ",
    "   ###ww#",
    "      ## ",
)
FOOD_COLORS = {"h": (222, 160, 96), "m": (184, 112, 56), "d": (134, 74, 36)}
# In the window of a furnace
FLAME = (
    "    o    ",
    "   oo    ",
    "   ooo   ",
    " o oyo o ",
    " oooyooo ",
    " ooyyyoo ",
    " oyywyyo ",
    "  oywyo  ",
    "   ooo   ",
)
PROGRESS_ARROW = (
    "            ww    ",
    "            wwww  ",
    "wwwwwwwwwwwwwwwww ",
    "wwwwwwwwwwwwwwwwww",
    "wwwwwwwwwwwwwwwww ",
    "            wwww  ",
    "            ww    ",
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
    "o": (238, 120, 28),
    "y": (255, 214, 84),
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

MEAT = (
    "            ",
    "    ####    ",
    "  ##mmmm##  ",
    " #hmmmmmmm# ",
    " #hmwwmmmmm#",
    "#hmmwwmmmmd#",
    "#hmmmmmmmdm#",
    "#mmmmmmhmmd#",
    " #mdmmmmmd# ",
    "  ##mmddd#  ",
    "    ####    ",
    "            ",
)
CHOP = (
    "            ",
    "   #####    ",
    "  #hhmmm##  ",
    " #hhmmmmmm# ",
    " #hmmmmhmm# ",
    " #mmmmmmmd# ",
    " #mmhmmmdd# ",
    "  #mmmmdd#  ",
    "   ###dww#  ",
    "      ##ww# ",
    "        ### ",
    "            ",
)
# The tools: h, m and d are the material, b and t the stick
TOOL_SHAPES = {
    "PICKAXE": (
        "   ######   ",
        "  #hhhmmm## ",
        "   ####hmm# ",
        "      #bdmm#",
        "     #bt#mm#",
        "    #bt# #m#",
        "   #bt#  #m#",
        "  #bt#   #d#",
        " #bt#     # ",
        "#bt#        ",
        "#t#         ",
        " #          ",
    ),
    "AXE": (
        "     ####   ",
        "    #hhmm#  ",
        "   #hmmmmm# ",
        "   #mmmmbt##",
        "   #mmmbtmm#",
        "    ##bt#md#",
        "    #bt###d#",
        "   #bt#   # ",
        "  #bt#      ",
        " #bt#       ",
        "#bt#        ",
        "###         ",
    ),
    "SHOVEL": (
        "        ### ",
        "       #hhm#",
        "      #hmmm#",
        "      #mmmd#",
        "      #bmd# ",
        "     #bt##  ",
        "    #bt#    ",
        "   #bt#     ",
        "  #bt#      ",
        " #bt#       ",
        "#bt#        ",
        "###         ",
    ),
    "SWORD": (
        "         ###",
        "        #hh#",
        "       #hhm#",
        "      #hhm# ",
        "     #hhm#  ",
        "    #hhm#   ",
        " ###hhm#    ",
        " #dddm#     ",
        "  #dd#      ",
        " #bt#d#     ",
        "#bt# ##     ",
        "###         ",
    ),
}
TOOL_COLORS = {
    "WOODEN": {"h": (196, 152, 96), "m": (168, 124, 72), "d": (128, 90, 48)},
    "STONE": {"h": (172, 172, 172), "m": (134, 134, 134), "d": (98, 98, 98)},
    "IRON": {"h": (250, 250, 250), "m": (212, 214, 220), "d": (158, 162, 170)},
    "DIAMOND": {"h": (190, 250, 246), "m": (84, 218, 212), "d": (42, 150, 154)},
}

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
    "ROTTEN_FLESH": (
        (
            "            ",
            "   ####     ",
            "  #hhmm###  ",
            " #hmmdmmmm# ",
            " #mdmmhmmm# ",
            "#hmmmmmgmm# ",
            "#mmgmmmmdm# ",
            "#mmmmdmmmm# ",
            " #dmmmmgm#  ",
            "  ##mdmm#   ",
            "    ####    ",
            "            ",
        ),
        {"h": (206, 122, 84), "m": (168, 82, 54), "d": (118, 48, 36), "g": (108, 124, 62)},
    ),
    "GUNPOWDER": (
        (
            "            ",
            "            ",
            "            ",
            "     ##     ",
            "    #hm#    ",
            "   #hmmm#   ",
            "  #hmmdmm#  ",
            " #hmdmmmhm# ",
            "#hmmmmdmmmd#",
            "#mmhmmmmdmm#",
            " ########## ",
            "            ",
        ),
        {"h": (150, 150, 154), "m": (104, 104, 108), "d": (66, 66, 70)},
    ),
    "RAW_BEEF": (
        MEAT,
        {"h": (236, 110, 104), "m": (206, 62, 62), "d": (158, 38, 42)},
    ),
    "STEAK": (
        MEAT,
        {"h": (168, 104, 64), "m": (126, 70, 40), "d": (88, 46, 26)},
    ),
    "RAW_PORK": (
        MEAT,
        {"h": (255, 188, 184), "m": (240, 150, 150), "d": (208, 110, 114)},
    ),
    "COOKED_PORK": (
        MEAT,
        {"h": (236, 188, 130), "m": (206, 146, 88), "d": (160, 102, 56)},
    ),
    "RAW_MUTTON": (
        CHOP,
        {"h": (240, 122, 106), "m": (214, 78, 70), "d": (164, 48, 46)},
    ),
    "COOKED_MUTTON": (
        CHOP,
        {"h": (178, 112, 66), "m": (138, 80, 44), "d": (96, 54, 30)},
    ),
    "DOOR": (
        (
            "  ########  ",
            "  #hmmmmh#  ",
            "  #m# m #  ",
            "  #m# m #  ",
            "  #mmmmmm#  ",
            "  #mddddm#  ",
            "  #mmmmmm#  ",
            "  #mddddw#  ",
            "  #mddddm#  ",
            "  #mddddm#  ",
            "  #hmmmmh#  ",
            "  ########  ",
        ),
        WOOD,
    ),
    "BED": (
        (
            "            ",
            "            ",
            "       ###  ",
            "     ##www# ",
            "   ##rrwwww#",
            " ##rrrrrww# ",
            "#rrrrrrr##m#",
            "#drrrr##mmm#",
            "#mdd##mm####",
            "#mmmmm##  # ",
            "#m####      ",
            "##          ",
        ),
        WOOD | {"r": (190, 44, 46), "d": (140, 28, 32)},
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
    **{
        f"{level}_{kind}": (rows, WOOD | {"b": (134, 92, 48), "t": (96, 64, 32)} | colors)
        for level, colors in TOOL_COLORS.items()
        for kind, rows in TOOL_SHAPES.items()
    },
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
