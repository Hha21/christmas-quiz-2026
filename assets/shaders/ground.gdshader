shader_type spatial;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
render_mode unshaded;
#else
render_mode ambient_light_disabled;
#endif
#include "res://assets/shaders/world_light.gdshaderinc"

uniform sampler2D colour_map : source_color, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_map : repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D detail : repeat_enable, filter_linear_mipmap_anisotropic;
varying vec3 world;

void vertex() {
	world = VERTEX;
}

void fragment() {
	vec2 uv = island_uv(world.xz);
	vec4 c = texture(colour_map, uv);
	vec3 n = normalize(texture(normal_map, uv).xyz * 2.0 - 1.0);
	vec3 geo = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	float steep = smoothstep(0.80, 0.55, geo.y) * smoothstep(0.55, 1.1, world.y);
	// cliffs: rock texture projected from the side, so it never smears
	vec2 side = abs(geo.x) > abs(geo.z) ? world.zy : world.xy;
	vec4 rough = texture(detail, side * vec2(0.075, 0.21));
	vec4 fine = texture(detail, side * vec2(0.33, 0.62) + 0.37);
	vec4 columns = texture(detail, side.yx * vec2(0.05, 0.42) + 0.11);
	float crag = smoothstep(7.0, 4.5, distance(world.xz, vec2(-23.4, -2.4)));
	float tone = columns.b * 0.55 + rough.r * 0.30 + fine.a * 0.30 - 0.08;
	vec3 rock = mix(vec3(0.050, 0.058, 0.100), vec3(0.235, 0.255, 0.345), tone);
	rock = mix(rock, mix(vec3(0.040, 0.020, 0.066), vec3(0.200, 0.110, 0.240), tone), crag);
	rock *= 0.55 + 0.45 * smoothstep(0.30, 0.46, columns.a); // dark clefts
	// snow only settles on narrow shelves, thicker near the top of each cliff
	vec4 broad = texture(detail, side * vec2(0.021, 0.05) + 0.7);
	float shelf = abs(fract(world.y * 0.62 + broad.r * 1.6) - 0.5) * 2.0;
	float ledge = smoothstep(0.86, 0.97, shelf + (geo.y - 0.42) * 0.55 + (broad.b - 0.55) * 0.5);
	rock = mix(rock, vec3(0.62, 0.72, 0.92), ledge * 0.75);
	vec3 bumped = normalize(geo + vec3(columns.b - 0.5, (rough.b - 0.5) * 0.7, fine.a - 0.5) * 1.5 * (1.0 - ledge));
	ALBEDO = mix(paint(c.rgb), rock, steep);
	vec3 normal = normalize(mix(n, bumped, steep));
	NORMAL = normalize((VIEW_MATRIX * vec4(normal, 0.0)).xyz);
	ROUGHNESS = 0.85;
	SPECULAR = 0.25;
	vec3 light = baked_sky(uv) * sky_tint;
	vec3 lamp = baked_lamps(uv, 0.0) * lamps_on(world);
	// lamps are low, so the relief of the snow shows up in their light
	light += lamp * (0.72 + 0.55 * clamp(normal.y - 0.5, 0.0, 0.5));
	// glints that come and go as the view moves
	float snow = (c.a * 2.0 - 1.0) * (1.0 - steep);
	vec2 grid = world.xz * 26.0;
	vec4 g = texture(detail, floor(grid) * 0.0137);
	vec2 spot = fract(grid) - 0.5 - (g.rg - 0.5) * 0.5;
	vec3 to_eye = normalize(CAMERA_POSITION_WORLD - world);
	float glint = pow(0.5 + 0.5 * sin(g.b * 90.0 + dot(to_eye, vec3(130.0, 90.0, 110.0)) * (0.6 + g.a) + TIME * 0.7), 28.0);
	float near = smoothstep(75.0, 20.0, distance(CAMERA_POSITION_WORLD, world));
	float sparkle = glint * smoothstep(0.24, 0.05, length(spot)) * snow * step(0.52, g.a) * near;
	EMISSION = ALBEDO * light + sparkle * (sky_tint * 0.9 + lamp * 1.2);
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	ALBEDO = on_screen(EMISSION + ALBEDO * moonlight(normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz)));
#endif
}
