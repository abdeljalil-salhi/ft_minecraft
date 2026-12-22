#version 330 core

// See meshes/model_mesh.py. The fragment shader is the one of the entities
layout (location = 0) in vec3 in_position;
layout (location = 1) in vec3 in_normal;
layout (location = 2) in vec3 in_color;

uniform mat4 matrix_projection;
uniform mat4 matrix_view;
uniform mat4 matrix_model;
uniform float model_red;
uniform vec2 model_light;  // Levels of the sky, and of the voxels that shine
// 0 for our own hand: it has the light of the eyes. In front of a wall, the hand itself
// can be inside of the wall, where there is no sun
uniform float light_distance;

out vec2 uv;
out vec3 normal;
out vec3 relative_position;
out vec3 model_color;
flat out int layer;
flat out float red;
flat out vec2 light_levels;

void main()
{
    vec4 position = matrix_model * vec4(in_position, 1.0);  // From the camera
    gl_Position = matrix_projection * matrix_view * position;

    relative_position = position.xyz * light_distance;
    normal = normalize(mat3(matrix_model) * in_normal);
    model_color = in_color;
    uv = vec2(0.0);
    layer = -1;  // No texture
    red = model_red;
    light_levels = model_light;
}
