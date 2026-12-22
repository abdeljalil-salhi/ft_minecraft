from numba import njit
from glm import vec3
from numpy import array, empty, int64, ndarray, zeros

from meshes.light import EMISSION, LIGHT_MARGIN, OPACITY, STOPS, compute_light
from objects.shapes import BOX_ARRAY, RIGHTS
from objects.texturing import (
    BED,
    CHEST,
    DOOR,
    FIRST_NON_SOLID,
    FIRST_PLANT,
    FURNACE,
    LAST_CHEST,
    WOOL,
    Texture,
)
from settings import CHUNK_SIZE, CHUNK_VOLUME

WATER = Texture.WATER.value
TORCH = Texture.TORCH.value

# For each side of a voxel: the direction of its neighbor, and its 4 corners in order
FACE_NEIGHBORS = array(
    [(0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, -1), (0, 0, 1)]
)
FACE_CORNERS = array(
    [
        [(0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)],
        [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)],
        [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)],
        [(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)],
        [(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)],
        [(0, 0, 1), (0, 1, 1), (1, 1, 1), (1, 0, 1)],
    ]
)
# The order of these corners in the 2 triangles, to be visible from the outside only
FACE_TRIANGLES = array(
    [
        (0, 3, 2, 0, 2, 1),
        (0, 2, 3, 0, 1, 2),
        (0, 1, 2, 0, 2, 3),
        (0, 2, 1, 0, 3, 2),
        (0, 1, 2, 0, 2, 3),
        (0, 2, 1, 0, 3, 2),
    ]
)

# The 8 voxels around a face, for a face looking at X, Y or Z. Same order as in `get_ao`:
# the corner number i of the face is between the voxels 8 - 2i, 9 - 2i and 10 - 2i
# (modulo 8). The last one is the voxel in front of the face itself
AROUND = array(
    [
        [(0, 0, -1), (0, -1, -1), (0, -1, 0), (0, -1, 1),
         (0, 0, 1), (0, 1, 1), (0, 1, 0), (0, 1, -1), (0, 0, 0)],
        [(0, 0, -1), (-1, 0, -1), (-1, 0, 0), (-1, 0, 1),
         (0, 0, 1), (1, 0, 1), (1, 0, 0), (1, 0, -1), (0, 0, 0)],
        [(-1, 0, 0), (-1, -1, 0), (0, -1, 0), (1, -1, 0),
         (1, 0, 0), (1, 1, 0), (0, 1, 0), (-1, 1, 0), (0, 0, 0)],
    ]
)
AXIS_X, AXIS_Y, AXIS_Z = 0, 1, 2

SHINING = 240  # Level of the voxels that shine: 4 times the maximum, see `get_lights`


