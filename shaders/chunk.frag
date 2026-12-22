#version 330 core

// Output color of the fragment
layout(location = 0) out vec4 fragColor;
// Direction of the face, for the SSAO
layout(location = 1) out vec4 fragNormal;

// Gamma correction constants
const vec3 gamma = vec3(2.2);          // Standard gamma correction value
const vec3 inv_gamma = 1.0 / gamma;    // Inverse for linear-to-sRGB conversion

// Texture sampler for blank voxel
uniform sampler2D unit_no_texture;
// Texture sampler for texture array
uniform sampler2DArray unit_texture_array;
#include horizon.glsl
#include light.glsl
// Distance where the chunks stop being loaded, hidden by the fog
uniform float render_distance;
// Set when the camera is under the water
uniform bool is_underwater;
uniform vec3 underwater_color;
uniform float underwater_distance;

// Flag to enable/disable texture mapping
uniform bool textures_enabled;

// Interpolated values from the vertex shader
in vec3 voxel_color;              // Color derived from voxel_id hashing
in vec2 uv;                       // UV coordinates for sampling the texture
in float shading;                 // Baked AO
in vec3 relative_position;        // Position from the camera, in the world's axes
in vec2 light_levels;             // Of the sky, and of the voxels that shine

// Interpolated values from the geometry shader
flat in int voxel_id;  // Unique identifier for voxel type (used for hashing color)
flat in int tile;      // Image of a chest, a door..., or -1
flat in int face_id;   // Face direction index (0–5)

// Shading mode (0 = flat, 1 = directional, 2 = directional + AO)
uniform int shading_mode;

// Sun and shadows (see srcs/renderer.py)
uniform vec3 sun_direction;            // Or the direction of the moon
uniform vec3 sun_light;                // Color of its light
uniform vec3 sky_light;                // Light received everywhere, even in the shadow
uniform bool shadows_enabled;
uniform sampler2DShadow shadow_map_0;  // Precise, around the player
uniform sampler2DShadow shadow_map_1;  // Larger
uniform mat4 shadow_matrix_0;
uniform mat4 shadow_matrix_1;
uniform vec3 shadow_offset_0;          // From the center of the map to the camera
uniform vec3 shadow_offset_1;
uniform vec2 shadow_distances;
uniform sampler2DShadow entity_shadow_map;  // Players and monsters
uniform mat4 entity_shadow_matrix;
uniform float entity_shadow_distance;

// Direction of each face. The plants are considered as horizontal, like the ground
const vec3 normals[7] = vec3[7](
    vec3(0, 1, 0), vec3(0, -1, 0), vec3(1, 0, 0), vec3(-1, 0, 0),
    vec3(0, 0, -1), vec3(0, 0, 1), vec3(0, 1, 0)
);

// Average of 9 points of the shadow map, to have soft borders
float read_shadow_map(sampler2DShadow shadow_map, vec3 position)
{
    vec2 pixel = 1.0 / vec2(textureSize(shadow_map, 0));
    float light = 0.0;
    for (int x = -1; x <= 1; x++)
        for (int y = -1; y <= 1; y++)
            light += texture(shadow_map, position + vec3(vec2(x, y) * pixel, 0.0));
    return light / 9.0;
}

// Part of the sun reaching the fragment: 0 in the shadow, 1 in the light
float get_sun_light(vec3 normal)
{
    float distance_to_camera = length(relative_position);
    if (!shadows_enabled || distance_to_camera > shadow_distances.y)
        return 1.0;

    // Without moving a bit away from the face, it would put itself in the shadow
    if (distance_to_camera < shadow_distances.x)
    {
        vec3 position = relative_position + shadow_offset_0 + normal * 0.06;
        float light = read_shadow_map(shadow_map_0, (shadow_matrix_0 * vec4(position, 1.0)).xyz * 0.5 + 0.5);
        if (light > 0.0 && distance_to_camera < entity_shadow_distance)
        {
            position = relative_position + normal * 0.03;
            light *= read_shadow_map(entity_shadow_map, (entity_shadow_matrix * vec4(position, 1.0)).xyz * 0.5 + 0.5);
        }
        return light;
    }
    vec3 position = relative_position + shadow_offset_1 + normal * 0.35;
    float light = read_shadow_map(shadow_map_1, (shadow_matrix_1 * vec4(position, 1.0)).xyz * 0.5 + 0.5);
    // The shadows disappear progressively
    return mix(light, 1.0, smoothstep(0.8, 1.0, distance_to_camera / shadow_distances.y));
}

void main()
{
    vec2 face_uv = uv;
    face_uv.x = uv.x / 3.0 - min(face_id, 2) / 3.0;
    int layer = voxel_id == WOOL_ID ? WOOL_ROW : voxel_id;
    if (tile >= 0)
    {
        // 3 images on each line, from right to left
        face_uv.x = (uv.x + 2.0 - tile % 3) / 3.0;
        layer = tile / 3;
    }

    vec3 texture_color = vec3(0.0);

    if (textures_enabled)
    {
        // Sample from the texture array using the voxel_id and face_uv
        vec4 texel = texture(unit_texture_array, vec3(face_uv, layer));

        // The empty parts of the plants
        if (texel.a < 0.5)
            discard;
        texture_color = texel.rgb;

        // Apply gamma correction (sRGB to linear space)
        texture_color = pow(texture_color, gamma);
    }
    else
    {
        // Sample base color from the texture using interpolated UVs
        texture_color = texture(unit_no_texture, uv).rgb;

        // Apply gamma correction (sRGB to linear space)
        texture_color = pow(texture_color, gamma);

        // Modulate with the voxel-specific color
        texture_color.rgb *= voxel_color;
    }

    // Light: the sky everywhere, plus the sun on the faces that are turned to it
    vec3 normal = normals[face_id];
    if (shading_mode != 0)
    {
        float sky_level = get_sky_level(light_levels.x);
        float sun = max(dot(normal, sun_direction), 0.0) * get_sun_access(sky_level);
        if (sun > 0.0)
            sun *= get_sun_light(normal);
        // The sky lights the top of the voxels more than the sides and the bottom
        vec3 light = sky_light * (0.8 + 0.2 * normal.y + 0.06 * normal.x);
        light = light * get_brightness(sky_level) + sun_light * sun;
        light = add_torch_light(light, light_levels.y, relative_position);
        if (light_levels.y > 0.99)
            light = vec3(1.0);  // The voxel itself shines
        texture_color *= light;
    }
    texture_color *= shading;
    fragNormal = vec4(normal * 0.5 + 0.5, 1.0);

    // Apply fog effect based on distance from camera
    float fog_distance = gl_FragCoord.z / gl_FragCoord.w;
    // The power of 4 keeps the fog light nearby, and makes it thick only near the edge
    float fog = 1.0 - exp2(-7.0 * pow(fog_distance / render_distance, 4.0));
    // The sky color is in sRGB, it has to be linear like the texture color
    texture_color = mix(texture_color, pow(get_horizon_color(relative_position), gamma), fog);

    // Under the water: everything is blue, and disappears quickly with the distance
    if (is_underwater)
    {
        float water_fog = 1.0 - exp2(-3.0 * fog_distance / underwater_distance);
        texture_color *= vec3(0.4, 0.7, 1.0);
        texture_color = mix(texture_color, pow(underwater_color, gamma), water_fog);
    }

    // Convert back to sRGB space (linear to sRGB)
    texture_color = pow(texture_color, inv_gamma);

    // Output final color with full alpha
    fragColor = vec4(texture_color, 1.0);
}