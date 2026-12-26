// Browsers use Godot's Compatibility renderer, which puts shader colours straight on the screen. The other
// renderers convert them first, with an AgX tone curve (set up in island.gd). on_screen() does the same here,
// so the island looks alike everywhere. It is matched to within a few shades of grey.
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
vec3 agx(vec3 c) {
	const mat3 inset = mat3(vec3(0.544908, 0.140440, 0.088827), vec3(0.373779, 0.754110, 0.178877), vec3(0.081385, 0.105434, 0.732250));
	const mat3 outset = mat3(vec3(1.964551, -0.299322, -0.164368), vec3(-0.855858, 1.326451, -0.238225), vec3(-0.108867, -0.027084, 1.402665));
	c = max(inset * c, vec3(2e-10));
	c = clamp((log2(c) + 12.47393) / 16.5, 0.0, 1.0);
	vec3 x2 = c * c;
	vec3 x4 = x2 * x2;
	c = 0.021 * c + 4.0111 * x2 - 25.682 * x2 * c + 70.359 * x4 - 74.778 * x4 * c + 27.069 * x4 * x2;
	return outset * pow(max(c, vec3(0.0)), vec3(2.4));
}

vec3 on_screen(vec3 c) {
	c = max(agx(c * 1.9), vec3(0.0));
	c = mix(12.92 * c, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
	c = mix(vec3(0.5), c, 1.06);
	c = mix(vec3(dot(vec3(1.0), c) * 0.33333), c, 1.18);
	return clamp(c, 0.0, 1.0);
}

// Colours from pictures and settings arrive unconverted too.
vec3 paint(vec3 c) {
	return pow(c, vec3(2.2));
}

// The moon, without its shadows, so the browser can skip drawing them.
vec3 moonlight(vec3 world_normal) {
	return vec3(0.108, 0.153, 0.24) * max(dot(world_normal, vec3(0.436, 0.810, 0.374)), 0.0);
}
#else
vec3 on_screen(vec3 c) {
	return c;
}

vec3 paint(vec3 c) {
	return c;
}
#endif
