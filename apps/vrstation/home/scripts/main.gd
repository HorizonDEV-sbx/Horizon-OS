# Horizon VR Station — Home VR.
# Nel visore (OpenXR, tramite SteamVR + ALVR) mostra il paesaggio di Horizon con la libreria dei giochi VR,
# le app di Horizon e la barra a pillola. Senza visore si apre in una finestra normale (anteprima e prove):
# trascina con il tasto destro per guardarti intorno, clic sinistro per premere, rotella per scorrere.
#
# Dati: ~/.local/share/horizon-vr/library.json (scritto dall'app Horizon VR Station sul PC):
#   {"games": [{"id": "620", "name": "…", "image": "/percorso/copertina.jpg"}],
#    "apps": [{"name": "…", "exec": "comando", "icon": "/percorso/icona.png"}],
#    "desktop": "comando che mostra il desktop del PC nel visore"}
# Argomenti (dopo "--"): --shot=FILE.png salva una schermata e chiude · --tab=giochi|app · --demo (dati finti)
extends Node3D

const Scenery := preload("res://scripts/scenery.gd")

var xr_active := false
var library: Panel3D
var bar: Panel3D
var data := {"games": [], "apps": [], "desktop": ""}
var args := {}
var tab := "giochi"
var grid: GridContainer
var scroll: ScrollContainer
var tab_buttons := {}
var title_count: Label
var toast: Label
var clock: Label
var clock_date: Label
var vol_label: Label
var camera: Camera3D
var controllers: Array[XRController3D] = []
var rays := {}
var _yaw := 0.0
var _pitch := -0.08
var _frames := 0
var _scroll_cool := 0.0

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		args[kv[0]] = kv[1] if kv.size() > 1 else "1"
	tab = args.get("tab", "giochi")
	add_child(Scenery.new())
	_setup_xr()
	_load_data()
	_build_library()
	_build_bar()
	_fill_grid()
	var t := Timer.new()
	t.wait_time = 1.0
	t.autostart = true
	t.timeout.connect(_tick)
	add_child(t)
	_tick()
	_update_volume()

# ------------------------------------------------------------------ visore o finestra
func _setup_xr() -> void:
	var origin := XROrigin3D.new()
	add_child(origin)
	var xr := XRServer.find_interface("OpenXR")
	if xr and xr.is_initialized() and not args.has("flat"):
		xr_active = true
		get_viewport().use_xr = true
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
		var cam := XRCamera3D.new()
		origin.add_child(cam)
		camera = cam
		for hand in ["left_hand", "right_hand"]:
			var c := XRController3D.new()
			c.tracker = hand
			origin.add_child(c)
			_add_ray(c)
			c.button_pressed.connect(func(n): _on_button(c, n, true))
			c.button_released.connect(func(n): _on_button(c, n, false))
			controllers.append(c)
	else:
		var cam := Camera3D.new()
		cam.position = Vector3(0, 1.6, 0)
		cam.fov = 72
		origin.add_child(cam)
		camera = cam
		DisplayServer.window_set_title("Horizon VR Station — anteprima (senza visore)")

func _add_ray(c: XRController3D) -> void:
	var mi := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.002
	cyl.bottom_radius = 0.004
	cyl.height = 1.0
	mi.mesh = cyl
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(0.85, 0.45, 1.0, 0.75)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mi.material_override = mat
	mi.rotation_degrees.x = -90
	c.add_child(mi)
	var dot := MeshInstance3D.new()
	var sp := SphereMesh.new()
	sp.radius = 0.012
	sp.height = 0.024
	dot.mesh = sp
	dot.material_override = mat
	add_child(dot)
	rays[c] = {"line": mi, "dot": dot, "panel": null, "point": Vector3.ZERO}

