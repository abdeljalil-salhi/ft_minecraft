#version 330 core

// Same format as chunk.vert
layout (location = 0) in uint packed_data;
layout (location = 1) in uint light;

uniform mat4 matrix_light;
uniform vec3 offset;  // Position of the chunk from the center of the shadow map

out vec2 uv;
flat out int voxel_id;

const vec2 plant_uv[6] = vec2[6](
    vec2(0.0, 1.0), vec2(0.0, 0.0), vec2(1.0, 0.0),
    vec2(0.0, 1.0), vec2(1.0, 0.0), vec2(1.0, 1.0)
);

#include shapes.glsl

void main()
{
    vec3 position = vec3(
        packed_data >> 26u,
        (packed_data >> 20u) & 63u,
        (packed_data >> 14u) & 63u
    );
    voxel_id = int((packed_data >> 6u) & 255u);
    if (voxel_id >= CHEST_ID)
        position = get_chest_position(position, light);
    uv = plant_uv[gl_VertexID % 6];
    gl_Position = matrix_light * vec4(position + offset, 1.0);
    // A torch gives light, and doesn't have any shadow: put it out of the map
    if (voxel_id == TORCH_ID)
        gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
}
