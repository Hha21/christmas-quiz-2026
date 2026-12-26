shader_type spatial;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
render_mode unshaded;
#else
render_mode ambient_light_disabled;
#endif
#include "res://assets/shaders/world_light.gdshaderinc"

// Vertex data written by build_world.py. CUSTOM0: baked sky light and the kind of surface.
// CUSTOM1: baked lamp light and a random phase for each bulb.
uniform float glow = 2.1;
varying vec3 world;
varying vec3 light;
varying float warm;
varying flat float kind; // 0 matte, 1 satin, 2 shiny, 3 steady glow, 4 twinkling bulb
varying flat float phase;
varying float near; // big glowing shapes would dazzle in a close-up

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	kind = floor(CUSTOM0.a * 255.0 / 40.0 + 0.5);
	phase = CUSTOM1.a;
	warm = lamps_on(world);
	near = mix(0.42, 1.0, smoothstep(7.0, 30.0, distance(world, CAMERA_POSITION_WORLD)));
	light = CUSTOM0.rgb * CUSTOM0.rgb * SKY_SCALE * sky_tint + CUSTOM1.rgb * CUSTOM1.rgb * LAMP_SCALE * warm;
	COLOR.rgb = pow(COLOR.rgb, vec3(2.2));
	if (kind > 3.5) {
		// coloured bulbs: push them away from white so they stay colourful once they bloom
		float grey = dot(COLOR.rgb, vec3(0.33));
		COLOR.rgb = max(mix(vec3(grey), COLOR.rgb, 1.7), vec3(0.0)) * 1.25;
	}
}

void fragment() {
	if (kind > 2.5) {
		float beat = 1.0;
		if (kind > 3.5) {
			beat = 0.45 + 1.0 * smoothstep(-0.35, 0.7, sin(TIME * (1.1 + phase * 1.7) + phase * 40.0));
		} else {
			beat = 0.94 + 0.06 * sin(TIME * (3.0 + phase * 5.0) + phase * 20.0);
		}
		ALBEDO = vec3(0.02);
		ROUGHNESS = 0.4;
		EMISSION = COLOR.rgb * mix(0.05, glow * beat * near, clamp(warm, 0.0, 1.0)) + COLOR.rgb * max(warm - 1.0, 0.0) * 2.0;
	} else {
		ALBEDO = COLOR.rgb;
		float shine = kind > 1.5 ? 1.0 : (kind > 0.5 ? 0.35 : 0.0);
		ROUGHNESS = mix(0.9, 0.22, shine);
		SPECULAR = mix(0.15, 0.6, shine);
		vec3 r = (INV_VIEW_MATRIX * vec4(reflect(-VIEW, NORMAL), 0.0)).xyz;
		float edge = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
		float seen = clamp(dot(light, vec3(0.5)), 0.0, 1.0);
		EMISSION = ALBEDO * light + surroundings(r, clamp(warm, 0.0, 1.0)) * (0.10 + 0.9 * edge) * shine * (0.25 + seen);
	}
	EMISSION = min(max(EMISSION, vec3(0.0)), vec3(8.0)); // a broken normal must not turn into a blinding dot
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	ALBEDO = on_screen(EMISSION + ALBEDO * moonlight(normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz)));
#endif
}
