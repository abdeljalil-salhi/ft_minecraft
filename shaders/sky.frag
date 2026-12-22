#version 330 core

layout (location = 0) out vec4 fragColor;

in vec2 uv;

uniform mat4 inverse_projection;
uniform mat3 inverse_view;
uniform vec3 zenith_color;    // Above us
uniform vec3 sun_position;    // Directions
uniform vec3 moon_position;
uniform float stars;          // 0 = invisible, during the day
uniform float clearness;      // 0 = nothing is visible behind the clouds of the rain

#include horizon.glsl

float hash(vec3 p)
{
    p = fract(p * vec3(0.1031, 0.1130, 0.0973));
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z);
}

// Position on a square object in the sky: between -1 and 1 when it's inside of it
vec2 get_position(vec3 direction, vec3 center, float size)
{
    float depth = dot(direction, center);
    if (depth <= 0.0)
        return vec2(10.0);  // Behind us
    vec3 right = normalize(cross(center, vec3(0.0, 0.0, 1.0)));
    vec3 up = cross(right, center);
    return vec2(dot(direction, right), dot(direction, up)) / (depth * size);
}

bool is_inside(vec2 position)
{
    return max(abs(position.x), abs(position.y)) < 1.0;
}

// The stars are on a big cube, divided in cells. Some cells contain a small square
float get_star(vec3 direction)
{
    // They turn with the sun
    vec3 right = normalize(cross(sun_position, vec3(0.0, 0.0, 1.0)));
    vec3 p = vec3(dot(direction, sun_position), dot(direction, right), dot(direction, cross(right, sun_position)));

    vec3 size = abs(p);
    vec3 cell;  // Position on the face, and number of the face
    if (size.x > size.y && size.x > size.z)
        cell = vec3(p.yz / size.x, p.x > 0.0 ? 1.0 : 2.0);
    else if (size.y > size.z)
        cell = vec3(p.xz / size.y, p.y > 0.0 ? 3.0 : 4.0);
    else
        cell = vec3(p.xy / size.z, p.z > 0.0 ? 5.0 : 6.0);

    vec2 position = cell.xy * 45.0;
    vec3 id = vec3(floor(position) + 100.0, cell.z * 17.0);
    float random = hash(id);
    if (random < 0.9)
        return 0.0;
    vec2 center = 0.2 + 0.6 * vec2(hash(id + 7.0), hash(id + 13.0));
    vec2 offset = abs(fract(position) - center);
    float brightness = 0.35 + 0.65 * hash(id + 23.0);
    return max(offset.x, offset.y) < 0.045 + 0.04 * brightness ? brightness : 0.0;
}

void main()
{
    // Direction seen through this pixel
    vec4 view = inverse_projection * vec4(uv * 2.0 - 1.0, 1.0, 1.0);
    vec3 direction = normalize(inverse_view * (view.xyz / view.w));

    // Darker and darker when looking up. The orange of the sunset stays near the horizon
    vec3 color = mix(get_horizon_color(direction), zenith_color, smoothstep(0.02, 0.8 - 0.3 * sunset, direction.y));

    // Nothing is visible under the horizon
    float above = smoothstep(-0.04, 0.03, direction.y);
    color += get_star(direction) * stars * smoothstep(0.0, 0.25, direction.y);

    // The sun, and the light around it
    float sun = max(dot(direction, sun_position), 0.0);
    vec3 glow = mix(vec3(1.0, 0.85, 0.6), vec3(1.0, 0.5, 0.2), sunset);
    color += glow * (0.35 * pow(sun, 60.0) + 0.3 * sunset * pow(sun, 8.0)) * above * clearness * smoothstep(-0.2, 0.0, sun_position.y);
    if (is_inside(get_position(direction, sun_position, 0.045)))
        color = mix(color, mix(vec3(1.0, 0.98, 0.9), vec3(1.0, 0.86, 0.55), sunset), above * clearness);

    // The moon has some darker pixels
    vec2 position = get_position(direction, moon_position, 0.04);
    color += vec3(0.10, 0.13, 0.2) * pow(max(dot(direction, moon_position), 0.0), 90.0) * stars * above * clearness;
    if (is_inside(position))
    {
        float spot = hash(vec3(floor((position + 1.0) * 4.0), 3.0)) > 0.72 ? 0.8 : 1.0;
        color = mix(color, vec3(0.86, 0.9, 0.98) * spot, above * clearness * max(stars, 0.25));
    }

    fragColor = vec4(color, 1.0);
}
