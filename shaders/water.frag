#version 330 core

layout (location = 0) out vec4 fragColor; // Final output color

in vec3 relative_position;
in vec2 uv;                              // Interpolated texture coordinates from vertex shader

uniform sampler2D unit_texture;          // Water texture
uniform vec3 water_tint;                 // Light of the day or of the night
uniform float render_distance;           // Distance where the chunks stop being loaded
uniform bool is_underwater;              // Set when the camera is under the water
uniform vec3 underwater_color;
uniform float underwater_distance;

#include horizon.glsl

void main(void)
{
    vec3 color = texture(unit_texture, uv).rgb * water_tint;
    float alpha = 0.65;

    // Same fog as the chunks (see chunk.frag)
    float fog_distance = gl_FragCoord.z / gl_FragCoord.w;
    float fog = 1.0 - exp2(-7.0 * pow(fog_distance / render_distance, 4.0));
    color = mix(color, get_horizon_color(relative_position), fog);
    alpha = mix(alpha, 1.0, fog);

    if (is_underwater)
    {
        float water_fog = 1.0 - exp2(-3.0 * fog_distance / underwater_distance);
        color = mix(color, underwater_color, water_fog);
        alpha = mix(alpha, 1.0, water_fog);
    }

    fragColor = vec4(color, alpha);
}
