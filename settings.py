from glm import radians, vec2
from math import sqrt


# Some of these values can be changed in the menu: they are then saved in options.json,
# and the ones of this file are only used the first time

# GAME SETTINGS
WINDOW_TITLE = "ft_minecraft"
WINDOW_RESOLUTION = vec2(1920, 1080)
KEYBOARD_QWERTY = False  # Set to False for AZERTY keyboard layout
SHOW_CHUNKS = False
GO_THROUGH = False


# CAMERA SETTINGS
ASPECT_RATIO = WINDOW_RESOLUTION.x / WINDOW_RESOLUTION.y
FOV_DEGREES = 50.0  # Vertical
NEAR = 0.1
FAR = 2000.0
PITCH_LIMIT = radians(89.0)
MAX_RAY_DISTANCE = 6.0


# WORLD SETTINGS
SEED = 16  # Of the default world of server.py. The menu creates worlds with any seed
SAVES_DIRECTORY = "saves"
# To increase when the generation changes: the voxels saved in the previous world would
# be at the wrong place in the new one
WORLD_VERSION = 4

CHUNK_SIZE = 48
H_CHUNK_SIZE = CHUNK_SIZE // 2
CHUNK_AREA = CHUNK_SIZE * CHUNK_SIZE
CHUNK_VOLUME = CHUNK_SIZE * CHUNK_AREA
CHUNK_SPHERE_RADIUS = H_CHUNK_SIZE * sqrt(3.0)

PADDED_SIZE = CHUNK_SIZE + 2  # A chunk with a border of 1 voxel on each side

WORLD_HEIGHT = 3  # In chunks. The world has no limits on X and Z
SEA_LEVEL = 40  # The voxels under this height are filled with water

DAY_LENGTH = 1200.0  # Seconds for a day and a night. Use 60 to see everything quickly


# STREAMING SETTINGS
RENDER_DISTANCE = 10  # In chunks: how far chunks are visible around the player
# If the game is slow, use 6 (288 voxels)
UNLOAD_MARGIN = 3  # Further than RENDER_DISTANCE + this, chunks are forgotten
WORKER_THREADS = 2
MAX_JOBS = 16  # Jobs given to the workers at once (more = less reactive to movement)
MAX_UPLOADS = 8  # Meshes sent to the GPU per frame (more = faster loading, less smooth)


# GRAPHICS SETTINGS
SHADOW_MAP_SIZE = 2048  # Higher = more precise shadows, but slower
SHADOW_DISTANCES = (40.0, 240.0)  # Reach of the precise shadows, and of the others
ENTITY_SHADOW_SIZE = 1024  # For the players and the monsters
ENTITY_SHADOW_DISTANCE = 24.0
SSAO_SAMPLES = 12  # Higher = smoother, but slower
SSAO_RADIUS = 1.2  # In voxels


# NETWORK SETTINGS
CONNECTION_TIMEOUT = 15.0  # In seconds


# PLAYER SETTINGS
PLAYER_WIDTH = 0.6
PLAYER_HEIGHT = 1.8
PLAYER_DEPTH = 0.6
PLAYER_ROTATION_SPEED = 0.003

# Speeds in voxels per second
# The ones below are comfortable to play with, close to Minecraft's.
# Slower walk and faster flight: replace them with these lines
#   WALK_SPEED = 1.0         # 1 voxel per second
#   SPRINT_MULTIPLIER = 2.0  # 2 voxels per second
#   FLY_MULTIPLIER = 20.0    # 20 voxels per second, 40 when sprinting
WALK_SPEED = 4.3
SPRINT_MULTIPLIER = 1.6
FLY_MULTIPLIER = 5.0
JUMP_SPEED = 8.0  # High enough to jump a bit more than 1 voxel
GRAVITY = 25.0  # Added to the falling speed each second
MAX_FALL_SPEED = 50.0
SWIM_MULTIPLIER = 0.7  # Slower in the water
SWIM_UP_SPEED = 3.0
SINK_SPEED = 1.0

MAX_MOVE_STEP = 0.4  # Longer moves are split, to never go through a voxel

MOUSE_SENSITIVITY = 0.002
EYE_HEIGHT = 1.6
COLLISION_MARGIN = 0.000001  # Touching a voxel is not being inside of it