@njit(cache=True)
def get_ao(local_position: vec3, voxels: ndarray, plane: str) -> tuple:
    """
    Calculates the ambient occlusion (AO) values for a voxel based on its position.

    NOTE:
    This function samples the 8 surrounding voxels of a face based on its plane ("X", "Y", or "Z"),
    checks if each neighbor is empty (is_void), and then groups them into four sets of three.
    Each group corresponds to one corner of the face and is used to determine the level of AO to apply for shading.

    Args:
        local_position (vec3): 3D position of the voxel in the chunk
        voxels (ndarray): Voxels of the chunk with their border (see `build_chunk_mesh`)
        plane (str): The plane of the face ("X", "Y", or "Z")

    Returns:
        tuple: Four values representing the ambient occlusion for each corner of the face.
    """
    x, y, z = local_position

    # Determine which set of adjacent voxels to check based on the face's orientation (plane)
    if plane == "Y":
        # AO on horizontal (top/bottom) face — we scan around the XZ plane
        a = is_void((x, y, z - 1), voxels)  # Behind
        b = is_void((x - 1, y, z - 1), voxels)  # Back-left
        c = is_void((x - 1, y, z), voxels)  # Left
        d = is_void((x - 1, y, z + 1), voxels)  # Front-left
        e = is_void((x, y, z + 1), voxels)  # Front
        f = is_void((x + 1, y, z + 1), voxels)  # Front-right
        g = is_void((x + 1, y, z), voxels)  # Right
        h = is_void((x + 1, y, z - 1), voxels)  # Back-right

    elif plane == "X":
        # AO on vertical X face — we scan around the YZ plane
        a = is_void((x, y, z - 1), voxels)  # Behind
        b = is_void((x, y - 1, z - 1), voxels)  # Bottom-back
        c = is_void((x, y - 1, z), voxels)  # Bottom
        d = is_void((x, y - 1, z + 1), voxels)  # Bottom-front
        e = is_void((x, y, z + 1), voxels)  # Front
        f = is_void((x, y + 1, z + 1), voxels)  # Top-front
        g = is_void((x, y + 1, z), voxels)  # Top
        h = is_void((x, y + 1, z - 1), voxels)  # Top-back

    elif plane == "Z":
        # AO on vertical Z face — we scan around the XY plane
        a = is_void((x - 1, y, z), voxels)  # Left
        b = is_void((x - 1, y - 1, z), voxels)  # Bottom-left
        c = is_void((x, y - 1, z), voxels)  # Bottom
        d = is_void((x + 1, y - 1, z), voxels)  # Bottom-right
        e = is_void((x + 1, y, z), voxels)  # Right
        f = is_void((x + 1, y + 1, z), voxels)  # Top-right
        g = is_void((x, y + 1, z), voxels)  # Top
        h = is_void((x - 1, y + 1, z), voxels)  # Top-left

    # FINALLY we have how much ambient occlusion should be applied
    return (a + b + c), (g + h + a), (e + f + g), (c + d + e)


@njit(cache=True)
def get_lights(local_position: tuple, voxels: ndarray, light: tuple, axis: int) -> tuple:
    """
    Calculates the light at the 4 corners of a face, in the same order as `get_ao`. The GPU
    then makes a smooth transition between them.

    Args:
        local_position (tuple): Position of the voxel in front of the face
        voxels (ndarray): Voxels of the chunk with their border (see `build_chunk_mesh`)
        light (tuple): The 2 results of `compute_light`
        axis (int): Direction of the face: AXIS_X, AXIS_Y or AXIS_Z

    Returns:
        tuple: 4 values made of 2 levels: the one of the sky << 8 | the one of the voxels.
               Each one goes from 0 to 240: 4 times the sum of the 4 voxels around
    """
    sky, shining = light
    x, y, z = local_position
    levels = empty((9, 2), dtype="int64")
    is_open = empty(9, dtype="bool")
    for i in range(9):
        dx, dy, dz = AROUND[axis, i]
        voxel_id = voxels[y + dy + 1, z + dz + 1, x + dx + 1]
        is_open[i] = OPACITY[voxel_id] != STOPS
        lx, ly, lz = x + dx + LIGHT_MARGIN, y + dy + LIGHT_MARGIN, z + dz + LIGHT_MARGIN
        levels[i] = sky[ly, lz, lx], shining[ly, lz, lx]

    result = empty(4, dtype="int64")
    for corner in range(4):
        side, diagonal = (8 - 2 * corner) % 8, (9 - 2 * corner) % 8
        other_side = (10 - 2 * corner) % 8
        total_sky, total_shining = levels[8]
        for i in (side, diagonal, other_side):
            # The light doesn't go through a corner, and there is none inside the ground
            is_hidden = i == diagonal and not (is_open[side] or is_open[other_side])
            source = i if is_open[i] and not is_hidden else 8
            total_sky += levels[source, 0]
            total_shining += levels[source, 1]
        result[corner] = (total_sky * 4) << 8 | (total_shining * 4)
    return result[0], result[1], result[2], result[3]


