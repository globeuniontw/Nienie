#version 330
uniform vec2 center;
uniform float size;
uniform int kind;       // 1=butterfly, 2=heart, 3=sparkle, 4=crazy star, 5=sleep orb
uniform float phase;
uniform float alpha;
out vec4 frag;

void main() {
    if (alpha <= 0.01 || kind == 0) {
        discard;
    }
    vec2 p = (gl_FragCoord.xy - center) / max(1.0, size);
    vec4 outc = vec4(0.0);

    if (kind == 1) {
        // Flapping pastel pink-cyan butterfly!
        float flap = 0.55 + 0.45 * abs(sin(phase));
        vec2 bp = vec2(abs(p.x) / max(0.25, flap), p.y);
        float upper = length((bp - vec2(0.45, 0.24)) / vec2(0.55, 0.42));
        float lower = length((bp - vec2(0.32, -0.26)) / vec2(0.36, 0.30));
        float wing = max(1.0 - smoothstep(0.82, 1.02, upper), 1.0 - smoothstep(0.80, 1.02, lower));
        float body = 1.0 - smoothstep(0.06, 0.12, length(vec2(p.x * 1.4, p.y * 0.55)));
        vec3 wcol = mix(vec3(1.0, 0.72, 0.88), vec3(0.62, 0.88, 1.0), clamp(bp.y + 0.4, 0.0, 1.0));
        wcol = mix(vec3(0.57, 0.32, 0.68), wcol, smoothstep(0.26, 0.85, wing));
        wcol += 0.28 * (1.0 - smoothstep(0.07, 0.12, length(bp - vec2(0.62, 0.35))));
        vec3 bcol = vec3(0.36, 0.22, 0.42);
        float a = max(wing * 0.92, body);
        vec3 col = mix(wcol, bcol, body);
        outc = vec4(col, a);
    } else if (kind == 2) {
        // Soft 3D glossy heart
        vec2 hp = p * (1.30 + 0.10 * sin(phase));
        hp.y -= 0.10;
        float x = hp.x;
        float y = hp.y;
        // Distance to the two lobes and rounded point, with a stable edge at every size.
        vec2 h = vec2(abs(x), y + 0.69) / 1.66;
        float d;
        if (h.y + h.x > 1.0) {
            d = length(h - vec2(0.25, 0.75)) - 0.353553;
        } else {
            d = min(length(h - vec2(0, 1)), length(h - 0.5 * max(h.x+h.y, 0.0))) * sign(h.x - h.y);
        }
        float m = 1.0 - smoothstep(-0.022, 0.018, d);
        float shine = exp(-dot((hp - vec2(-0.26, 0.30)) / vec2(0.22, 0.18), (hp - vec2(-0.26, 0.30)) / vec2(0.22, 0.18)));
        vec3 col = mix(vec3(0.98, 0.36, 0.58), vec3(1.0, 0.78, 0.88), clamp(hp.y + 0.6, 0.0, 1.0) * 0.65);
        col = mix(col + vec3(0.35) * shine, vec3(0.92, 0.22, 0.48), smoothstep(-0.052, 0.0, d));
        outc = vec4(col, m);
    } else if (kind == 3) {
        // 4-point glowing star sparkle
        float c = cos(phase), s = sin(phase);
        vec2 sp = mat2(c, -s, s, c) * p;
        float star = 1.0 - smoothstep(0.72, 0.85, pow(abs(sp.x), 0.55) + pow(abs(sp.y), 0.55));
        float glow = exp(-dot(p, p) * 5.0) * 0.45;
        vec3 col = mix(vec3(1.0, 0.86, 0.46), vec3(1.0, 0.72, 0.92), 0.5 + 0.5 * sin(phase));
        outc = vec4(col, clamp(star + glow, 0.0, 1.0));
    } else if (kind == 4) {
        // Crazy comic pop star / anger spark!
        float ang = atan(p.y, p.x) + phase * 0.5;
        float r = length(p);
        float spikes = 0.42 + 0.34 * cos(ang * 5.0);
        float m = 1.0 - smoothstep(spikes - 0.08, spikes + 0.06, r);
        vec3 col = mix(vec3(1.0, 0.28, 0.36), vec3(1.0, 0.88, 0.24), smoothstep(0.15, 0.55, 1.0 - r));
        outc = vec4(col, m);
    } else if (kind == 5) {
        // Translucent floating sleep bubble
        float r = length(p);
        float fill = 1.0 - smoothstep(0.55, 0.68, r);
        float rim = smoothstep(0.42, 0.60, r) * (1.0 - smoothstep(0.60, 0.69, r));
        float glint = exp(-dot((p - vec2(-0.22, 0.26)) / 0.14, (p - vec2(-0.22, 0.26)) / 0.14));
        vec3 col = mix(vec3(0.76, 0.88, 1.0), vec3(1.0), glint * 0.9 + rim * 0.5);
        outc = vec4(col, clamp(fill * 0.28 + rim * 0.55 + glint * 0.65, 0.0, 1.0));
    }

    if (outc.a <= 0.01) discard;
    frag = vec4(outc.rgb, outc.a * alpha);
}
