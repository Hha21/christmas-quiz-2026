shader_type sky;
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

vec3 bokeh(vec3 dir) {
	vec3 c = mix(vec3(0.035, 0.016, 0.012), vec3(0.10, 0.045, 0.025), smoothstep(-0.8, 0.5, dir.y));
	for (int layer = 0; layer < 3; layer++) {
		float k = float(layer);
		vec2 p = vec2(atan(dir.x, -dir.z) * (3.2 + k * 1.4), dir.y * (4.0 + k * 1.5)) + k * 13.7;
		vec2 cell = floor(p);
		float h = hash(cell);
		vec2 at = fract(p) - 0.5 - (vec2(hash(cell + 4.0), hash(cell + 9.0)) - 0.5) * 0.5;
		float size = 0.13 + 0.17 * hash(cell + 2.0);
		float disc = smoothstep(size, size * 0.82, length(at)) * (0.55 + 0.45 * smoothstep(size * 0.5, size, length(at)));
		vec3 tone = h < 0.35 ? vec3(1.0, 0.66, 0.28) : (h < 0.55 ? vec3(1.0, 0.25, 0.16) : (h < 0.72 ? vec3(0.35, 0.9, 0.42) : vec3(1.0, 0.82, 0.5)));
		c += tone * disc * step(0.45, hash(cell + 31.0)) * (0.10 + 0.13 * sin(TIME * (0.4 + h) + h * 40.0));
	}
	return max(c, vec3(0.0));
}

void sky() {
	vec3 dir = EYEDIR;
	float up = dir.y - horizon;
	vec3 c = mix(vec3(0.022, 0.040, 0.120), vec3(0.005, 0.010, 0.040), smoothstep(0.0, 0.40, up));
	c += vec3(0.16, 0.06, 0.12) * exp(-max(up, 0.0) * 12.0) * 0.30;
	c += stars(dir) * smoothstep(0.02, 0.2, up) * 0.9;
	vec3 lights = curtain(dir, 0.13, 0.10, vec3(0.12, 0.95, 0.52), vec3(0.16, 0.35, 0.95));
	lights += curtain(dir, 0.57, 0.17, vec3(0.10, 0.75, 0.70), vec3(0.62, 0.22, 0.85)) * 0.8;
	lights += curtain(dir, 0.83, 0.05, vec3(0.20, 1.0, 0.40), vec3(0.15, 0.5, 0.9)) * 0.6;
	c += lights * lights * aurora * 0.55 + lights * aurora * 0.07;
	vec3 moon = normalize(vec3(0.62, horizon + 0.44, -0.72));
	float m = dot(normalize(dir), moon);
	c += vec3(1.0, 0.95, 0.82) * smoothstep(0.99915, 0.9994, m) * 2.2 + vec3(0.45, 0.55, 0.85) * pow(max(m, 0.0), 260.0) * 0.35;
	COLOR = mix(c, bokeh(dir), room);
}
