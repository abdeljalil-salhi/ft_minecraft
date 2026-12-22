#version 330 core

// Same format as entity.vert, but only the position is needed
layout (location = 0) in vec3 in_position;
layout (location = 3) in mat4 in_model;

uniform mat4 matrix_light;

void main()
{
    gl_Position = matrix_light * in_model * vec4(in_position, 1.0);
}
