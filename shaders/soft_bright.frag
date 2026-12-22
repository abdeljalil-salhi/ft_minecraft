#version 330 core

// Keeps what is bright. The image is 8 times smaller: each pixel is the average of 8x8 others

layout (location = 0) out vec4 fragColor;

in vec2 uv;

uniform sampler2D unit_photo;

void main()
{
    vec2 pixel = 1.0 / vec2(textureSize(unit_photo, 0));
    vec3 total = vec3(0.0);
    // Between 4 pixels, the GPU already returns their average: 4x4 points are enough
    for (int x = -3; x <= 3; x += 2)
        for (int y = -3; y <= 3; y += 2)
            total += max(texture(unit_photo, uv + vec2(x, y) * pixel).rgb - 0.55, 0.0);
    fragColor = vec4(total / 16.0, 1.0);
}