@njit(cache=True)
def pack_data(
    x: int,
    y: int,
    z: int,
    voxel_id: int,
    face_id: int,
    ao_id: int,
    flip_id: int,
    light: int,
) -> int:
    """
    Packs everything about a vertex into a single 64-bit integer. The GPU reads it as 2
    numbers of 32 bits: the light is the second one, and the first one is described below.

    This function compresses the following values into a compact form:
    - x, y, z: the voxel's position within the chunk (each uses 6 bits)
    - voxel_id: the ID representing the type of the voxel (8 bits)
    - face_id: which face is being represented (e.g., top, bottom, side) (3 bits)
    - ao_id: ambient occlusion level (2 bits)
    - flip_id: whether the face is flipped or not for shading consistency (1 bit)

    The layout in the final 32-bit packed value is:
        [ x:6 | y:6 | z:6 | voxel_id:8 | face_id:3 | ao_id:2 | flip_id:1 ]

    Args:
        x (int): X position in the chunk (0-63)
        y (int): Y position in the chunk (0-63)
        z (int): Z position in the chunk (0-63)
        voxel_id (int): Voxel type ID (0-255)
        face_id (int): Face index (0-7)
        ao_id (int): AO shading value (0-3)
        flip_id (int): Whether to flip the face's shading (0 or 1)
        light (int): Levels of light (see `get_lights`), and the shape of the torches
                     (see `add_torch`)

    Returns:
        int: A 64-bit integer encoding all the above values.
    """
    a, b, c, d, e, f, g = x, y, z, voxel_id, face_id, ao_id, flip_id

    # bit widths for each component
    b_bit, c_bit, d_bit, e_bit, f_bit, g_bit = 6, 6, 8, 3, 2, 1

    # Compute bit shifts needed to position each value correctly
    fg_bit = f_bit + g_bit         # 2 + 1 = 3
    efg_bit = e_bit + fg_bit       # 3 + 3 = 6
    defg_bit = d_bit + efg_bit     # 8 + 6 = 14
    cdefg_bit = c_bit + defg_bit   # 6 + 14 = 20
    bcdefg_bit = b_bit + cdefg_bit # 6 + 20 = 26

    # Pack values using bitwise shifts and ORs to compress into one integer
    packed_data = (
        light << 32      |  # The second number
        a << bcdefg_bit |   # x shifted to highest position
        b << cdefg_bit   |  # y shifted to 2nd highest position
        c << defg_bit    |  # z shifted after y
        d << efg_bit     |  # voxel_id
        e << fg_bit      |  # face_id
        f << g_bit       |  # ao_id
        g                 # flip_id at the least significant bit
    )

    return packed_data


@njit(cache=True)
def is_void(local_position: tuple, voxels: ndarray) -> bool:
    """
    Checks if we can see through the voxel at the given position (air, water, plant)

    Args:
        local_position (tuple): 3D position in the chunk, from -1 to CHUNK_SIZE:
                                -1 and CHUNK_SIZE are voxels of the neighboring chunks
        voxels (ndarray): Voxels of the chunk with their border (see `build_chunk_mesh`)

    Returns:
        bool: True if we can see through the voxel, False otherwise
    """
    x, y, z = local_position

    # + 1 because of the border
    voxel_id = voxels[y + 1, z + 1, x + 1]
    return voxel_id == 0 or (voxel_id >= FIRST_NON_SOLID and voxel_id != WOOL)


@njit(cache=True)
def add_data(vertex_data: ndarray, index: int, *vertices: tuple) -> int:
    """
    Adds vertex data to the vertex_data array

    Args:
        vertex_data (ndarray): array to store vertex data
        index (int): current index in the `vertex_data` array

    Returns:
        int: updated index in the `vertex_data` array
    """
    for vertex in vertices:
        vertex_data[index] = vertex
        index += 1
    return index


@njit(cache=True)
def get_water_height(x: int, y: int, z: int, voxels: ndarray) -> int:
    """
    Height of the water at the corner of a voxel, from 0 to 8 (= the full voxel).

    It's the highest of the 4 voxels around the corner. They all find the same result, so
    the surface has slopes and no holes.
    """
    height = 1
    for dx in (-1, 0):
        for dz in (-1, 0):
            voxel_id = voxels[y + 1, z + dz + 1, x + dx + 1]
            if not WATER <= voxel_id < FIRST_PLANT:
                continue
            if WATER <= voxels[y + 2, z + dz + 1, x + dx + 1] < FIRST_PLANT:
                return 8  # It falls from above
            height = max(height, 7 - (voxel_id - WATER))
    return height


