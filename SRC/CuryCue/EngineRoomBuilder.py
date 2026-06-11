import os
import re


TOX_DIR = 'TOX/engine_presets'
HOST_TOX_PATH = 'TOX/engine_hosts/EngineHost.v0.tox'

ENGINE_IO_HEADERS = ['name', 'kind', 'dir', 'required', 'local_op', 'source_op']
ENGINE_CONTRACT_HEADERS = ['name', 'kind', 'dir', 'required', 'local_op']
ENGINE_SETTINGS_HEADERS = ['name', 'source_par', 'target_par', 'kind', 'required']
ENGINE_IO_KINDS = ['top', 'chop']
ENGINE_IO_DIRECTIONS = ['in', 'out']
ENGINE_IO_NAME_RE = re.compile(r'^[A-Za-z0-9_]+$')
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
		return
	try:
		par.readOnly = bool(state)
	except Exception:
		pass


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
	dat.nodeX = -850
	dat.nodeY = 225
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
	dat.nodeX = -850
	dat.nodeY = -175
	dat.par.file = 'SRC/CuryCue/EngineTimelineClass.py'
	dat.par.syncfile = True
	dat.par.language = 'python'
	dat.viewer = True
	timeline = _op(outer, 'src_Timeline')
	if timeline is not None:
		try:
			dat.dock = timeline
		except Exception:
			pass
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


def _ensure_engine_io(outer):
	table = _op(outer, 'ENGINE_IO')
	if table is None:
		table = outer.create(tableDAT, 'ENGINE_IO')
	table.nodeX = -850
	table.nodeY = 425
	table.viewer = True
	headers = _table_headers(table)
	rows = _table_rows(table) if headers else []
	if headers != ENGINE_IO_HEADERS or not rows:
		table.clear()
		table.appendRow(ENGINE_IO_HEADERS)
		lane = _default_routing_output_name(outer.parent()) or 'main'
		table.appendRow([lane, 'top', 'out', '1', _source_main_top_name(outer), ''])
	return table


def _upsert_engine_io_row(outer, values):
	table = _ensure_engine_io(outer)
	headers = _table_headers(table)
	if headers != ENGINE_IO_HEADERS:
		return table
	row_name = values[0]
	target_row = -1
	for row in range(1, table.numRows):
		if table[row, 0].val.strip() == row_name:
			target_row = row
			break
	if target_row < 0:
		table.appendRow(values)
		return table
	for col, value in enumerate(values):
		table[target_row, col] = value
	return table


def _upsert_engine_settings_row(outer, values):
	table = _ensure_engine_settings(outer)
	headers = _table_headers(table)
	if headers != ENGINE_SETTINGS_HEADERS:
		return table
	row_name = values[0]
	target_row = -1
	for row in range(1, table.numRows):
		if table[row, 0].val.strip() == row_name:
			target_row = row
			break
	if target_row < 0:
		table.appendRow(values)
		return table
	for col, value in enumerate(values):
		table[target_row, col] = value
	return table


def _delete_engine_settings_rows(outer, names):
	table = _ensure_engine_settings(outer)
	targets = set(names)
	for row in range(table.numRows - 1, 0, -1):
		if table[row, 0].val.strip() in targets:
			table.deleteRow(row)
	return table


def _ensure_timeline_io_rows(outer):
	_upsert_engine_io_row(outer, ['timeline', 'chop', 'in', '0', 'rx_timeline', 'src_Timeline'])
	_upsert_engine_io_row(outer, ['status', 'chop', 'out', '0', 'out_Status', ''])
	return


def _ensure_engine_settings(outer):
	table = _op(outer, 'ENGINE_SETTINGS')
	if table is None:
		table = outer.create(tableDAT, 'ENGINE_SETTINGS')
	table.nodeX = -850
	table.nodeY = 550
	table.viewer = True
	headers = _table_headers(table)
	if headers != ENGINE_SETTINGS_HEADERS:
		table.clear()
		table.appendRow(ENGINE_SETTINGS_HEADERS)
	return table


def _table_headers(table):
	if table is None or table.numRows == 0:
		return []
	return [table[0, col].val.strip() for col in range(table.numCols)]


def _table_rows(table):
	headers = _table_headers(table)
	rows = []
	if not headers:
		return rows
	for rowIndex in range(1, table.numRows):
		item = {}
		for col, key in enumerate(headers):
			item[key] = table[rowIndex, col].val.strip() if col < table.numCols else ''
		if item.get('name', ''):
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