func _physics_process(delta: float) -> void:
	_scroll_cool = max(0.0, _scroll_cool - delta)
	for c in controllers:
		var r: Dictionary = rays[c]
		var from := c.global_position
		var dir := -c.global_transform.basis.z
		var hit = _raycast(from, from + dir * 6.0)
		var length := 6.0
		r["panel"] = null
		if hit:
			r["panel"] = hit.panel
			r["point"] = hit.position
			length = from.distance_to(hit.position)
			hit.panel.pointer(hit.position, "move")
			var stick := c.get_vector2("primary")
			if abs(stick.y) > 0.6 and _scroll_cool == 0.0:
				hit.panel.pointer(hit.position, "scroll_up" if stick.y > 0 else "scroll_down")
				_scroll_cool = 0.06
		var line: MeshInstance3D = r["line"]
		line.scale = Vector3(1, length, 1)
		line.position = Vector3(0, 0, -length * 0.5)
		var dot: MeshInstance3D = r["dot"]
		dot.visible = hit != null
		if hit:
			dot.global_position = hit.position

func _on_button(c: XRController3D, name: String, pressed: bool) -> void:
	if name != "trigger_click" and name != "select_button":
		return
	var r: Dictionary = rays[c]
	if r["panel"]:
		r["panel"].pointer(r["point"], "down" if pressed else "up")

## Raggio contro i pannelli: {panel, position} oppure null
func _raycast(from: Vector3, to: Vector3):
	var q := PhysicsRayQueryParameters3D.create(from, to)
	var res := get_world_3d().direct_space_state.intersect_ray(q)
	if res.is_empty() or not res.collider.has_meta("panel"):
		return null
	return {"panel": res.collider.get_meta("panel"), "position": res.position}

func _unhandled_input(e: InputEvent) -> void:
	if xr_active:
		return
	if e is InputEventMouseMotion and e.button_mask & MOUSE_BUTTON_MASK_RIGHT:
		_yaw -= e.relative.x * 0.004
		_pitch = clamp(_pitch - e.relative.y * 0.004, -1.2, 1.2)
		camera.rotation = Vector3(_pitch, _yaw, 0)
	var hit = null
	if e is InputEventMouse:
		var from := camera.project_ray_origin(e.position)
		hit = _raycast(from, from + camera.project_ray_normal(e.position) * 8.0)
	if hit == null:
		return
	if e is InputEventMouseMotion:
		hit.panel.pointer(hit.position, "move")
	elif e is InputEventMouseButton:
		match e.button_index:
			MOUSE_BUTTON_LEFT:
				hit.panel.pointer(hit.position, "down" if e.pressed else "up")
			MOUSE_BUTTON_WHEEL_UP:
				if e.pressed: hit.panel.pointer(hit.position, "scroll_up")
			MOUSE_BUTTON_WHEEL_DOWN:
				if e.pressed: hit.panel.pointer(hit.position, "scroll_down")

func _process(_d: float) -> void:
	_frames += 1
	# prova: --click=X,Y simula un clic del mouse in quel punto della finestra (al fotogramma 40)
	if args.has("click") and _frames == 40:
		var xy: PackedStringArray = args["click"].split(",")
		var pos := Vector2(float(xy[0]), float(xy[1]))
		for pressed in [true, false]:
			var b := InputEventMouseButton.new()
			b.button_index = MOUSE_BUTTON_LEFT
			b.pressed = pressed
			b.position = pos
			Input.parse_input_event(b)
	if args.has("shot") and _frames == int(args.get("frames", "90")):
		get_viewport().get_texture().get_image().save_png(args["shot"])
		print("[home] schermata ", args["shot"])
		get_tree().quit()

# ------------------------------------------------------------------ dati
func _load_data() -> void:
	var path := OS.get_environment("HORIZON_VR_LIBRARY")
	if path == "":
		path = OS.get_environment("HOME") + "/.local/share/horizon-vr/library.json"
	if args.has("demo"):
		path = "res://demo/library.json"
	if FileAccess.file_exists(path):
		var j = JSON.parse_string(FileAccess.get_file_as_string(path))
		if j is Dictionary:
			for k in ["games", "apps"]:
				if j.get(k) is Array:
					data[k] = j[k]
			data["desktop"] = str(j.get("desktop", ""))
	print("[home] giochi: ", data.games.size(), " app: ", data.apps.size(), " visore: ", xr_active)

