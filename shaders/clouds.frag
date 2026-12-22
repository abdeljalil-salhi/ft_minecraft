#version 330 core

// Output color of the pixel
layout (location = 0) out vec4 fragColor;

#include horizon.glsl

// Cloud color
uniform vec3 cloud_color;

in float brightness;  // Depends on the face
in vec3 relative_position;

void main(void)
{
    // Estimate distance from camera to the fragment using depth
    float fog_distance = gl_FragCoord.z / gl_FragCoord.w;

    // Blend cloud color with skybox color based on distance (fog effect)
    // The further the cloud, the more it blends with the sky
    vec3 color = mix(
        cloud_color * brightness,
        get_horizon_color(relative_position),
        1.0 - exp(-0.000001 * fog_distance * fog_distance)
    );

    // Set the final fragment color with a constant alpha (transparency)
    fragColor = vec4(color, 0.88);
}