@njit(cache=True)
def add_water(
    vertex_data: ndarray,
    index: int,
    x: int,
    y: int,
    z: int,
    voxels: ndarray,
    light: tuple,
) -> int:
    """
    Adds the faces of a water voxel that touch the air. The ones against the ground or
    other water voxels are never visible.

    The id of the voxel is not needed: its place in the vertex is used for the height of
    the water (see `get_water_height`).
    """
    heights = empty((2, 2), dtype="int64")
    for cx in range(2):
        for cz in range(2):
            heights[cx, cz] = get_water_height(x + cx, y, z + cz, voxels)
    lights = get_lights((x, y, z), voxels, light, AXIS_Y)

    for face_id in range(6):
        dx, dy, dz = FACE_NEIGHBORS[face_id]
        neighbor = voxels[y + dy + 1, z + dz + 1, x + dx + 1]
        if neighbor != 0 and neighbor < FIRST_PLANT:
            continue
        for corner in (0, 1, 2, 0, 2, 3):
            cx, cy, cz = FACE_CORNERS[face_id, corner]
            # The bottom of the voxel is never moved
            height = heights[cx, cz] if cy else 8
            corner_light = lights[(1 if cz == 0 else 2) if cx else (0 if cz == 0 else 3)]
            vertex_data[index] = pack_data(
                x + cx, y + cy, z + cz, height, face_id, 3, 0, corner_light
            )
            index += 1
    return index


@njit(cache=True)
def add_plant(
    vertex_data: ndarray, index: int, x: int, y: int, z: int, voxel_id: int, light: int
) -> int:
    """
    Adds a plant: 2 vertical squares crossing each other, along the diagonals of the
    voxel. Each one is added twice, in opposite directions, to be visible from both sides.
    """
    for x0, z0, x1, z1 in ((0, 0, 1, 1), (1, 1, 0, 0), (1, 0, 0, 1), (0, 1, 1, 0)):
        # face_id 6 is for plants: no shading
        v0 = pack_data(x + x0, y, z + z0, voxel_id, 6, 3, 0, light)
        v1 = pack_data(x + x0, y + 1, z + z0, voxel_id, 6, 3, 0, light)
        v2 = pack_data(x + x1, y + 1, z + z1, voxel_id, 6, 3, 0, light)
        v3 = pack_data(x + x1, y, z + z1, voxel_id, 6, 3, 0, light)
        index = add_data(vertex_data, index, v0, v1, v2, v0, v2, v3)
    return index


@njit(cache=True)
def add_torch(
    vertex_data: ndarray, index: int, x: int, y: int, z: int, voxels: ndarray, light: int
) -> int:
    """
    Adds a torch: a thin box. The positions of the vertices are whole numbers, so this adds
    the faces of a full voxel, and chunk.vert moves them closer to the center.

    A torch needs a voxel under it. If there is none, it leans on a wall, and the shader
    has to know which one: it's written after the light.
    """
    lean = 0
    if is_void((x, y - 1, z), voxels):
        for face_id in range(2, 6):
            dx, dy, dz = FACE_NEIGHBORS[face_id]
            if not is_void((x + dx, y, z + dz), voxels):
                lean = face_id
                break

    for face_id in range(6):
        for corner in FACE_TRIANGLES[face_id]:
            cx, cy, cz = FACE_CORNERS[face_id, corner]
            shape = lean << 16 | cy << 19  # Is it at the top? It's further from the wall
            vertex_data[index] = pack_data(
                x + cx, y + cy, z + cz, TORCH, face_id, 3, 0, light | shape
            )
            index += 1
    return index


