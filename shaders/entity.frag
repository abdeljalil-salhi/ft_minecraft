#version 330 core

layout (location = 0) out vec4 fragColor;
layout (location = 1) out vec4 fragNormal;  // For the SSAO

in vec2 uv;
in vec3 normal;
flat in int layer;
flat in float red;

uniform sampler2DArray unit_texture;
uniform vec3 sun_direction;
uniform vec3 skybox_color;
uniform float render_distance;
uniform bool is_underwater;
uniform vec3 underwater_color;
uniform float underwater_distance;

void main()
{
    vec3 color = texture(unit_texture, vec3(uv, layer)).rgb;
    color *= 0.65 + 0.4 * max(dot(normal, sun_direction), 0.0);
    color = mix(color, vec3(1.0, 0.1, 0.1), 0.45 * red);

    // Same fog as the chunks (see chunk.frag)
    float fog_distance = gl_FragCoord.z / gl_FragCoord.w;
    color = mix(color, skybox_color, 1.0 - exp2(-7.0 * pow(fog_distance / render_distance, 4.0)));
    if (is_underwater)
        color = mix(color, underwater_color, 1.0 - exp2(-3.0 * fog_distance / underwater_distance));

    fragColor = vec4(color, 1.0);
    fragNormal = vec4(normal * 0.5 + 0.5, 1.0);
}
