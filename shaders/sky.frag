#version 330 core

layout (location = 0) out vec4 fragColor;

in vec2 uv;

uniform mat4 inverse_projection;
uniform mat3 inverse_view;
uniform vec3 horizon_color;  // Same as the fog
uniform vec3 sun_direction;

const vec3 zenith_color = vec3(0.22, 0.47, 0.86);

void main()
{
    // Direction seen through this pixel
    vec4 view = inverse_projection * vec4(uv * 2.0 - 1.0, 1.0, 1.0);
    vec3 direction = normalize(inverse_view * (view.xyz / view.w));

    // Darker and darker blue when looking up
    vec3 color = mix(horizon_color, zenith_color, smoothstep(0.02, 0.8, direction.y));

    // The sun, and the light around it
    float sun = dot(direction, sun_direction);
    color += vec3(1.0, 0.85, 0.6) * 0.35 * pow(max(sun, 0.0), 60.0);
    color = mix(color, vec3(1.0, 0.98, 0.9), smoothstep(0.9988, 0.9993, sun));

    fragColor = vec4(color, 1.0);
}
