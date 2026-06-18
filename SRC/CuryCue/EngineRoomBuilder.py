import os
import re


TOX_DIR = 'TOX/engine_presets'
HOST_TOX_PATH = 'TOX/engine_hosts/EngineHost.v0.tox'
PRESET_UI_NAME = 'PRESET_UI'
PRESET_UI_COLOR = (0.1, 0.6, 0.9)
PRESET_UI_DEFAULT_W = 960
PRESET_UI_DEFAULT_H = 300
PRESET_INIT_TEMPLATE = '''# Preset init: same in native and engine. Local refs only.

def onActivate(context):
	pass

def onRelease(context):
	pass
'''

ENGINE_IN_HEADERS = ['name', 'transmitter', 'receiver', 'kind', 'required']
ENGINE_OUT_HEADERS = ['route', 'source_node', 'kind', 'required']
LEGACY_ENGINE_IO_HEADERS = ['name', 'kind', 'dir', 'required', 'transmitter', 'receiver']
ENGINE_VALIDATION_HEADERS = ['problem', 'op', 'where', 'reference']
ENGINE_KINDS = ['top', 'chop', 'dat']
ENGINE_NAME_RE = re.compile(r'^[A-Za-z0-9_]+$')
ENGINE_ROOM_LAYOUT = {
	'EngineRoomPulseExec': (-1800, 500),
	'EngineIoClass': (-1625, 500),
	'EngineRoomStateExec': (-1800, 375),
	'ENGINE_ROOM_BLACK': (-1625, 375),
	'ENGINE_VALIDATION': (-1800, 250, 130, 90),
	'ENGINE_IN': (-1800, 25, 560, 162),
	'ENGINE_OUT': (-1800, -175, 562, 168),
	'PRESET_UI': (-1175, 75, 241, 107),
	'src_Timeline': (-850, -50),
	'EngineTimelineClass': (-850, -175),
	'src_Timeline_callbacks': (-700, -175),
	'PRESET_INIT': (-650, 20),
}
ENGINE_ROOM_ANNOTATION = {
	'name': 'annotate3',
	'title': 'Engine Room',
	'nodeX': -1834,
	'nodeY': -231,
	'nodeWidth': 1555,
	'nodeHeight': 888,
	'color': (0.5, 0.35, 0.05),
}
# Engine sources must be self-contained: a saved tox runs in a separate
# TouchEngine process where nothing above the source COMP exists. The single
# validation criterion is structural — a reference may point anywhere INSIDE
# the source subtree, and must never escape above it. Node names are the
# preset author's business and are never checked.
ENGINE_REF_PARENT_CALL_RE = re.compile(r"\bparent\s*\(\s*(\d*)\s*\)")
ENGINE_REF_PARENT_SHORTCUT_RE = re.compile(r"\bparent\.([A-Za-z_]\w*)")
ENGINE_REF_QUOTED_PATH_RE = re.compile(r"['\"]((?:\.\./)+[^'\"]*|/[^'\"]*)['\"]")

ENGINE_SLOT_CALLBACKS = '''"""
EngineRoom Engine COMP callbacks.
"""

def onInitialize(engineComp: engineCOMP, callCount: int) -> int:
	return 0

def onReady(engineComp: engineCOMP):
	room = me.parent()
	try:
		room.ext.EngineRoomClass.OnSlotReady(engineComp)
	except Exception as e:
		print('EngineRoom slot ready callback failed: {} {}'.format(engineComp.path, e))
	return

def onStart(engineComp: engineCOMP):
	return

def whileRunning(engineComp: engineCOMP):
	return

def onDone(engineComp: engineCOMP):
	return

def onError(engineComp: engineCOMP):
	room = me.parent()
	try:
		room.ext.EngineRoomClass.OnSlotError(engineComp)
	except Exception as e:
		print('EngineRoom slot error callback failed: {} {}'.format(engineComp.path, e))
	return
'''


def _op(parent_op, name):
	return parent_op.op(name) if parent_op is not None else None


def _connect(src, dst, input_index):
	if src is None or dst is None:
		return False
	try:
		dst.inputConnectors[input_index].disconnect()
	except Exception:
		pass
	try:
		dst.inputConnectors[input_index].connect(src.outputConnectors[0])
		return True
	except Exception:
		return False


def _ensure_page(comp, name):
	for page in comp.customPages:
		if page.name == name:
			return page
	return comp.appendCustomPage(name)


def _ensure_toggle(comp, page_name, par_name, default=False, label=None):
	page = _ensure_page(comp, page_name)
	par = page.appendToggle(par_name, label=label or par_name, replace=True)[0]
	par.val = default
	return par


def _ensure_int(comp, page_name, par_name, default=0, label=None):
	page = _ensure_page(comp, page_name)
	par = page.appendInt(par_name, label=label or par_name, replace=True)[0]
	par.val = default
	return par


def _ensure_float(comp, page_name, par_name, default=0, label=None):
	page = _ensure_page(comp, page_name)
	par = page.appendFloat(par_name, label=label or par_name, replace=True)[0]
	par.val = default
	return par


def _ensure_str(comp, page_name, par_name, default='', label=None):
	page = _ensure_page(comp, page_name)
	par = page.appendStr(par_name, label=label or par_name, replace=True)[0]
	par.val = default
	return par


def _ensure_file(comp, page_name, par_name, default='', label=None):
	page = _ensure_page(comp, page_name)
	par = page.appendFile(par_name, label=label or par_name, replace=True)[0]
	par.val = default
	return par


def _ensure_pulse(comp, page_name, par_name, label=None):
	page = _ensure_page(comp, page_name)
	return page.appendPulse(par_name, label=label or par_name, replace=True)[0]


def _ensure_menu(comp, page_name, par_name, names, labels, default_name, label=None):
	current = None
	try:
		if len(comp.pars(par_name)) > 0:
			current = comp.par[par_name].eval()
	except Exception:
		current = None
	page = _ensure_page(comp, page_name)
	par = page.appendMenu(par_name, label=label or par_name, replace=True)[0]
	par.menuNames = names
	par.menuLabels = labels
	selected = current if current in names else default_name
	par.menuIndex = names.index(selected) if selected in names else 0
	return par


def _destroy_custom_par(comp, par_name):
	if comp is None:
		return False
	removed = False
	for par in list(comp.pars(par_name)):
		try:
			if par.isCustom:
				par.destroy()
				removed = True
		except Exception:
			pass
	return removed


def _set_constant(par, value):
	if par is None:
		return
	try:
		par.expr = ''
		par.mode = ParMode.CONSTANT
	except Exception:
		pass
	try:
		par.val = value
	except Exception:
		pass


def _set_expr(par, expr):
	if par is None:
		return
	try:
		par.expr = expr
		par.mode = ParMode.EXPRESSION
	except Exception:
		pass


def _set_read_only(par, state=True):
	if par is None:
		return None
	try:
		par.readOnly = bool(state)
	except Exception:
		pass
	return par


def _set_start_section(par, state=True):
	if par is None:
		return None
	try:
		par.startSection = bool(state)
	except Exception:
		pass
	return par


def _set_node_layout(op_obj, layout_name=None):
	if op_obj is None:
		return None
	pos = ENGINE_ROOM_LAYOUT.get(layout_name or op_obj.name, None)
	if pos is None:
		return op_obj
	try:
		op_obj.nodeX = pos[0]
		op_obj.nodeY = pos[1]
		if len(pos) > 2:
			op_obj.nodeWidth = pos[2]
			op_obj.nodeHeight = pos[3]
	except Exception:
		pass
	return op_obj


def _preset_armed(outer):
	try:
		return bool(outer is not None and len(outer.pars('Armed')) > 0 and outer.par.Armed.eval())
	except Exception:
		return False


def _ensure_engine_room_annotation(outer):
	annotation = _op(outer, ENGINE_ROOM_ANNOTATION['name'])
	if annotation is None:
		try:
			annotation = outer.create(annotateCOMP, ENGINE_ROOM_ANNOTATION['name'])
		except Exception:
			return None
	if annotation is None or annotation.OPType != 'annotateCOMP':
		return None
	enclose_pars = annotation.pars('encloseops')
	enclose_par = enclose_pars[0] if enclose_pars else None
	old_expr = ''
	old_value = None
	if enclose_par is not None:
		try:
			old_expr = enclose_par.expr
		except Exception:
			old_expr = ''
		try:
			old_value = enclose_par.eval()
		except Exception:
			old_value = enclose_par.val
		_set_constant(enclose_par, False)
	try:
		annotation.nodeX = ENGINE_ROOM_ANNOTATION['nodeX']
		annotation.nodeY = ENGINE_ROOM_ANNOTATION['nodeY']
		annotation.nodeWidth = ENGINE_ROOM_ANNOTATION['nodeWidth']
		annotation.nodeHeight = ENGINE_ROOM_ANNOTATION['nodeHeight']
		annotation.color = ENGINE_ROOM_ANNOTATION['color']
	except Exception:
		pass
	for par_name, value in [
		('Titletext', ENGINE_ROOM_ANNOTATION['title']),
		('Titleheight', 30),
		('Titlealign', 'left'),
		('Mode', 'annotate'),
		('includeinorder', True),
	]:
		pars = annotation.pars(par_name)
		if pars:
			_set_constant(pars[0], value)
	if enclose_par is not None:
		if old_expr:
			_set_expr(enclose_par, old_expr)
		else:
			_set_constant(enclose_par, old_value)
	return annotation


def _ensure_engine_room_class_dat(room):
	dat = _op(room, 'EngineRoomClass')
	if dat is None:
		dat = room.create(textDAT, 'EngineRoomClass')
		dat.nodeX = -500
		dat.nodeY = 350
	dat.par.file = 'SRC/CuryCue/EngineRoomClass.py'
	dat.par.syncfile = True
	dat.par.language = 'python'
	return dat


def _ensure_engine_room_builder_dat(content):
	dat = _op(content, 'EngineRoomBuilder')
	if dat is None:
		dat = content.create(textDAT, 'EngineRoomBuilder')
		dat.nodeX = -900
		dat.nodeY = 1150
	dat.par.file = 'SRC/CuryCue/EngineRoomBuilder.py'
	dat.par.syncfile = True
	dat.par.language = 'python'
	dat.viewer = True
	return dat


