#version 330 core

layout (location = 0) out vec4 fragColor;

in vec2 uv;
flat in int is_snow;
in float opacity;

uniform vec3 tint;  // Of the light of the sky

void main()
{
    if (is_snow == 1)
        fragColor = vec4(vec3(0.97, 0.98, 1.0) * tint, 0.9 * opacity);
    else  // Transparent at the top of the drop
        fragColor = vec4(vec3(0.62, 0.72, 0.92) * tint, 0.55 * opacity * (1.0 - uv.y));
}