@njit(cache=True)
def get_chest_tile(face_id: int, facing: int, part: int, join: int) -> int:
    """
    Returns the image to use on a face of a chest. They are after the other textures, 3 on
    each line: see `chest` in tools/make_textures.py.

    Args:
        facing (int): The face that is the front
        part (int): 0 for a small chest, 1 or 2 for the left or right half of a large one
        join (int): The face that touches the other half, or -1
    """
    if face_id == 0:
        return 2 if part == 0 else (8, 9, 11, 10)[join - 2]
    if face_id == 1:
        if part == 0:
            return 0
        # Seen from below, +X and -X are reversed
        return (9, 8, 11, 10)[join - 2]
    if face_id == facing:
        return (1, 4, 5)[part]
    if face_id == facing ^ 1:  # The back, seen from behind: left and right are reversed
        return (3, 7, 6)[part]
    return 3


@njit(cache=True)
def add_chest(
    vertex_data: ndarray, index: int, x: int, y: int, z: int, voxel_id: int, light: int
) -> int:
    """
    Adds a chest. As for the torches, these are the faces of a full voxel, and the shader makes
    it smaller (see shapes.glsl). After the light, there are: the image (4 bits), the corner
    of the voxel (3 bits), and if it has to move along X and Z (2 bits).
    """
    facing, part = 2 + (voxel_id - CHEST) // 3, (voxel_id - CHEST) % 3
    join = -1
    if part:
        # The right of the chest (see `get_right` in srcs/chests.py), or its left
        right = (4, 5, 3, 2)[facing - 2]
        join = right if part == 1 else right ^ 1

    for face_id in range(6):
        if face_id == join:
            continue  # Between the 2 halves
        tile = get_chest_tile(face_id, facing, part, join)
        for corner in FACE_TRIANGLES[face_id]:
            cx, cy, cz = FACE_CORNERS[face_id, corner]
            move_x = int(join != (2 if cx else 3))
            move_z = int(join != (5 if cz else 4))
            shape = tile | cx << 4 | cy << 5 | cz << 6 | move_x << 7 | move_z << 8
            vertex_data[index] = pack_data(
                x + cx, y + cy, z + cz, voxel_id, face_id, 3, 0, light | shape << 16
            )
            index += 1
    return index


@njit(cache=True)
def get_furniture_tile(voxel_id: int, face_id: int) -> tuple:
    """
    Returns the image to use on a face of a door, a bed or a furnace, or -1 if it's never
    visible, and how many times it's turned by 90 degrees. The images are after the ones of the
    chests: see `furniture` in tools/make_textures.py.
    """
    if voxel_id >= FURNACE:
        facing, is_lit = 2 + (voxel_id - FURNACE) // 2, (voxel_id - FURNACE) % 2
        if face_id < 2:
            return 11, 0
        return (8 + is_lit if face_id == facing else 10), 0

    if voxel_id >= BED:
        facing, is_head = 2 + (voxel_id - BED) // 2, (voxel_id - BED) % 2
        if face_id == 0:
            return 4 + is_head, (3, 1, 2, 0)[facing - 2]
        if face_id == 1:
            return 3, 0
        # Between the 2 halves
        if face_id == (facing ^ 1 if is_head else facing):
            return -1, 0
        return 6 + is_head, 0

    facing, state = 2 + (voxel_id - DOOR) // 4, (voxel_id - DOOR) % 4
    is_open, is_top = state >= 2, state % 2
    if face_id == (1 if is_top else 0):
        return -1, 0  # Between the 2 halves
    right = RIGHTS[facing - 2]
    # The outside of the door, that has its handle on the left. It turns when it opens
    outside = right ^ 1 if is_open else facing
    if face_id == outside:
        return (2 if is_top else 0), 0
    if face_id == outside ^ 1:
        return (2 if is_top else 1), 0
    return 3, 0


