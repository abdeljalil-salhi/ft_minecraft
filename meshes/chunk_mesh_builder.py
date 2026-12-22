from numba import njit
from glm import vec3
from numpy import array, empty, ndarray, zeros

from objects.texturing import FIRST_NON_SOLID, FIRST_PLANT, Texture
from settings import CHUNK_SIZE, CHUNK_VOLUME, PADDED_SIZE

WATER = Texture.WATER.value

# For each side of a voxel: the direction of its neighbor, and its 4 corners in order
WATER_NEIGHBORS = array(
    [(0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, -1), (0, 0, 1)]
)
WATER_CORNERS = array(
    [
        [(0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)],
        [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)],
        [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)],
        [(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)],
        [(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)],
        [(0, 0, 1), (0, 1, 1), (1, 1, 1), (1, 0, 1)],
    ]
)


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
def pack_data(
    x: int, y: int, z: int, voxel_id: int, face_id: int, ao_id: int, flip_id: int
) -> tuple:
    """
    Packs multiple voxel face attributes into a single 32-bit integer.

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

    Returns:
        int: A 32-bit integer encoding all the above values.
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
    return voxel_id == 0 or voxel_id >= FIRST_NON_SOLID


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
    vertex_data: ndarray, index: int, x: int, y: int, z: int, voxels: ndarray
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

    for face_id in range(6):
        dx, dy, dz = WATER_NEIGHBORS[face_id]
        neighbor = voxels[y + dy + 1, z + dz + 1, x + dx + 1]
        if neighbor != 0 and neighbor < FIRST_PLANT:
            continue
        for corner in (0, 1, 2, 0, 2, 3):
            cx, cy, cz = WATER_CORNERS[face_id, corner]
            # The bottom of the voxel is never moved
            height = heights[cx, cz] if cy else 8
            vertex_data[index] = pack_data(x + cx, y + cy, z + cz, height, face_id, 3, 0)
            index += 1
    return index


@njit(cache=True)
def add_plant(
    vertex_data: ndarray, index: int, x: int, y: int, z: int, voxel_id: int
) -> int:
    """
    Adds a plant: 2 vertical squares crossing each other, along the diagonals of the
    voxel. Each one is added twice, in opposite directions, to be visible from both sides.
    """
    for x0, z0, x1, z1 in ((0, 0, 1, 1), (1, 1, 0, 0), (1, 0, 0, 1), (0, 1, 1, 0)):
        # face_id 6 is for plants: no shading
        v0 = pack_data(x + x0, y, z + z0, voxel_id, 6, 3, 0)
        v1 = pack_data(x + x0, y + 1, z + z0, voxel_id, 6, 3, 0)
        v2 = pack_data(x + x1, y + 1, z + z1, voxel_id, 6, 3, 0)
        v3 = pack_data(x + x1, y, z + z1, voxel_id, 6, 3, 0)
        index = add_data(vertex_data, index, v0, v1, v2, v0, v2, v3)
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

    result = empty(len(vertex_data), dtype="uint32")
    next_index = starts.copy()
    for i in range(0, len(vertex_data), 6):
        face_id = (vertex_data[i] >> 3) & 7
        for j in range(6):
            result[next_index[face_id] + j] = vertex_data[i + j]
        next_index[face_id] += 6
    return result, starts


# nogil: lets the other threads run during this function (it's called by the workers)
@njit(nogil=True, cache=True)
def build_chunk_mesh(voxels: ndarray) -> tuple:
    """
    Builds vertex data for a chunk mesh.

    Each face is made of 2 triangles (6 vertices).
    Each vertex is a single 32-bit integer (see `pack_data`).

    Args:
        voxels (ndarray): 3D array [y, z, x] of the chunk's voxels, with a border of
                          1 voxel copied from the neighboring chunks. The border is
                          needed to hide the faces and compute the AO between chunks

    Returns:
        tuple: vertex data of the chunk, vertex data of its water, and where each face_id
               starts in the first one (see `group_by_face`). The water is separate
               because it's transparent: it has to be drawn after the rest
    """
    # Well, here; the maximum number of visible faces is 3,
    # and each face is built from 2 triangles with 3 vertices each,
    # so 3 * 2 * 3 = 18 vertices per voxel.
    # Allocate a large enough buffer to hold the maximum number of vertices (overestimation)
    vertex_data = empty(CHUNK_VOLUME * 18, dtype="uint32")
    index = 0
    water_data = empty(CHUNK_VOLUME * 18, dtype="uint32")
    water_index = 0

    for x in range(CHUNK_SIZE):
        for y in range(CHUNK_SIZE):
            for z in range(CHUNK_SIZE):
                voxel_id = voxels[y + 1, z + 1, x + 1]
                if not voxel_id:
                    continue  # Skip empty voxels

                if FIRST_NON_SOLID <= voxel_id < FIRST_PLANT:
                    water_index = add_water(water_data, water_index, x, y, z, voxels)
                    continue
                if voxel_id >= FIRST_PLANT:
                    index = add_plant(vertex_data, index, x, y, z, voxel_id)
                    continue

                # Check and add mesh data for each of the 6 faces
                # If the neighboring voxel is void (air), the face is visible

                # To solve the problem of AO being higher on the opposite side,
                # we flip the face if the AO is higher on the opposite side

                # Top face (+y)
                if is_void((x, y + 1, z), voxels):
                    ao = get_ao((x, y + 1, z), voxels, "Y")
                    flip_id = ao[1] + ao[3] > ao[0] + ao[2]

                    v0 = pack_data(x, y + 1, z, voxel_id, 0, ao[0], flip_id)
                    v1 = pack_data(x + 1, y + 1, z, voxel_id, 0, ao[1], flip_id)
                    v2 = pack_data(x + 1, y + 1, z + 1, voxel_id, 0, ao[2], flip_id)
                    v3 = pack_data(x, y + 1, z + 1, voxel_id, 0, ao[3], flip_id)

                    if flip_id:
                        index = add_data(vertex_data, index, v1, v0, v3, v1, v3, v2)
                    else:
                        index = add_data(vertex_data, index, v0, v3, v2, v0, v2, v1)

                # Bottom face (-y)
                if is_void((x, y - 1, z), voxels):
                    ao = get_ao((x, y - 1, z), voxels, "Y")
                    flip_id = ao[1] + ao[3] > ao[0] + ao[2]

                    v0 = pack_data(x, y, z, voxel_id, 1, ao[0], flip_id)
                    v1 = pack_data(x + 1, y, z, voxel_id, 1, ao[1], flip_id)
                    v2 = pack_data(x + 1, y, z + 1, voxel_id, 1, ao[2], flip_id)
                    v3 = pack_data(x, y, z + 1, voxel_id, 1, ao[3], flip_id)

                    if flip_id:
                        index = add_data(vertex_data, index, v1, v3, v0, v1, v2, v3)
                    else:
                        index = add_data(vertex_data, index, v0, v2, v3, v0, v1, v2)

                # Right face (+x)
                if is_void((x + 1, y, z), voxels):
                    ao = get_ao((x + 1, y, z), voxels, "X")
                    flip_id = ao[1] + ao[3] > ao[0] + ao[2]

                    v0 = pack_data(x + 1, y, z, voxel_id, 2, ao[0], flip_id)
                    v1 = pack_data(x + 1, y + 1, z, voxel_id, 2, ao[1], flip_id)
                    v2 = pack_data(x + 1, y + 1, z + 1, voxel_id, 2, ao[2], flip_id)
                    v3 = pack_data(x + 1, y, z + 1, voxel_id, 2, ao[3], flip_id)

                    if flip_id:
                        index = add_data(vertex_data, index, v3, v0, v1, v3, v1, v2)
                    else:
                        index = add_data(vertex_data, index, v0, v1, v2, v0, v2, v3)

                # Left face (-x)
                if is_void((x - 1, y, z), voxels):
                    ao = get_ao((x - 1, y, z), voxels, "X")
                    flip_id = ao[1] + ao[3] > ao[0] + ao[2]

                    v0 = pack_data(x, y, z, voxel_id, 3, ao[0], flip_id)
                    v1 = pack_data(x, y + 1, z, voxel_id, 3, ao[1], flip_id)
                    v2 = pack_data(x, y + 1, z + 1, voxel_id, 3, ao[2], flip_id)
                    v3 = pack_data(x, y, z + 1, voxel_id, 3, ao[3], flip_id)

                    if flip_id:
                        index = add_data(vertex_data, index, v3, v1, v0, v3, v2, v1)
                    else:
                        index = add_data(vertex_data, index, v0, v2, v1, v0, v3, v2)

                # Back face (-z)
                if is_void((x, y, z - 1), voxels):
                    ao = get_ao((x, y, z - 1), voxels, "Z")
                    flip_id = ao[1] + ao[3] > ao[0] + ao[2]

                    v0 = pack_data(x, y, z, voxel_id, 4, ao[0], flip_id)
                    v1 = pack_data(x, y + 1, z, voxel_id, 4, ao[1], flip_id)
                    v2 = pack_data(x + 1, y + 1, z, voxel_id, 4, ao[2], flip_id)
                    v3 = pack_data(x + 1, y, z, voxel_id, 4, ao[3], flip_id)

                    if flip_id:
                        index = add_data(vertex_data, index, v3, v0, v1, v3, v1, v2)
                    else:
                        index = add_data(vertex_data, index, v0, v1, v2, v0, v2, v3)

                # Front face (+z)
                if is_void((x, y, z + 1), voxels):
                    ao = get_ao((x, y, z + 1), voxels, "Z")
                    flip_id = ao[1] + ao[3] > ao[0] + ao[2]

                    v0 = pack_data(x, y, z + 1, voxel_id, 5, ao[0], flip_id)
                    v1 = pack_data(x, y + 1, z + 1, voxel_id, 5, ao[1], flip_id)
                    v2 = pack_data(x + 1, y + 1, z + 1, voxel_id, 5, ao[2], flip_id)
                    v3 = pack_data(x + 1, y, z + 1, voxel_id, 5, ao[3], flip_id)

                    if flip_id:
                        index = add_data(vertex_data, index, v3, v1, v0, v3, v2, v1)
                    else:
                        index = add_data(vertex_data, index, v0, v2, v1, v0, v3, v2)

    # Return only the portion of the vertex data array that was filled
    # copy() lets the big buffers be freed now, instead of when the mesh is uploaded
    vertices, face_starts = group_by_face(vertex_data[:index])
    return vertices, water_data[:water_index].copy(), face_starts