def ReadEngineIO(outer):
	if isinstance(outer, str):
		outer = op(outer)
	table = _op(outer, 'ENGINE_IO')
	return _table_rows(table)


def ReadEngineSettings(outer):
	if isinstance(outer, str):
		outer = op(outer)
	table = _ensure_engine_settings(outer)
	return _table_rows(table)


def _required(value):
	return str(value).strip().lower() not in ['', '0', 'false', 'no', 'off']


def _setting_kind(kind):
	kind = str(kind or '').strip().lower()
	return kind if kind in ['file', 'str', 'float', 'int', 'toggle'] else 'str'


def _setting_value(value, kind):
	kind = _setting_kind(kind)
	if kind in ['file', 'str']:
		return str(value)
	if kind == 'float':
		return float(value)
	if kind == 'int':
		return int(float(value))
	if kind == 'toggle':
		return bool(value)
	return value


def _ensure_setting_par(source, par_name, kind):
	if source is None or not par_name:
		return None
	existing = source.pars(par_name)
	if len(existing) > 0:
		return existing[0]
	kind = _setting_kind(kind)
	if kind == 'file':
		return _ensure_file(source, 'Engine Settings', par_name, '', par_name)
	if kind == 'float':
		return _ensure_float(source, 'Engine Settings', par_name, 0, par_name)
	if kind == 'int':
		return _ensure_int(source, 'Engine Settings', par_name, 0, par_name)
	if kind == 'toggle':
		return _ensure_toggle(source, 'Engine Settings', par_name, False, par_name)
	return _ensure_str(source, 'Engine Settings', par_name, '', par_name)


def SyncEngineSettings(outer, source=None):
	if isinstance(outer, str):
		outer = op(outer)
	if outer is None:
		raise Exception('No preset specified')
	source = source if source is not None else _op(outer, outer.name)
	if source is None:
		raise Exception('{} has no same-name source'.format(outer.path))
	rows = ReadEngineSettings(outer)
	errors = []
	for row in rows:
		name = row.get('name', '')
		source_par = row.get('source_par', '')
		target_par = row.get('target_par', '')
		kind = _setting_kind(row.get('kind', ''))
		required = _required(row.get('required', ''))
		label = name or source_par or target_par
		if not source_par or not target_par:
			if required:
				errors.append('{} has empty source_par or target_par'.format(label))
			continue
		src = outer.pars(source_par)
		if len(src) == 0:
			if required:
				errors.append('{} missing outer parameter {}'.format(label, source_par))
			continue
		try:
			value = _setting_value(src[0].eval(), kind)
		except Exception as e:
			if required:
				errors.append('{} cannot read {} as {}: {}'.format(label, source_par, kind, e))
			continue
		if required and kind in ['file', 'str'] and not str(value).strip():
			errors.append('{} is required but empty'.format(label))
			continue
		dst = _ensure_setting_par(source, target_par, kind)
		if dst is None:
			if required:
				errors.append('{} cannot create inner parameter {}'.format(label, target_par))
			continue
		_set_constant(dst, value)
	if errors:
		raise Exception('ENGINE_SETTINGS sync failed: {}'.format('; '.join(errors)))
	return rows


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


def _scan_ref_text(source, owner, label, text, errors):
	if not text:
		return
	if _path_escapes_source(source, owner, text):
		errors.append('{} references a path above the engine source: {}'.format(label, text.strip()[:80]))
	for match in ENGINE_REF_QUOTED_PATH_RE.finditer(text):
		if _path_escapes_source(source, owner, match.group(1)):
			errors.append('{} references a path above the engine source: {}'.format(label, match.group(1)[:80]))
	owner_depth = _depth_below_source(source, owner)
	for match in ENGINE_REF_PARENT_CALL_RE.finditer(text):
		levels = int(match.group(1) or 1)
		if owner_depth >= 0 and levels > owner_depth:
			errors.append('{} climbs above the engine source: parent({})'.format(label, levels))
	for match in ENGINE_REF_PARENT_SHORTCUT_RE.finditer(text):
		shortcut = match.group(1)
		if _shortcut_escapes(source, owner, shortcut):
			errors.append('{} uses parent.{} which resolves outside the engine source'.format(label, shortcut))
	return


