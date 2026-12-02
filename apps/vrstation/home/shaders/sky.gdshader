// Cielo della Home VR: tramonto viola di Horizon OS, stelle e una luna rosa.
shader_type sky;

uniform vec3 zenith : source_color = vec3(0.07, 0.03, 0.10);
uniform vec3 middle : source_color = vec3(0.32, 0.13, 0.42);
uniform vec3 horizon : source_color = vec3(0.86, 0.47, 0.78);
uniform vec3 ground : source_color = vec3(0.10, 0.04, 0.13);
uniform vec3 moon_dir = vec3(0.35, 0.28, -0.89);
uniform vec3 moon_color : source_color = vec3(1.0, 0.86, 0.95);

float hash(vec3 p) {
	p = fract(p * 0.3183099 + 0.1);
	p *= 17.0;
	return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

void sky() {
	vec3 d = normalize(EYEDIR);
	float h = d.y;
	vec3 col;
	if (h >= 0.0) {
		float t = pow(clamp(h, 0.0, 1.0), 0.55);
		col = mix(horizon, middle, smoothstep(0.0, 0.35, t));
		col = mix(col, zenith, smoothstep(0.35, 1.0, t));
		// stelle: più fitte in alto
		vec3 cell = floor(d * 260.0);
		float s = hash(cell);
		float star = step(0.9965, s) * smoothstep(0.08, 0.5, h);
		float tw = 0.6 + 0.4 * sin(TIME * (1.0 + s * 3.0) + s * 40.0);
		col += vec3(1.0, 0.92, 1.0) * star * tw * 0.9;
		// luna con alone
		float m = dot(d, normalize(moon_dir));
		col += moon_color * smoothstep(0.9985, 0.9992, m);
		col += moon_color * 0.25 * pow(max(m, 0.0), 220.0);
		col += horizon * 0.10 * pow(max(m, 0.0), 12.0);
	} else {
		col = mix(horizon * 0.45, ground, smoothstep(0.0, 0.25, -h));
	}
	COLOR = col;
}