def _ensure_engine_io_class_dat(outer):
	dat = _op(outer, 'EngineIoClass')
	if dat is None:
		dat = outer.create(textDAT, 'EngineIoClass')
	_set_node_layout(dat)
	dat.par.file = 'SRC/CuryCue/EngineIoClass.py'
	dat.par.syncfile = True
	dat.par.language = 'python'
	dat.viewer = True
	if len(outer.pars('ext1object')) > 0:
		outer.par.ext1object = 'me.op("./EngineIoClass").module.EngineIoClass(me)'
	if len(outer.pars('ext1name')) > 0:
		outer.par.ext1name = 'EngineIoClass'
	if len(outer.pars('ext1promote')) > 0:
		outer.par.ext1promote = True
	return dat


def _install_extension(comp, class_name, object_expr, start_index=2):
	for index in range(start_index, 8):
		object_pars = comp.pars('ext{}object'.format(index))
		name_pars = comp.pars('ext{}name'.format(index))
		promote_pars = comp.pars('ext{}promote'.format(index))
		if not object_pars or not name_pars:
			continue
		current_name = name_pars[0].eval()
		current_object = object_pars[0].eval()
		if current_name and current_name != class_name:
			continue
		if current_object and class_name not in current_object:
			continue
		object_pars[0].val = object_expr
		name_pars[0].val = class_name
		if promote_pars:
			promote_pars[0].val = True
		return True
	return False


def _ensure_engine_timeline_class_dat(outer):
	dat = _op(outer, 'EngineTimelineClass')
	if dat is None:
		dat = outer.create(textDAT, 'EngineTimelineClass')
	dat.par.file = 'SRC/CuryCue/EngineTimelineClass.py'
	dat.par.syncfile = True
	dat.par.language = 'python'
	dat.viewer = True
	timeline = _op(outer, 'src_Timeline')
	if timeline is not None:
		try:
			dat.dock = None
		except Exception:
			pass
	_set_node_layout(dat)
	_install_extension(
		outer,
		'EngineTimelineClass',
		'me.op("./EngineTimelineClass").module.EngineTimelineClass(me)',
		2,
	)
	return dat


def _ensure_slot(room, index):
	name = 'slot{:02d}'.format(index)
	slot = _op(room, name)
	if slot is None:
		slot = room.create(engineCOMP, name)
		slot.nodeX = 0
		slot.nodeY = -220 * (index - 1)
	slot.allowCooking = True
	host_tox = room.par.Enginehosttoxpath.eval() if len(room.pars('Enginehosttoxpath')) > 0 and room.par.Enginehosttoxpath.eval() else HOST_TOX_PATH
	if len(slot.pars('file')) > 0 and slot.par.file.eval() != host_tox:
		slot.par.file = host_tox
	if len(slot.pars('oncompcreate')) > 0:
		slot.par.oncompcreate = 'initialize'
	if len(slot.pars('assetpaths')) > 0:
		slot.par.assetpaths = 'toe'
	if len(slot.pars('readywhen')) > 0:
		slot.par.readywhen = 'loaded'
	if len(slot.pars('startoninit')) > 0:
		slot.par.startoninit = True
	if len(slot.pars('play')) > 0:
		slot.par.play = True
	if len(slot.pars('wait')) > 0:
		slot.par.wait = False
	if len(slot.pars('reloadoncrash')) > 0:
		slot.par.reloadoncrash = True
	if len(slot.pars('allowui')) > 0:
		slot.par.allowui = True
	slot.store('engine_owner', slot.fetch('engine_owner', ''))
	slot.store('engine_tox', slot.fetch('engine_tox', ''))
	slot.store('engine_host_tox', host_tox)
	_ensure_slot_callbacks(room, slot)

	status = _op(room, name + '_status')
	if status is None:
		status = room.create(infoCHOP, name + '_status')
		status.nodeX = -250
		status.nodeY = slot.nodeY
	status.par.op = slot.path
	if len(status.pars('infotype')) > 0:
		status.par.infotype = 'enginestatus'
	if not slot.fetch('engine_owner', '') and len(slot.pars('initialize')) > 0:
		try:
			component_loaded = float(status['component_loaded'][0]) if status['component_loaded'] is not None else 0
			component_loading = float(status['component_loading'][0]) if status['component_loading'] is not None else 0
			engine_launching = float(status['engine_launching'][0]) if status['engine_launching'] is not None else 0
			if not component_loaded and not component_loading and not engine_launching:
				slot.par.initialize.pulse()
		except Exception:
			pass
	return slot

def _ensure_slot_callbacks(room, slot):
	callbacks = _op(room, slot.name + '_callbacks')
	if callbacks is None:
		callbacks = room.create(textDAT, slot.name + '_callbacks')
		callbacks.nodeX = -190
		callbacks.nodeY = slot.nodeY - 160
	callbacks.par.language = 'python'
	callbacks.text = ENGINE_SLOT_CALLBACKS
	if len(slot.pars('callbacks')) > 0:
		slot.par.callbacks = callbacks
	return callbacks


def _ensure_slot_output(room, slot):
	out = _op(room, slot.name + '_OUT')
	if out is None:
		out = room.create(nullTOP, slot.name + '_OUT')
		out.nodeX = 300
		out.nodeY = slot.nodeY
	if len(out.inputs) == 0:
		_connect(_op(room, 'BLACK'), out, 0)
	return out


def _ensure_empty_host_status(room):
	dat = _op(room, 'EMPTY_HOST_STATUS')
	if dat is None:
		dat = room.create(tableDAT, 'EMPTY_HOST_STATUS')
		dat.nodeX = -100
		dat.nodeY = -600
	dat.clear()
	dat.appendRow(['key', 'value'])
	dat.appendRow(['status', 'empty'])
	dat.appendRow(['loaded_tox', ''])
	dat.appendRow(['loaded_path', ''])
	dat.appendRow(['loaded_exists', '0'])
	dat.appendRow(['loaded_out_input', ''])
	dat.appendRow(['route_prefix', ''])
	return dat


def _ensure_slot_host_status(room, slot):
	dat = _op(room, slot.name + '_HOST_STATUS')
	if dat is None:
		dat = room.create(nullDAT, slot.name + '_HOST_STATUS')
		dat.nodeX = 300
		dat.nodeY = slot.nodeY - 120
	if len(dat.inputs) == 0:
		_connect(_ensure_empty_host_status(room), dat, 0)
	return dat


def _ensure_slotcount_exec(room):
	pex = _op(room, 'EngineRoomSlotcountExec')
	if pex is None:
		pex = room.create(parameterexecuteDAT, 'EngineRoomSlotcountExec')
		pex.nodeX = -500
		pex.nodeY = 180
	pex.par.op = '..'
	pex.par.pars = 'Applyslotcount'
	pex.par.valuechange = False
	pex.par.valueschanged = False
	pex.par.onpulse = True
	pex.par.custom = True
	pex.par.builtin = False
	pex.text = """def onPulse(par):
\tif par.name != 'Applyslotcount':
\t\treturn
\troom = parent()
\ttry:
\t\tslot_count = max(1, int(room.par.Slotcount.eval()))
\texcept Exception:
\t\tslot_count = 1
\tbuilderOp = room.parent().op('EngineRoomBuilder')
\tif builderOp is None:
\t\tui.status = 'EngineRoom slot count apply failed: EngineRoomBuilder is missing'
\t\treturn
\tbuilderOp.module.SetupEngineRoom(room.parent(), slot_count=slot_count)
\tui.status = 'EngineRoom slot count applied: {}'.format(slot_count)
\treturn
"""
	return pex


SETUP_NO_TARGET = '__none__'
SETUP_EXCLUDED_PRESETS = set(['EngineRoom', 'presetTemplate'])


def _content_preset_ops(content):
	if content is None:
		return []
	names = []
	finder = _op(content, 'FindContentPresets')
	if finder is not None:
		try:
			for row in range(1, finder.numRows):
				name = finder[row, 0].val.strip()
				if name:
					names.append(name)
		except Exception:
			names = []
	if not names:
		try:
			names = [child.name for child in content.children if 'ContentPreset' in child.tags]
		except Exception:
			names = []
	result = []
	seen = set()
	for name in names:
		if name in seen:
			continue
		seen.add(name)
		preset = _op(content, name)
		if preset is not None:
			result.append(preset)
	return result


def _is_setup_candidate(preset):
	if preset is None:
		return False
	if preset.name in SETUP_EXCLUDED_PRESETS:
		return False
	if 'ContentPreset' not in preset.tags:
		return False
	if _op(preset, preset.name) is None:
		return False
	return True


def _populate_setup_targets(room):
	if isinstance(room, str):
		room = op(room)
	if room is None:
		return []
	content = room.parent()
	candidates = sorted([preset.name for preset in _content_preset_ops(content) if _is_setup_candidate(preset)])
	if candidates:
		names = candidates
		labels = candidates
		default_name = candidates[0]
	else:
		names = [SETUP_NO_TARGET]
		labels = ['(no candidates)']
		default_name = SETUP_NO_TARGET
	if len(room.pars('Setuptarget')) > 0:
		par = room.par.Setuptarget
		try:
			current = par.eval()
		except Exception:
			current = None
		par.menuNames = names
		par.menuLabels = labels
		selected = current if current in names else default_name
		par.menuIndex = names.index(selected) if selected in names else 0
	else:
		_ensure_menu(room, 'Setup', 'Setuptarget', names, labels, default_name, 'Setup Target')
	return candidates


def RunPresetSetup(room):
	if isinstance(room, str):
		room = op(room)
	if room is None:
		raise Exception('No EngineRoom COMP specified')
	if len(room.pars('Setuptarget')) == 0:
		_populate_setup_targets(room)
		raise Exception('Setup target menu is missing')
	target = room.par.Setuptarget.eval()
	if not target or target == SETUP_NO_TARGET:
		ui.status = 'EngineRoom setup skipped: no candidate preset selected'
		return False
	content = room.parent()
	preset = _op(content, target)
	if not _is_setup_candidate(preset):
		_populate_setup_targets(room)
		raise Exception('{} is not a valid ContentPreset setup target'.format(target))
	SetupPreset(preset)
	_populate_setup_targets(room)
	ui.status = 'EngineRoom setup applied: {}'.format(preset.path)
	return True


