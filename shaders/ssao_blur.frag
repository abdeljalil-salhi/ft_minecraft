#version 330 core

// Average of 4x4 pixels: the size of the noise in ssao.frag

layout (location = 0) out vec4 fragColor;

uniform sampler2D unit_ssao;

void main()
{
    ivec2 last = textureSize(unit_ssao, 0) - 1;
    float total = 0.0;
    for (int x = -2; x < 2; x++)
        for (int y = -2; y < 2; y++)
            total += texelFetch(unit_ssao, clamp(ivec2(gl_FragCoord.xy) + ivec2(x, y), ivec2(0), last), 0).r;
    fragColor = vec4(vec3(total / 16.0), 1.0);
}