@njit(cache=True)
def add_furniture(
    vertex_data: ndarray, index: int, x: int, y: int, z: int, voxel_id: int, light: int
) -> int:
    """
    Adds a door, a bed or a furnace: the box of objects/shapes.py. The positions of the vertices
    are whole numbers, so what is missing is after the light: 4 bits for each axis, in pixels,
    then the image (4 bits).
    """
    box = BOX_ARRAY[voxel_id]
    for face_id in range(6):
        tile, turns = get_furniture_tile(voxel_id, face_id)
        if tile == -1:
            continue
        # Only the front of a furnace shines
        level = SHINING | light if tile == 9 else light
        for corner in FACE_TRIANGLES[face_id]:
            cx, cy, cz = FACE_CORNERS[face_id, (corner + turns) % 4]
            px, py, pz = box[cx * 3], box[1 + cy * 3], box[2 + cz * 3]
            shape = px % 16 | (py % 16) << 4 | (pz % 16) << 8 | tile << 12
            vertex_data[index] = pack_data(
                x + px // 16,
                y + py // 16,
                z + pz // 16,
                voxel_id,
                face_id,
                3,
                0,
                level | shape << 16,
            )
            index += 1
    return index


@njit(cache=True)
def group_by_face(vertex_data: ndarray) -> tuple:
    """
    Sorts the squares (6 vertices) by face_id: all the top faces, then all the bottom
    ones... When rendering, the faces that look away from the player can then be skipped.

    Returns:
        tuple: the sorted vertices, and where each face_id (0 to 6) starts. The last
               value is the end of the vertices.
    """
    starts = zeros(8, dtype="int64")
    for i in range(0, len(vertex_data), 6):
        starts[((vertex_data[i] >> 3) & 7) + 1] += 6
    for face_id in range(7):
        starts[face_id + 1] += starts[face_id]

    result = empty(len(vertex_data), dtype="int64")
    next_index = starts.copy()
    for i in range(0, len(vertex_data), 6):
        face_id = (vertex_data[i] >> 3) & 7
        for j in range(6):
            result[next_index[face_id] + j] = vertex_data[i + j]
        next_index[face_id] += 6
    return result, starts


