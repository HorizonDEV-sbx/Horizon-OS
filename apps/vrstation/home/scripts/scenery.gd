# Paesaggio della Home VR: cielo viola, tre catene di montagne, pini, lago e pedana luminosa.
# Tutto generato al volo (niente modelli da scaricare).
extends Node3D

const C_FAR := Color(0.55, 0.30, 0.66)
const C_MID := Color(0.36, 0.17, 0.48)
const C_NEAR := Color(0.20, 0.08, 0.28)
const C_TREE := Color(0.12, 0.05, 0.18)

func _ready() -> void:
	var env := WorldEnvironment.new()
	var e := Environment.new()
	var sky := Sky.new()
	var sm := ShaderMaterial.new()
	sm.shader = load("res://shaders/sky.gdshader")
	sky.sky_material = sm
	e.background_mode = Environment.BG_SKY
	e.sky = sky
	e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	e.ambient_light_energy = 0.9
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.fog_enabled = true
	e.fog_light_color = Color(0.62, 0.35, 0.68)
	e.fog_density = 0.0035
	e.fog_sky_affect = 0.0
	e.glow_enabled = true
	e.glow_intensity = 0.6
	env.environment = e
	add_child(env)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-25, 160, 0)
	sun.light_color = Color(1.0, 0.78, 0.92)
	sun.light_energy = 0.7
	add_child(sun)

	_mountains(380.0, 95.0, C_FAR, 1, 0.006)
	_mountains(230.0, 60.0, C_MID, 2, 0.011)
	_mountains(140.0, 34.0, C_NEAR, 3, 0.02)
	_ground()
	_trees()
	_pad()

## Anello di montagne a distanza r, altezza massima h
func _mountains(r: float, h: float, col: Color, seed_: int, freq: float) -> void:
	var noise := FastNoiseLite.new()
	noise.seed = seed_ * 31
	noise.frequency = freq
	noise.fractal_octaves = 4
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n := 220
	var depth := r * 0.35
	for i in n:
		var a0 := TAU * i / n
		var a1 := TAU * (i + 1) / n
		var h0 := _height(noise, a0, r, h)
		var h1 := _height(noise, a1, r, h)
		var p0 := Vector3(sin(a0), 0, -cos(a0))
		var p1 := Vector3(sin(a1), 0, -cos(a1))
		var top0 := p0 * r + Vector3(0, h0, 0)
		var top1 := p1 * r + Vector3(0, h1, 0)
		var base0 := p0 * (r - depth) + Vector3(0, -2, 0)
		var base1 := p1 * (r - depth) + Vector3(0, -2, 0)
		var back0 := p0 * (r + depth) + Vector3(0, -2, 0)
		var back1 := p1 * (r + depth) + Vector3(0, -2, 0)
		var lit := col.lightened(0.12)
		for tri in [[base0, top0, top1], [base0, top1, base1], [top0, back0, back1], [top0, back1, top1]]:
			for v in tri:
				st.set_color(lit if v.y > h * 0.55 else col)
				st.add_vertex(v)
	st.generate_normals()
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.roughness = 1.0
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)

func _height(noise: FastNoiseLite, a: float, r: float, h: float) -> float:
	var x := sin(a) * r
	var z := cos(a) * r
	var v := (noise.get_noise_2d(x, z) + 1.0) * 0.5
	return h * (0.25 + pow(v, 1.6) * 0.95)

func _ground() -> void:
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(900, 900)
	mi.mesh = pm
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.09, 0.035, 0.12)
	mat.roughness = 0.95
	mi.material_override = mat
	add_child(mi)
	# lago davanti: riflette il cielo
	var lake := MeshInstance3D.new()
	var lm := PlaneMesh.new()
	lm.size = Vector2(120, 60)
	lake.mesh = lm
	lake.position = Vector3(0, 0.02, -60)
	var lmat := StandardMaterial3D.new()
	lmat.albedo_color = Color(0.45, 0.25, 0.55)
	lmat.metallic = 0.9
	lmat.roughness = 0.08
	lake.material_override = lmat
	add_child(lake)

func _trees() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 42
	var cone := CylinderMesh.new()
	cone.top_radius = 0.0
	cone.bottom_radius = 1.0
	cone.height = 1.0
	cone.radial_segments = 7
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = cone
	mm.instance_count = 420
	for i in mm.instance_count:
		var a := rng.randf() * TAU
		var d := rng.randf_range(26.0, 120.0)
		var pos := Vector3(sin(a) * d, 0, -cos(a) * d)
		if pos.z < -25 and abs(pos.x) < 64 and pos.z > -95:   # niente alberi nel lago
			pos.x += sign(pos.x if pos.x != 0 else 1.0) * 64
		var hgt := rng.randf_range(3.5, 8.0)
		var b := Basis().scaled(Vector3(hgt * 0.28, hgt, hgt * 0.28))
		mm.set_instance_transform(i, Transform3D(b, pos + Vector3(0, hgt * 0.5, 0)))
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	var mat := StandardMaterial3D.new()
	mat.albedo_color = C_TREE
	mat.roughness = 1.0
	mi.material_override = mat
	add_child(mi)

## Pedana dove stai: un cerchio con il bordo che si illumina
func _pad() -> void:
	var mi := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 1.6
	cm.bottom_radius = 1.6
	cm.height = 0.04
	cm.radial_segments = 64
	mi.mesh = cm
	mi.position.y = 0.02
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.09, 0.04, 0.12)
	mat.roughness = 0.4
	mat.metallic = 0.3
	mi.material_override = mat
	add_child(mi)
	var ring := MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 1.58
	tm.outer_radius = 1.64
	tm.rings = 96
	ring.mesh = tm
	ring.position.y = 0.045
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = Color(0.8, 0.3, 0.94)
	rmat.emission_enabled = true
	rmat.emission = Color(0.8, 0.3, 0.94)
	rmat.emission_energy_multiplier = 2.5
	ring.material_override = rmat
	add_child(ring)
