import os


HOST_INFRA_NAMES = set([
	'BLACK',
	'STATUS_OUT',
	'STATUS_CHOP_OUT',
	'loaded_STATUS',
	'EMPTY_TIMELINE_STATUS',
	'host_Errors',
	'host_Status',
	'EngineHostClass',
	'EngineHostParExec',
	'host_Errors_callbacks',
])


class EngineHostClass:
	# input readiness barrier (docs/engine-room-preset-contract.md,
	# "Input readiness barrier")
	BARRIER_POLL_FRAMES = 3
	BARRIER_SLOW_POLL_FRAMES = 30
	BARRIER_GRACE_FRAMES = 60
	BARRIER_SLOW_AFTER_FRAMES = 600
	INPUT_WATCHDOG_POLL_FRAMES = 30

	def __init__(self, ownerComp):
		self.ownerComp = ownerComp
		self._initCommandCounters()
		self._schedulePendingCommandCheck()
		return

	def _counterValue(self, parName):
		if len(self.ownerComp.pars(parName)) == 0:
			return 0
		try:
			return int(float(getattr(self.ownerComp.par, parName).eval()))
		except Exception:
			return 0

	def _counterStoreKey(self, parName):
		return 'engine_host_seen_{}'.format(parName)

	def _initCommandCounters(self):
		for parName in ['Loadrequest', 'Clearrequest', 'Resetrequest', 'Openwindowrequest']:
			key = self._counterStoreKey(parName)
			try:
				if key in self.ownerComp.storage:
					continue
			except Exception:
				pass
			self.ownerComp.store(key, self._counterValue(parName))
		return

	def ConsumeCommand(self, parName, allowEqual=False):
		current = self._counterValue(parName)
		key = self._counterStoreKey(parName)
		last = self.ownerComp.fetch(key, current)
		self.ownerComp.store(key, current)
		if current > last:
			return True
		return allowEqual and current == last and current > 0

	def _hasPresetToxPath(self):
		if len(self.ownerComp.pars('Presettoxpath')) == 0:
			return False
		try:
			return bool(str(self.ownerComp.par.Presettoxpath.eval()).strip())
		except Exception:
			return False

	def _schedulePendingCommandCheck(self):
		try:
			run(
				"target = op({!r})\nif target is not None:\n\ttarget.ext.EngineHostClass.ProcessPendingCommands()".format(self.ownerComp.path),
				delayFrames=1
			)
		except Exception:
			pass
		return

	def ProcessPendingCommands(self):
		if self.ConsumeCommand('Clearrequest'):
			self.ClearPreset()
			return True
		if self._hasPresetToxPath() and self.ConsumeCommand('Loadrequest', allowEqual=True):
			self.LoadPreset()
			return True
		if self.ConsumeCommand('Openwindowrequest'):
			self.OpenPresetWindow()
			return True
		return False

	def _statusDat(self):
		return self.ownerComp.op('host_Status')

	def _errorsDat(self):
		return self.ownerComp.op('host_Errors')

	def _opPath(self, target):
		try:
			return target.path if target is not None else ''
		except Exception:
			return ''

	def _firstInputPath(self, target):
		try:
			if target is None or len(target.inputs) < 1:
				return ''
			return self._opPath(target.inputs[0])
		except Exception:
			return ''

	def _laneNames(self):
		try:
			names = self.ownerComp.fetch('engine_host_lanes', [])
			return list(names) if names else []
		except Exception:
			return []

	def _registerLane(self, laneName):
		names = self._laneNames()
		if laneName not in names:
			names.append(laneName)
			self.ownerComp.store('engine_host_lanes', names)
		return

	def _isLaneChild(self, child):
		name = child.name
		if name in self._laneNames():
			return True
		return name.startswith('lane_') and (name.endswith('_src') or name.endswith('_switch'))

	def _isDatInputChild(self, child):
		try:
			return str(child.family) == 'DAT' and child.OPType == 'inDAT'
		except Exception:
			return False

	def _laneSwitch(self, laneName):
		return self.ownerComp.op('lane_{}_switch'.format(laneName))

	def _ensureLaneOutput(self, laneName, laneIndex):
		# one root outTOP per contract TOP lane, named exactly like the lane.
		# TouchEngine grows the matching Engine COMP connector at runtime, so
		# lanes are created on demand; they stay alive for the host process
		# lifetime because removing a root out would collapse the connectors
		# the main process is wired to.
		black = self._black()
		baseY = -250 - laneIndex * 150
		src = self.ownerComp.op('lane_{}_src'.format(laneName))
		if src is None:
			src = self.ownerComp.create(nullTOP, 'lane_{}_src'.format(laneName))
			src.nodeX = 200
			src.nodeY = baseY
			src.viewer = True
		switch = self._laneSwitch(laneName)
		if switch is None:
			switch = self.ownerComp.create(switchTOP, 'lane_{}_switch'.format(laneName))
			switch.nodeX = 400
			switch.nodeY = baseY
			switch.viewer = True
		out = self.ownerComp.op(laneName)
		if out is None:
			out = self.ownerComp.create(outTOP, laneName)
			out.nodeX = 600
			out.nodeY = baseY
			out.viewer = True
		if black is not None and not self._isConnectedInput(switch, 0, black):
			self._connect(black, switch, 0)
		if not self._isConnectedInput(switch, 1, src):
			self._connect(src, switch, 1)
		if not self._isConnectedInput(out, 0, switch):
			self._connect(switch, out, 0)
		self._registerLane(laneName)
		return src, switch, out

	def _parkLanes(self):
		for laneName in self._laneNames():
			switch = self._laneSwitch(laneName)
			if switch is not None and len(switch.pars('index')):
				switch.par.index = 0
		return

	def _laneSummary(self):
		try:
			states = self.ownerComp.fetch('engine_host_lane_states', {})
			return '; '.join('{}:{}'.format(key, states[key]) for key in sorted(states))
		except Exception:
			return ''

	def _loadedInputSummary(self, loaded):
		if loaded is None:
			return ''
		items = []
		try:
			for index, connector in enumerate(loaded.inputConnectors):
				inOp = connector.inOP
				target = loaded.inputs[index] if index < len(loaded.inputs) else None
				items.append('{}:{}<-{}'.format(index, inOp.name if inOp is not None else '', self._opPath(target)))
		except Exception:
			return ''
		return '; '.join(items)

	def _tableRows(self, dat, requiredKey):
		if dat is None or dat.numRows == 0:
			return []
		headers = [dat[0, col].val.strip() for col in range(dat.numCols)]
		rows = []
		for rowIndex in range(1, dat.numRows):
			item = {}
			for col, key in enumerate(headers):
				item[key] = dat[rowIndex, col].val.strip() if col < dat.numCols else ''
			if item.get(requiredKey, ''):
				rows.append(item)
		return rows

	def _legacyContractRows(self, loaded):
		return self._tableRows(loaded.op('ENGINE_CONTRACT') if loaded is not None else None, 'name')

	def _inRows(self, loaded):
		rows = self._tableRows(loaded.op('ENGINE_IN') if loaded is not None else None, 'name')
		if rows:
			return rows
		legacy = []
		for row in self._legacyContractRows(loaded):
			if row.get('dir', '').lower() == 'in':
				legacy.append({
					'name': row.get('name', ''),
					'transmitter': row.get('transmitter', '') or 'tx_{}'.format(row.get('name', '')),
					'receiver': row.get('receiver', ''),
					'kind': row.get('kind', ''),
					'required': row.get('required', ''),
				})
		return legacy

	def _outRows(self, loaded):
		rows = self._tableRows(loaded.op('ENGINE_OUT') if loaded is not None else None, 'route')
		if rows:
			return rows
		legacy = []
		for row in self._legacyContractRows(loaded):
			if row.get('dir', '').lower() == 'out':
				legacy.append({
					'route': row.get('name', ''),
					'source_node': row.get('transmitter', ''),
					'kind': row.get('kind', ''),
					'required': row.get('required', ''),
				})
		return legacy

	def _contractRows(self, loaded):
		return self._inRows(loaded) + self._outRows(loaded)

	def _inputRows(self, loaded):
		return self._inRows(loaded)

	def _ensureDatInput(self, row, index):
		name = row.get('transmitter', '')
		dat = self.ownerComp.op(name)
		if dat is None:
			try:
				dat = self.ownerComp.create(inDAT, name)
				dat.nodeX = -450
				dat.nodeY = 300 - index * 140
				dat.viewer = True
			except Exception:
				return None
		return dat

	def _receiverDatTarget(self, receiver):
		if receiver is None or receiver.OPType != 'selectDAT' or len(receiver.pars('dat')) == 0:
			return ''
		try:
			return str(receiver.par.dat.val).strip()
		except Exception:
			return ''

	def _isRequired(self, row):
		return str(row.get('required', '')).strip().lower() not in ['', '0', 'false', 'no', 'off']

	def _setInputWarning(self, value):
		self._storeWarningValue('engine_host_input_warning_base', value)
		self._updateInputWarning()
		return

	def _storeWarningValue(self, key, value):
		try:
			if value:
				self.ownerComp.store(key, value)
			else:
				self.ownerComp.unstore(key)
		except Exception:
			pass
		return

	def _updateInputWarning(self):
		parts = []
		for key in ['engine_host_input_warning_base', 'engine_host_watchdog_warning']:
			try:
				value = str(self.ownerComp.fetch(key, '') or '').strip()
			except Exception:
				value = ''
			if value and value not in parts:
				parts.append(value)
		try:
			if parts:
				self.ownerComp.store('engine_host_input_warning', '; '.join(parts))
			else:
				self.ownerComp.unstore('engine_host_input_warning')
		except Exception:
			pass
		return

	def _setWatchdogWarning(self, value):
		try:
			oldValue = str(self.ownerComp.fetch('engine_host_watchdog_warning', '') or '')
		except Exception:
			oldValue = ''
		self._storeWarningValue('engine_host_watchdog_warning', value)
		self._updateInputWarning()
		try:
			newValue = str(self.ownerComp.fetch('engine_host_watchdog_warning', '') or '')
		except Exception:
			newValue = ''
		if newValue != oldValue:
			self._writeStatus()
		return

	def _routePrefix(self):
		if len(self.ownerComp.pars('Routeprefix')) == 0:
			return ''
		try:
			return self.ownerComp.par.Routeprefix.eval()
		except Exception:
			return ''

	def _channelName(self, row):
		prefix = self._routePrefix()
		if not prefix:
			return ''
		return '{}.{}'.format(prefix, row.get('name', ''))

	def _setReceiverName(self, receiver, kind, channelName):
		if receiver is None or not channelName:
			return False
		kind = kind.lower()
		try:
			if kind == 'top':
				if len(receiver.pars('usespoutactivesender')):
					receiver.par.usespoutactivesender = False
				if len(receiver.pars('sendername')):
					receiver.par.sendername = channelName
					return True
			elif kind == 'chop':
				if len(receiver.pars('name')):
					receiver.par.name = channelName
					if len(receiver.pars('memtype')):
						receiver.par.memtype = 'local'
					if len(receiver.pars('active')):
						receiver.par.active = True
					return True
		except Exception:
			return False
		return False

	def _setLoadedReceiverNames(self, loaded):
		if not self._contractRows(loaded):
			self._setInputWarning('')
			self._setStatus('contract_missing')
			return False
		inputRows = self._inputRows(loaded)
		if not inputRows:
			self._setInputWarning('')
			return True
		warnings = []
		datIndex = 0
		for row in inputRows:
			if row.get('kind', '').lower() == 'dat':
				datInput = self._ensureDatInput(row, datIndex)
				datIndex += 1
				if datInput is None:
					message = 'input_route_failed:{} host tx missing'.format(row.get('name', ''))
					if self._isRequired(row):
						self._setInputWarning('')
						self._setStatus(message)
						return False
					warnings.append(message)
					continue
				receiver = loaded.op(row.get('receiver', ''))
				expected = '../{}'.format(row.get('transmitter', ''))
				if receiver is None:
					message = 'input_missing:{}'.format(row.get('name', ''))
					if self._isRequired(row):
						self._setInputWarning('')
						self._setStatus(message)
						return False
					warnings.append(message)
					continue
				if str(receiver.family) != 'DAT' or receiver.OPType != 'selectDAT' or self._receiverDatTarget(receiver) != expected:
					message = 'input_route_failed:{} expected {}'.format(row.get('name', ''), expected)
					if self._isRequired(row):
						self._setInputWarning('')
						self._setStatus(message)
						return False
					warnings.append(message)
				continue
			receiver = loaded.op(row.get('receiver', ''))
			if receiver is None:
				message = 'input_missing:{}'.format(row.get('name', ''))
				if self._isRequired(row):
					self._setInputWarning('')
					self._setStatus(message)
					return False
				warnings.append(message)
				continue
			if not self._setReceiverName(receiver, row.get('kind', ''), self._channelName(row)):
				message = 'input_route_failed:{}'.format(row.get('name', ''))
				if self._isRequired(row):
					self._setInputWarning('')
					self._setStatus(message)
					return False
				warnings.append(message)
		self._setInputWarning('; '.join(warnings))
		return True

	def _lastErrorSummary(self):
		err = self._errorsDat()
		if err is None:
			return ''
		try:
			if len(err.pars('logcurrent')) > 0:
				err.par.logcurrent.pulse()
		except Exception:
			pass
		try:
			rows = err.numRows
		except Exception:
			rows = 0
		if rows <= 0:
			return ''
		try:
			last = [err[rows - 1, c].val for c in range(err.numCols)]
			return ' | '.join([str(x) for x in last if str(x)])
		except Exception:
			return 'errorDAT rows={}'.format(rows)

	def _writeStatus(self):
		dat = self._statusDat()
		if dat is None:
			return
		loaded = self._loaded()
		try:
			dat.clear()
			dat.appendRow(['key', 'value'])
			dat.appendRow(['status', self.ownerComp.fetch('engine_host_status', '')])
			dat.appendRow(['loaded_tox', self.ownerComp.fetch('engine_host_loaded_tox', '')])
			dat.appendRow(['loaded_path', self._opPath(loaded)])
			dat.appendRow(['loaded_exists', '1' if loaded is not None else '0'])
			dat.appendRow(['lanes', self._laneSummary()])
			dat.appendRow(['loaded_status_input', self._firstInputPath(self._loadedStatus())])
			dat.appendRow(['loaded_inputs', self._loadedInputSummary(loaded)])
			dat.appendRow(['route_prefix', self._routePrefix()])
			dat.appendRow(['contract_rows', str(len(self._contractRows(loaded))) if loaded is not None else ''])
			dat.appendRow(['input_warning', self.ownerComp.fetch('engine_host_input_warning', '')])
			dat.appendRow(['input_warning_base', self.ownerComp.fetch('engine_host_input_warning_base', '')])
			dat.appendRow(['input_watchdog', self.ownerComp.fetch('engine_host_watchdog_warning', '')])
			dat.appendRow(['input_watchdog_lanes', self.ownerComp.fetch('engine_host_watchdog_lanes', '')])
			dat.appendRow(['load_request', self.ownerComp.par.Loadrequest.eval() if len(self.ownerComp.pars('Loadrequest')) else ''])
			dat.appendRow(['clear_request', self.ownerComp.par.Clearrequest.eval() if len(self.ownerComp.pars('Clearrequest')) else ''])
			dat.appendRow(['seen_load_request', self.ownerComp.fetch(self._counterStoreKey('Loadrequest'), '')])
			dat.appendRow(['seen_clear_request', self.ownerComp.fetch(self._counterStoreKey('Clearrequest'), '')])
			dat.appendRow(['preset_tox_path', self.ownerComp.par.Presettoxpath.eval() if len(self.ownerComp.pars('Presettoxpath')) else ''])
			dat.appendRow(['open_window_request', self.ownerComp.par.Openwindowrequest.eval() if len(self.ownerComp.pars('Openwindowrequest')) else ''])
			dat.appendRow(['seen_open_window_request', self.ownerComp.fetch(self._counterStoreKey('Openwindowrequest'), '')])
			dat.appendRow(['engine_window', self.ownerComp.fetch('engine_host_window_status', '')])
			dat.appendRow(['init_path', self.ownerComp.fetch('engine_host_init_path', '')])
			dat.appendRow(['init_event', self.ownerComp.fetch('engine_host_init_event', '')])
			dat.appendRow(['init_hook', self.ownerComp.fetch('engine_host_init_hook', '')])
			dat.appendRow(['init_count', self.ownerComp.fetch('engine_host_init_count', 0)])
			dat.appendRow(['init_error', self.ownerComp.fetch('engine_host_init_error', '')])
			barrier = self.ownerComp.fetch('engine_host_barrier', None)
			barrierLanes = ''
			if barrier:
				try:
					barrierLanes = '; '.join(
						'{}:{}'.format(lane['name'], 'ready' if self._laneReady(lane) else 'waiting')
						for lane in barrier.get('lanes', [])
					)
				except Exception:
					barrierLanes = 'unreadable'
			dat.appendRow(['barrier_lanes', barrierLanes])
			dat.appendRow(['barrier_elapsed', self.ownerComp.fetch('engine_host_barrier_elapsed', '')])
			dat.appendRow(['last_error', self._lastErrorSummary()])
		except Exception:
			pass
		return

	def _setStatus(self, value):
		if len(self.ownerComp.pars('Status')):
			self.ownerComp.par.Status = value
		self.ownerComp.store('engine_host_status', value)
		self._writeStatus()
		return

	def _loaded(self):
		path = self.ownerComp.fetch('engine_host_loaded_path', '')
		return op(path) if path else None

	def _black(self):
		return self.ownerComp.op('BLACK')

	def _loadedStatus(self):
		return self.ownerComp.op('loaded_STATUS')

	def _emptyTimelineStatus(self):
		return self.ownerComp.op('EMPTY_TIMELINE_STATUS')

	def _engineWindow(self):
		loaded = self._loaded()
		return loaded.op('ENGINE_WINDOW') if loaded is not None else None

	def _engineWindowStatus(self, value):
		if len(self.ownerComp.pars('Windowstatus')):
			self.ownerComp.par.Windowstatus = value
		try:
			self.ownerComp.store('engine_host_window_status', value)
		except Exception:
			pass
		try:
			self._writeStatus()
		except Exception:
			pass
		return

	def OpenPresetWindow(self, targetPath=None):
		win = self._engineWindow()
		if win is None:
			self._engineWindowStatus('missing_ENGINE_WINDOW')
			return False
		try:
			if len(win.pars('justifyoffsetto')) > 0:
				win.par.justifyoffsetto = 'primarydisplay'
			if len(win.pars('vsyncmode')) > 0:
				win.par.vsyncmode = 'disabled'
			if len(win.pars('winopen')) > 0:
				win.par.winopen.pulse()
			try:
				target = win.par.winop.eval() if len(win.pars('winop')) > 0 else None
				targetPath = target.path if target is not None else ''
			except Exception:
				targetPath = ''
			self._engineWindowStatus('open: {}{}'.format(win.path, ' -> {}'.format(targetPath) if targetPath else ''))
			return True
		except Exception as e:
			self._engineWindowStatus('open_error: {}'.format(e))
			return False

	def ClosePresetWindow(self):
		win = self._engineWindow()
		if win is None:
			return False
		try:
			if len(win.pars('winclose')) > 0:
				win.par.winclose.pulse()
			self._engineWindowStatus('closed')
			return True
		except Exception as e:
			self._engineWindowStatus('close_error: {}'.format(e))
			return False

	def OpenDebugWindow(self, targetPath=None):
		return self.OpenPresetWindow(targetPath)

	def CloseDebugWindow(self):
		return self.ClosePresetWindow()

	def _connect(self, src, dst, inputIndex=0):
		if src is None or dst is None or len(dst.inputConnectors) <= inputIndex:
			return False
		try:
			dst.inputConnectors[inputIndex].disconnect()
		except Exception:
			pass
		try:
			dst.inputConnectors[inputIndex].connect(src)
		except Exception:
			return False
		try:
			return len(dst.inputs) > inputIndex and dst.inputs[inputIndex] == src
		except Exception:
			return False

	def _isConnectedInput(self, dst, inputIndex, src):
		try:
			return len(dst.inputs) > inputIndex and dst.inputs[inputIndex] == src
		except Exception:
			return False

	def ClearPreset(self):
		# invalidate any pending barrier poll before tearing anything down
		self._bumpBarrierGeneration()
		self._clearBarrierState()
		self._clearInputWatchdog()
		self._setInputWarning('')
		self._destroyProbes()
		loaded = self._loaded()
		if loaded is not None:
			# a preset still parked behind the barrier never activated: there
			# is nothing to release, and module access inside a
			# cooking-disabled parent fails with a compilation error
			if loaded.allowCooking:
				self._runContentInit(loaded, 'release')
			else:
				self.ownerComp.store('engine_host_init_error', '')
			try:
				loaded.destroy()
			except Exception:
				pass
		for child in list(self.ownerComp.children):
			if child.name in HOST_INFRA_NAMES or self._isLaneChild(child) or self._isDatInputChild(child):
				continue
			try:
				child.destroy()
			except Exception:
				pass
		self.ownerComp.store('engine_host_loaded_path', '')
		self.ownerComp.store('engine_host_loaded_tox', '')
		self._parkLanes()
		try:
			self.ownerComp.store('engine_host_lane_states', {name: 'black' for name in self._laneNames()})
		except Exception:
			pass
		self._connect(self._emptyTimelineStatus(), self._loadedStatus(), 0)
		self._setStatus('empty')
		return True

	def _connectLoadedInputs(self, loaded):
		if loaded is None:
			return False
		return self._setLoadedReceiverNames(loaded)

	def _topOutRows(self, loaded):
		return [row for row in self._outRows(loaded) if row.get('kind', '').lower() == 'top']

	def _connectLoadedOutputs(self, loaded):
		# one named lane per contract TOP output: lane_<name>_src <- loaded
		# preset connector, lane_<name>_switch gates BLACK/src, root outTOP
		# named <lane> exposes it as an Engine COMP connector
		if loaded is None:
			return False
		rows = self._topOutRows(loaded)
		states = {}
		ok = bool(rows)
		connByName = {}
		try:
			for connector in loaded.outputConnectors:
				outOp = connector.outOP
				if outOp is not None and str(outOp.family) == 'TOP':
					connByName[outOp.name] = connector
		except Exception:
			pass
		for index, row in enumerate(rows):
			laneName = row.get('route', '')
			localName = row.get('source_node', '')
			if not laneName:
				continue
			src, switch, out = self._ensureLaneOutput(laneName, index)
			connector = connByName.get(localName)
			if connector is None or src is None or switch is None or out is None:
				if switch is not None and len(switch.pars('index')):
					switch.par.index = 0
				states[laneName] = 'missing:{}'.format(localName)
				if self._isRequired(row):
					ok = False
				continue
			try:
				src.inputConnectors[0].disconnect()
			except Exception:
				pass
			try:
				src.inputConnectors[0].connect(connector)
			except Exception:
				states[laneName] = 'connect_failed'
				if self._isRequired(row):
					ok = False
				continue
			if len(switch.pars('index')):
				switch.par.index = 1
			states[laneName] = 'routed'
		# lanes left over from a previous preset go black, never stale content
		for laneName in self._laneNames():
			if laneName not in states:
				switch = self._laneSwitch(laneName)
				if switch is not None and len(switch.pars('index')):
					switch.par.index = 0
				states[laneName] = 'black'
		self.ownerComp.store('engine_host_lane_states', states)
		return ok

	def _connectLoadedStatus(self, loaded):
		outTarget = self._loadedStatus()
		if loaded is None or outTarget is None:
			return False
		preferred = None
		preferredNames = []
		for row in self._outRows(loaded):
			if row.get('kind', '').lower() == 'chop':
				name = row.get('source_node', '')
				if name:
					preferredNames.append(name)
		for connector in loaded.outputConnectors:
			outOp = connector.outOP
			if outOp is None:
				continue
			try:
				if str(outOp.family) != 'CHOP':
					continue
			except Exception:
				continue
			if outOp.name in preferredNames:
				preferred = connector
				break
		if preferred is None:
			self._connect(self._emptyTimelineStatus(), outTarget, 0)
			return False
		try:
			outTarget.inputConnectors[0].disconnect()
		except Exception:
			pass
		try:
			outTarget.inputConnectors[0].connect(preferred)
		except Exception:
			return False
		return True

	def _syncCustomParameters(self, loaded):
		# Preset controls cross the Engine boundary as data streams.
		# The host must not know preset-specific channel names.
		return

	def _engineInitDat(self, loaded):
		return loaded.op('PRESET_INIT') if loaded is not None else None

	def _engineContext(self, eventName, toxPath=''):
		return {
			'event': eventName,
			'host_path': self.ownerComp.path,
			'loaded_path': self._opPath(self._loaded()),
			'route_prefix': self._routePrefix(),
			'tox_path': toxPath or self.ownerComp.fetch('engine_host_loaded_tox', ''),
		}

	# Unified content-init dispatch (see docs/engine-room-preset-contract.md
	# "Content init hook"). The preset's PRESET_INIT module is authored ONCE and
	# runs identically in native and engine: onActivate(context) on every
	# activation, onRelease(context) on deactivation. Legacy per-mode names are
	# still honored for backward compatibility. Runs inside the engine process,
	# so the module must use local refs only.
	_INIT_HOOKS = {
		'activate': ('onActivate', ['onEngineLoad', 'onEngineReset', 'onEngineReuse']),
		'release': ('onRelease', ['onEngineRelease']),
	}

	def _runContentInit(self, loaded, event, toxPath=''):
		initDat = self._engineInitDat(loaded)
		self.ownerComp.store('engine_host_init_event', event)
		self.ownerComp.store('engine_host_init_path', self._opPath(initDat))
		self.ownerComp.store('engine_host_init_hook', '')
		self.ownerComp.store('engine_host_init_error', '')
		if initDat is None:
			self.ownerComp.store('engine_host_init_hook', 'missing')
			self._writeStatus()
			return True
		unified, legacy = self._INIT_HOOKS.get(event, (None, []))
		func = None
		try:
			module = initDat.module
			if unified is not None:
				func = getattr(module, unified, None)
			if func is None:
				for name in legacy:
					func = getattr(module, name, None)
					if func is not None:
						break
		except Exception as e:
			self.ownerComp.store('engine_host_init_error', str(e))
			self._setStatus('init_error: {}'.format(e))
			self._writeStatus()
			return False
		if func is None:
			self.ownerComp.store('engine_host_init_hook', 'none')
			self._writeStatus()
			return True
		try:
			context = self._engineContext(event, toxPath)
			context['mode'] = 'engine'
			try:
				hookName = func.__name__
			except Exception:
				hookName = unified or 'hook'
			self.ownerComp.store('engine_host_init_hook', hookName)
			func(context)
			try:
				count = int(self.ownerComp.fetch('engine_host_init_count', 0))
			except Exception:
				count = 0
			self.ownerComp.store('engine_host_init_count', count + 1)
			self.ownerComp.store('engine_host_init_error', '')
			self._writeStatus()
			return True
		except Exception as e:
			self.ownerComp.store('engine_host_init_error', str(e))
			self._setStatus('init_error: {}'.format(e))
			self._writeStatus()
			return False

	def _barrierGeneration(self):
		try:
			return int(self.ownerComp.fetch('engine_host_barrier_generation', 0))
		except Exception:
			return 0

	def _bumpBarrierGeneration(self):
		generation = self._barrierGeneration() + 1
		self.ownerComp.store('engine_host_barrier_generation', generation)
		return generation

	def _probeName(self, laneName):
		return 'probe_{}'.format(laneName)

	def _destroyProbes(self):
		for child in list(self.ownerComp.children):
			if child.name.startswith('probe_'):
				try:
					child.destroy()
				except Exception:
					pass
		return

	def _barrierLanes(self, loaded):
		lanes = []
		for row in self._inRows(loaded):
			kind = row.get('kind', '').lower()
			name = row.get('name', '')
			if not name or kind not in ['chop', 'top', 'dat']:
				continue
			lanes.append({
				'name': name,
				'kind': kind,
				'required': self._isRequired(row),
				'transmitter': row.get('transmitter', ''),
			})
		return lanes

	def _ensureProbe(self, lane):
		# host-owned generic readers: the barrier watches the transport itself
		# (channel/sender names come from the lane contract, never from preset
		# channel names), so presets declare nothing new
		name = self._probeName(lane['name'])
		channelName = self._channelName({'name': lane['name']})
		if not channelName:
			return None
		probe = self.ownerComp.op(name)
		try:
			if lane['kind'] == 'chop':
				if probe is None:
					probe = self.ownerComp.create(sharedmeminCHOP, name)
					probe.nodeX = -650
					probe.nodeY = 300
				probe.par.name = channelName
				probe.par.memtype = 'local'
				probe.par.active = True
			elif lane['kind'] == 'top':
				if probe is None:
					probe = self.ownerComp.create(syphonspoutinTOP, name)
					probe.nodeX = -650
					probe.nodeY = 150
				if len(probe.pars('usespoutactivesender')):
					probe.par.usespoutactivesender = False
				if len(probe.pars('sendername')):
					probe.par.sendername = channelName
		except Exception:
			return None
		return probe

	def _laneReady(self, lane):
		kind = lane['kind']
		if kind == 'dat':
			# dat lanes ride the Engine COMP connector into a host inDAT;
			# existence-only check, an empty table must not block (parity with
			# the pre-barrier behavior)
			return self.ownerComp.op(lane.get('transmitter', '')) is not None
		probe = self.ownerComp.op(self._probeName(lane['name']))
		if probe is None:
			return False
		try:
			if kind == 'chop':
				return probe.numChans > 0 and probe.numSamples > 0
			if kind == 'top':
				return probe.width > 2
		except Exception:
			return False
		return False

	def _barrierState(self):
		return self.ownerComp.fetch('engine_host_barrier', None)

	def _clearBarrierState(self):
		try:
			self.ownerComp.unstore('engine_host_barrier')
		except Exception:
			pass
		return

	def _scheduleBarrierPoll(self, generation, delayFrames):
		try:
			run(
				"target = op({!r})\nif target is not None:\n\ttarget.ext.EngineHostClass.PollInputBarrier({})".format(self.ownerComp.path, int(generation)),
				delayFrames=delayFrames
			)
		except Exception:
			pass
		return

	def _setBarrierWaitingStatus(self, waitingNames):
		self._setStatus('input_waiting:{}'.format(','.join(waitingNames)))
		return

	def _beginInputBarrier(self, loaded, toxPath):
		generation = self._bumpBarrierGeneration()
		self.ownerComp.store('engine_host_barrier_elapsed', 0)
		lanes = self._barrierLanes(loaded)
		if not lanes:
			# output-only presets: nothing to wait for
			return self._completeActivation(toxPath)
		for lane in lanes:
			if lane['kind'] in ['chop', 'top']:
				self._ensureProbe(lane)
		self.ownerComp.store('engine_host_barrier', {
			'generation': generation,
			'tox_path': toxPath,
			'start_frame': absTime.frame,
			'lanes': lanes,
		})
		waiting = [lane['name'] for lane in lanes if not self._laneReady(lane)]
		if not waiting:
			self._clearBarrierState()
			return self._completeActivation(toxPath)
		self._setBarrierWaitingStatus(waiting)
		self._scheduleBarrierPoll(generation, self.BARRIER_POLL_FRAMES)
		return True

	def PollInputBarrier(self, generation):
		state = self._barrierState()
		if not state:
			return False
		try:
			if int(state.get('generation', -1)) != int(generation):
				return False
		except Exception:
			return False
		lanes = state.get('lanes', [])
		waitingRequired = [lane['name'] for lane in lanes if lane['required'] and not self._laneReady(lane)]
		waitingOptional = [lane['name'] for lane in lanes if not lane['required'] and not self._laneReady(lane)]
		try:
			elapsed = absTime.frame - int(state.get('start_frame', absTime.frame))
		except Exception:
			elapsed = 0
		self.ownerComp.store('engine_host_barrier_elapsed', elapsed)
		if not waitingRequired and (not waitingOptional or elapsed > self.BARRIER_GRACE_FRAMES):
			self._clearBarrierState()
			if waitingOptional:
				self._setInputWarning('optional_input_skipped:{}'.format(','.join(waitingOptional)))
			return self._completeActivation(state.get('tox_path', ''))
		self._setBarrierWaitingStatus(waitingRequired + waitingOptional)
		delay = self.BARRIER_POLL_FRAMES if elapsed < self.BARRIER_SLOW_AFTER_FRAMES else self.BARRIER_SLOW_POLL_FRAMES
		self._scheduleBarrierPoll(generation, delay)
		return False

	def _inputWatchdogLanes(self, loaded):
		lanes = []
		for row in self._inRows(loaded):
			kind = row.get('kind', '').lower()
			name = row.get('name', '')
			if not name or kind not in ['chop', 'top']:
				continue
			lanes.append({
				'name': name,
				'kind': kind,
				'receiver': row.get('receiver', ''),
			})
		return lanes

	def _receiverWarnings(self, loaded, lane):
		receiverName = lane.get('receiver', '')
		receiver = loaded.op(receiverName) if loaded is not None and receiverName else None
		if receiver is None:
			return 'receiver_missing'
		try:
			return str(receiver.warnings()).strip()
		except Exception as e:
			return 'warning_read_failed:{}'.format(e)

	def _inputWatchdogLostLanes(self, loaded, lanes):
		lost = []
		for lane in lanes:
			warning = self._receiverWarnings(loaded, lane)
			if warning:
				lost.append(lane.get('name', ''))
		return [name for name in lost if name]

	def _clearInputWatchdog(self):
		for key in ['engine_host_watchdog_warning', 'engine_host_watchdog_lanes']:
			try:
				self.ownerComp.unstore(key)
			except Exception:
				pass
		self._updateInputWarning()
		return

	def _scheduleInputWatchdog(self, generation):
		try:
			run(
				"target = op({!r})\nif target is not None:\n\ttarget.ext.EngineHostClass.PollInputWatchdog({})".format(self.ownerComp.path, int(generation)),
				delayFrames=self.INPUT_WATCHDOG_POLL_FRAMES
			)
		except Exception:
			pass
		return

	def _beginInputWatchdog(self, loaded):
		lanes = self._inputWatchdogLanes(loaded)
		if not lanes:
			self._clearInputWatchdog()
			return
		try:
			self.ownerComp.store('engine_host_watchdog_lanes', 'ok')
		except Exception:
			pass
		self._setWatchdogWarning('')
		self._scheduleInputWatchdog(self._barrierGeneration())
		return

	def PollInputWatchdog(self, generation):
		try:
			if int(generation) != self._barrierGeneration():
				return False
		except Exception:
			return False
		try:
			if self.ownerComp.fetch('engine_host_status', '') != 'ready':
				return False
		except Exception:
			return False
		loaded = self._loaded()
		if loaded is None:
			return False
		lanes = self._inputWatchdogLanes(loaded)
		if not lanes:
			self._clearInputWatchdog()
			return True
		lost = self._inputWatchdogLostLanes(loaded, lanes)
		try:
			self.ownerComp.store('engine_host_watchdog_lanes', ','.join(lost) if lost else 'ok')
		except Exception:
			pass
		self._setWatchdogWarning('input_lost:{}'.format(','.join(lost)) if lost else '')
		self._scheduleInputWatchdog(generation)
		return not bool(lost)

	def _completeActivation(self, toxPath=''):
		loaded = self._loaded()
		if loaded is None:
			self._setStatus('load_error')
			return False
		# probes and receivers must never read the same shared-memory block at
		# the same time: destroy probes and unpark in one script block, no
		# frame can run between the two
		self._destroyProbes()
		loaded.allowCooking = True
		self._setStatus('activating')
		outputOk = self._connectLoadedOutputs(loaded)
		self._connectLoadedStatus(loaded)
		self._syncCustomParameters(loaded)
		initOk = self._runContentInit(loaded, 'activate', toxPath)
		if not initOk:
			return False
		if outputOk:
			self._setStatus('ready')
			self._beginInputWatchdog(loaded)
			return True
		self._setStatus('no_output')
		return False

	def LoadPreset(self, toxPath=None):
		toxPath = toxPath or self.ownerComp.par.Presettoxpath.eval()
		if not toxPath:
			self._setStatus('tox_missing')
			return False
		if not os.path.exists(toxPath):
			self._setStatus('tox_missing')
			return False
		# Loadrequest is the fresh-load path. Resetrequest is the cheap same-copy
		# init path; reusing loaded_preset here hides saved tox/DAT changes.
		self.ClearPreset()
		self._setStatus('loading')
		try:
			loaded = self.ownerComp.loadTox(toxPath)
		except Exception as e:
			self._setStatus('load_error: {}'.format(e))
			return False
		if loaded is None:
			self._setStatus('load_error')
			return False
		# Input readiness barrier: park the preset in the same script block as
		# loadTox, so nothing inside cooks or evaluates parameters until the
		# declared input lanes actually carry data. Verified empirically:
		# loadTox does not evaluate child parameter expressions synchronously,
		# and a parked root blocks external pulls entirely.
		loaded.allowCooking = False
		try:
			# a stale comp can still own the canonical name (rename below fails
			# silently otherwise and duplicates accumulate across loads)
			existing = self.ownerComp.op('loaded_preset')
			if existing is not None and existing is not loaded:
				existing.destroy()
		except Exception:
			pass
		try:
			loaded.name = 'loaded_preset'
		except Exception:
			pass
		self.ownerComp.store('engine_host_loaded_path', loaded.path)
		self.ownerComp.store('engine_host_loaded_tox', toxPath)
		self._setStatus('inputs_configuring')
		inputsOk = self._connectLoadedInputs(loaded)
		if not inputsOk:
			return False
		return self._beginInputBarrier(loaded, toxPath)

	def ResetLoadedPreset(self):
		loaded = self._loaded()
		if loaded is None:
			return False
		if self._barrierState() is not None:
			# barrier still waiting: content has never cooked; the pending
			# activation runs onActivate itself once inputs are ready
			return False
		return self._runContentInit(loaded, 'activate')
