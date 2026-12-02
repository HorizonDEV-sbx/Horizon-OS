# Pannello 2D nello spazio 3D: un SubViewport con dei Control, mostrato su un rettangolo.
# I puntatori (controller in VR, mouse in modalità schermo) chiamano pointer() con il punto colpito.
class_name Panel3D
extends Node3D

var viewport: SubViewport
var root: Control
var size_m: Vector2
var size_px: Vector2i
var _mesh: MeshInstance3D
var _pressed := false
var _last_px := Vector2.ZERO

func _init(px: Vector2i, meters: Vector2) -> void:
	size_px = px
	size_m = meters
	viewport = SubViewport.new()
	viewport.size = px
	viewport.transparent_bg = true
	viewport.gui_embed_subwindows = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	viewport.msaa_2d = Viewport.MSAA_4X
	add_child(viewport)
	root = Control.new()
	root.size = Vector2(px)
	root.mouse_filter = Control.MOUSE_FILTER_PASS
	viewport.add_child(root)

	_mesh = MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = meters
	_mesh.mesh = q
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	mat.albedo_texture = viewport.get_texture()
	_mesh.material_override = mat
	add_child(_mesh)

	var body := StaticBody3D.new()
	body.set_meta("panel", self)
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(meters.x, meters.y, 0.01)
	shape.shape = box
	body.add_child(shape)
	add_child(body)

## Punto del mondo → pixel del pannello (o (-1,-1) se fuori)
func to_px(world: Vector3) -> Vector2:
	var l := to_local(world)
	var u := l.x / size_m.x + 0.5
	var v := 0.5 - l.y / size_m.y
	if u < 0.0 or u > 1.0 or v < 0.0 or v > 1.0:
		return Vector2(-1, -1)
	return Vector2(u * size_px.x, v * size_px.y)

## Evento del puntatore: kind = "move" | "down" | "up" | "scroll_up" | "scroll_down"
func pointer(world: Vector3, kind: String) -> void:
	var p := to_px(world)
	if p.x < 0.0:
		if kind == "up" and _pressed:
			p = _last_px
		else:
			return
	if kind == "move":
		var m := InputEventMouseMotion.new()
		m.position = p
		m.global_position = p
		m.relative = p - _last_px
		m.button_mask = MOUSE_BUTTON_MASK_LEFT if _pressed else 0
		viewport.push_input(m)
	elif kind == "down" or kind == "up":
		var b := InputEventMouseButton.new()
		b.button_index = MOUSE_BUTTON_LEFT
		b.pressed = kind == "down"
		b.position = p
		b.global_position = p
		viewport.push_input(b)
		_pressed = b.pressed
	else:
		var w := InputEventMouseButton.new()
		w.button_index = MOUSE_BUTTON_WHEEL_UP if kind == "scroll_up" else MOUSE_BUTTON_WHEEL_DOWN
		w.pressed = true
		w.position = p
		w.global_position = p
		viewport.push_input(w)
		var w2 := w.duplicate()
		w2.pressed = false
		viewport.push_input(w2)
	_last_px = p