def _scan_par_refs(source, owner, par, errors):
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
		_scan_ref_text(source, owner, label, expr, errors)
		return
	if mode == ParMode.BIND:
		try:
			bind_expr = par.bindExpr or ''
		except Exception:
			bind_expr = ''
		_scan_ref_text(source, owner, label, bind_expr, errors)
		return
	if mode == ParMode.EXPORT:
		export_path = ''
		try:
			export_path = par.exportOP.path if par.exportOP is not None else ''
		except Exception:
			export_path = ''
		if export_path and not (export_path == source.path or export_path.startswith(source.path + '/') or _is_system_path(export_path)):
			errors.append('{} is exported from {} outside the engine source'.format(label, export_path))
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
				errors.append('{} references {} outside the engine source'.format(label, resolved.path))
			return
	_scan_ref_text(source, owner, label, raw, errors)
	return


def _scan_dat_contents(source, dat, errors):
	try:
		for row in range(dat.numRows):
			for col in range(dat.numCols):
				label = '{}[{},{}]'.format(dat.path, row, col)
				_scan_ref_text(source, dat, label, dat[row, col].val, errors)
		return
	except Exception:
		pass
	try:
		_scan_ref_text(source, dat, dat.path, dat.text, errors)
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


def _validate_engine_io(outer, source, rows):
	errors = []
	warnings = []
	headers = _table_headers(_op(outer, 'ENGINE_IO'))
	if not rows:
		errors.append('ENGINE_IO is empty')
	for key in ENGINE_IO_HEADERS:
		if key not in headers:
			errors.append('ENGINE_IO missing column {}'.format(key))
	seenNames = set()
	for row in rows:
		name = row.get('name', '')
		kind = row.get('kind', '').lower()
		direction = row.get('dir', '').lower()
		localName = row.get('local_op', '')
		sourceName = row.get('source_op', '')
		local = source.op(localName) if localName else None
		tx = outer.op('tx_{}'.format(name)) if direction == 'in' and name else None
		txInput = None
		try:
			if tx is not None and len(tx.inputs) > 0:
				txInput = tx.inputs[0]
		except Exception:
			txInput = None
		if name in seenNames:
			errors.append('{} is duplicated in ENGINE_IO'.format(name))
		seenNames.add(name)
		if not ENGINE_IO_NAME_RE.match(name):
			errors.append('{} has invalid name; use letters, numbers, underscore'.format(name))
		if kind not in ENGINE_IO_KINDS:
			errors.append('{} has unsupported kind {}; supported: {}'.format(name, kind, ', '.join(ENGINE_IO_KINDS)))
		if direction not in ENGINE_IO_DIRECTIONS:
			errors.append('{} has invalid dir {}'.format(name, direction))
		if local is None:
			errors.append('{} missing local_op {}'.format(name, localName))
		else:
			family = _kind_to_family(kind)
			if family and str(local.family) != family:
				errors.append('{} local_op {} is {}, expected {}'.format(name, localName, local.family, family))
		if direction == 'in' and _required(row.get('required', '')):
			if txInput is None:
				if not sourceName:
					errors.append('{} required input has no source_op or tx_{} input'.format(name, name))
				elif outer.op(sourceName) is None:
					errors.append('{} missing source_op {}'.format(name, sourceName))
			else:
				family = _kind_to_family(kind)
				if family and str(txInput.family) != family:
					errors.append('{} tx_{} input is {}, expected {}'.format(name, name, txInput.family, family))
		if direction == 'out' and sourceName:
			warnings.append('{} is output; source_op is ignored'.format(name))
	# TOP output lanes participate in content routing, so their lane names must
	# match PresetsRoutingTable outputs; everything else is free naming
	routing_names = _routing_output_names(outer.parent())
	top_out_rows = [row for row in rows if row.get('dir', '').lower() == 'out' and row.get('kind', '').lower() == 'top']
	if routing_names:
		for row in top_out_rows:
			name = row.get('name', '')
			if name and name not in routing_names:
				errors.append('{} is a TOP output lane; lane names must match PresetsRoutingTable outputs ({})'.format(name, ', '.join(routing_names)))
			elif name and _op(outer, name) is None:
				warnings.append('{}: preset has no {} op, engine output will not reach the composite'.format(name, name))
	if not top_out_rows:
		warnings.append('no TOP output lane declared; engine renders nothing visible')
	for child in [source] + source.findChildren():
		if _is_annotation_helper(child) or _is_system_clone_descendant(child):
			continue
		for par in child.pars():
			_scan_par_refs(source, child, par, errors)
		try:
			if str(child.family) == 'DAT' and child.OPType in ['textDAT', 'tableDAT'] and len(child.inputs) == 0:
				_scan_dat_contents(source, child, errors)
		except Exception:
			pass
	errors = list(dict.fromkeys(errors))
	try:
		source.store('engine_io_warnings', warnings)
	except Exception:
		pass
	if errors:
		raise Exception('ENGINE_IO validation failed: {}'.format('; '.join(errors)))
	return warnings


