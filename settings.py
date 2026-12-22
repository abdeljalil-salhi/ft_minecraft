from glm import radians, vec2, vec3
from math import atan, tan, sqrt


# GAME SETTINGS
WINDOW_TITLE = "ft_minecraft"
WINDOW_RESOLUTION = vec2(1920, 1080)
KEYBOARD_QWERTY = False  # Set to False for AZERTY keyboard layout
SHOW_CHUNKS = False
GO_THROUGH = False


# CAMERA SETTINGS
ASPECT_RATIO = WINDOW_RESOLUTION.x / WINDOW_RESOLUTION.y
FOV_DEGREES = 50.0
VERTICAL_FOV = radians(FOV_DEGREES)
HORIZONTAL_FOV = 2.0 * atan(tan(VERTICAL_FOV * 0.5) * ASPECT_RATIO)
NEAR = 0.1
FAR = 2000.0
PITCH_LIMIT = radians(89.0)
MAX_RAY_DISTANCE = 6.0


# WORLD SETTINGS
SEED = 16
SAVES_DIRECTORY = "saves"
# To increase when the generation changes: the voxels saved in the previous world would
# be at the wrong place in the new one
WORLD_VERSION = 2

CHUNK_SIZE = 48
H_CHUNK_SIZE = CHUNK_SIZE // 2
CHUNK_AREA = CHUNK_SIZE * CHUNK_SIZE
CHUNK_VOLUME = CHUNK_SIZE * CHUNK_AREA
CHUNK_SPHERE_RADIUS = H_CHUNK_SIZE * sqrt(3.0)

PADDED_SIZE = CHUNK_SIZE + 2  # A chunk with a border of 1 voxel on each side

WORLD_HEIGHT = 3  # In chunks. The world has no limits on X and Z
SEA_LEVEL = 40  # The voxels under this height are filled with water


# STREAMING SETTINGS
RENDER_DISTANCE = 10  # In chunks: how far chunks are visible around the player
# If the game is slow, use 6: 288 voxels, still more than the 260 of the subject
UNLOAD_DISTANCE = RENDER_DISTANCE + 3  # Further than that, chunks are forgotten
WORKER_THREADS = 2
MAX_JOBS = 16  # Jobs given to the workers at once (more = less reactive to movement)
MAX_UPLOADS = 8  # Meshes sent to the GPU per frame (more = faster loading, less smooth)


# GRAPHICS SETTINGS
SHADOW_MAP_SIZE = 2048  # Higher = more precise shadows, but slower
SHADOW_DISTANCES = (40.0, 240.0)  # Reach of the precise shadows, and of the others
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
# To follow the subject exactly, replace them with these lines:
#   WALK_SPEED = 1.0         # "Walking speed of approximately 1 cube per second"
#   SPRINT_MULTIPLIER = 2.0  # "and 2 cubes per second when sprinting"
#   FLY_MULTIPLIER = 20.0    # "running speed multiplied by 20 when flying"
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
PLAYER_POSITION = vec3(0, WORLD_HEIGHT * CHUNK_SIZE, 0)

MOUSE_SENSITIVITY = 0.002
EYE_HEIGHT = 1.6
COLLISION_MARGIN = 0.000001  # Touching a voxel is not being inside of it
