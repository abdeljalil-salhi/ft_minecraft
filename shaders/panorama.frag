#version 330 core

// The landscape behind the main menu: 6 images around the camera
layout (location = 0) out vec4 fragColor;

in vec2 uv;

uniform samplerCube unit_panorama;
uniform mat3 rotation;
uniform vec2 tangents;  // Half of what is visible at a distance of 1

void main()
{
    vec3 direction = rotation * vec3((uv * 2.0 - 1.0) * tangents, -1.0);
    fragColor = vec4(texture(unit_panorama, direction).rgb, 1.0);
}
