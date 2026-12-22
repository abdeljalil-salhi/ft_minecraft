// Added to the shaders that contain "#include light.glsl" (see srcs/shader.py).
// The levels come from meshes/light.py, and go from 0 to 1

uniform float min_sky_level;  // 1 in the Nether: it has no sky, but it's not dark
uniform float held_level;     // Of the torch in our hand, 0 if there is none

const vec3 TORCH_LIGHT = vec3(1.0, 0.64, 0.32);
const vec3 CAVE_LIGHT = vec3(0.007, 0.007, 0.009);  // Never completely black

// The levels go down regularly, but the light has to go down faster at the beginning
float get_brightness(float level)
{
    return level / (4.0 - 3.0 * level);
}

float get_sky_level(float level)
{
    return max(level, min_sky_level);
}

// The shadow maps don't reach everywhere: this removes the sun from the caves
float get_sun_access(float sky_level)
{
    return smoothstep(0.3, 0.8, sky_level);
}

// Adds the light of the voxels that shine to the one of the day. The torch in our hand is
// added here: it moves all the time, so it can't be in the meshes. It also loses 1 level out
// of 15 for each voxel
vec3 add_torch_light(vec3 light, float level, vec3 relative_position)
{
    level = max(level, held_level - length(relative_position) / 15.0);
    // During the day, the light of a torch is not visible next to the one of the sun
    float day = dot(light, vec3(0.3, 0.6, 0.1));
    return light + CAVE_LIGHT + TORCH_LIGHT * get_brightness(level) * max(1.0 - day, 0.0);
}
