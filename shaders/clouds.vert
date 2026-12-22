#version 330 core

// Input vertex position from the vertex buffer
// The 4th number is the face: 0 = top, 1 = bottom, 2 = side
layout (location = 0) in vec4 in_position;

// Uniforms (passed in from the CPU side)
uniform mat4 matrix_projection;        // Projection matrix (camera lens)
uniform mat4 matrix_view;              // View matrix (camera position and rotation)
uniform vec2 origin;                   // Cell of the first corner of the cloud square
uniform vec3 camera;                   // Position of the camera
uniform float drift;                   // Distance the clouds have moved since the start
uniform float cloud_scale;             // Scale factor for cloud size/spacing

out float brightness;
out vec3 relative_position;            // From the camera

const float brightnesses[3] = float[3](1.0, 0.8, 0.9);

void main(void)
{
    vec3 position = in_position.xyz;
    brightness = brightnesses[int(in_position.w)];

    // From cloud cells to world position
    position.xz = (position.xz + origin) * cloud_scale;

    // The wind blows along X
    position.x += drift;

    // Relative to the camera, like everything else
    position -= camera;
    relative_position = position;

    // Final position in clip space (applies camera projection)
    gl_Position = matrix_projection * matrix_view * vec4(position, 1.0);
}