def _ensure_setup_exec(room):
	pex = _op(room, 'EngineRoomSetupExec')
	if pex is None:
		pex = room.create(parameterexecuteDAT, 'EngineRoomSetupExec')
		pex.nodeX = -500
		pex.nodeY = 280
	pex.par.op = '..'
	pex.par.pars = 'Setuppreset Setuprefresh'
	pex.par.valuechange = False
	pex.par.valueschanged = False
	pex.par.onpulse = True
	pex.par.custom = True
	pex.par.builtin = False
	pex.text = """def onPulse(par):
\troom = parent()
\tbuilderOp = room.parent().op('EngineRoomBuilder')
\tif builderOp is None:
\t\tui.status = 'EngineRoom setup failed: EngineRoomBuilder is missing'
\t\treturn
\tif par.name == 'Setuprefresh':
\t\tcandidates = builderOp.module._populate_setup_targets(room)
\t\tui.status = 'EngineRoom setup targets refreshed: {}'.format(len(candidates))
\t\treturn
\tif par.name == 'Setuppreset':
\t\ttry:
\t\t\tbuilderOp.module.RunPresetSetup(room)
\t\texcept Exception as e:
\t\t\tui.status = 'EngineRoom setup failed: {}'.format(e)
\t\t\traise
\treturn
"""
	return pex


def _source_main_top_name(outer):
	# Resolve the source's own main TOP output by structure, not by a baked-in
	# name: the op feeding the source's first TOP output connector, falling
	# back to a single outTOP child. Names are the preset author's business.
	source = _op(outer, outer.name)
	if source is None:
		return ''
	try:
		for connector in source.outputConnectors:
			outOp = connector.outOP
			if outOp is not None and str(outOp.family) == 'TOP':
				return outOp.name
	except Exception:
		pass
	names = []
	try:
		for child in source.children:
			if str(child.family) == 'TOP' and child.OPType == 'outTOP':
				names.append(child.name)
	except Exception:
		pass
	return names[0] if len(names) == 1 else ''


def _source_top_for_route(outer, route_name, allow_main_fallback=False):
	source = _op(outer, outer.name)
	if source is None:
		return ''
	route_name = str(route_name or '').strip()
	names = []
	if route_name:
		names.append(route_name)
	default_route = _default_routing_output_name(outer.parent())
	if allow_main_fallback or (route_name and route_name == default_route):
		main_name = _source_main_top_name(outer)
		if main_name and main_name not in names:
			names.append(main_name)
	for name in names:
		try:
			top = source.op(name)
			if top is not None and str(top.family) == 'TOP':
				return top.name
		except Exception:
			pass
	return ''


def _ensure_engine_in(outer):
	table = _op(outer, 'ENGINE_IN')
	if table is None:
		table = outer.create(tableDAT, 'ENGINE_IN')
		table.viewer = True
	_set_node_layout(table)
	headers = _table_headers(table)
	if headers != ENGINE_IN_HEADERS:
		table.clear()
		table.appendRow(ENGINE_IN_HEADERS)
	return table


def _ensure_engine_out(outer, create_default=True):
	table = _op(outer, 'ENGINE_OUT')
	if table is None:
		table = outer.create(tableDAT, 'ENGINE_OUT')
		table.viewer = True
	_set_node_layout(table)
	headers = _table_headers(table)
	if headers != ENGINE_OUT_HEADERS:
		table.clear()
		table.appendRow(ENGINE_OUT_HEADERS)
	rows = _table_rows(table, 'route')
	if create_default:
		existing_routes = set([row.get('route', '') for row in rows])
		output_names = _routing_output_names(outer.parent())
		if not output_names:
			output_names = ['main']
		for lane in output_names:
			if lane in existing_routes:
				continue
			if lane != 'main' and _op(outer, lane) is None:
				continue
			source_node = _source_top_for_route(outer, lane, allow_main_fallback=(lane == 'main'))
			if not source_node:
				continue
			table.appendRow([lane, source_node, 'top', '1'])
	return table


def _upsert_table_row(table, values, key_index):
	row_name = values[key_index]
	target_row = -1
	for row in range(1, table.numRows):
		if table[row, key_index].val.strip() == row_name:
			target_row = row
			break
	if target_row < 0:
		table.appendRow(values)
		return table
	for col, value in enumerate(values):
		table[target_row, col] = value
	return table


def _upsert_engine_in_row(outer, values):
	table = _ensure_engine_in(outer)
	headers = _table_headers(table)
	if headers != ENGINE_IN_HEADERS:
		return table
	return _upsert_table_row(table, values, 0)


def _upsert_engine_out_row(outer, values):
	table = _ensure_engine_out(outer, create_default=False)
	headers = _table_headers(table)
	if headers != ENGINE_OUT_HEADERS:
		return table
	return _upsert_table_row(table, values, 0)


def _ensure_timeline_io_rows(outer):
	_upsert_engine_in_row(outer, ['timeline', 'tx_timeline', 'rx_timeline', 'chop', '0'])
	_upsert_engine_out_row(outer, ['status', 'out_Status', 'chop', '0'])
	return


def _remove_legacy_engine_settings(outer):
	table = _op(outer, 'ENGINE_SETTINGS')
	if table is not None:
		table.destroy()
	return


def _table_headers(table):
	if table is None or table.numRows == 0:
		return []
	return [table[0, col].val.strip() for col in range(table.numCols)]


def _table_rows(table, required_key='name'):
	headers = _table_headers(table)
	rows = []
	if not headers:
		return rows
	for rowIndex in range(1, table.numRows):
		item = {}
		for col, key in enumerate(headers):
			item[key] = table[rowIndex, col].val.strip() if col < table.numCols else ''
		if not required_key or item.get(required_key, ''):
			rows.append(item)
	return rows


def _is_engine_window_comp(win):
	return win is not None and len(win.pars('winopen')) > 0 and len(win.pars('winop')) > 0


def _engine_window_comp(outer):
	source = _op(outer, outer.name)
	if source is None:
		return None
	win = _op(source, 'ENGINE_WINDOW')
	return win if _is_engine_window_comp(win) else None


def _engine_window_target_name(win):
	if win is None or len(win.pars('winop')) == 0:
		return ''
	try:
		target = win.par.winop.eval()
		if target is not None:
			return target.name
	except Exception:
		pass
	try:
		raw = str(win.par.winop.val).strip()
	except Exception:
		raw = ''
	return raw.replace('./', '', 1).strip()


def _engine_window_int(win, par_name):
	if win is None or len(win.pars(par_name)) == 0:
		return 0
	try:
		return max(0, int(float(getattr(win.par, par_name).eval())))
	except Exception:
		return 0


def _normalize_engine_window(win):
	if win is None:
		return
	try:
		if len(win.pars('justifyoffsetto')) > 0:
			win.par.justifyoffsetto = 'primarydisplay'
		if len(win.pars('vsyncmode')) > 0:
			win.par.vsyncmode = 'disabled'
	except Exception:
		pass
	return


def ReadEngineWindow(outer):
	if isinstance(outer, str):
		outer = op(outer)
	win = _engine_window_comp(outer)
	_normalize_engine_window(win)
	return {
		'has_window': win is not None,
		'target': _engine_window_target_name(win),
		'title': str(win.par.title.eval()).strip() if win is not None and len(win.pars('title')) > 0 else '',
		'width': _engine_window_int(win, 'winw'),
		'height': _engine_window_int(win, 'winh'),
	}


def _sync_engine_window_pars(outer):
	info = ReadEngineWindow(outer)
	if len(outer.pars('Hasenginewindow')) > 0:
		outer.par.Hasenginewindow = info['has_window']
	if len(outer.pars('Enginewindowtarget')) > 0:
		outer.par.Enginewindowtarget = info['target']
	if len(outer.pars('Enginewindowtitle')) > 0:
		outer.par.Enginewindowtitle = info['title']
	if len(outer.pars('Enginewindoww')) > 0:
		outer.par.Enginewindoww = info['width']
	if len(outer.pars('Enginewindowh')) > 0:
		outer.par.Enginewindowh = info['height']
	return info


def _legacy_engine_io_rows(outer):
	table = _op(outer, 'ENGINE_IO')
	return _table_rows(table, 'name')


def _legacy_input_row(row):
	return [
		row.get('name', ''),
		row.get('transmitter', '') or 'tx_{}'.format(row.get('name', '')),
		row.get('receiver', ''),
		row.get('kind', ''),
		row.get('required', ''),
	]


def _legacy_output_row(row):
	return [
		row.get('name', ''),
		row.get('transmitter', ''),
		row.get('kind', ''),
		row.get('required', ''),
	]


def MigrateEngineIOTables(outer, destroy_legacy=False):
	if isinstance(outer, str):
		outer = op(outer)
	if outer is None:
		return False
	legacy = _op(outer, 'ENGINE_IO')
	legacy_rows = _legacy_engine_io_rows(outer)
	if not legacy_rows:
		return False
	in_table = _ensure_engine_in(outer)
	out_table = _ensure_engine_out(outer, create_default=False)
	if not _table_rows(in_table, 'name'):
		for row in legacy_rows:
			if row.get('dir', '').lower() == 'in':
				in_table.appendRow(_legacy_input_row(row))
	if not _table_rows(out_table, 'route'):
		for row in legacy_rows:
			if row.get('dir', '').lower() == 'out':
				out_table.appendRow(_legacy_output_row(row))
	if destroy_legacy and legacy is not None:
		try:
			legacy.destroy()
		except Exception:
			pass
	return True


def ReadEngineIn(outer):
	if isinstance(outer, str):
		outer = op(outer)
	table = _op(outer, 'ENGINE_IN')
	rows = _table_rows(table, 'name')
	if rows:
		return rows
	return [_legacy_input_row(row) for row in _legacy_engine_io_rows(outer) if row.get('dir', '').lower() == 'in']


def ReadEngineOut(outer):
	if isinstance(outer, str):
		outer = op(outer)
	table = _op(outer, 'ENGINE_OUT')
	rows = _table_rows(table, 'route')
	if rows:
		return rows
	return [_legacy_output_row(row) for row in _legacy_engine_io_rows(outer) if row.get('dir', '').lower() == 'out']


def ReadEngineIO(outer):
	# Legacy API retained only for old tooling during the schema migration.
	if isinstance(outer, str):
		outer = op(outer)
	return _legacy_engine_io_rows(outer)


