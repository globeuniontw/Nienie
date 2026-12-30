#version 330
layout(location = 0) in vec2 a_uv;

uniform sampler2D depthMap;
uniform sampler2D depthMapNext;
uniform float frameBlend;
uniform vec3 look;          // (cam_x, cam_y, cam_z) normalized parallax offset
uniform vec4 deform1;       // (bob_y, shift_x, head_tilt, lean)
uniform vec4 deform2;       // (squash_x, squash_y, breath, hair_sway)
uniform vec4 deform3;       // (ear_wiggle, tail_wag, shake_x, shake_y)
uniform vec4 extra;         // (head_yaw, head_pitch, flip_x, land_squash)
uniform float aspect;       // output aspect
uniform float zScale;       // relief depth scale (0.36 front, 0.24 rear volume shell)
uniform float zBias;        // rear shell depth offset (0.0 front, -0.14 rear)

out vec2 v_uv;
out float v_depth;
out vec3 v_pos;

void main() {
    vec2 uv = a_uv;
    float tex_u = mix(uv.x, 1.0 - uv.x, step(0.5, extra.z));
    v_uv = vec2(tex_u, uv.y);

    // Sample smoothly interpolated relief height (r) & interior thickness (g) between current & next frame
    vec2 dt0 = texture(depthMap, v_uv).rg;
    vec2 dt1 = texture(depthMapNext, v_uv).rg;
    float d = mix(dt0.r, dt1.r, frameBlend);
    float thick = mix(dt0.g, dt1.g, frameBlend);
    v_depth = d;

    // Centered quad coordinates: x in [-1, 1], y in [-1, 1] (+y up, bottom anchored at y=-1)
    float x = (uv.x - 0.5) * 2.0;
    float y = (0.5 - uv.y) * 2.0;

    // Subtle uniform breathing + gentle squash & stretch (clamped to preserve crisp chibi proportions)
    float land = clamp(extra.w, -0.5, 0.5);
    float sy = clamp(deform2.y, 0.96, 1.04) * (1.0 - 0.035 * land) * (1.0 + 0.008 * deform2.z);
    float sx = clamp(deform2.x, 0.96, 1.04) * (1.0 + 0.030 * land) * (1.0 + 0.005 * deform2.z);
    x *= sx;
    y = -1.0 + (y + 1.0) * sy;

    // Ultra-gentle body lean anchored at feet
    float lean = clamp(deform1.w, -0.04, 0.04);
    x += lean * (y + 1.0) * 0.25;

    // Clean rigid-body tilt around lower pivot (0.0, -0.78) — zero face/eye twisting!
    float ang = clamp(deform1.z, -0.10, 0.10);
    float ca = cos(ang), sa = sin(ang);
    vec2 rel = vec2(x, y + 0.78);
    x = rel.x * ca - rel.y * sa;
    y = rel.x * sa + rel.y * ca - 0.78;

    // Hair tips lag behind the head. Keep the roots and eyes fixed.
    vec2 rest = vec2(v_uv.x - 0.5, 0.5 - v_uv.y) * 2.0;
    float side_w = smoothstep(0.30, 0.58, abs(rest.x))
                 * (1.0 - smoothstep(-0.48, 0.44, rest.y))
                 * smoothstep(-0.65, -0.43, rest.y);
    float ear_w = smoothstep(0.54, 0.87, rest.y) * smoothstep(0.18, 0.48, abs(rest.x));
    x += clamp(deform2.w, -0.075, 0.075) * side_w;
    x += deform3.x * 0.026 * ear_w;
    y += deform3.x * 0.043 * ear_w * sign(rest.x);

    // Tail flick around the attachment point, clear of the feet.
    float tail_w = smoothstep(0.18, 0.45, rest.x)
                 * smoothstep(-0.89, -0.71, rest.y)
                 * (1.0 - smoothstep(-0.58, -0.38, rest.y));
    y += clamp(deform3.y, -1.2, 1.2) * 0.055 * tail_w;

    // Whole-body bob, horizontal shift & subtle shake
    x += clamp(deform1.y, -0.04, 0.04) + clamp(deform3.z, -0.012, 0.012);
    y += clamp(deform1.x, -0.015, 0.040) + clamp(deform3.w, -0.012, 0.012);

    // Volumetric 3D relief with stitched rear shell (thick == 0 at all edges prevents double-outline ghosting)
    float z = d * zScale + zBias * thick;
    float yaw = clamp(extra.x * 0.20 + look.x * 0.20, -0.22, 0.22);
    float pitch = clamp(extra.y * 0.14 + look.y * 0.14, -0.15, 0.15);
    float cy = cos(yaw), syaw = sin(yaw);
    float rx = x * cy + z * syaw;
    float rz = -x * syaw + z * cy;
    float cp = cos(pitch), sp = sin(pitch);
    float ry = y * cp - rz * sp;
    rz = y * sp + rz * cp;

    float focal = 3.8;
    float zoom = clamp(look.z, 0.88, 1.18);
    vec2 cam = vec2(look.x * 0.28, look.y * 0.19);
    float dist = focal - (rz - 0.16) * 0.68;
    vec2 proj = (vec2(rx, ry) - cam * (rz - 0.16) * 1.05) * (focal / max(1.0, dist)) * 1.000 * zoom;
    proj.x /= max(0.5, aspect);

    v_pos = vec3(rx, ry, rz);
    gl_Position = vec4(proj, -rz * 0.25, 1.0);
}
