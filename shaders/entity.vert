#version 330 core

// Vertex of the cube
layout (location = 0) in vec3 in_position;
layout (location = 1) in vec3 in_normal;
layout (location = 2) in vec2 in_uv;
// Different for each box (see meshes/entity_mesh.py)
layout (location = 3) in mat4 in_model;
layout (location = 7) in float in_texture;
layout (location = 8) in float in_red;
layout (location = 9) in vec2 in_light;  // Levels of the sky, and of the voxels that shine

uniform mat4 matrix_projection;
uniform mat4 matrix_view;

out vec2 uv;
out vec3 normal;
out vec3 relative_position;  // From the camera
out vec3 model_color;  // Not used here: see model.vert
flat out int layer;
flat out float red;
flat out vec2 light_levels;

void main()
{
    vec4 position = in_model * vec4(in_position, 1.0);  // From the camera
    gl_Position = matrix_projection * matrix_view * position;

    relative_position = position.xyz;
    uv = in_uv;
    // The scale of the box is not the same on all the axes: dividing by its square keeps
    // the normal perpendicular to the face
    vec3 size = vec3(dot(in_model[0], in_model[0]), dot(in_model[1], in_model[1]), dot(in_model[2], in_model[2]));
    normal = normalize(mat3(in_model) * (in_normal / size));

    // The head (1) has a face (0) on its front side: +X
    layer = int(in_texture);
    if (layer % 5 == 1 && in_normal.x > 0.5)
        layer -= 1;
    // The ends of the arms and legs only have the color of that end
    if (layer % 5 >= 3 && abs(in_normal.y) > 0.5)
        uv.y = in_normal.y > 0.0 ? 0.1 : 0.9;
    red = in_red;
    light_levels = in_light;
    model_color = vec3(0.0);
}