def _required(value):
	return str(value).strip().lower() not in ['', '0', 'false', 'no', 'off']


def _kind_to_family(kind):
	kind = str(kind).strip().lower()
	return {
		'top': 'TOP',
		'chop': 'CHOP',
		'dat': 'DAT',
	}.get(kind, '')


def _set_read_only_string(comp, par_name, value):
	if comp is None or len(comp.pars(par_name)) == 0:
		return
	par = getattr(comp.par, par_name)
	try:
		par.readOnly = False
	except Exception:
		pass
	_set_constant(par, value)
	try:
		par.readOnly = True
	except Exception:
		pass
	return


def _set_save_status(outer, status, warnings=None):
	try:
		_set_read_only_string(outer, 'Enginesavestatus', str(status)[:400])
		if warnings is not None:
			_set_read_only_string(outer, 'Engineiowarnings', '; '.join(warnings)[:800])
	except Exception:
		pass
	return


def _single_line(text, limit=120):
	value = re.sub(r'\s+', ' ', str(text or '')).strip()
	if len(value) > limit:
		value = value[:limit - 3] + '...'
	return value


def _add_validation_issue(issues, category, owner, where, detail):
	op_path = ''
	try:
		op_path = owner.path if owner is not None and hasattr(owner, 'path') else str(owner or '')
	except Exception:
		op_path = str(owner or '')
	issues.append({
		'problem': _single_line(category, 80),
		'op': _single_line(op_path, 160),
		'where': _single_line(where, 120),
		'reference': _single_line(detail, 160),
	})
	return


def _validation_issue_key(issue):
	return (
		issue.get('problem', ''),
		issue.get('op', ''),
		issue.get('where', ''),
		issue.get('reference', ''),
	)


def _dedupe_validation_issues(issues):
	result = []
	seen = set()
	for issue in issues:
		key = _validation_issue_key(issue)
		if key in seen:
			continue
		seen.add(key)
		result.append(issue)
	return result


def _write_engine_validation(outer, issues):
	table = _op(outer, 'ENGINE_VALIDATION')
	if table is None and not issues:
		return None
	if table is None:
		table = outer.create(tableDAT, 'ENGINE_VALIDATION')
	_set_node_layout(table)
	table.viewer = True
	table.clear()
	table.appendRow(ENGINE_VALIDATION_HEADERS)
	for issue in sorted(issues, key=_validation_issue_key):
		table.appendRow([issue.get(key, '') for key in ENGINE_VALIDATION_HEADERS])
	return table


def _validation_summary(issues, warnings):
	counts = {}
	for issue in issues:
		category = issue.get('problem', '')
		counts[category] = counts.get(category, 0) + 1
	label_by_category = {
		'Escapes source': 'escape source',
		'ENGINE contract': 'ENGINE_IN/OUT',
		'Output lane': 'output lane',
	}
	parts = []
	for category in ['Escapes source', 'ENGINE contract', 'Output lane']:
		count = counts.get(category, 0)
		if count:
			parts.append('{} {}'.format(count, label_by_category.get(category, category)))
	for category in sorted(counts.keys()):
		if category not in label_by_category:
			parts.append('{} {}'.format(counts[category], category))
	summary = 'Validation failed: {} issue(s)'.format(len(issues))
	if parts:
		summary += ' - {}'.format(', '.join(parts))
	if warnings:
		summary += ', {} warning(s)'.format(len(warnings))
	summary += '. See ENGINE_VALIDATION.'
	return summary


def _is_inside_source(source, target):
	if target is None:
		return True
	path = target.path
	return path == source.path or path.startswith(source.path + '/')


def _depth_below_source(source, opObj):
	# levels below the engine source root: the source itself = 0, its direct
	# children = 1; -1 when opObj is not inside the source at all
	if opObj is None:
		return -1
	if opObj.path == source.path:
		return 0
	prefix = source.path + '/'
	if not opObj.path.startswith(prefix):
		return -1
	return len(opObj.path[len(prefix):].split('/'))


def _is_system_path(path):
	# TD system trees exist in every process, including TouchEngine
	for prefix in ('/sys', '/ui', '/local'):
		if path == prefix or path.startswith(prefix + '/'):
			return True
	return False


def _shortcut_escapes(source, owner, shortcut):
	# True only when parent.<shortcut> resolves to an ancestor OUTSIDE the
	# source; an unresolvable shortcut is equally dead in the engine process
	cur = owner.parent() if owner is not None else None
	while cur is not None:
		found = ''
		try:
			pars = cur.pars('parentshortcut')
			found = str(pars[0].eval()) if pars else ''
		except Exception:
			found = ''
		if found == shortcut:
			return not _is_inside_source(source, cur)
		try:
			cur = cur.parent()
		except Exception:
			cur = None
	return False


def _abs_path_escapes(source, path_text):
	target = None
	try:
		target = op(path_text)
	except Exception:
		target = None
	if target is None:
		# unresolvable now -> equally dead inside the engine, not an escape
		return False
	if _is_system_path(target.path):
		return False
	return not _is_inside_source(source, target)


def _path_escapes_source(source, owner, path_text):
	# relative paths resolve from the owner COMP itself, or from the owner's
	# parent COMP for non-COMP operators
	text = path_text.strip()
	if not text:
		return False
	if text.startswith('/'):
		return _abs_path_escapes(source, text)
	climb = 0
	rest = text
	while rest.startswith('../'):
		climb += 1
		rest = rest[3:]
	if climb == 0:
		return False
	base = owner if getattr(owner, 'isCOMP', False) else owner.parent()
	if base is None:
		return False
	resolved = None
	try:
		resolved = base.op(text)
	except Exception:
		resolved = None
	if resolved is not None:
		return not (_is_inside_source(source, resolved) or _is_system_path(resolved.path))
	base_depth = _depth_below_source(source, base)
	if base_depth < 0:
		return False
	return climb > base_depth


def _allowed_parent_dat_ref(owner, path_text, allowed_parent_dat_refs):
	if not allowed_parent_dat_refs:
		return False
	text = path_text.strip()
	for owner_path, allowed_path in allowed_parent_dat_refs:
		try:
			if owner.path == owner_path and text == allowed_path:
				return True
		except Exception:
			pass
	return False


def _scan_ref_text(source, owner, label, text, issues, allowed_parent_dat_refs=None):
	if not text:
		return
	if not _allowed_parent_dat_ref(owner, text, allowed_parent_dat_refs) and _path_escapes_source(source, owner, text):
		_add_validation_issue(issues, 'Escapes source', owner, label, text)
	for match in ENGINE_REF_QUOTED_PATH_RE.finditer(text):
		if not _allowed_parent_dat_ref(owner, match.group(1), allowed_parent_dat_refs) and _path_escapes_source(source, owner, match.group(1)):
			_add_validation_issue(issues, 'Escapes source', owner, label, match.group(1))
	owner_depth = _depth_below_source(source, owner)
	for match in ENGINE_REF_PARENT_CALL_RE.finditer(text):
		levels = int(match.group(1) or 1)
		if owner_depth >= 0 and levels > owner_depth:
			_add_validation_issue(issues, 'Escapes source', owner, label, 'parent({})'.format(levels))
	for match in ENGINE_REF_PARENT_SHORTCUT_RE.finditer(text):
		shortcut = match.group(1)
		if _shortcut_escapes(source, owner, shortcut):
			_add_validation_issue(issues, 'Escapes source', owner, label, 'parent.{}'.format(shortcut))
	return


def _scan_par_refs(source, owner, par, issues, allowed_parent_dat_refs=None):
	label = '{}:{}'.format(owner.path, par.name)
	try:
		mode = par.mode
	except Exception:
		mode = None
	if mode == ParMode.EXPRESSION:
		try:
			expr = par.expr or ''
		except Exception:
			expr = ''
		_scan_ref_text(source, owner, label, expr, issues, allowed_parent_dat_refs)
		return
	if mode == ParMode.BIND:
		try:
			bind_expr = par.bindExpr or ''
		except Exception:
			bind_expr = ''
		_scan_ref_text(source, owner, label, bind_expr, issues, allowed_parent_dat_refs)
		return
	if mode == ParMode.EXPORT:
		export_path = ''
		try:
			export_path = par.exportOP.path if par.exportOP is not None else ''
		except Exception:
			export_path = ''
		if export_path and not (export_path == source.path or export_path.startswith(source.path + '/') or _is_system_path(export_path)):
			_add_validation_issue(issues, 'Escapes source', owner, label, export_path)
		return
	try:
		raw = str(par.val)
	except Exception:
		raw = ''
	if not raw:
		return
	try:
		# file paths resolve against the project folder, not the op tree;
		# both processes share the project folder, so they are not escapes
		if par.style in ('File', 'Folder'):
			return
	except Exception:
		pass
	try:
		is_op_par = bool(par.isOP)
	except Exception:
		is_op_par = False
	if is_op_par:
		resolved = None
		try:
			resolved = par.eval()
		except Exception:
			resolved = None
		if resolved is not None and hasattr(resolved, 'path'):
			if not _is_inside_source(source, resolved) and not _is_system_path(resolved.path):
				if _allowed_parent_dat_ref(owner, raw, allowed_parent_dat_refs):
					return
				_add_validation_issue(issues, 'Escapes source', owner, label, resolved.path)
			return
	_scan_ref_text(source, owner, label, raw, issues, allowed_parent_dat_refs)
	return


def _is_reference_table_cell(value):
	text = str(value or '').strip()
	if not text:
		return False
	if len(text) > 120:
		return False
	if re.search(r'\s', text):
		return False
	for marker in ['//', '/*', ';', '(']:
		if marker in text:
			return False
	return text.startswith('/') or text.startswith('../') or text.startswith('parent.')


def _scan_dat_contents(source, dat, issues, allowed_parent_dat_refs=None):
	if dat.OPType != 'tableDAT':
		return
	try:
		for row in range(dat.numRows):
			for col in range(dat.numCols):
				value = dat[row, col].val
				if not _is_reference_table_cell(value):
					continue
				label = '{}[{},{}]'.format(dat.path, row, col)
				_scan_ref_text(source, dat, label, value, issues, allowed_parent_dat_refs)
		return
	except Exception:
		pass
	return


