#version 330 core

// Same format as the chunks (see chunk.vert), but only the position and face are used
layout (location = 0) in uint packed_data;
layout (location = 1) in uint light;

uniform mat4 matrix_projection;                 // Projection matrix (perspective)
uniform mat4 matrix_view;                       // View matrix (camera)
uniform mat4 matrix_model;                      // Position of the chunk

out vec2 light_levels;                          // Of the sky, and of the voxels that shine
out vec3 relative_position;                     // From the camera
out vec2 uv;                                    // Pass texture coordinates to fragment shader

void main(void)
{
    vec3 position = vec3(
        packed_data >> 26u,
        (packed_data >> 20u) & 63u,
        (packed_data >> 14u) & 63u
    );
    uint face_id = (packed_data >> 3u) & 7u;

    // One texture per voxel, along the 2 axes of the face
    if (face_id < 2u)
        uv = position.xz;
    else if (face_id < 4u)
        uv = position.zy;
    else
        uv = position.xy;

    light_levels = vec2((light >> 8u) & 255u, light & 255u) / 240.0;

    // Height of the water (see `get_water_height`)
    position.y -= 1.0 - float((packed_data >> 6u) & 255u) / 8.0;

    relative_position = (matrix_model * vec4(position, 1.0)).xyz;
    gl_Position = matrix_projection * matrix_view * vec4(relative_position, 1.0);
}
