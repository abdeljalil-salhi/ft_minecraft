#version 330 core

// Input vertex position from the vertex buffer
layout (location = 0) in vec3 in_position;

// Uniforms (passed in from the CPU side)
uniform mat4 matrix_projection;        // Projection matrix (camera lens)
uniform mat4 matrix_view;              // View matrix (camera position and rotation)
uniform vec2 origin;                   // Cell of the first corner of the cloud square
uniform float drift;                   // Distance the clouds have moved since the start
uniform float cloud_scale;             // Scale factor for cloud size/spacing

void main(void)
{
    vec3 position = vec3(in_position);

    // From cloud cells to world position
    position.xz = (position.xz + origin) * cloud_scale;

    // The wind blows along X
    position.x += drift;

    // Final position in clip space (applies camera projection)
    gl_Position = matrix_projection * matrix_view * vec4(position, 1.0);
}