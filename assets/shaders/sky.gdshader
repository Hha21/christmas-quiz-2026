shader_type sky;
#include "res://assets/shaders/screen.gdshaderinc"
// Evening over the island. The camera looks down at the board, so the horizon sits far below level
// and the aurora hangs low enough to be seen above the mountains.
uniform float horizon = -0.42;
uniform float aurora = 1.0;
uniform float room = 0.0;      // 0 the island's own sky, 1 the dark cosy room outside the snow globe
uniform sampler2D detail : repeat_enable, filter_linear_mipmap;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

vec3 stars(vec3 dir) {
	vec2 p = vec2(atan(dir.x, -dir.z) * 9.0, dir.y * 16.0) * 5.0;
	vec2 cell = floor(p);
	float h = hash(cell);
	vec2 at = fract(p) - 0.5 - (vec2(hash(cell + 7.0), hash(cell + 19.0)) - 0.5) * 0.7;
	float twinkle = 0.6 + 0.4 * sin(TIME * (1.0 + h * 3.0) + h * 60.0);
	return mix(vec3(0.75, 0.85, 1.0), vec3(1.0, 0.85, 0.65), hash(cell + 3.0)) * smoothstep(0.11, 0.0, length(at)) * step(0.72, h) * twinkle * (0.3 + 1.3 * fract(h * 17.0));
}

vec3 curtain(vec3 dir, float shift, float height, vec3 low, vec3 high) {
	float a = atan(dir.x, -dir.z);
	float wave = texture(detail, vec2(a * 0.16 + shift + TIME * 0.0035, shift * 3.0 + TIME * 0.0021)).r - 0.5;
	float fold = texture(detail, vec2(a * 0.55 - TIME * 0.006, shift + 0.4)).g;
	float base = horizon + height + wave * 0.34;
	float t = (dir.y - base) / 0.55;
	float rays = 0.45 + 0.75 * texture(detail, vec2(a * 2.6 + wave * 0.7 + TIME * 0.004, shift + 0.15)).b;
	float body = smoothstep(0.0, 0.07, t) * exp(-t * 3.4) * rays * smoothstep(0.25, 0.75, fold);
	return mix(low, high, clamp(t * 1.7, 0.0, 1.0)) * body;
}

// Moonlit cloud tops far below, so the island seems to float.
vec3 clouds(vec3 dir) {
	vec2 p = dir.xz / max(-dir.y, 0.05);
	float big = texture(detail, p * 0.10 + vec2(TIME * 0.0011, 0.0)).r;
	float small = texture(detail, p * 0.31 + vec2(0.4, TIME * 0.0017)).r;
	float puff = smoothstep(0.34, 0.72, big * 0.62 + small * 0.38);
	float lit = clamp(0.5 + 3.0 * (puff - smoothstep(0.34, 0.72, texture(detail, p * 0.10 + vec2(TIME * 0.0011 + 0.012, -0.010)).r * 0.62 + small * 0.38)), 0.0, 1.0);
	return mix(vec3(0.007, 0.013, 0.043), mix(vec3(0.022, 0.034, 0.090), vec3(0.060, 0.082, 0.165), lit), puff);
}

// The room outside the snow globe: dark, with fairy lights far out of focus.
vec3 bokeh(vec3 dir) {
	float a = atan(dir.x, -dir.z);
	vec3 c = mix(vec3(0.020, 0.006, 0.010), vec3(0.006, 0.004, 0.012), smoothstep(-0.75, 0.25, dir.y));
	for (int layer = 0; layer < 4; layer++) {
		float k = float(layer);
		vec2 p = vec2(a * (5.0 + k * 2.3), dir.y * (6.0 + k * 2.4) + a * 0.7) + k * 13.7;
		vec2 cell = floor(p);
		float h = hash(cell);
		float size = 0.10 + 0.17 * hash(cell + 2.0);
		vec2 at = fract(p) - 0.5 - (vec2(hash(cell + 4.0), hash(cell + 9.0)) - 0.5) * (0.9 - size * 2.0);
		float d = length(at) / size;
		float disc = smoothstep(1.0, 0.86, d) * (0.42 + 0.58 * smoothstep(0.55, 0.95, d));
		vec3 tone = h < 0.45 ? vec3(1.0, 0.56, 0.18) : (h < 0.66 ? vec3(1.0, 0.13, 0.09) : (h < 0.80 ? vec3(0.13, 0.75, 0.30) : (h < 0.90 ? vec3(0.20, 0.42, 1.0) : vec3(1.0, 0.80, 0.46))));
		float beat = 0.75 + 0.25 * sin(TIME * (0.5 + h * 0.8) + h * 40.0);
		c += tone * disc * step(0.56, hash(cell + 31.0)) * beat * mix(0.115, 0.045, k / 3.0);
	}
	return c;
}

void sky() {
	vec3 dir = EYEDIR;
	float up = dir.y - horizon;
	vec3 c = mix(vec3(0.022, 0.040, 0.120), vec3(0.005, 0.010, 0.040), smoothstep(0.0, 0.40, up));
	c = mix(clouds(dir), c, smoothstep(-0.16, 0.0, up));
	c += vec3(0.16, 0.06, 0.12) * exp(-abs(up) * 12.0) * 0.30;
	c += stars(dir) * smoothstep(0.02, 0.2, up) * 0.9;
	vec3 lights = curtain(dir, 0.13, 0.10, vec3(0.12, 0.95, 0.52), vec3(0.16, 0.35, 0.95));
	lights += curtain(dir, 0.57, 0.17, vec3(0.10, 0.75, 0.70), vec3(0.62, 0.22, 0.85)) * 0.8;
	lights += curtain(dir, 0.83, 0.05, vec3(0.20, 1.0, 0.40), vec3(0.15, 0.5, 0.9)) * 0.6;
	c += lights * lights * aurora * 0.55 + lights * aurora * 0.07;
	vec3 moon = normalize(vec3(0.62, horizon + 0.44, -0.72));
	float m = dot(normalize(dir), moon);
	vec2 face = vec2(dot(dir, normalize(cross(moon, vec3(0.0, 1.0, 0.0)))), dir.y - moon.y) * 24.0;
	float seas = smoothstep(0.42, 0.66, texture(detail, face * 0.16 + 0.31).r);
	c += vec3(1.0, 0.95, 0.82) * smoothstep(0.99915, 0.9994, m) * mix(0.62, 0.38, seas) + vec3(0.45, 0.55, 0.85) * pow(max(m, 0.0), 260.0) * 0.22;
	COLOR = on_screen(mix(c, bokeh(dir), room));
}
