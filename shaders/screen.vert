#version 330 core

// A triangle covering the whole screen, for the effects applied to each pixel
layout (location = 0) in vec2 in_position;

out vec2 uv;  // Position on the screen, from 0 to 1

void main()
{
    uv = in_position * 0.5 + 0.5;
    gl_Position = vec4(in_position, 1.0, 1.0);  // As far as possible
}