def _is_annotation_helper(opObj):
	path = opObj.path if opObj is not None else ''
	return (
		'/annotation/' in path
		or '/networkbox' in path
		or '/annotate' in path
		or opObj.name.startswith('networkbox')
		or opObj.name.startswith('annotate')
	)


def _is_system_clone_descendant(opObj):
	# clones of TD system networks (e.g. the standard local/time COMP) carry
	# system-tree references by design and travel with any process
	cur = opObj
	while cur is not None:
		try:
			clonePars = cur.pars('clone')
			if clonePars:
				text = clonePars[0].expr if clonePars[0].expr else str(clonePars[0].val)
				if '/sys/' in text or 'op.TDTox' in text:
					return True
		except Exception:
			pass
		try:
			cur = cur.parent()
		except Exception:
			cur = None
	return False


def _validate_engine_io(outer, source, in_rows, out_rows):
	issues = []
	warnings = []
	in_table = _op(outer, 'ENGINE_IN')
	out_table = _op(outer, 'ENGINE_OUT')
	in_headers = _table_headers(in_table)
	out_headers = _table_headers(out_table)
	if not in_rows and not out_rows:
		_add_validation_issue(issues, 'ENGINE contract', outer, 'ENGINE_IN/ENGINE_OUT', 'contract tables are empty')
	if in_table is None:
		_add_validation_issue(issues, 'ENGINE contract', outer, 'ENGINE_IN', 'missing table')
	else:
		for key in ENGINE_IN_HEADERS:
			if key not in in_headers:
				_add_validation_issue(issues, 'ENGINE contract', in_table, 'headers', 'missing column {}'.format(key))
	if out_table is None:
		_add_validation_issue(issues, 'ENGINE contract', outer, 'ENGINE_OUT', 'missing table')
	else:
		for key in ENGINE_OUT_HEADERS:
			if key not in out_headers:
				_add_validation_issue(issues, 'ENGINE contract', out_table, 'headers', 'missing column {}'.format(key))
	seen_inputs = set()
	allowed_parent_dat_refs = []
	for row in in_rows:
		name = row.get('name', '')
		transmitter = row.get('transmitter', '')
		receiver = row.get('receiver', '')
		kind = row.get('kind', '').lower()
		local = source.op(receiver) if receiver else None
		tx = outer.op(transmitter) if transmitter else None
		txInput = None
		try:
			if tx is not None and len(tx.inputs) > 0:
				txInput = tx.inputs[0]
		except Exception:
			txInput = None
		if name in seen_inputs:
			_add_validation_issue(issues, 'ENGINE contract', in_table or outer, name, 'duplicated input name')
		seen_inputs.add(name)
		if not ENGINE_NAME_RE.match(name):
			_add_validation_issue(issues, 'ENGINE contract', in_table or outer, name, 'invalid name; use letters, numbers, underscore')
		if not transmitter:
			_add_validation_issue(issues, 'ENGINE contract', in_table or outer, name, 'missing transmitter')
		if not receiver:
			_add_validation_issue(issues, 'ENGINE contract', in_table or outer, name, 'missing receiver')
		if kind not in ENGINE_KINDS:
			_add_validation_issue(issues, 'ENGINE contract', in_table or outer, name, 'unsupported kind {}; supported: {}'.format(kind, ', '.join(ENGINE_KINDS)))
		if local is None:
			_add_validation_issue(issues, 'ENGINE contract', in_table or outer, name, 'missing inner op {}'.format(receiver))
		else:
			family = _kind_to_family(kind)
			if family and str(local.family) != family:
				_add_validation_issue(issues, 'ENGINE contract', local, name, 'inner op {} is {}, expected {}'.format(receiver, local.family, family))
			if kind == 'dat':
				expected_path = '../{}'.format(transmitter)
				allowed_parent_dat_refs.append((local.path, expected_path))
				if local.OPType != 'selectDAT':
					_add_validation_issue(issues, 'ENGINE contract', local, name, 'inner op {} must be selectDAT targeting {}'.format(receiver, expected_path))
				else:
					actual_path = ''
					try:
						actual_path = str(local.par.dat.val).strip() if len(local.pars('dat')) > 0 else ''
					except Exception:
						actual_path = ''
					if actual_path != expected_path:
						_add_validation_issue(issues, 'ENGINE contract', local, name, 'inner op {} targets {}, expected {}'.format(receiver, actual_path or '<empty>', expected_path))
		if _required(row.get('required', '')):
			if txInput is None:
				_add_validation_issue(issues, 'ENGINE contract', in_table or outer, name, 'required input has nothing wired into {}'.format(transmitter))
			else:
				family = _kind_to_family(kind)
				if family and str(txInput.family) != family:
					_add_validation_issue(issues, 'ENGINE contract', txInput, name, '{} input is {}, expected {}'.format(transmitter, txInput.family, family))
	seen_outputs = set()
	routing_names = _routing_output_names(outer.parent())
	top_out_rows = []
	for row in out_rows:
		route = row.get('route', '')
		source_node = row.get('source_node', '')
		kind = row.get('kind', '').lower()
		local = source.op(source_node) if source_node else None
		if route in seen_outputs:
			_add_validation_issue(issues, 'ENGINE contract', out_table or outer, route, 'duplicated output route')
		seen_outputs.add(route)
		if not ENGINE_NAME_RE.match(route):
			_add_validation_issue(issues, 'ENGINE contract', out_table or outer, route, 'invalid route; use letters, numbers, underscore')
		if not source_node:
			_add_validation_issue(issues, 'ENGINE contract', out_table or outer, route, 'missing source_node')
		if kind not in ENGINE_KINDS:
			_add_validation_issue(issues, 'ENGINE contract', out_table or outer, route, 'unsupported kind {}; supported: {}'.format(kind, ', '.join(ENGINE_KINDS)))
		if local is None:
			_add_validation_issue(issues, 'ENGINE contract', out_table or outer, route, 'missing source_node op {}'.format(source_node))
		else:
			family = _kind_to_family(kind)
			if family and str(local.family) != family:
				_add_validation_issue(issues, 'ENGINE contract', local, route, 'source_node {} is {}, expected {}'.format(source_node, local.family, family))
		if kind == 'top':
			top_out_rows.append(row)
	# TOP output lanes participate in content routing, so their lane names must
	# match PresetsRoutingTable outputs; everything else is free naming.
	if routing_names:
		for row in top_out_rows:
			route = row.get('route', '')
			if route and route not in routing_names:
				_add_validation_issue(issues, 'Output lane', out_table or outer, route, 'TOP output route must match PresetsRoutingTable outputs ({})'.format(', '.join(routing_names)))
			elif route and _op(outer, route) is None:
				warnings.append('{}: preset has no {} op, engine output will not reach the composite'.format(route, route))
	if not top_out_rows:
		warnings.append('no TOP output lane declared; engine renders nothing visible')
	for child in [source] + source.findChildren():
		if _is_annotation_helper(child) or _is_system_clone_descendant(child):
			continue
		for par in child.pars():
			_scan_par_refs(source, child, par, issues, allowed_parent_dat_refs)
		try:
			if str(child.family) == 'DAT' and child.OPType == 'tableDAT' and len(child.inputs) == 0:
				_scan_dat_contents(source, child, issues, allowed_parent_dat_refs)
		except Exception:
			pass
	issues = _dedupe_validation_issues(issues)
	try:
		source.store('engine_io_warnings', warnings)
	except Exception:
		pass
	if issues:
		_write_engine_validation(outer, issues)
		summary = _validation_summary(issues, warnings)
		_set_save_status(outer, summary, warnings)
		try:
			ui.status = summary
		except Exception:
			pass
		raise Exception(summary)
	_write_engine_validation(outer, [])
	return warnings


def _write_contract_table(source, name, headers, rows, node_y):
	table = source.op(name)
	created = False
	if table is None:
		table = source.create(tableDAT, name)
		created = True
		table.nodeX = -350
		table.nodeY = node_y
		table.viewer = True
	table.clear()
	table.appendRow(headers)
	for row in rows:
		table.appendRow([row.get(key, '') for key in headers])
	return table, created


def _write_contract(source, in_rows, out_rows):
	stale = source.op('ENGINE_CONTRACT')
	if stale is not None:
		try:
			stale.destroy()
		except Exception:
			pass
	created = []
	table, was_created = _write_contract_table(source, 'ENGINE_IN', ENGINE_IN_HEADERS, in_rows, 450)
	if was_created:
		created.append(table)
	table, was_created = _write_contract_table(source, 'ENGINE_OUT', ENGINE_OUT_HEADERS, out_rows, 375)
	if was_created:
		created.append(table)
	return created


def _park_input_receivers_for_save(source, rows):
	states = []
	if source is None:
		return states
	for row in rows:
		receiver_name = row.get('receiver', '')
		receiver = source.op(receiver_name) if receiver_name else None
		if receiver is None or len(receiver.pars('active')) == 0:
			continue
		try:
			states.append((receiver, receiver.par.active.eval()))
			receiver.par.active = False
		except Exception:
			pass
	return states


def _restore_input_receivers(states):
	for receiver, value in states:
		try:
			receiver.par.active = value
		except Exception:
			pass
	return


