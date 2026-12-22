// Added to the shaders that contain "#include horizon.glsl" (see srcs/shader.py).
// The fog must have exactly the color of the sky behind it, else we would see where the
// world stops: that's why the sky and all the fogs use this same function

uniform vec3 skybox_color;    // Of the horizon
uniform vec3 sunset_color;
uniform float sunset;         // 0 = day or night, 1 = the sun is on the horizon
uniform vec3 sunset_side;     // Horizontal direction of the sun

// Color of the horizon in a direction: orange on the side of the sunset
vec3 get_horizon_color(vec3 direction)
{
    vec2 side = normalize(direction.xz + vec2(0.0001, 0.0));
    float closeness = max(dot(side, sunset_side.xz) * 0.5 + 0.5, 0.0);
    return mix(skybox_color, sunset_color, sunset * closeness * closeness);
}
