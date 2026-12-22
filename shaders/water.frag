#version 330 core

layout (location = 0) out vec4 fragColor; // Final output color

in vec3 relative_position;
in vec2 uv;                              // Interpolated texture coordinates from vertex shader
in vec2 light_levels;                    // Of the sky, and of the voxels that shine

uniform sampler2D unit_texture;          // Water texture
uniform vec3 water_tint;                 // Light of the day or of the night
uniform float render_distance;           // Distance where the chunks stop being loaded
uniform bool is_underwater;              // Set when the camera is under the water
uniform vec3 underwater_color;
uniform float underwater_distance;

#include horizon.glsl
#include light.glsl

void main(void)
{
    vec3 light = pow(water_tint, vec3(2.2)) * get_brightness(get_sky_level(light_levels.x));
    light = add_torch_light(light, light_levels.y, relative_position);
    vec3 color = texture(unit_texture, uv).rgb * pow(light, vec3(1.0 / 2.2));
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
