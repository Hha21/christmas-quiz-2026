shader_type spatial;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
render_mode unshaded;
#else
render_mode ambient_light_disabled;
#endif
#include "res://assets/shaders/world_light.gdshaderinc"

// Everything that moves: tokens, tiles, characters, the train. It borrows the ground's baked light
// from wherever it stands. One material per surface kind, tinted per instance.
uniform float shine = 0.0;
uniform float glow = 0.0;
uniform bool tinted = false;
instance uniform vec4 tint : source_color = vec4(0.7, 0.02, 0.05, 1.0);
instance uniform vec4 flash : source_color = vec4(1.0, 1.0, 1.0, 0.0); // a coloured overlay, strength in alpha
instance uniform float studio = 0.0; // 1 lights it like a photo studio, for things held up to the camera
varying vec3 light;
varying float warm;
varying float grain;
const vec3 KEY = vec3(-0.433, 0.722, 0.577); // the studio lamp, over the viewer's left shoulder

void vertex() {
	vec3 world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec2 uv = island_uv(mix(MODEL_MATRIX[3].xz, world.xz, 0.6));
	warm = lamps_on(world);
	vec3 n = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	COLOR.rgb = pow(COLOR.rgb, vec3(2.2));
	grain = fract(sin(dot(floor(VERTEX * 9.0), vec3(12.99, 78.23, 37.72))) * 4375.5);
	vec3 sky = max(baked_sky(uv), vec3(0.45)) * sky_tint * (0.70 + 0.40 * n.y);
	vec3 lamp = baked_lamps(uv, 2.0) * (0.85 - 0.25 * n.y) + vec3(0.30, 0.20, 0.11) * (0.6 + 0.4 * n.z);
	light = sky + lamp * warm;
	vec3 v = (VIEW_MATRIX * vec4(n, 0.0)).xyz;
	light = mix(light, vec3(0.16, 0.18, 0.26) + vec3(0.92, 0.84, 0.74) * max(dot(v, KEY), 0.0), studio);
	warm = max(warm, studio);
}

void fragment() {
	vec3 base = tinted ? paint(tint.rgb) * clamp(COLOR.r / 0.672, 0.0, 1.0) : COLOR.rgb;
	float edge = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	if (glow > 0.0) {
		float beat = 0.9 + 0.1 * sin(TIME * (2.0 + grain * 4.0) + grain * 20.0);
		ALBEDO = vec3(0.02);
		EMISSION = COLOR.rgb * glow * beat * mix(0.15, 1.0, clamp(warm, 0.0, 1.0));
	} else {
		ALBEDO = base;
		ROUGHNESS = mix(0.88, 0.2, shine);
		SPECULAR = mix(0.2, 0.6, shine);
		vec3 r = (INV_VIEW_MATRIX * vec4(reflect(-VIEW, NORMAL), 0.0)).xyz;
		EMISSION = base * light + surroundings(r, clamp(warm, 0.0, 1.0)) * (0.10 + 0.9 * edge) * shine;
		float gleam = pow(clamp(dot(normalize(reflect(-VIEW, NORMAL)), KEY), 0.0, 1.0), mix(9.0, 46.0, shine));
		EMISSION += (base * 0.6 + 0.4) * vec3(1.0, 0.90, 0.74) * gleam * shine * studio;
		EMISSION += (sky_tint * 0.55 + vec3(0.20, 0.13, 0.06) * warm) * edge * 0.45; // a soft rim, so figures stand out
	}
	EMISSION = min(max(EMISSION, vec3(0.0)), vec3(8.0)); // a broken normal must not turn into a blinding dot
	EMISSION = mix(EMISSION, paint(flash.rgb) * 1.4, flash.a);
	ALBEDO = mix(ALBEDO, vec3(0.0), flash.a);
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	ALBEDO = on_screen(EMISSION + ALBEDO * moonlight(normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz)));
#endif
}