def SetupEngineRoom(content, slot_count=None):
	if isinstance(content, str):
		content = op(content)
	if content is None:
		raise Exception('No Content COMP specified')
	_ensure_engine_room_builder_dat(content)
	room = _op(content, 'EngineRoom')
	if room is None:
		room = content.create(baseCOMP, 'EngineRoom')
		room.nodeX = -900
		room.nodeY = 1200
	room.allowCooking = True
	if 'ContentPreset' in room.tags:
		room.tags.remove('ContentPreset')

	if slot_count is None:
		try:
			slot_count = int(room.par.Slotcount.eval()) if len(room.pars('Slotcount')) > 0 else 2
		except Exception:
			slot_count = 2
	slot_count = max(1, int(slot_count))

	_ensure_int(room, 'EngineRoom', 'Slotcount', slot_count, 'Slot Count')
	_ensure_pulse(room, 'EngineRoom', 'Applyslotcount', 'Apply Slot Count')
	_ensure_file(room, 'EngineRoom', 'Enginehosttoxpath', HOST_TOX_PATH, 'Engine Host Tox Path')
	_ensure_str(room, 'EngineRoom', 'Engineionamespace', 'EngineIo', 'Engine IO Namespace')
	_set_read_only(_ensure_str(room, 'EngineRoom', 'Status', 'idle', 'Status'), True)
	_ensure_slotcount_exec(room)
	_populate_setup_targets(room)
	_ensure_pulse(room, 'Setup', 'Setuprefresh', 'Refresh Targets')
	_ensure_pulse(room, 'Setup', 'Setuppreset', 'Set Up Selected Preset')
	_ensure_setup_exec(room)

	classDat = _ensure_engine_room_class_dat(room)
	room.par.ext0object = 'me.op("./EngineRoomClass").module.EngineRoomClass(me)'
	room.par.ext0name = 'EngineRoomClass'
	room.par.ext0promote = True

	status = _op(room, 'slot_status')
	if status is None:
		status = room.create(tableDAT, 'slot_status')
		status.nodeX = -500
		status.nodeY = 50
	status.clear()
	status.appendRow(['slot', 'run_id', 'owner', 'tox', 'state', 'ready'])

	black = _op(room, 'BLACK')
	if black is None:
		black = room.create(constantTOP, 'BLACK')
		black.nodeX = -500
		black.nodeY = -250
	black.par.outputresolution = 'custom'
	# fallback output resolution follows the content system when it exposes
	# Resolutionw/h custom parameters
	blackW, blackH = 1280, 720
	try:
		if len(content.pars('Resolutionw')) > 0 and len(content.pars('Resolutionh')) > 0:
			blackW = int(content.par.Resolutionw.eval())
			blackH = int(content.par.Resolutionh.eval())
	except Exception:
		pass
	black.par.resolutionw = blackW
	black.par.resolutionh = blackH
	black.par.colorr = 0
	black.par.colorg = 0
	black.par.colorb = 0
	black.par.alpha = 1

	for i in range(1, int(slot_count) + 1):
		slot = _ensure_slot(room, i)
		_ensure_slot_output(room, slot)
		_ensure_slot_host_status(room, slot)
	try:
		room.par.reinitextensions.pulse()
	except Exception:
		pass
	try:
		room.ext.EngineRoomClass.WriteStatus()
	except Exception:
		pass
	return room


def _default_tox_path(outer):
	return '{}/{}.tox'.format(TOX_DIR, outer.name)


def _ensure_timeline_source(outer):
	src = _op(outer, 'src_Timeline')
	if src is None:
		src = outer.create(scriptCHOP, 'src_Timeline')
	_set_node_layout(src)
	src.viewer = True
	callbacks = _ensure_engine_timeline_class_dat(outer)
	_set_node_layout(_op(outer, 'src_Timeline_callbacks'))
	if len(src.pars('callbacks')) > 0:
		src.par.callbacks = callbacks
	if len(src.pars('timeslice')) > 0:
		src.par.timeslice = False
	return src


def _ensure_timeline_source_callbacks(source):
	callbacks = _op(source, 'EngineTimelineSourceCallbacks')
	if callbacks is None:
		callbacks = source.create(textDAT, 'EngineTimelineSourceCallbacks')
	callbacks.nodeX = 50
	callbacks.nodeY = 575
	callbacks.viewer = True
	callbacks.par.file = 'SRC/CuryCue/EngineTimelineSourceCallbacks.py'
	callbacks.par.syncfile = True
	callbacks.par.language = 'python'
	return callbacks


def _ensure_timeline_receiver(source):
	rx = _op(source, 'rx_timeline')
	if rx is None:
		rx = source.create(sharedmeminCHOP, 'rx_timeline')
	rx.nodeX = -625
	rx.nodeY = 700
	rx.viewer = True
	if len(rx.pars('memtype')) > 0:
		rx.par.memtype = 'local'
	if len(rx.pars('active')) > 0:
		rx.par.active = True
	return rx


def _ensure_timeline_status(source):
	callbacks = _ensure_timeline_source_callbacks(source)
	status_src = _op(source, 'status_Timeline')
	if status_src is None:
		status_src = source.create(scriptCHOP, 'status_Timeline')
	status_src.nodeX = 50
	status_src.nodeY = 700
	status_src.viewer = True
	if len(status_src.pars('callbacks')) > 0:
		status_src.par.callbacks = callbacks
	if len(status_src.pars('timeslice')) > 0:
		status_src.par.timeslice = False

	status = _op(source, 'out_Status')
	if status is None or status.OPType != 'outCHOP':
		if status is not None:
			try:
				status.destroy()
			except Exception:
				pass
		status = source.create(outCHOP, 'out_Status')
	status.nodeX = 250
	status.nodeY = 700
	status.viewer = True
	_connect(status_src, status, 0)

	exec_dat = _op(source, 'TimelineCommandExec')
	if exec_dat is None:
		exec_dat = source.create(chopexecuteDAT, 'TimelineCommandExec')
	exec_dat.nodeX = -425
	exec_dat.nodeY = 700
	exec_dat.viewer = True
	exec_dat.par.file = 'SRC/CuryCue/EngineTimelineSourceCallbacks.py'
	exec_dat.par.syncfile = True
	exec_dat.par.language = 'python'
	if len(exec_dat.pars('chop')) > 0:
		exec_dat.par.chop = 'rx_timeline'
	if len(exec_dat.pars('active')) > 0:
		exec_dat.par.active = True
	if len(exec_dat.pars('valuechange')) > 0:
		exec_dat.par.valuechange = True
	if len(exec_dat.pars('offtoon')) > 0:
		exec_dat.par.offtoon = False
	if len(exec_dat.pars('ontooff')) > 0:
		exec_dat.par.ontooff = False
	if len(exec_dat.pars('whileon')) > 0:
		exec_dat.par.whileon = False
	if len(exec_dat.pars('whileoff')) > 0:
		exec_dat.par.whileoff = False
	return status


def _ensure_timeline_profile(outer):
	source = _op(outer, outer.name)
	if source is None:
		return False
	MigrateEngineIOTables(outer, destroy_legacy=True)
	_ensure_timeline_io_rows(outer)
	_ensure_timeline_source(outer)
	_ensure_timeline_receiver(source)
	_ensure_timeline_status(source)
	return True


def _configured_preset(outer):
	if isinstance(outer, str):
		outer = op(outer)
	if outer is None:
		raise Exception('No preset specified')
	if len(outer.pars('Enginecapable')) == 0:
		raise Exception('{} is not set up for EngineRoom; run SetupPreset first'.format(outer.path))
	if _op(outer, outer.name) is None:
		raise Exception('{} has no same-name source'.format(outer.path))
	return outer


def AddTimelineProfile(outer):
	outer = _configured_preset(outer)
	if not _ensure_timeline_profile(outer):
		raise Exception('{} timeline profile setup failed'.format(outer.path))
	# timeline is the one input whose source is builder-generated (src_Timeline),
	# so the builder wires it into the transmitter explicitly. EnsureOps creates
	# tx_timeline/rx_timeline; then src_Timeline -> tx_timeline. (Generic typed
	# inputs leave tx empty for the user to wire.)
	try:
		if hasattr(outer.ext, 'EngineIoClass'):
			outer.ext.EngineIoClass.EnsureOps()
	except Exception:
		pass
	src = _op(outer, 'src_Timeline')
	tx = _op(outer, 'tx_timeline')
	if src is not None and tx is not None:
		_connect(src, tx, 0)
	_refresh_preset_io_route(outer)
	return outer


INPUT_KINDS = ('chop', 'top', 'dat')


def AddInput(outer, kind):
	# Generic typed input: a line into the preset of TD type chop/top/dat.
	# EngineIoClass.EnsureOps() is the single creator — it builds tx_<kind>
	# (outer transmitter) + rx_<kind> (inner receiver) for every ENGINE_IN
	# row, for all three families. No per-type code here, no semantic names.
	outer = _configured_preset(outer)
	kind = str(kind).strip().lower()
	if kind not in INPUT_KINDS:
		raise Exception('Unknown input kind {}; expected one of {}'.format(kind, ', '.join(INPUT_KINDS)))
	MigrateEngineIOTables(outer, destroy_legacy=True)
	_upsert_engine_in_row(outer, [kind, 'tx_{}'.format(kind), 'rx_{}'.format(kind), kind, '0'])
	try:
		if hasattr(outer.ext, 'EngineIoClass'):
			outer.ext.EngineIoClass.EnsureOps()
	except Exception:
		pass
	_refresh_preset_io_route(outer)
	return outer


def AddOutputLane(outer, routing_name=None):
	outer = _configured_preset(outer)
	routing_name = routing_name or (outer.par.Outputlane.eval() if len(outer.pars('Outputlane')) > 0 else '')
	if not routing_name or routing_name == SETUP_NO_TARGET:
		raise Exception('No output lane selected')
	if routing_name not in _routing_output_names(outer.parent()):
		raise Exception('{} is not in PresetsRoutingTable'.format(routing_name))
	if _op(outer, routing_name) is None:
		raise Exception('{} has no outer output {}'.format(outer.path, routing_name))
	MigrateEngineIOTables(outer, destroy_legacy=True)
	source_node = _source_top_for_route(outer, routing_name)
	if not source_node:
		raise Exception('{} has no source TOP output for {}'.format(outer.path, routing_name))
	_upsert_engine_out_row(outer, [routing_name, source_node, 'top', '1'])
	_ensure_output_gate(outer, routing_name)
	_refresh_preset_io_route(outer)
	return outer


def _freeze_root_panel_size(source):
	if source is None:
		return
	for parName in ['w', 'h']:
		pars = source.pars(parName)
		if len(pars) == 0:
			continue
		par = pars[0]
		try:
			text = par.expr if par.expr else str(par.val)
		except Exception:
			text = ''
		if 'parent.vcont' not in text and 'ContentSystemBar' not in text:
			continue
		try:
			value = par.eval()
		except Exception:
			value = par.val
		_set_constant(par, value)
	return


def _routing_output_names(content):
	table = _op(content, 'PresetsRoutingTable') if content is not None else None
	if table is None or table.numRows < 2:
		return []
	headers = [table[0, col].val.strip() for col in range(table.numCols)]
	try:
		source_col = headers.index('Preset source')
	except Exception:
		source_col = 0
	try:
		par_col = headers.index('Composite par')
	except Exception:
		par_col = -1
	names = []
	for row in range(1, table.numRows):
		name = table[row, source_col].val.strip() if source_col < table.numCols else ''
		if not name:
			continue
		if par_col >= 0 and par_col < table.numCols:
			if table[row, par_col].val.strip().lower() != 'tops':
				continue
		if name not in names:
			names.append(name)
	return names


