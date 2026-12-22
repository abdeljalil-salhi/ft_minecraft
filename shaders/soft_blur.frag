#version 330 core

// Each pixel becomes the average of its neighbors, on a line or on a column. The closest ones
// count more (gaussian blur)

layout (location = 0) out vec4 fragColor;

uniform sampler2D unit_image;
uniform ivec2 direction;  // (1, 0) or (0, 1)
uniform float size;
uniform int reach;        // Further than that, they don't count

void main()
{
    ivec2 last = textureSize(unit_image, 0) - 1;
    vec4 color = vec4(0.0);
    float total = 0.0;
    for (int i = -reach; i <= reach; i++)
    {
        float weight = exp(-float(i * i) / (2.0 * size * size));
        ivec2 position = clamp(ivec2(gl_FragCoord.xy) + i * direction, ivec2(0), last);
        color += texelFetch(unit_image, position, 0) * weight;
        total += weight;
    }
    fragColor = color / total;
}
