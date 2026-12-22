#version 330 core

// The last step of srcs/soft_image.py

layout (location = 0) out vec4 fragColor;

in vec2 uv;

uniform sampler2D unit_photo;
uniform sampler2D unit_soft;  // What is far, blurred
uniform sampler2D unit_glow;  // What is bright, blurred
uniform float glow_strength;
uniform vec3 warmth;

#include distance.glsl

void main()
{
    vec3 color = texture(unit_photo, uv).rgb;
    vec4 soft = texture(unit_soft, uv);
    vec3 blurred = mix(color, soft.rgb / soft.a, get_blur(uv));
    // In the sky, the stars would disappear: what is brighter than around stays sharp
    bool is_sky = texture(unit_depth, uv).r == 1.0;
    color = is_sky ? max(color, blurred) : blurred;
    // What is bright shines on what is around, without going over 1
    color = 1.0 - (1.0 - color) * (1.0 - 2.0 * glow_strength * texture(unit_glow, uv).rgb);
    // Multiplies the dark colors, but never goes over 1: the blue sky stays blue
    fragColor = vec4(1.0 - pow(1.0 - color, warmth), 1.0);
}
