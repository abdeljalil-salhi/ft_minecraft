#version 330 core

uniform sampler2DArray unit_texture_array;

in vec2 uv;
flat in int voxel_id;

const int FIRST_PLANT = 52;  // See objects/texturing.py

void main()
{
    // Only the depth is written. The plants need the shape of their texture
    if (voxel_id >= FIRST_PLANT && voxel_id < CHEST_ID &&
        texture(unit_texture_array, vec3(uv.x / 3.0 + 1.0 / 3.0, uv.y, voxel_id)).a < 0.5)
        discard;
}