def _default_routing_output_name(content):
	names = _routing_output_names(content)
	return names[0] if names else ''


def _populate_output_lane_menu(outer):
	if isinstance(outer, str):
		outer = op(outer)
	if outer is None:
		return []
	output_names = _routing_output_names(outer.parent())
	if output_names:
		names = output_names
		labels = output_names
		default_name = output_names[0]
	else:
		names = [SETUP_NO_TARGET]
		labels = ['(no output lanes)']
		default_name = SETUP_NO_TARGET
	if len(outer.pars('Outputlane')) > 0:
		par = outer.par.Outputlane
		try:
			current = par.eval()
		except Exception:
			current = None
		par.menuNames = names
		par.menuLabels = labels
		selected = current if current in names else default_name
		par.menuIndex = names.index(selected) if selected in names else 0
	else:
		_ensure_menu(outer, 'EngineRoom', 'Outputlane', names, labels, default_name, 'Output Lane')
	return output_names


def _selector_name(output_name):
	return '{}_SELECT'.format(output_name)


def _managed_gate_names(output_names):
	names = ['ENGINE_ROOM_SELECT', 'ENGINE_ROOM_SWITCH', 'ENGINE_ROOM_READY_SWITCH', 'ENGINE_ROOM_ENGINE_SELECT', 'ENGINE_ROOM_BLACK']
	for output_name in output_names:
		names.append(_selector_name(output_name))
	return names


def _gate_target(outer, output_name):
	out = _op(outer, output_name)
	if out is None:
		return None
	try:
		if len(out.inputs) > 0 and out.inputs[0] is not None:
			return out.inputs[0]
	except Exception:
		pass
	return out


def _top_from_source(outer, source, output_name):
	if source is None:
		return None
	try:
		if str(source.family) == 'TOP':
			return source
	except Exception:
		pass
	names = []
	try:
		rows = ReadEngineOut(outer)
	except Exception:
		rows = []
	top_out_rows = [row for row in rows if row.get('kind', '').lower() == 'top']
	for row in top_out_rows:
		name = row.get('source_node', '')
		if row.get('route', '') == output_name or name == output_name:
			if name and name not in names:
				names.append(name)
	if len(top_out_rows) == 1 and output_name == _default_routing_output_name(outer.parent()):
		name = top_out_rows[0].get('source_node', '')
		if name and name not in names:
			names.append(name)
	if output_name and output_name not in names:
		names.append(output_name)
	for name in names:
		try:
			top = source.op(name)
			if top is not None and str(top.family) == 'TOP':
				return top
		except Exception:
			pass
	# structural fallback: the op feeding the source's first TOP output connector
	try:
		for connector in source.outputConnectors:
			outOp = connector.outOP
			if outOp is not None and str(outOp.family) == 'TOP':
				return outOp
	except Exception:
		pass
	return None


def _ensure_output_gate(outer, output_name):
	target = _gate_target(outer, output_name)
	if target is None:
		return None

	output_names = _routing_output_names(outer.parent())
	default_output = output_names[0] if output_names else output_name
	selector_name = _selector_name(output_name)
	selector = _op(outer, selector_name)
	if selector is None and output_name == default_output:
		legacy = _op(outer, 'ENGINE_ROOM_SELECT')
		if legacy is not None:
			try:
				legacy.name = selector_name
				selector = legacy
			except Exception:
				selector = legacy
	if selector is None:
		selector = outer.create(selectTOP, selector_name)
	# Output selectors are managed EngineRoom scaffold nodes; keep their
	# placement canonical around the user's output lane.
	selector.nodeX = target.nodeX - 250
	selector.nodeY = target.nodeY - 125
	selector.viewer = True

	current_input = target.inputs[0] if len(target.inputs) > 0 else _op(outer, outer.name)
	if current_input is not None and current_input.name not in _managed_gate_names(output_names):
		outer.store('engine_room_native_source_{}'.format(output_name), current_input.path)
		if output_name == default_output:
			outer.store('engine_room_native_source', current_input.path)

	native_path = outer.fetch('engine_room_native_source_{}'.format(output_name), '')
	if not native_path and output_name == default_output:
		native_path = outer.fetch('engine_room_native_source', '')
	native = op(native_path) if native_path else None
	if native is not None and native.path != outer.path and not native.path.startswith(outer.path + '/'):
		native = None
	if native is None:
		native = _op(outer, outer.name)
		if native is not None:
			outer.store('engine_room_native_source_{}'.format(output_name), native.path)
			if output_name == default_output:
				outer.store('engine_room_native_source', native.path)
	native_top = _top_from_source(outer, native, output_name)
	if native_top is not None:
		try:
			selector.par.top = native_top
		except Exception:
			selector.par.top = native_top.path
	_connect(selector, target, 0)
	return selector


def _install_preset_pars(outer, tox_path):
	_ensure_menu(outer, 'EngineRoom', 'Rendermode',
		['native', 'engine_room'], ['Native', 'Engine Room'], 'native', 'Render Mode')
	_destroy_custom_par(outer, 'Playbackprofile')
	# the output contract lives in ENGINE_OUT; a separate Mainoutput par
	# duplicated it with conflicting semantics and is retired
	_destroy_custom_par(outer, 'Mainoutput')
	_set_start_section(_ensure_file(outer, 'EngineRoom', 'Enginetoxpath', tox_path, 'Engine Tox Path'), True)
	_ensure_str(outer, 'EngineRoom', 'Enginesubcomp', '', 'Engine SubCOMP')
	_set_start_section(_ensure_pulse(outer, 'EngineRoom', 'Saveenginetox', 'Save Engine Tox'), True)
	_set_start_section(_set_read_only(_ensure_str(outer, 'EngineRoom', 'Enginestate', 'native', 'Engine State'), True), True)
	_set_read_only(_ensure_str(outer, 'EngineRoom', 'Engineslot', '', 'Engine Slot'), True)
	_set_start_section(_set_read_only(_ensure_str(outer, 'EngineRoom', 'Enginesavestatus', '', 'Engine Save Status'), True), True)
	_set_read_only(_ensure_str(outer, 'EngineRoom', 'Engineiowarnings', '', 'Engine IO Warnings'), True)
	_set_read_only(_ensure_toggle(outer, 'EngineWindow', 'Hasenginewindow', False, 'Has Engine Window'), True)
	_set_read_only(_ensure_str(outer, 'EngineWindow', 'Enginewindowtarget', '', 'Engine Window Target'), True)
	_set_read_only(_ensure_str(outer, 'EngineWindow', 'Enginewindowtitle', '', 'Engine Window Title'), True)
	_set_read_only(_ensure_int(outer, 'EngineWindow', 'Enginewindoww', 0, 'Engine Window W'), True)
	_set_read_only(_ensure_int(outer, 'EngineWindow', 'Enginewindowh', 0, 'Engine Window H'), True)
	return


def _sort_engine_room_page(outer):
	page = None
	for custom_page in outer.customPages:
		if custom_page.name == 'EngineRoom':
			page = custom_page
			break
	if page is None:
		return
	page_par_names = set([par.name for par in page.pars])
	order = [
		'Rendermode',
		'Enginetoxpath',
		'Enginesubcomp',
		'Saveenginetox',
		'Enginestate',
		'Engineslot',
		'Enginesavestatus',
		'Engineiowarnings',
		'Outputlane',
		'Addoutputlane',
		'Addtimelineio',
		'Adddatinput',
		'Addchopinput',
		'Addtopinput',
		'Createpresetui',
		'Enginecapable',
	]
	names = [name for name in order if name in page_par_names]
	if not names:
		return
	try:
		page.sort(*names)
	except Exception:
		pass
	return


def _ensure_preset_capability_pars(outer):
	_populate_output_lane_menu(outer)
	_set_start_section(outer.par.Outputlane if len(outer.pars('Outputlane')) > 0 else None, True)
	_ensure_pulse(outer, 'EngineRoom', 'Addoutputlane', 'Add Output Lane')
	_set_start_section(_ensure_pulse(outer, 'EngineRoom', 'Addtimelineio', 'Add Timeline IO'), True)
	_set_start_section(_ensure_pulse(outer, 'EngineRoom', 'Adddatinput', 'Add DAT input'), True)
	_ensure_pulse(outer, 'EngineRoom', 'Addchopinput', 'Add CHOP input')
	_ensure_pulse(outer, 'EngineRoom', 'Addtopinput', 'Add TOP input')
	_set_start_section(_ensure_pulse(outer, 'EngineRoom', 'Createpresetui', 'Create Preset UI'), True)
	_set_start_section(_set_read_only(_ensure_toggle(outer, 'EngineRoom', 'Enginecapable', True, 'Allow Engine Room'), True), True)
	_destroy_custom_par(outer, 'Addcontrolinput')
	_sort_engine_room_page(outer)
	return


def _set_preset_viewer(outer):
	for output_name in _routing_output_names(outer.parent()):
		if _op(outer, output_name) is None:
			continue
		try:
			if len(outer.pars('opviewer')) > 0:
				outer.par.opviewer = './{}'.format(output_name)
				return True
		except Exception:
			pass
	return False


def _ensure_gate(outer):
	black = _op(outer, 'ENGINE_ROOM_BLACK')
	if black is None:
		black = outer.create(constantTOP, 'ENGINE_ROOM_BLACK')
	_set_node_layout(black)
	black.viewer = True
	black.par.outputresolution = 'custom'
	_set_expr(black.par.resolutionw, 'parent.vcont.par.Resolutionw')
	_set_expr(black.par.resolutionh, 'parent.vcont.par.Resolutionh')
	black.par.colorr = 0
	black.par.colorg = 0
	black.par.colorb = 0
	black.par.alpha = 1

	selectors = []
	for output_name in _routing_output_names(outer.parent()):
		selector = _ensure_output_gate(outer, output_name)
		if selector is not None:
			selectors.append(selector)
	for oldName in ['ENGINE_ROOM_SWITCH', 'ENGINE_ROOM_READY_SWITCH', 'ENGINE_ROOM_ENGINE_SELECT']:
		old = _op(outer, oldName)
		if old is not None:
			old.destroy()
	return selectors[0] if selectors else None


