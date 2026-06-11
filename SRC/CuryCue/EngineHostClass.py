import os


HOST_INFRA_NAMES = set([
	'BLACK',
	'PROJ_OUT',
	'STATUS_OUT',
	'STATUS_CHOP_OUT',
	'loaded_OUT',
	'loaded_STATUS',
	'EMPTY_TIMELINE_STATUS',
	'host_Errors',
	'host_Status',
	'OUTPUT_SWITCH',
	'EngineHostClass',
	'EngineHostParExec',
	'host_Errors_callbacks',
])


class EngineHostClass:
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

	def _switchIndex(self):
		switch = self._switch()
		if switch is None or len(switch.pars('index')) == 0:
			return ''
		try:
			return str(switch.par.index.eval())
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

	def _contractDat(self, loaded):
		return loaded.op('ENGINE_CONTRACT') if loaded is not None else None

	def _contractRows(self, loaded):
		contract = self._contractDat(loaded)
		if contract is None or contract.numRows == 0:
			return []
		headers = [contract[0, col].val.strip() for col in range(contract.numCols)]
		rows = []
		for rowIndex in range(1, contract.numRows):
			item = {}
			for col, key in enumerate(headers):
				item[key] = contract[rowIndex, col].val.strip() if col < contract.numCols else ''
			if item.get('name', ''):
				rows.append(item)
		return rows

	def _inputRows(self, loaded):
		return [row for row in self._contractRows(loaded) if row.get('dir', '').lower() == 'in']

	def _isRequired(self, row):
		return str(row.get('required', '')).strip().lower() not in ['', '0', 'false', 'no', 'off']

	def _setInputWarning(self, value):
		try:
			if value:
				self.ownerComp.store('engine_host_input_warning', value)
			else:
				self.ownerComp.unstore('engine_host_input_warning')
		except Exception:
			pass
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
		contract = self._contractDat(loaded)
		if contract is None or contract.numRows == 0:
			self._setInputWarning('')
			self._setStatus('contract_missing')
			return False
		inputRows = self._inputRows(loaded)
		if not inputRows:
			self._setInputWarning('')
			return True
		warnings = []
		for row in inputRows:
			receiver = loaded.op(row.get('local_op', ''))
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
			dat.appendRow(['loaded_out_input', self._firstInputPath(self._loadedOut())])
			dat.appendRow(['loaded_status_input', self._firstInputPath(self._loadedStatus())])
			dat.appendRow(['loaded_inputs', self._loadedInputSummary(loaded)])
			dat.appendRow(['output_switch_index', self._switchIndex()])
			dat.appendRow(['route_prefix', self._routePrefix()])
			dat.appendRow(['contract_rows', str(len(self._contractRows(loaded))) if loaded is not None else ''])
			dat.appendRow(['input_warning', self.ownerComp.fetch('engine_host_input_warning', '')])
			dat.appendRow(['load_request', self.ownerComp.par.Loadrequest.eval() if len(self.ownerComp.pars('Loadrequest')) else ''])
			dat.appendRow(['clear_request', self.ownerComp.par.Clearrequest.eval() if len(self.ownerComp.pars('Clearrequest')) else ''])
			dat.appendRow(['seen_load_request', self.ownerComp.fetch(self._counterStoreKey('Loadrequest'), '')])
			dat.appendRow(['seen_clear_request', self.ownerComp.fetch(self._counterStoreKey('Clearrequest'), '')])
			dat.appendRow(['preset_tox_path', self.ownerComp.par.Presettoxpath.eval() if len(self.ownerComp.pars('Presettoxpath')) else ''])
			dat.appendRow(['open_window_request', self.ownerComp.par.Openwindowrequest.eval() if len(self.ownerComp.pars('Openwindowrequest')) else ''])
			dat.appendRow(['seen_open_window_request', self.ownerComp.fetch(self._counterStoreKey('Openwindowrequest'), '')])
			dat.appendRow(['engine_window', self.ownerComp.fetch('engine_host_window_status', '')])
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

	def _switch(self):
		return self.ownerComp.op('OUTPUT_SWITCH')

	def _loadedOut(self):
		return self.ownerComp.op('loaded_OUT')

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
		loaded = self._loaded()
		if loaded is not None:
			try:
				loaded.destroy()
			except Exception:
				pass
		for child in list(self.ownerComp.children):
			if child.name in HOST_INFRA_NAMES:
				continue
			try:
				child.destroy()
			except Exception:
				pass
		self.ownerComp.store('engine_host_loaded_path', '')
		self.ownerComp.store('engine_host_loaded_tox', '')
		self._connect(self._black(), self._loadedOut(), 0)
		self._connect(self._emptyTimelineStatus(), self._loadedStatus(), 0)
		switch = self._switch()
		if switch is not None and len(switch.pars('index')):
			switch.par.index = 0
		self._setStatus('empty')
		return True

	def _connectLoadedInputs(self, loaded):
		if loaded is None:
			return False
		return self._setLoadedReceiverNames(loaded)

	def _connectLoadedOutput(self, loaded):
		outTarget = self._loadedOut()
		if loaded is None or outTarget is None:
			return False
		preferred = None
		preferredNames = []
		for row in self._contractRows(loaded):
			if row.get('dir', '').lower() == 'out' and row.get('kind', '').lower() == 'top':
				name = row.get('local_op', '')
				if name:
					preferredNames.append(name)
		for connector in loaded.outputConnectors:
			outOp = connector.outOP
			if outOp is not None and outOp.name in preferredNames:
				preferred = connector
				break
		if preferred is None:
			return False
		try:
			outTarget.inputConnectors[0].disconnect()
		except Exception:
			pass
		try:
			outTarget.inputConnectors[0].connect(preferred)
		except Exception:
			return False
		switch = self._switch()
		if switch is not None and len(switch.pars('index')):
			switch.par.index = 1
		return True

	def _connectLoadedStatus(self, loaded):
		outTarget = self._loadedStatus()
		if loaded is None or outTarget is None:
			return False
		preferred = None
		preferredNames = []
		for row in self._contractRows(loaded):
			if row.get('dir', '').lower() == 'out' and row.get('kind', '').lower() == 'chop':
				name = row.get('local_op', '')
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
		return loaded.op('ENGINE_INIT') if loaded is not None else None

	def _engineContext(self, eventName, toxPath=''):
		return {
			'event': eventName,
			'host_path': self.ownerComp.path,
			'loaded_path': self._opPath(self._loaded()),
			'route_prefix': self._routePrefix(),
			'tox_path': toxPath or self.ownerComp.fetch('engine_host_loaded_tox', ''),
		}

	def _callEngineInit(self, loaded, functionName, eventName, toxPath=''):
		initDat = self._engineInitDat(loaded)
		if initDat is None:
			return True
		try:
			func = getattr(initDat.module, functionName, None)
		except Exception as e:
			self._setStatus('init_error: {}'.format(e))
			return False
		if func is None:
			return True
		try:
			func(self._engineContext(eventName, toxPath))
			return True
		except Exception as e:
			self._setStatus('init_error: {}'.format(e))
			return False

	def LoadPreset(self, toxPath=None):
		toxPath = toxPath or self.ownerComp.par.Presettoxpath.eval()
		if not toxPath:
			self._setStatus('tox_missing')
			return False
		if not os.path.exists(toxPath):
			self._setStatus('tox_missing')
			return False
		if self.ownerComp.fetch('engine_host_loaded_tox', '') == toxPath and self._loaded() is not None:
			loaded = self._loaded()
			inputsOk = self._connectLoadedInputs(loaded)
			if not inputsOk:
				return False
			outputOk = self._connectLoadedOutput(loaded)
			self._connectLoadedStatus(loaded)
			self._syncCustomParameters(loaded)
			self._callEngineInit(loaded, 'onEngineReuse', 'reuse', toxPath)
			if outputOk:
				self._setStatus('ready')
				return True
			self._setStatus('no_output')
			return False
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
		try:
			loaded.name = 'loaded_preset'
		except Exception:
			pass
		self.ownerComp.store('engine_host_loaded_path', loaded.path)
		self.ownerComp.store('engine_host_loaded_tox', toxPath)
		inputsOk = self._connectLoadedInputs(loaded)
		if not inputsOk:
			return False
		outputOk = self._connectLoadedOutput(loaded)
		self._connectLoadedStatus(loaded)
		self._syncCustomParameters(loaded)
		initOk = self._callEngineInit(loaded, 'onEngineLoad', 'load', toxPath)
		if not initOk:
			return False
		if inputsOk and outputOk:
			self._setStatus('ready')
			return True
		if outputOk:
			self._setStatus('output_only')
			return False
		self._setStatus('no_output')
		return False

	def ResetFeedbacks(self):
		loaded = self._loaded()
		if loaded is None:
			return False
		return self._callEngineInit(loaded, 'onEngineReset', 'reset')
