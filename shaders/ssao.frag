#version 330 core

// Screen Space Ambient Occlusion: the light coming from the sky has trouble reaching the
// corners. For each pixel, we take some points around it. The more of them are hidden
// behind something (the depth of the screen is closer), the darker the pixel is.

layout (location = 0) out float occlusion;

in vec2 uv;

uniform sampler2D unit_normal;
uniform sampler2D unit_depth;
uniform mat4 matrix_projection;
uniform mat4 inverse_projection;
uniform mat3 view_rotation;
uniform float radius;         // Size of the area around the pixel, in voxels
uniform vec3 samples[SSAO_SAMPLES];

const float MAX_DISTANCE = 90.0;  // Too small to be visible further

// Position seen through a pixel, from the camera
vec3 get_position(vec2 screen_uv)
{
    float depth = texture(unit_depth, screen_uv).r;
    vec4 position = inverse_projection * vec4(vec3(screen_uv, depth) * 2.0 - 1.0, 1.0);
    return position.xyz / position.w;
}

void main()
{
    occlusion = 1.0;

    vec3 position = get_position(uv);
    float distance_to_camera = -position.z;
    if (distance_to_camera > MAX_DISTANCE)
        return;

    vec3 normal = normalize(view_rotation * (texture(unit_normal, uv).xyz * 2.0 - 1.0));

    // Turn the samples by a different angle for each pixel of a 4x4 square. It replaces
    // visible bands by a regular noise, that the blur removes completely
    ivec2 pixel = ivec2(gl_FragCoord.xy) % 4;
    float angle = float((pixel.x * 4 + pixel.y * 7 + pixel.x * pixel.y * 3) % 16) * 0.3927;
    vec3 random_direction = vec3(cos(angle), sin(angle), 0.13);

    // Make the half sphere of samples point in the direction of the normal
    vec3 tangent = normalize(random_direction - normal * dot(random_direction, normal));
    mat3 to_surface = mat3(tangent, cross(normal, tangent), normal);

    float hidden = 0.0;
    vec3 start = position + normal * (0.02 + 0.002 * distance_to_camera);
    for (int i = 0; i < SSAO_SAMPLES; i++)
    {
        vec3 point = start + to_surface * samples[i] * radius;
        vec4 projected = matrix_projection * vec4(point, 1.0);
        vec2 point_uv = projected.xy / projected.w * 0.5 + 0.5;

        float visible_z = get_position(point_uv).z;
        // Ignore what is far in front of the pixel, it's not a corner
        float weight = smoothstep(0.0, 1.0, radius / abs(position.z - visible_z));
        hidden += (visible_z > point.z + 0.01 ? 1.0 : 0.0) * weight;
    }

    float strength = 0.9 * (1.0 - smoothstep(0.6, 1.0, distance_to_camera / MAX_DISTANCE));
    occlusion = 1.0 - strength * hidden / float(SSAO_SAMPLES);
}