# ------------------------------------------------------------------ pannelli
func _build_library() -> void:
	library = Panel3D.new(Vector2i(1920, 1120), Vector2(2.06, 1.2))
	library.position = Vector3(0, 1.55, -2.1)
	add_child(library)
	var bg := Panel.new()
	bg.add_theme_stylebox_override("panel", HomeUI.box(HomeUI.BG, 48, Color(1, 1, 1, 0.08)))
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	library.root.add_child(bg)
	var m := MarginContainer.new()
	m.set_anchors_preset(Control.PRESET_FULL_RECT)
	for s in ["left", "right"]:
		m.add_theme_constant_override("margin_" + s, 56)
	m.add_theme_constant_override("margin_top", 44)
	m.add_theme_constant_override("margin_bottom", 36)
	library.root.add_child(m)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 24)
	m.add_child(col)

	var head := HBoxContainer.new()
	head.add_theme_constant_override("separation", 18)
	col.add_child(head)
	var tv := VBoxContainer.new()
	tv.add_theme_constant_override("separation", 0)
	tv.add_child(HomeUI.label("Horizon VR Station", 52, HomeUI.TEXT, true))
	title_count = HomeUI.label("", 26, HomeUI.SUB)
	tv.add_child(title_count)
	head.add_child(tv)
	var sp := Control.new()
	sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(sp)
	for t in [["giochi", "Giochi VR"], ["app", "App di Horizon"]]:
		var b := HomeUI.pill(t[1], 30, t[0] == tab)
		b.pressed.connect(func(): _set_tab(t[0]))
		tab_buttons[t[0]] = b
		head.add_child(b)

	scroll = ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.scroll_deadzone = 12
	col.add_child(scroll)
	grid = GridContainer.new()
	grid.columns = 5
	grid.add_theme_constant_override("h_separation", 26)
	grid.add_theme_constant_override("v_separation", 26)
	scroll.add_child(grid)

	toast = HomeUI.label("", 28, HomeUI.TEXT)
	toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(toast)

func _build_bar() -> void:
	bar = Panel3D.new(Vector2i(1560, 130), Vector2(1.3, 0.108))
	bar.position = Vector3(0, 0.82, -1.25)
	bar.rotation_degrees.x = -32
	add_child(bar)
	var bg := Panel.new()
	bg.add_theme_stylebox_override("panel", HomeUI.box(Color(0.09, 0.04, 0.12, 0.92), 75, Color(1, 1, 1, 0.10)))
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	bar.root.add_child(bg)
	var row := HBoxContainer.new()
	row.set_anchors_preset(Control.PRESET_FULL_RECT)
	row.offset_left = 44
	row.offset_right = -36
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 18)
	bar.root.add_child(row)
	row.child_entered_tree.connect(func(n): if n is Control: n.size_flags_vertical = Control.SIZE_SHRINK_CENTER)

	var logo := HomeUI.label("H", 58, HomeUI.ACCENT, true)
	row.add_child(logo)
	var cv := VBoxContainer.new()
	cv.alignment = BoxContainer.ALIGNMENT_CENTER
	cv.add_theme_constant_override("separation", -6)
	clock = HomeUI.label("--:--", 42, HomeUI.TEXT, true)
	clock_date = HomeUI.label("", 22, HomeUI.SUB)
	cv.add_child(clock)
	cv.add_child(clock_date)
	row.add_child(cv)
	var sp := Control.new()
	sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(sp)

	var desk := HomeUI.pill("Desktop del PC", 28, true)
	desk.pressed.connect(_show_desktop)
	row.add_child(desk)
	var lib := HomeUI.pill("Libreria", 28)
	lib.pressed.connect(func(): library.visible = not library.visible)
	row.add_child(lib)
	var vm := HomeUI.pill("−", 30)
	vm.pressed.connect(func(): _volume("5%-"))
	row.add_child(vm)
	vol_label = HomeUI.label("Volume", 26, HomeUI.TEXT)
	row.add_child(vol_label)
	var vp := HomeUI.pill("+", 30)
	vp.pressed.connect(func(): _volume("5%+"))
	row.add_child(vp)
	var quit := HomeUI.pill("Esci", 28)
	quit.pressed.connect(func(): get_tree().quit())
	row.add_child(quit)

