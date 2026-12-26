shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_back, shadows_disabled, fog_disabled;
#include "res://assets/shaders/screen.gdshaderinc"
// The dome of the snow globe: almost invisible in the middle, bright at the rim, with a soft window reflected in it.
uniform float strength = 1.0;
varying vec3 out_dir;

void vertex() {
	out_dir = normalize(VERTEX);
}

float pane(vec2 p, vec2 middle, vec2 size, float soft) {
	vec2 d = smoothstep(size + soft, size - soft, abs(p - middle));
	return d.x * d.y;
}

void fragment() {
	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float rim = pow(1.0 - facing, 3.2);
	// work in the viewer's own axes, so the reflection stays put as the globe turns
	vec2 n = NORMAL.xy;
	vec2 bent = n + vec2(n.y * n.y, -n.x * n.x) * 0.18;
	float window = pane(bent, vec2(-0.52, 0.50), vec2(0.13, 0.17), 0.012);
	window *= 1.0 - pane(bent, vec2(-0.52, 0.50), vec2(0.008, 0.3), 0.006) - pane(bent, vec2(-0.52, 0.50), vec2(0.3, 0.008), 0.006);
	float glint = smoothstep(0.055, 0.0, length((n - vec2(0.60, -0.55)) * vec2(1.0, 1.6)));
	float lower = smoothstep(0.75, 1.0, length(n)) * smoothstep(0.1, -0.7, n.y);
	vec3 c = mix(vec3(0.55, 0.75, 1.0), vec3(1.0, 0.72, 0.42), smoothstep(0.2, -0.8, n.y)) * (rim * 0.75 + lower * 0.25);
	c += vec3(1.0, 0.93, 0.80) * max(window, 0.0) * 0.55 + vec3(1.0, 0.85, 0.6) * glint * 0.8;
	ALBEDO = on_screen(c * 1.2);
	ALPHA = clamp(rim * 0.55 + max(window, 0.0) * 0.26 + glint * 0.5 + 0.015, 0.0, 1.0) * strength;
}
