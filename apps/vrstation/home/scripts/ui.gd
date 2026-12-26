# Interfaccia dei pannelli della Home VR (stile Horizon OS): barra a pillola e libreria.
class_name HomeUI
extends RefCounted

const ACCENT := Color("#1593bf")
const TEXT := Color("#eaf6fa")
const SUB := Color("#a9becc")
const BG := Color(0.07, 0.03, 0.094, 0.86)
const CARD := Color(0.12, 0.07, 0.16, 0.92)
const LINE := Color("#243a48")

static func box(col: Color, radius: int, border := Color(0, 0, 0, 0)) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = col
	s.set_corner_radius_all(radius)
	s.anti_aliasing = true
	if border.a > 0.0:
		s.set_border_width_all(2)
		s.border_color = border
	return s

static func label(text: String, size: int, col := TEXT, bold := false) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	if bold:
		l.add_theme_font_override("font", bold_font())
	return l

static var _bold: FontVariation
## Grassetto ricavato dal carattere predefinito (uguale su ogni sistema, mai in corsivo)
static func bold_font() -> FontVariation:
	if _bold == null:
		_bold = FontVariation.new()
		_bold.base_font = ThemeDB.fallback_font
		_bold.variation_embolden = 0.9
	return _bold

## Pulsante a pillola; primary = colore pieno
static func pill(text: String, size: int, primary := false) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_size_override("font_size", size)
	var base := ACCENT if primary else CARD
	b.add_theme_stylebox_override("normal", box(base, 999, Color(0, 0, 0, 0) if primary else LINE))
	b.add_theme_stylebox_override("hover", box(base.lightened(0.15), 999, ACCENT))
	b.add_theme_stylebox_override("pressed", box(base.darkened(0.2), 999, ACCENT))
	for k in ["normal", "hover", "pressed"]:
		var sb: StyleBoxFlat = b.get_theme_stylebox(k)
		sb.content_margin_left = size * 1.4
		sb.content_margin_right = size * 1.4
		sb.content_margin_top = size * 0.32
		sb.content_margin_bottom = size * 0.32
	b.add_theme_font_override("font", bold_font())
	b.add_theme_color_override("font_color", Color.WHITE if primary else TEXT)
	b.add_theme_color_override("font_hover_color", Color.WHITE)
	b.add_theme_color_override("font_pressed_color", Color.WHITE)
	return b

## Riquadro di un gioco o di un'app: copertina (o iniziale), nome sotto
static func tile(title: String, image_path: String, w: int, h: int) -> Button:
	var b := Button.new()
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(w, h + 64)
	b.add_theme_stylebox_override("normal", box(CARD, 26, LINE))
	b.add_theme_stylebox_override("hover", box(CARD.lightened(0.08), 26, ACCENT))
	b.add_theme_stylebox_override("pressed", box(CARD.darkened(0.2), 26, ACCENT))
	var v := VBoxContainer.new()
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.set_anchors_preset(Control.PRESET_FULL_RECT)
	v.add_theme_constant_override("separation", 10)
	b.add_child(v)
	var tex: Texture2D = null
	if image_path != "" and FileAccess.file_exists(image_path):
		var img := Image.load_from_file(image_path)
		if img:
			tex = ImageTexture.create_from_image(img)
	var cover: Control
	if tex:
		var tr := TextureRect.new()
		tr.texture = tex
		tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		tr.clip_contents = true
		cover = tr
	else:
		var p := Panel.new()
		var g := box(ACCENT.darkened(0.35), 22)
		p.add_theme_stylebox_override("panel", g)
		var ini := label(title.substr(0, 1).to_upper(), int(h * 0.42), TEXT, true)
		ini.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		ini.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		ini.set_anchors_preset(Control.PRESET_FULL_RECT)
		p.add_child(ini)
		cover = p
	cover.custom_minimum_size = Vector2(w - 20, h - 10)
	cover.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var margin := MarginContainer.new()
	margin.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for side in ["left", "right", "top"]:
		margin.add_theme_constant_override("margin_" + side, 10)
	margin.add_child(cover)
	v.add_child(margin)
	var name := label(title, 24, TEXT)
	name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	name.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	name.custom_minimum_size = Vector2(w - 24, 0)
	name.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(name)
	return b
