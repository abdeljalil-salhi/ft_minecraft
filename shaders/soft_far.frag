#version 330 core

// Keeps what is far. Without this, the close objects would leave a halo around them

layout (location = 0) out vec4 fragColor;

in vec2 uv;

uniform sampler2D unit_photo;

#include distance.glsl

void main()
{
    // The weight of the pixel is kept too, to divide by the total after the blur
    float weight = get_blur(uv) + 0.001;
    fragColor = vec4(texture(unit_photo, uv).rgb * weight, weight);
}