def _write_contract(source, rows):
	contract = source.op('ENGINE_CONTRACT')
	created = False
	if contract is None:
		contract = source.create(tableDAT, 'ENGINE_CONTRACT')
		created = True
	contract.nodeX = -350
	contract.nodeY = 450
	contract.viewer = True
	contract.clear()
	contract.appendRow(ENGINE_CONTRACT_HEADERS)
	for row in rows:
		contract.appendRow([row.get(key, '') for key in ENGINE_CONTRACT_HEADERS])
	return contract, created


def _park_input_receivers_for_save(source, rows):
	states = []
	if source is None:
		return states
	for row in rows:
		if row.get('dir', '').lower() != 'in':
			continue
		local_op = row.get('local_op', '')
		receiver = source.op(local_op) if local_op else None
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


def _ensure_control_source_select(outer):
	src_params = _op(outer, 'src_Params')
	if src_params is None:
		src_params = outer.create(selectCHOP, 'src_Params')
	src_params.nodeX = -850
	src_params.nodeY = 825
	src_params.viewer = True
	if len(src_params.pars('chops')) > 0:
		src_params.par.chops = ''
	return src_params


def _ensure_timeline_source(outer):
	src = _op(outer, 'src_Timeline')
	if src is None:
		src = outer.create(scriptCHOP, 'src_Timeline')
	src.nodeX = -850
	src.nodeY = -50
	src.viewer = True
	callbacks = _ensure_engine_timeline_class_dat(outer)
	if len(src.pars('callbacks')) > 0:
		src.par.callbacks = callbacks
	if len(src.pars('timeslice')) > 0:
		src.par.timeslice = False
	return src


def _ensure_control_receiver(source):
	rx = _op(source, 'rx_control')
	if rx is None:
		rx = source.create(sharedmeminCHOP, 'rx_control')
	rx.nodeX = -625
	rx.nodeY = 300
	rx.viewer = True
	if len(rx.pars('memtype')) > 0:
		rx.par.memtype = 'local'
	if len(rx.pars('active')) > 0:
		rx.par.active = True
	return rx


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
	_ensure_timeline_io_rows(outer)
	_ensure_timeline_source(outer)
	_ensure_timeline_receiver(source)
	_ensure_timeline_status(source)
	return True


def _set_player_engine_io(outer, main_output=None):
	table = _ensure_engine_io(outer)
	main_output = main_output or _source_main_top_name(outer)
	lane = _default_routing_output_name(outer.parent()) or 'main'
	table.clear()
	table.appendRow(ENGINE_IO_HEADERS)
	table.appendRow([lane, 'top', 'out', '1', main_output, ''])
	table.appendRow(['timeline', 'chop', 'in', '0', 'rx_timeline', 'src_Timeline'])
	table.appendRow(['control', 'chop', 'in', '1', 'rx_control', 'src_Params'])
	table.appendRow(['status', 'chop', 'out', '0', 'out_Status', ''])
	return table


def _ensure_player_settings(outer):
	_upsert_engine_settings_row(outer, ['file', 'File', 'File', 'file', '1'])
	_delete_engine_settings_rows(outer, ['speed', 'Speed', 'playerspeed', 'PlayerSpeed'])
	return _ensure_engine_settings(outer)


def _ensure_player_speed_control(source):
	if source is None or len(source.pars('Speed')) == 0:
		return False
	expr = "max(0.001, float(me.op('rx_control')['PlayerSpeed'])) if me.op('rx_control') is not None and me.op('rx_control').numChans > 0 and me.op('rx_control')['PlayerSpeed'] is not None else 1"
	_set_expr(source.par.Speed, expr)
	_set_read_only(source.par.Speed, True)
	return True


