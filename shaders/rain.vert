#version 330 core

// No attribute: everything comes from the number of the drop (see objects/rain.py)
uniform mat4 matrix_projection;
uniform mat4 matrix_view;
uniform vec3 eye;             // Position of the camera, modulo the size of the area
uniform float eye_height;     // The real one
uniform vec2 map_offset;      // From the corner of the map to the camera
uniform sampler2D ground;     // Height of the ground, and what falls: 0, 1 (rain) or 2 (snow)
uniform float area;
uniform float height;
uniform float time;

out vec2 uv;
flat out int is_snow;
out float opacity;

const vec2 corners[6] = vec2[6](
    vec2(0, 0), vec2(1, 0), vec2(1, 1), vec2(0, 0), vec2(1, 1), vec2(0, 1)
);

vec4 hash(float number)
{
    vec4 p = fract(vec4(number) * vec4(0.1031, 0.1030, 0.0973, 0.1099));
    p += dot(p, p.wzxy + 33.33);
    return fract((p.xxyz + p.yzzw) * p.zywx);
}

void main()
{
    vec4 random = hash(float(gl_InstanceID) + 1.0);
    // The columns don't move when the camera does: they only go from a side to the other
    vec3 position;
    position.xz = mod(random.xz * area - eye.xz, area) - area / 2.0;

    vec2 column = texelFetch(ground, ivec2(floor(position.xz + map_offset)), 0).rg;
    is_snow = int(column.g > 1.5);
    float speed = (is_snow == 1 ? 2.0 : 19.0) * (0.85 + 0.3 * random.w);
    position.y = mod(random.y * height - time * speed - eye.y, height) - height / 2.0;

    // Too close to the camera, a drop would cover a part of the screen
    if (column.g < 0.5 || position.y < column.r - eye_height || length(position.xz) < 1.2)
    {
        gl_Position = vec4(2.0, 2.0, 2.0, 1.0);  // Out of the screen
        return;
    }

    if (is_snow == 1)  // The flakes are not going straight down
        position.xz += 0.35 * vec2(sin(time * 0.9 + random.w * 40.0), cos(time * 0.7 + random.x * 40.0));

    // Turned to the camera: a thin line for the rain, a small square for the snow
    uv = corners[gl_VertexID];
    vec3 right = normalize(vec3(-position.z, 0.0, position.x) + vec3(0.0001, 0.0, 0.0));
    vec2 size = is_snow == 1 ? vec2(0.07) : vec2(0.022, 0.75);
    vec3 up = vec3(0.0, 1.0, 0.0);
    if (is_snow == 1)
        up = normalize(cross(right, position));
    opacity = 1.0 - smoothstep(0.6, 1.0, length(position.xz) / (area / 2.0));
    position += right * (uv.x - 0.5) * size.x + up * uv.y * size.y;
    gl_Position = matrix_projection * matrix_view * vec4(position, 1.0);
}
