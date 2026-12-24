"""GLSL sources (``#version 330 core``, no extensions: works on macOS core profiles too).

Three passes per frame:

1. FIELD (low resolution): the domain-warped fbm "ink marbling" field. Stores the smooth field
   value (r), the first warp length (g) and the second warp x (b). Cheap because it is small.
2. COMPOSITE (window resolution): posterises the field into the scene's three inks with a
   rotated halftone screen per ink drum (riso style), adds marbling veins and paper tooth, then
   lays the 1280x720 UI texture on top (sharp-bilinear scaling, shake offset).
3. POST: riso misregistration (RGB split on impacts), vignette, grain, white flash and the
   optional CRT curvature + scanlines.
"""

VERT = """
#version 330 core
in vec2 in_pos;
out vec2 v_uv;
void main() {
    v_uv = in_pos * 0.5 + 0.5;
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""

FIELD = """
#version 330 core
uniform float u_phase;      // marbling phase, accumulated on the CPU (speed follows the energy)
uniform float u_energy;
uniform vec2 u_aspect;      // (window w / h, 1)
uniform vec2 u_drift;       // slow camera drift + shake parallax, in field units
in vec2 v_uv;
out vec4 f_color;

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    float a = hash(i);
    float b = hash(i + vec2(1.0, 0.0));
    float c = hash(i + vec2(0.0, 1.0));
    float d = hash(i + vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    mat2 m = mat2(1.6, 1.2, -1.2, 1.6);
    for (int i = 0; i < 4; i++) {
        v += a * noise(p);
        p = m * p;
        a *= 0.5;
    }
    return v;
}

void main() {
    vec2 p = (v_uv - 0.5) * u_aspect * 2.1 + u_drift;
    // impacts warp the ink a little, bounded and independent of time (no phase jumps)
    p += u_energy * 0.12 * vec2(sin(p.y * 3.1), cos(p.x * 2.7));
    float t = u_phase * 0.045;
    vec2 q = vec2(fbm(p + vec2(0.0, t)), fbm(p + vec2(5.2, 1.3) - t * 0.8));
    vec2 r = vec2(fbm(p + 3.6 * q + vec2(1.7, 9.2) + 0.18 * t),
                  fbm(p + 3.6 * q + vec2(8.3, 2.8) - 0.14 * t));
    float f = fbm(p + 3.0 * r + vec2(0.0, -0.05 * t));
    f_color = vec4(f, clamp(length(q) * 0.8, 0.0, 1.0), r.x, 1.0);
}
"""

COMPOSITE = """
#version 330 core
uniform sampler2D u_field;
uniform sampler2D u_ui;
uniform sampler2D u_paper;
uniform vec3 u_c0;
uniform vec3 u_c1;
uniform vec3 u_c2;
uniform vec2 u_res;          // window size (px)
uniform vec4 u_ui_rect;      // canvas placement in window px: x, y (from top), w, h
uniform vec2 u_ui_size;      // canvas texture size (1280, 720)
uniform int u_bgra;          // the UI bytes come as BGRA
uniform float u_time;
uniform float u_energy;
uniform float u_dot;         // halftone cell size (px)
uniform int u_low;           // cheap mode: one field tap, no veins
uniform sampler2D u_cover;   // transition layer over the whole window (margins included)
uniform int u_has_cover;
uniform vec4 u_cover_rect;   // its placement in window px: x, y (from top), w, h
in vec2 v_uv;
out vec4 f_color;

mat2 rot(float a) { float c = cos(a); float s = sin(a); return mat2(c, -s, s, c); }

// 0 at the centre of a halftone cell, ~1 at its corners
float screen_dist(vec2 frag, float angle, float cell) {
    vec2 h = rot(angle) * frag / cell;
    vec2 c = fract(h) - 0.5;
    return length(c) * 1.41421;
}

vec3 marble(vec2 frag) {
    vec2 uv = frag / u_res;
    vec4 fd = texture(u_field, uv);
    // the accent drum is printed slightly out of register (classic riso)
    vec4 fa = (u_low == 1) ? fd : texture(u_field, uv + vec2(1.6, -1.1) / u_res);
    float v = smoothstep(0.17, 0.66, fd.r);
    float va = smoothstep(0.17, 0.66, fa.r);
    float paper = texture(u_paper, frag / 256.0).r;

    // ink 1 (middle tone): solid above its band, halftone dots growing through the transition
    float t1 = smoothstep(0.36, 0.56, v + (paper - 0.5) * 0.04);
    float d1 = screen_dist(frag, 0.2618, u_dot);
    float on1 = (t1 >= 0.999) ? 1.0 : 1.0 - smoothstep(t1 * 1.08 - 0.06, t1 * 1.08 + 0.06, d1);
    // ink 2 (accent): only the crests of the swirl, at another screen angle
    float rib = va + (fa.g - 0.5) * 0.05;
    float t2 = 1.0 - smoothstep(0.018, 0.05, abs(rib - 0.78));
    float d2 = screen_dist(frag + 2.0, 0.7854, u_dot * 0.9);
    float on2 = (t2 >= 0.999) ? 1.0 : 1.0 - smoothstep(t2 * 1.1 - 0.07, t2 * 1.1 + 0.07, d2);

    vec3 mid = mix(u_c0, u_c1, 0.72);          // inks are toned down: the UI must stay on top
    vec3 col = mix(u_c0, mid, on1);
    vec3 acc = mix(mid, u_c2, 0.7);
    col = mix(col, acc, on2 * 0.94);

    if (u_low == 1) return col * (0.93 + 0.1 * paper);
    // marbling veins: thin contour lines of the warped field, like combed ink on water,
    // printed with the "other" ink (light lines on the dark, dark lines on the middle tone)
    float x = fd.r * 13.0 + fd.b * 0.7;
    float w = max(fwidth(x), 1e-4);
    float d = abs(fract(x) - 0.5);
    float vein = 1.0 - smoothstep(0.5 - w * 1.3, 0.5 - w * 0.35, d);
    vec3 vein_col = mix(mix(mid, u_c2, 0.3), u_c0, on1);
    float vein_alpha = mix(0.38, 0.45, on1) * (1.0 - on2) * smoothstep(0.05, 0.25, v);
    col = mix(col, vein_col, vein * vein_alpha);

    // paper tooth: ink sits unevenly on the fibres
    col *= 0.93 + 0.1 * paper;
    return col;
}