def _ensure_preset_pulse_exec(outer):
	pex = _op(outer, 'EngineRoomPulseExec')
	if pex is None:
		pex = outer.create(parameterexecuteDAT, 'EngineRoomPulseExec')
	_set_node_layout(pex)
	pex.viewer = True
	pex.par.op = '..'
	pex.par.pars = 'Saveenginetox Addtimelineio Addchopinput Addtopinput Adddatinput Addoutputlane Createpresetui'
	pex.par.onpulse = True
	pex.par.valuechange = False
	pex.par.valueschanged = False
	pex.par.custom = True
	pex.par.builtin = False
	pex.text = """def onPulse(par):
\tpreset = parent()
\tbuilderOp = preset.parent().op('EngineRoomBuilder')
\tif builderOp is None:
\t\traise Exception('EngineRoomBuilder is missing next to presets')
\ttry:
\t\tif par.name == 'Saveenginetox':
\t\t\ttox_path = builderOp.module.SaveEngineTox(preset)
\t\t\tui.status = 'Saved engine-room tox: {}'.format(tox_path)
\t\telif par.name == 'Addtimelineio':
\t\t\tbuilderOp.module.AddTimelineProfile(preset)
\t\t\tui.status = 'EngineRoom timeline IO added: {}'.format(preset.path)
\t\telif par.name == 'Addchopinput':
\t\t\tbuilderOp.module.AddInput(preset, 'chop')
\t\t\tui.status = 'EngineRoom CHOP input added: {}'.format(preset.path)
\t\telif par.name == 'Addtopinput':
\t\t\tbuilderOp.module.AddInput(preset, 'top')
\t\t\tui.status = 'EngineRoom TOP input added: {}'.format(preset.path)
\t\telif par.name == 'Adddatinput':
\t\t\tbuilderOp.module.AddInput(preset, 'dat')
\t\t\tui.status = 'EngineRoom DAT input added: {}'.format(preset.path)
\t\telif par.name == 'Addoutputlane':
\t\t\tlane = preset.par.Outputlane.eval() if len(preset.pars('Outputlane')) > 0 else ''
\t\t\tbuilderOp.module.AddOutputLane(preset, lane)
\t\t\tui.status = 'EngineRoom output lane added: {} {}'.format(preset.path, lane)
\t\telif par.name == 'Createpresetui':
\t\t\tpresetUi = builderOp.module.CreatePresetUi(preset)
\t\t\tui.status = 'Preset UI ready: {}'.format(presetUi.path)
\t\t\ttry:
\t\t\t\tbar = op('/project1/ServerShowModeSideUI/ContentSystemBarV2')
\t\t\t\tif bar is not None and hasattr(bar.ext, 'ContentSystemBar'):
\t\t\t\t\tbar.ext.ContentSystemBar.ForceRefresh()
\t\t\texcept Exception:
\t\t\t\tpass
\texcept Exception as e:
\t\tif par.name == 'Saveenginetox':
\t\t\tif len(preset.pars('Enginesavestatus')) > 0:
\t\t\t\tpreset.par.Enginesavestatus = 'error: {}'.format(e)[:400]
\t\tui.status = 'Engine-room action failed: {}'.format(e)
\t\traise
\treturn
"""
	return pex


def _refresh_preset_io_route(outer):
	try:
		if not hasattr(outer.ext, 'EngineIoClass'):
			return False
		armed = bool(outer.par.Armed.eval()) if len(outer.pars('Armed')) > 0 else False
		active = float(outer.par.Active.eval()) if len(outer.pars('Active')) > 0 else 0
		if armed or active > 0:
			return outer.ext.EngineIoClass.SetNativeRoute()
		outer.ext.EngineIoClass.DisableTransmitters()
		return True
	except Exception:
		return False


def _request_engine_reload_after_save(outer):
	if outer is None or len(outer.pars('Rendermode')) == 0:
		return False
	try:
		if outer.par.Rendermode.eval() != 'engine_room':
			return False
	except Exception:
		return False
	room = _op(outer.parent(), 'EngineRoom')
	if room is None or not hasattr(room.ext, 'EngineRoomClass'):
		return False
	try:
		return bool(room.ext.EngineRoomClass.ReloadPresetFromDisk(outer.path))
	except Exception:
		return False


def _ensure_preset_state_exec(outer):
	pex = _op(outer, 'EngineRoomStateExec')
	if pex is None:
		pex = outer.create(parameterexecuteDAT, 'EngineRoomStateExec')
	_set_node_layout(pex)
	pex.viewer = True
	pex.par.op = '..'
	pex.par.pars = 'Active Armed Rendermode'
	pex.par.onpulse = False
	pex.par.valuechange = True
	pex.par.valueschanged = False
	pex.par.custom = True
	pex.par.builtin = False
	pex.text = """def onValueChange(par, prev):
\tpreset = parent()
\troom = op('/project1/Content/EngineRoom')
\tif room is not None and hasattr(room.ext, 'EngineRoomClass'):
\t\troom.ext.EngineRoomClass.UpdatePreset(preset)
\treturn
"""
	return pex


def CreatePresetUi(outer):
	if isinstance(outer, str):
		outer = op(outer)
	if outer is None:
		raise Exception('No preset specified')
	presetUi = _op(outer, PRESET_UI_NAME)
	if presetUi is not None and presetUi.OPType != 'containerCOMP':
		raise Exception('{} exists but is not a containerCOMP'.format(presetUi.path))
	if presetUi is None:
		presetUi = outer.create(containerCOMP, PRESET_UI_NAME)
		presetUi.par.w = PRESET_UI_DEFAULT_W
		presetUi.par.h = PRESET_UI_DEFAULT_H
	_set_node_layout(presetUi, PRESET_UI_NAME)
	try:
		presetUi.tags.add('preset_ui')
		if 'content' in presetUi.tags:
			presetUi.tags.remove('content')
	except Exception:
		pass
	try:
		presetUi.color = PRESET_UI_COLOR
	except Exception:
		pass
	try:
		presetUi.viewer = True
	except Exception:
		pass
	try:
		presetUi.allowCooking = _preset_armed(outer)
	except Exception:
		pass
	return presetUi


def _ensure_preset_init_dat(outer):
	source = _op(outer, outer.name)
	if source is None:
		return None
	initDat = _op(source, 'PRESET_INIT')
	if initDat is not None:
		if initDat.OPType != 'textDAT':
			raise Exception('{} exists but is not a textDAT'.format(initDat.path))
		return initDat
	initDat = source.create(textDAT, 'PRESET_INIT')
	_set_node_layout(initDat, 'PRESET_INIT')
	try:
		initDat.viewer = True
	except Exception:
		pass
	try:
		initDat.par.language = 'python'
	except Exception:
		pass
	initDat.text = PRESET_INIT_TEMPLATE
	return initDat


def SetupPreset(outer, tox_path=None):
	if isinstance(outer, str):
		outer = op(outer)
	if outer is None:
		raise Exception('No preset specified')
	_ensure_engine_room_builder_dat(outer.parent())
	tox_path = tox_path if tox_path else _default_tox_path(outer)
	_install_preset_pars(outer, tox_path)
	MigrateEngineIOTables(outer, destroy_legacy=True)
	_ensure_engine_in(outer)
	_ensure_engine_out(outer)
	_set_node_layout(_op(outer, 'ENGINE_VALIDATION'))
	_remove_legacy_engine_settings(outer)
	_ensure_engine_io_class_dat(outer)
	_ensure_engine_room_annotation(outer)
	_sync_engine_window_pars(outer)
	_ensure_preset_init_dat(outer)
	_ensure_gate(outer)
	_set_preset_viewer(outer)
	_ensure_preset_capability_pars(outer)
	_ensure_preset_pulse_exec(outer)
	_ensure_preset_state_exec(outer)
	try:
		outer.par.reinitextensions.pulse()
	except Exception:
		pass
	try:
		if hasattr(outer.ext, 'EngineIoClass'):
			outer.ext.EngineIoClass.EnsureOps()
	except Exception:
		pass
	_refresh_preset_io_route(outer)
	return outer


def SaveEngineTox(outer):
	if isinstance(outer, str):
		outer = op(outer)
	if outer is None:
		raise Exception('No preset specified')
	_set_save_status(outer, 'saving', [])
	source = _op(outer, outer.name)
	try:
		if source is None:
			raise Exception('{} has no same-name source'.format(outer.path))
		MigrateEngineIOTables(outer, destroy_legacy=True)
		_remove_legacy_engine_settings(outer)
		in_rows = ReadEngineIn(outer)
		out_rows = ReadEngineOut(outer)
		_sync_engine_window_pars(outer)
		warnings = _validate_engine_io(outer, source, in_rows, out_rows)
		tox_path = _default_tox_path(outer)
		if len(outer.pars('Enginetoxpath')) > 0:
			outer.par.Enginetoxpath = tox_path
		folder = os.path.dirname(tox_path)
		if folder and not os.path.exists(folder):
			os.makedirs(folder)
		was_cooking = source.allowCooking
		created_contract_tables = []
		receiver_states = []
		source.allowCooking = True
		try:
			created_contract_tables = _write_contract(source, in_rows, out_rows)
			receiver_states = _park_input_receivers_for_save(source, in_rows)
			source.save(tox_path)
		finally:
			_restore_input_receivers(receiver_states)
			for table in created_contract_tables:
				try:
					table.destroy()
				except Exception:
					pass
			if len(outer.pars('Rendermode')) > 0 and outer.par.Rendermode.eval() == 'engine_room':
				source.allowCooking = False
			else:
				source.allowCooking = was_cooking
		try:
			outer.store('engine_io_warnings', warnings)
		except Exception:
			pass
		reload_requested = _request_engine_reload_after_save(outer)
		status = 'saved/reloading: {}'.format(tox_path) if reload_requested else 'saved: {}'.format(tox_path)
		_set_save_status(outer, status, warnings)
		return tox_path
	except Exception as e:
		current_status = ''
		try:
			current_status = outer.par.Enginesavestatus.eval() if len(outer.pars('Enginesavestatus')) > 0 else ''
		except Exception:
			current_status = ''
		if not str(current_status).startswith('Validation failed:'):
			_set_save_status(outer, 'error: {}'.format(e), [])
		raise