def _ensure_player_movie_index(source):
	if source is None:
		return False
	movie = _op(source, 'moviefilein1')
	if movie is None or len(movie.pars('index')) == 0:
		return False
	baseExpr = "max(0, ((float(op('TIMELINE')['frame']) if op('TIMELINE') is not None and op('TIMELINE')['frame'] is not None else op('AnimationTimeControl').par.Start.eval()) - op('AnimationTimeControl').par.Start.eval()) * max(0.001, parent().par.Speed.eval()))"
	frameCount = 0
	try:
		frameCount = int(getattr(movie, 'trueNumImages', 0) or getattr(movie, 'numImages', 0) or 0)
	except Exception:
		frameCount = 0
	if frameCount > 1:
		expr = "({}) % {}".format(baseExpr, frameCount)
	else:
		expr = baseExpr
	_set_expr(movie.par.index, expr)
	return True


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
		rows = ReadEngineIO(outer)
	except Exception:
		rows = []
	top_out_rows = [row for row in rows if row.get('dir', '').lower() == 'out' and row.get('kind', '').lower() == 'top']
	for row in top_out_rows:
		if row.get('name', '') == output_name or row.get('local_op', '') == output_name:
			name = row.get('local_op', '')
			if name and name not in names:
				names.append(name)
	if len(top_out_rows) == 1 and output_name == _default_routing_output_name(outer.parent()):
		name = top_out_rows[0].get('local_op', '')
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
		# position only freshly created selectors; existing layout is the
		# user's and the builder must not rearrange it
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
	_ensure_toggle(outer, 'EngineRoom', 'Enginecapable', True, 'Engine Capable')
	_ensure_menu(outer, 'EngineRoom', 'Rendermode',
		['native', 'engine_room'], ['Native', 'Engine Room'], 'native', 'Render Mode')
	_destroy_custom_par(outer, 'Playbackprofile')
	# the output contract lives in ENGINE_IO; a separate Mainoutput par
	# duplicated it with conflicting semantics and is retired
	_destroy_custom_par(outer, 'Mainoutput')
	_ensure_file(outer, 'EngineRoom', 'Enginetoxpath', tox_path, 'Engine Tox Path')
	_ensure_str(outer, 'EngineRoom', 'Enginesubcomp', '', 'Engine SubCOMP')
	_ensure_pulse(outer, 'EngineRoom', 'Saveenginetox', 'Save Engine Tox')
	_set_read_only(_ensure_str(outer, 'EngineRoom', 'Enginestate', 'native', 'Engine State'), True)
	_set_read_only(_ensure_str(outer, 'EngineRoom', 'Engineslot', '', 'Engine Slot'), True)
	_set_read_only(_ensure_str(outer, 'EngineRoom', 'Enginesavestatus', '', 'Engine Save Status'), True)
	_set_read_only(_ensure_str(outer, 'EngineRoom', 'Engineiowarnings', '', 'Engine IO Warnings'), True)
	_set_read_only(_ensure_toggle(outer, 'EngineWindow', 'Hasenginewindow', False, 'Has Engine Window'), True)
	_set_read_only(_ensure_str(outer, 'EngineWindow', 'Enginewindowtarget', '', 'Engine Window Target'), True)
	_set_read_only(_ensure_str(outer, 'EngineWindow', 'Enginewindowtitle', '', 'Engine Window Title'), True)
	_set_read_only(_ensure_int(outer, 'EngineWindow', 'Enginewindoww', 0, 'Engine Window W'), True)
	_set_read_only(_ensure_int(outer, 'EngineWindow', 'Enginewindowh', 0, 'Engine Window H'), True)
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
	black.nodeX = -850
	black.nodeY = 100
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
	pex.nodeX = -850
	pex.nodeY = 325
	pex.viewer = True
	pex.par.op = '..'
	pex.par.pars = 'Saveenginetox'
	pex.par.onpulse = True
	pex.par.valuechange = False
	pex.par.valueschanged = False
	pex.par.custom = True
	pex.par.builtin = False
	pex.text = """def onPulse(par):
\tif par.name == 'Saveenginetox':
\t\tpreset = parent()
\t\tbuilderOp = preset.parent().op('EngineRoomBuilder')
\t\tif builderOp is None:
\t\t\traise Exception('EngineRoomBuilder is missing next to presets')
\t\ttry:
\t\t\ttox_path = builderOp.module.SaveEngineTox(preset)
\t\t\tui.status = 'Saved engine-room tox: {}'.format(tox_path)
\t\texcept Exception as e:
\t\t\tif len(preset.pars('Enginesavestatus')) > 0:
\t\t\t\tpreset.par.Enginesavestatus = 'error: {}'.format(e)[:400]
\t\t\tui.status = 'Engine-room tox save failed: {}'.format(e)
\t\t\traise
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


def _ensure_preset_state_exec(outer):
	pex = _op(outer, 'EngineRoomStateExec')
	if pex is None:
		pex = outer.create(parameterexecuteDAT, 'EngineRoomStateExec')
	pex.nodeX = -850
	pex.nodeY = 225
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


def SetupPreset(outer, tox_path=None, playback_profile='realtime'):
	if isinstance(outer, str):
		outer = op(outer)
	if outer is None:
		raise Exception('No preset specified')
	_ensure_engine_room_builder_dat(outer.parent())
	tox_path = tox_path if tox_path else _default_tox_path(outer)
	_install_preset_pars(outer, tox_path)
	_ensure_engine_io(outer)
	_ensure_engine_settings(outer)
	_ensure_engine_io_class_dat(outer)
	_sync_engine_window_pars(outer)
	if playback_profile == 'timeline':
		_ensure_timeline_profile(outer)
	_ensure_gate(outer)
	_set_preset_viewer(outer)
	_ensure_preset_pulse_exec(outer)
	_ensure_preset_state_exec(outer)
	try:
		outer.par.reinitextensions.pulse()
	except Exception:
		pass
	_refresh_preset_io_route(outer)
	return outer


def SetupTimelinePlayerPreset(outer, tox_path=None, main_output=None, save_tox=False, set_engine_mode=False):
	if isinstance(outer, str):
		outer = op(outer)
	if outer is None:
		raise Exception('No preset specified')
	SetupPreset(outer, tox_path=tox_path, playback_profile='timeline')
	source = _op(outer, outer.name)
	if source is None:
		raise Exception('{} has no same-name source'.format(outer.path))
	_ensure_control_source_select(outer)
	_set_player_engine_io(outer, main_output)
	_ensure_timeline_profile(outer)
	_ensure_control_receiver(source)
	_ensure_player_settings(outer)
	SyncEngineSettings(outer, source)
	_ensure_player_speed_control(source)
	_ensure_player_movie_index(source)
	_freeze_root_panel_size(source)
	_refresh_preset_io_route(outer)
	if save_tox:
		SaveEngineTox(outer)
	if set_engine_mode and len(outer.pars('Rendermode')) > 0:
		outer.par.Rendermode = 'engine_room'
	return outer


def SetupTimelinePlayerPresets(content, prefix='PLY_', save_tox=False, set_engine_mode=False):
	if isinstance(content, str):
		content = op(content)
	if content is None:
		raise Exception('No Content COMP specified')
	results = []
	for child in sorted(content.children, key=lambda item: item.name):
		if not child.name.startswith(prefix):
			continue
		if _op(child, child.name) is None:
			results.append([child.path, 'skip', 'missing same-name source'])
			continue
		try:
			SetupTimelinePlayerPreset(child, save_tox=save_tox, set_engine_mode=set_engine_mode)
			status = 'saved' if save_tox else 'prepared'
			if set_engine_mode:
				status += ', engine_room'
			results.append([child.path, 'ok', status])
		except Exception as e:
			results.append([child.path, 'error', str(e)])
	return results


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
		rows = ReadEngineIO(outer)
		SyncEngineSettings(outer, source)
		_sync_engine_window_pars(outer)
		warnings = _validate_engine_io(outer, source, rows)
		tox_path = _default_tox_path(outer)
		if len(outer.pars('Enginetoxpath')) > 0:
			outer.par.Enginetoxpath = tox_path
		folder = os.path.dirname(tox_path)
		if folder and not os.path.exists(folder):
			os.makedirs(folder)
		was_cooking = source.allowCooking
		contract = None
		contract_created = False
		receiver_states = []
		source.allowCooking = True
		try:
			contract, contract_created = _write_contract(source, rows)
			receiver_states = _park_input_receivers_for_save(source, rows)
			source.save(tox_path)
		finally:
			_restore_input_receivers(receiver_states)
			if contract_created and contract is not None:
				try:
					contract.destroy()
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
		_set_save_status(outer, 'saved: {}'.format(tox_path), warnings)
		return tox_path
	except Exception as e:
		_set_save_status(outer, 'error: {}'.format(e), [])
		raise