func _set_tab(t: String) -> void:
	tab = t
	print("[home] scheda ", t)
	for k in tab_buttons:
		var b: Button = tab_buttons[k]
		var fresh := HomeUI.pill(b.text, 30, k == t)
		for st in ["normal", "hover", "pressed"]:
			b.add_theme_stylebox_override(st, fresh.get_theme_stylebox(st))
		b.add_theme_color_override("font_color", fresh.get_theme_color("font_color"))
		fresh.free()
	_fill_grid()

func _fill_grid() -> void:
	for c in grid.get_children():
		c.queue_free()
	scroll.scroll_vertical = 0
	var items: Array = data.games if tab == "giochi" else data.apps
	if tab == "giochi":
		title_count.text = ("1 gioco VR installato in Steam" if items.size() == 1 else "%d giochi VR installati in Steam" % items.size()) if items.size() > 0 else \
			"Nessun gioco VR installato: aprili da Steam sul PC"
	else:
		title_count.text = "Si aprono sul desktop del PC: guardali con «Desktop del PC»"
	for it in items:
		var t := HomeUI.tile(str(it.get("name", "?")), str(it.get("image", it.get("icon", ""))), 330, 300 if tab == "giochi" else 230)
		t.pressed.connect(func(): _launch(it))
		grid.add_child(t)

# ------------------------------------------------------------------ azioni
func _launch(it: Dictionary) -> void:
	if tab == "giochi" or it.has("id"):
		var url := str(it.get("url", ""))
		if not url.begins_with("steam://"):
			url = "steam://launch/%s/VR" % str(it.get("id"))
		OS.create_process("steam", [url])
		_toast("Avvio di %s…" % it.get("name", ""))
	else:
		OS.create_process("/bin/sh", ["-c", str(it.get("exec", ""))])
		_toast("%s si apre sul desktop del PC" % it.get("name", ""))

func _show_desktop() -> void:
	if data.desktop == "":
		_toast("Desktop non disponibile: avvia la VR dall'app Horizon VR Station")
		return
	OS.create_process("/bin/sh", ["-c", data.desktop])
	_toast("Desktop del PC: usa l'orologio sul polso sinistro per mostrarlo o nasconderlo")

func _volume(step: String) -> void:
	OS.execute("wpctl", ["set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", step])
	_update_volume()

func _update_volume() -> void:
	var out := []
	if OS.execute("wpctl", ["get-volume", "@DEFAULT_AUDIO_SINK@"], out) == 0 and out.size() > 0:
		var parts := str(out[0]).split(" ")
		if parts.size() > 1:
			vol_label.text = "Volume %d%%" % int(round(float(parts[1]) * 100))

func _toast(s: String) -> void:
	toast.text = s
	var tw := create_tween()
	toast.modulate.a = 1.0
	tw.tween_interval(3.0)
	tw.tween_property(toast, "modulate:a", 0.0, 0.6)

const GIORNI := ["domenica", "lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato"]
const MESI := ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
	"settembre", "ottobre", "novembre", "dicembre"]

func _tick() -> void:
	var d := Time.get_datetime_dict_from_system()
	clock.text = "%02d:%02d" % [d.hour, d.minute]
	clock_date.text = "%s %d %s" % [GIORNI[d.weekday], d.day, MESI[d.month - 1]]
