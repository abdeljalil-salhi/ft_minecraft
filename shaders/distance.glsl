// Added to the shaders that contain "#include distance.glsl" (see srcs/shader.py)
uniform sampler2D unit_depth;
uniform float near;
uniform float far;
uniform vec2 blur_distances;

// How blurry a pixel is: 0 when it's close, 1 when it's far
float get_blur(vec2 uv)
{
    // The depth is between 0 and 1, but most of its values are for what is very close
    float depth = texture(unit_depth, uv).r;
    float distance_to_camera = near * far / (far - depth * (far - near));
    return clamp((distance_to_camera - blur_distances.x) / (blur_distances.y - blur_distances.x), 0.0, 1.0);
}
