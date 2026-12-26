#version 330 core

// Makes the edges smoother (FXAA). Without it, a line that is almost horizontal looks like
// stairs. For each pixel:
//     1. Is there an edge? Only if its brightness is very different from its neighbors
//     2. Is it horizontal or vertical, and on which side of the pixel?
//     3. Follow the edge on both sides, to find where this step of the stairs ends
//     4. The closer the end is, the more the color of the other side is mixed

layout (location = 0) out vec4 fragColor;

in vec2 uv;

uniform sampler2D unit_color;

const float MIN_CONTRAST = 0.04;       // Under that, nobody sees the edge
const float RELATIVE_CONTRAST = 0.12;  // Compared to the brightest neighbor
const float SMALL_DETAILS = 0.5;       // How much the isolated pixels are mixed: 0 to 1
const int STEPS = 10;                  // Along the edge
// In pixels: larger and larger, to go far without reading everything
const float step_sizes[STEPS] = float[STEPS](1.0, 1.0, 1.0, 1.0, 1.5, 2.0, 2.0, 2.0, 4.0, 8.0);

float get_brightness(vec2 position)
{
    return dot(texture(unit_color, position).rgb, vec3(0.299, 0.587, 0.114));
}

void main()
{
    vec2 pixel = 1.0 / vec2(textureSize(unit_color, 0));
    fragColor = vec4(texture(unit_color, uv).rgb, 1.0);

    // 1. The neighbors
    float center = get_brightness(uv);
    float up = get_brightness(uv + vec2(0, 1) * pixel);
    float down = get_brightness(uv - vec2(0, 1) * pixel);
    float right = get_brightness(uv + vec2(1, 0) * pixel);
    float left = get_brightness(uv - vec2(1, 0) * pixel);
    float highest = max(center, max(max(up, down), max(left, right)));
    float lowest = min(center, min(min(up, down), min(left, right)));
    float contrast = highest - lowest;
    if (contrast < max(MIN_CONTRAST, highest * RELATIVE_CONTRAST))
        return;

    // 2. The direction: where the brightness changes the most
    float up_right = get_brightness(uv + vec2(1, 1) * pixel);
    float up_left = get_brightness(uv + vec2(-1, 1) * pixel);
    float down_right = get_brightness(uv + vec2(1, -1) * pixel);
    float down_left = get_brightness(uv + vec2(-1, -1) * pixel);
    float vertical_change = 2.0 * abs(up + down - 2.0 * center)
        + abs(up_right + down_right - 2.0 * right) + abs(up_left + down_left - 2.0 * left);
    float horizontal_change = 2.0 * abs(left + right - 2.0 * center)
        + abs(up_right + up_left - 2.0 * up) + abs(down_right + down_left - 2.0 * down);
    bool is_horizontal = vertical_change >= horizontal_change;

    // `across` goes to the other side of the edge, and `along` follows it
    vec2 across = is_horizontal ? vec2(0.0, pixel.y) : vec2(pixel.x, 0.0);
    vec2 along = is_horizontal ? vec2(pixel.x, 0.0) : vec2(0.0, pixel.y);
    float after = is_horizontal ? up : right;
    float before = is_horizontal ? down : left;
    float other = after;
    if (abs(before - center) > abs(after - center))
    {
        across = -across;
        other = before;
    }
    float change = abs(other - center);

    // 3. Exactly between the 2 sides, the GPU gives their average. At the end of the step,
    // it's not the same average anymore
    float average = (center + other) / 2.0;
    vec2 start = uv + across / 2.0;
    float distances[2] = float[2](0.0, 0.0);
    float differences[2] = float[2](0.0, 0.0);
    for (int side = 0; side < 2; side++)
        for (int i = 0; i < STEPS; i++)
        {
            distances[side] += step_sizes[i];
            vec2 position = start + along * distances[side] * (side == 0 ? 1.0 : -1.0);
            differences[side] = get_brightness(position) - average;
            if (abs(differences[side]) >= change / 4.0)
                break;
        }

    // 4. Half of the other color at the end of the step, and nothing in its middle. Only on
    // one side of the edge: else both would exchange their colors
    int closest = distances[0] < distances[1] ? 0 : 1;
    float amount = 0.0;
    if ((differences[closest] < 0.0) != (center < average))
        amount = 0.5 - distances[closest] / (distances[0] + distances[1]);

    // A pixel alone has no edge to follow: it's compared to the average around it
    float around = (2.0 * (up + down + left + right) + up_right + up_left + down_right + down_left) / 12.0;
    float detail = smoothstep(0.0, 1.0, clamp(abs(around - center) / contrast, 0.0, 1.0));
    amount = max(amount, detail * detail * SMALL_DETAILS);

    fragColor.rgb = texture(unit_color, uv + across * amount).rgb;
}
