#version 330
uniform sampler2D spriteTex;
uniform sampler2D depthMap;
uniform vec3 look;
uniform vec3 tint;
uniform float blushBoost;
uniform float lightOutline;

in vec2 v_uv;
in float v_depth;
in vec3 v_pos;
out vec4 frag;

void main() {
    vec4 base = texture(spriteTex, v_uv);
    if (base.a < 0.015) {
        discard;
    }

    // Derive smooth surface normal from relief height gradient
    float d_eps = 1.0 / vec2(textureSize(depthMap, 0)).x * 2.0;
    float hx = texture(depthMap, v_uv + vec2(d_eps, 0.0)).r - texture(depthMap, v_uv - vec2(d_eps, 0.0)).r;
    float hy = texture(depthMap, v_uv + vec2(0.0, d_eps)).r - texture(depthMap, v_uv - vec2(0.0, d_eps)).r;
    vec3 n = normalize(vec3(-hx * 4.2, hy * 4.2, 1.0));

    // Ultra-clean neutral lighting that preserves exact original sprite hue & brightness
    vec3 eyeDir = normalize(vec3(look.x * 0.35, look.y * 0.25, 1.0));
    vec3 keyDir = normalize(vec3(-0.32 + look.x * 0.32, 0.48 + look.y * 0.25, 0.88));
    float diff = clamp(dot(n, keyDir), 0.0, 1.0);
    float spec = pow(max(0.0, dot(n, normalize(eyeDir + keyDir))), 22.0);
    float viewAngle = clamp(length(look.xy), 0.0, 1.0);

    float shade = 0.975 + 0.045 * diff;
    vec3 col = base.rgb * tint * shade + vec3(0.03) * spec * viewAngle;

    frag = vec4(clamp(col, 0.0, 1.0), base.a);
}
