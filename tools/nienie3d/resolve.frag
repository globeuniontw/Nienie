#version 330
uniform sampler2D src;
uniform vec2 invSize;
out vec4 frag;
void main() {
    vec2 base = (gl_FragCoord.xy - 0.5) * invSize;
    vec2 q = invSize * 0.25;
    vec4 s0 = texture(src, base + vec2(-q.x, -q.y));
    vec4 s1 = texture(src, base + vec2( q.x, -q.y));
    vec4 s2 = texture(src, base + vec2(-q.x,  q.y));
    vec4 s3 = texture(src, base + vec2( q.x,  q.y));
    float aSum = s0.a + s1.a + s2.a + s3.a;
    vec3 rgb = aSum > 1e-4 ? (s0.rgb * s0.a + s1.rgb * s1.a + s2.rgb * s2.a + s3.rgb * s3.a) / aSum : vec3(0.0);
    frag = vec4(rgb, aSum * 0.25);
}