vec4 fetch_pm(vec2 p) {
    ivec2 q = clamp(ivec2(p), ivec2(0), ivec2(u_ui_size) - 1);
    vec4 c = texelFetch(u_ui, q, 0);
    if (u_bgra == 1) c = c.bgra;
    return vec4(c.rgb * c.a, c.a);           // premultiply before filtering: no dark/stale fringes
}

vec4 sample_ui(vec2 local) {
    // sharp bilinear: crisp texels when scaling up, smooth when scaling down (premultiplied result)
    vec2 scale = max(u_ui_rect.zw / u_ui_size, vec2(1.0));
    vec2 texel = local * u_ui_size;
    vec2 base = floor(texel);
    vec2 s = fract(texel) - 0.5;
    vec2 region = 0.5 - 0.5 / scale;
    vec2 f = (s - clamp(s, -region, region)) * scale + 0.5;
    vec2 q = base + f - 0.5;
    vec2 i = floor(q);
    vec2 w = q - i;
    vec4 a = mix(fetch_pm(i), fetch_pm(i + vec2(1.0, 0.0)), w.x);
    vec4 b = mix(fetch_pm(i + vec2(0.0, 1.0)), fetch_pm(i + vec2(1.0, 1.0)), w.x);
    return mix(a, b, w.y);
}

void main() {
    vec2 frag = gl_FragCoord.xy;
    vec3 col = marble(frag);
    vec2 tl = vec2(frag.x, u_res.y - frag.y);                 // from the top-left
    vec2 local = (tl - u_ui_rect.xy) / u_ui_rect.zw;
    if (local.x >= 0.0 && local.y >= 0.0 && local.x < 1.0 && local.y < 1.0) {
        vec4 ui = sample_ui(local);
        col = col * (1.0 - ui.a) + ui.rgb;
    }
    if (u_has_cover == 1) {
        vec2 lc = (tl - u_cover_rect.xy) / u_cover_rect.zw;
        if (lc.x >= 0.0 && lc.y >= 0.0 && lc.x < 1.0 && lc.y < 1.0) {
            vec4 cv = texture(u_cover, lc);
            if (u_bgra == 1) cv = cv.bgra;
            col = mix(col, cv.rgb, cv.a);
        }
    }
    f_color = vec4(col, 1.0);
}
"""

POST = """
#version 330 core
uniform sampler2D u_scene;
uniform sampler2D u_paper;
uniform vec2 u_res;
uniform float u_time;
uniform float u_aberr;       // misregistration in px
uniform vec2 u_aberr_dir;
uniform float u_flash;
uniform vec3 u_flash_color;
uniform float u_vignette;
uniform vec3 u_ink;
uniform float u_crt;
uniform float u_grain;
in vec2 v_uv;
out vec4 f_color;

vec2 curve(vec2 uv) {
    uv = uv * 2.0 - 1.0;
    vec2 off = abs(uv.yx) / vec2(6.5, 5.0);
    uv = uv + uv * off * off;
    return uv * 0.5 + 0.5;
}

void main() {
    vec2 uv = v_uv;
    float edge = 1.0;
    if (u_crt > 0.5) {
        uv = curve(uv);
        vec2 e = smoothstep(vec2(0.0), vec2(0.004), uv) * smoothstep(vec2(0.0), vec2(0.004), 1.0 - uv);
        edge = e.x * e.y;
    }
    vec2 off = u_aberr_dir * u_aberr / u_res;
    vec3 col;
    if (u_aberr > 0.05) {
        col.r = texture(u_scene, uv + off).r;
        col.g = texture(u_scene, uv).g;
        col.b = texture(u_scene, uv - off).b;
    } else {
        col = texture(u_scene, uv).rgb;
    }
    // vignette towards the ink colour (not black: it is a printed page)
    vec2 d = (v_uv - 0.5) * vec2(1.0, 0.85);
    float vig = smoothstep(0.32, 0.86, length(d) * 1.18);
    col = mix(col, u_ink * 0.6, vig * u_vignette);
    // grain: static paper fibres + a film noise that boils at 12 fps
    float fib = texture(u_paper, gl_FragCoord.xy / 512.0 + 0.31).g;
    float tick = floor(u_time * 12.0);
    float n = texture(u_paper, gl_FragCoord.xy / 256.0 + vec2(fract(tick * 0.618), fract(tick * 0.382))).b;
    col += ((fib - 0.5) * 0.018 + (n - 0.5) * 0.045) * u_grain;
    if (u_crt > 0.5) {
        float sl = 0.82 + 0.18 * sin(gl_FragCoord.y * 3.14159 * 0.5);
        col *= sl;
        float m = mod(gl_FragCoord.x, 3.0);
        col *= vec3(m < 1.0 ? 1.06 : 0.97, (m >= 1.0 && m < 2.0) ? 1.06 : 0.97, m >= 2.0 ? 1.06 : 0.97);
        col *= edge;
    }
    col = mix(col, u_flash_color, clamp(u_flash, 0.0, 1.0));
    f_color = vec4(col, 1.0);
}
"""