# nogil: lets the other threads run during this function (it's called by the workers)
@njit(nogil=True, cache=True)
def build_chunk_mesh(surroundings: ndarray) -> tuple:
    """
    Builds vertex data for a chunk mesh.

    Each face is made of 2 triangles (6 vertices).
    Each vertex is a single 64-bit integer (see `pack_data`).

    Args:
        surroundings (ndarray): 3D array [y, z, x] of the chunk's voxels, with the ones
                                of the neighboring chunks that can give it some light
                                (see `World.get_surroundings`)

    Returns:
        tuple: vertex data of the chunk, vertex data of its water, where each face_id
               starts in the first one (see `group_by_face`), and the light of each voxel
               (sky << 4 | voxels). The water is separate because it's transparent: it has
               to be drawn after the rest
    """
    light = compute_light(surroundings)
    # Here, only a border of 1 voxel is needed: to hide the faces and compute the AO
    inside = slice(LIGHT_MARGIN - 1, LIGHT_MARGIN + CHUNK_SIZE + 1)
    voxels = surroundings[inside, inside, inside].copy()

    # Well, here; the maximum number of visible faces is 3,
    # and each face is built from 2 triangles with 3 vertices each,
    # so 3 * 2 * 3 = 18 vertices per voxel.
    # Allocate a large enough buffer to hold the maximum number of vertices (overestimation)
    vertex_data = empty(CHUNK_VOLUME * 18, dtype="int64")
    index = 0
    water_data = empty(CHUNK_VOLUME * 18, dtype="int64")
    water_index = 0

    for x in range(CHUNK_SIZE):
        for y in range(CHUNK_SIZE):
            for z in range(CHUNK_SIZE):
                voxel_id = voxels[y + 1, z + 1, x + 1]
                if not voxel_id:
                    continue  # Skip empty voxels

                if FIRST_NON_SOLID <= voxel_id < FIRST_PLANT:
                    water_index = add_water(
                        water_data, water_index, x, y, z, voxels, light
                    )
                    continue
                if voxel_id >= FIRST_PLANT and voxel_id != WOOL:
                    # The light of its own voxel, everywhere
                    lx, ly, lz = x + LIGHT_MARGIN, y + LIGHT_MARGIN, z + LIGHT_MARGIN
                    level = int64(light[0][ly, lz, lx]) << 12  # 4 bits from 15 to 240
                    if EMISSION[voxel_id] and voxel_id < FURNACE:
                        level |= SHINING
                    else:
                        level |= int64(light[1][ly, lz, lx]) << 4
                    if voxel_id == TORCH:
                        index = add_torch(vertex_data, index, x, y, z, voxels, level)
                    elif CHEST <= voxel_id <= LAST_CHEST:
                        index = add_chest(vertex_data, index, x, y, z, voxel_id, level)
                    elif voxel_id >= DOOR:
                        index = add_furniture(vertex_data, index, x, y, z, voxel_id, level)
                    else:
                        index = add_plant(vertex_data, index, x, y, z, voxel_id, level)
                    continue
                shining = SHINING if EMISSION[voxel_id] else 0

                # Check and add mesh data for each of the 6 faces
                # If the neighboring voxel is void (air), the face is visible

                # To solve the problem of AO being higher on the opposite side,
                # we flip the face if the AO is higher on the opposite side

                # Top face (+y)
                if is_void((x, y + 1, z), voxels):
                    ao = get_ao((x, y + 1, z), voxels, "Y")
                    lights = get_lights((x, y + 1, z), voxels, light, AXIS_Y)
                    flip_id = ao[1] + ao[3] > ao[0] + ao[2]

                    v0 = pack_data(x, y + 1, z, voxel_id, 0, ao[0], flip_id, lights[0] | shining)
                    v1 = pack_data(x + 1, y + 1, z, voxel_id, 0, ao[1], flip_id, lights[1] | shining)
                    v2 = pack_data(x + 1, y + 1, z + 1, voxel_id, 0, ao[2], flip_id, lights[2] | shining)
                    v3 = pack_data(x, y + 1, z + 1, voxel_id, 0, ao[3], flip_id, lights[3] | shining)

                    if flip_id:
                        index = add_data(vertex_data, index, v1, v0, v3, v1, v3, v2)
                    else:
                        index = add_data(vertex_data, index, v0, v3, v2, v0, v2, v1)

                # Bottom face (-y)
                if is_void((x, y - 1, z), voxels):
                    ao = get_ao((x, y - 1, z), voxels, "Y")
                    lights = get_lights((x, y - 1, z), voxels, light, AXIS_Y)
                    flip_id = ao[1] + ao[3] > ao[0] + ao[2]

                    v0 = pack_data(x, y, z, voxel_id, 1, ao[0], flip_id, lights[0] | shining)
                    v1 = pack_data(x + 1, y, z, voxel_id, 1, ao[1], flip_id, lights[1] | shining)
                    v2 = pack_data(x + 1, y, z + 1, voxel_id, 1, ao[2], flip_id, lights[2] | shining)
                    v3 = pack_data(x, y, z + 1, voxel_id, 1, ao[3], flip_id, lights[3] | shining)

                    if flip_id:
                        index = add_data(vertex_data, index, v1, v3, v0, v1, v2, v3)
                    else:
                        index = add_data(vertex_data, index, v0, v2, v3, v0, v1, v2)

                # Right face (+x)
                if is_void((x + 1, y, z), voxels):
                    ao = get_ao((x + 1, y, z), voxels, "X")
                    lights = get_lights((x + 1, y, z), voxels, light, AXIS_X)
                    flip_id = ao[1] + ao[3] > ao[0] + ao[2]

                    v0 = pack_data(x + 1, y, z, voxel_id, 2, ao[0], flip_id, lights[0] | shining)
                    v1 = pack_data(x + 1, y + 1, z, voxel_id, 2, ao[1], flip_id, lights[1] | shining)
                    v2 = pack_data(x + 1, y + 1, z + 1, voxel_id, 2, ao[2], flip_id, lights[2] | shining)
                    v3 = pack_data(x + 1, y, z + 1, voxel_id, 2, ao[3], flip_id, lights[3] | shining)

                    if flip_id:
                        index = add_data(vertex_data, index, v3, v0, v1, v3, v1, v2)
                    else:
                        index = add_data(vertex_data, index, v0, v1, v2, v0, v2, v3)

                # Left face (-x)
                if is_void((x - 1, y, z), voxels):
                    ao = get_ao((x - 1, y, z), voxels, "X")
                    lights = get_lights((x - 1, y, z), voxels, light, AXIS_X)
                    flip_id = ao[1] + ao[3] > ao[0] + ao[2]

                    v0 = pack_data(x, y, z, voxel_id, 3, ao[0], flip_id, lights[0] | shining)
                    v1 = pack_data(x, y + 1, z, voxel_id, 3, ao[1], flip_id, lights[1] | shining)
                    v2 = pack_data(x, y + 1, z + 1, voxel_id, 3, ao[2], flip_id, lights[2] | shining)
                    v3 = pack_data(x, y, z + 1, voxel_id, 3, ao[3], flip_id, lights[3] | shining)

                    if flip_id:
                        index = add_data(vertex_data, index, v3, v1, v0, v3, v2, v1)
                    else:
                        index = add_data(vertex_data, index, v0, v2, v1, v0, v3, v2)

                # Back face (-z)
                if is_void((x, y, z - 1), voxels):
                    ao = get_ao((x, y, z - 1), voxels, "Z")
                    lights = get_lights((x, y, z - 1), voxels, light, AXIS_Z)
                    flip_id = ao[1] + ao[3] > ao[0] + ao[2]

                    v0 = pack_data(x, y, z, voxel_id, 4, ao[0], flip_id, lights[0] | shining)
                    v1 = pack_data(x, y + 1, z, voxel_id, 4, ao[1], flip_id, lights[1] | shining)
                    v2 = pack_data(x + 1, y + 1, z, voxel_id, 4, ao[2], flip_id, lights[2] | shining)
                    v3 = pack_data(x + 1, y, z, voxel_id, 4, ao[3], flip_id, lights[3] | shining)

                    if flip_id:
                        index = add_data(vertex_data, index, v3, v0, v1, v3, v1, v2)
                    else:
                        index = add_data(vertex_data, index, v0, v1, v2, v0, v2, v3)

                # Front face (+z)
                if is_void((x, y, z + 1), voxels):
                    ao = get_ao((x, y, z + 1), voxels, "Z")
                    lights = get_lights((x, y, z + 1), voxels, light, AXIS_Z)
                    flip_id = ao[1] + ao[3] > ao[0] + ao[2]

                    v0 = pack_data(x, y, z + 1, voxel_id, 5, ao[0], flip_id, lights[0] | shining)
                    v1 = pack_data(x, y + 1, z + 1, voxel_id, 5, ao[1], flip_id, lights[1] | shining)
                    v2 = pack_data(x + 1, y + 1, z + 1, voxel_id, 5, ao[2], flip_id, lights[2] | shining)
                    v3 = pack_data(x + 1, y, z + 1, voxel_id, 5, ao[3], flip_id, lights[3] | shining)

                    if flip_id:
                        index = add_data(vertex_data, index, v3, v1, v0, v3, v2, v1)
                    else:
                        index = add_data(vertex_data, index, v0, v2, v1, v0, v3, v2)

    # Return only the portion of the vertex data array that was filled
    # copy() lets the big buffers be freed now, instead of when the mesh is uploaded
    vertices, face_starts = group_by_face(vertex_data[:index])
    inside = slice(LIGHT_MARGIN, LIGHT_MARGIN + CHUNK_SIZE)
    levels = light[0][inside, inside, inside] << 4 | light[1][inside, inside, inside]
    return (
        vertices,
        water_data[:water_index].copy(),
        face_starts,
        levels.astype("uint8").ravel(),
    )
