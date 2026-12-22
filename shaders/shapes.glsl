// Added to the vertex shaders that contain "#include shapes.glsl" (see srcs/shader.py)

// Makes a chest from a full voxel: 1 pixel less on each side, and 2 less at the top. See
// `add_chest` in meshes/chunk_mesh_builder.py for the bits
vec3 get_chest_position(vec3 position, uint light)
{
    vec3 corner = vec3((light >> 20u) & 1u, (light >> 21u) & 1u, (light >> 22u) & 1u);
    // The 2 halves of a large chest touch each other
    vec3 moves = vec3((light >> 23u) & 1u, corner.y * 2.0, (light >> 24u) & 1u);
    return position + (1.0 - 2.0 * corner) * moves / 16.0;
}

// Doors, beds and furnaces: the pixels missing in the whole numbers of the position. See
// `add_furniture` in meshes/chunk_mesh_builder.py for the bits
vec3 get_furniture_position(vec3 position, uint light)
{
    return position + vec3((light >> 16u) & 15u, (light >> 20u) & 15u, (light >> 24u) & 15u) / 16.0;
}

vec3 get_shape_position(vec3 position, int voxel_id, uint light)
{
    if (voxel_id >= DOOR_ID)
        return get_furniture_position(position, light);
    if (voxel_id >= CHEST_ID && voxel_id != WOOL_ID)
        return get_chest_position(position, light);
    return position;
}
