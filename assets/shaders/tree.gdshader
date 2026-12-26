shader_type spatial;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
render_mode unshaded;
#else
render_mode ambient_light_disabled;
#endif
#include "res://assets/shaders/world_light.gdshaderinc"

// One copy per tree. INSTANCE_CUSTOM: lamp light at its foot (square root), and a phase for the wind.
varying vec3 light;

void vertex() {
	vec3 world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float h = clamp(VERTEX.y / 3.2, 0.0, 1.0);
	float sway = sin(TIME * 1.1 + INSTANCE_CUSTOM.a * 30.0) + 0.5 * sin(TIME * 2.3 + INSTANCE_CUSTOM.a * 71.0);
	VERTEX.x += sway * 0.022 * VERTEX.y * h;
	COLOR.rgb = pow(COLOR.rgb, vec3(2.2)) * (0.86 + 0.28 * fract(INSTANCE_CUSTOM.a * 7.3));
	vec3 lamp = INSTANCE_CUSTOM.rgb * INSTANCE_CUSTOM.rgb * 3.0 * lamps_on(world);
	float open = 0.42 + 0.58 * clamp(NORMAL.y * 0.5 + 0.35 + h * 0.4, 0.0, 1.0);
	light = sky_tint * open * 0.92 + lamp * (1.0 - h * 0.7) * (0.65 + 0.35 * clamp(-NORMAL.y + 0.6, 0.0, 1.0));
}

void fragment() {
	ALBEDO = COLOR.rgb;
	ROUGHNESS = 0.9;
	SPECULAR = 0.15;
	EMISSION = ALBEDO * light;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	ALBEDO = on_screen(EMISSION + ALBEDO * moonlight(normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz)));
#endif
}
