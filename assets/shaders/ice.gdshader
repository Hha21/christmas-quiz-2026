shader_type spatial;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
render_mode unshaded;
#else
render_mode ambient_light_disabled;
#endif
#include "res://assets/shaders/world_light.gdshaderinc"

uniform sampler2D detail : repeat_enable, filter_linear_mipmap_anisotropic;
varying vec3 world;

float cracks(vec2 p) {
	vec4 a = texture(detail, p * 0.071);
	vec4 b = texture(detail, p * 0.113 + 0.31);
	return smoothstep(0.045, 0.0, abs(a.a - 0.5)) * 0.8 + smoothstep(0.03, 0.0, abs(b.b - 0.5)) * 0.5;
}

float scratches(vec2 p) {
	float s = 0.0;
	for (int i = 0; i < 4; i++) {
		float k = float(i);
		vec2 c = vec2(1.5 + k * 3.1, 8.4 + sin(k * 2.1) * 1.4);
		float d = length((p - c) * vec2(1.0, 1.35));
		s += smoothstep(0.02, 0.0, abs(d - (0.9 + 0.33 * k))) + smoothstep(0.016, 0.0, abs(d - (1.25 + 0.41 * k)));
	}
	return s;
}

void vertex() {
	world = VERTEX;
}

void fragment() {
	vec2 uv = island_uv(world.xz);
	vec4 d = texture(detail, world.xz * vec2(0.055, 0.075));
	vec4 e = texture(detail, world.xz * 0.21 + 0.4);
	float line = clamp(cracks(world.xz) + cracks(world.xz * 2.3 + 9.0) * 0.4 + scratches(world.xz) * 0.5, 0.0, 1.0);
	// a second, deeper layer of cracks shifts with the view and gives the ice thickness
	vec3 eye = normalize(world - CAMERA_POSITION_WORLD);
	float deep = cracks(world.xz + eye.xz / max(-eye.y, 0.2) * 0.35);
	float shore = smoothstep(0.80, 1.02, length((world.xz - vec2(5.8, 9.75)) / vec2(8.9, 2.85))); // snow blows against the banks
	float dusting = smoothstep(0.62, 0.90, d.b * 0.6 + e.a * 0.25 + shore * 0.45);
	vec3 base = mix(vec3(0.012, 0.070, 0.160), vec3(0.045, 0.190, 0.320), d.a);
	base += vec3(0.08, 0.20, 0.28) * deep * 0.45;
	ALBEDO = mix(mix(base, vec3(0.62, 0.82, 0.95), line * 0.42), vec3(0.72, 0.82, 1.0), dusting * 0.6);
	vec3 n = normalize(vec3((e.b - 0.5) * 0.06, 1.0, (e.a - 0.5) * 0.06));
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	ROUGHNESS = mix(0.12, 0.8, dusting);
	SPECULAR = 0.7;
	vec3 r = reflect(eye, n);
	float fresnel = 0.10 + 0.75 * pow(1.0 - clamp(r.y, 0.0, 1.0), 3.0);
	float warm = lamps_on(world);
	vec3 light = baked_sky(uv) * sky_tint + baked_lamps(uv, 0.0) * warm;
	// lights on the far shore, smeared into long reflections
	vec3 streak = vec3(0.0);
	for (int i = 1; i <= 6; i++) {
		float k = float(i);
		streak += baked_lamps(uv + vec2((d.a - 0.5) * 0.004 * k, -0.0095 * k), 1.5 + k * 0.35) / (1.0 + 0.35 * k);
	}
	vec3 mirror = surroundings(r, 0.25 * warm) * 1.2 + streak * 0.55 * warm;
	EMISSION = ALBEDO * light + mirror * fresnel * (1.0 - dusting * 0.85);
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	ALBEDO = on_screen(EMISSION + ALBEDO * moonlight(normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz)));
#endif
}
