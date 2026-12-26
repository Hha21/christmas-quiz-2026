// The island's light. Cycles baked two layers: the evening sky, and every lamp and window.
// The game can dim either one, or let the lamps spread outwards as a wave from one spot.
#include "res://assets/shaders/screen.gdshaderinc"

global uniform sampler2D ground_sky : repeat_disable, filter_linear_mipmap;
global uniform sampler2D ground_lamps : repeat_disable, filter_linear_mipmap;
global uniform vec3 sky_tint;
global uniform float lamp_level;
global uniform vec4 lamp_wave; // where the wave started, and how far it has reached

const float SKY_SCALE = 1.6;
const float LAMP_SCALE = 6.0;
const vec2 ISLAND_MIN = vec2(-31.5, -32.5);
const float ISLAND_SIZE = 63.0;

float lamps_on(vec3 world) {
	float reach = lamp_wave.w - distance(world, lamp_wave.xyz);
	float crest = exp(-pow((reach - 2.2) / 1.5, 2.0)) * step(lamp_wave.w, 70.0);
	return lamp_level * smoothstep(0.0, 2.5, reach) + crest * 1.3;
}

vec2 island_uv(vec2 xz) {
	return (xz - ISLAND_MIN) / ISLAND_SIZE;
}

vec3 baked_sky(vec2 uv) {
	vec3 s = texture(ground_sky, uv).rgb;
	return s * s * SKY_SCALE;
}

vec3 baked_lamps(vec2 uv, float blur) {
	vec3 s = textureLod(ground_lamps, uv, blur).rgb;
	return s * s * LAMP_SCALE;
}

// A cheap stand-in for reflections: night above, a warm glow along the horizon.
vec3 surroundings(vec3 dir, float warm) {
	vec3 night = mix(vec3(0.02, 0.03, 0.07), sky_tint * 0.75, smoothstep(-0.15, 0.9, dir.y));
	return night + vec3(1.0, 0.62, 0.28) * exp(-abs(dir.y + 0.02) * 6.0) * 0.55 * warm;
}
