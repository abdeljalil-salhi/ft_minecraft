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
