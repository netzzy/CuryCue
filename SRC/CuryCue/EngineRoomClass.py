import os


MANAGED_PARS = set([
	'Enginecapable',
	'Rendermode',
	'Enginetoxpath',
	'Enginesubcomp',
	'Saveenginetox',
	'Enginestate',
	'Engineslot',
	'Engineiowarnings',
	'Hasenginewindow',
	'Enginewindowtarget',
	'Enginewindowtitle',
	'Enginewindoww',
	'Enginewindowh',
])

HOST_TOX_PATH = 'TOX/engine_hosts/EngineHost.v0.tox'
ENGINE_IN_HEADERS = ['name', 'transmitter', 'receiver', 'kind', 'required']
ENGINE_OUT_HEADERS = ['route', 'source_node', 'kind', 'required']
DEFAULT_CHANNEL_NAMESPACE = 'EngineIo'


class EngineRoomClass:
	def __init__(self, ownerComp):
		self.ownerComp = ownerComp
		self.ownerComp.store('engine_room_all_ready_logged', '')
		return

	def _safePar(self, comp, parName, default=None):
		if comp is None or len(comp.pars(parName)) == 0:
			return default
		try:
			return getattr(comp.par, parName).eval()
		except Exception:
			return default

	def _setPar(self, comp, parName, value):
		if comp is None or len(comp.pars(parName)) == 0:
			return
		try:
			par = getattr(comp.par, parName)
			if par.eval() == value:
				return
			par.val = value
		except Exception:
			try:
				par = getattr(comp.par, parName)
				par.expr = ''
				par.val = value
			except Exception:
				pass

	def _statusChop(self, slot):
		status = self.ownerComp.op(slot.name + '_status')
		return status

	def _chan(self, chopOp, channel, default=0):
		try:
			if chopOp is None or chopOp.numChans < 1:
				return default
			return float(chopOp[channel])
		except Exception:
			return default

	def _slotState(self, slot):
		if slot is None:
			return 'missing'
		status = self._statusChop(slot)
		if self._chan(status, 'engine_error') or self._chan(status, 'component_error'):
			return 'error'
		if self._chan(status, 'component_loading') or self._chan(status, 'engine_launching'):
			return 'loading'
		if self._chan(status, 'component_loaded') and self._chan(status, 'engine_running'):
			return 'ready'
		if self._chan(status, 'component_loaded'):
			return 'loaded'
		if self._slotFetch(slot, 'engine_owner', ''):
			return 'loading'
		return 'idle'

	def _slotReady(self, slot):
		return self._slotState(slot) in ['ready', 'loaded']

	def _configureSlotProcess(self, slot):
		if slot is None:
			return
		if len(slot.pars('allowui')) > 0:
			self._setPar(slot, 'allowui', True)
		if len(slot.pars('play')) > 0:
			self._setPar(slot, 'play', True)
		if len(slot.pars('wait')) > 0:
			self._setPar(slot, 'wait', False)
		if len(slot.pars('readywhen')) > 0:
			self._setPar(slot, 'readywhen', 'loaded')
		if len(slot.pars('oncompcreate')) > 0:
			self._setPar(slot, 'oncompcreate', 'initialize')
		if len(slot.pars('assetpaths')) > 0:
			self._setPar(slot, 'assetpaths', 'toe')
		if len(slot.pars('reloadoncrash')) > 0:
			self._setPar(slot, 'reloadoncrash', True)
		if len(slot.pars('startoninit')) > 0:
			self._setPar(slot, 'startoninit', True)
		return

	def _engineRunning(self, slot):
		return bool(self._chan(self._statusChop(slot), 'engine_running'))

	def _engineLaunching(self, slot):
		return bool(self._chan(self._statusChop(slot), 'engine_launching'))

	def _componentLoaded(self, slot):
		return bool(self._chan(self._statusChop(slot), 'component_loaded'))

	def _componentLoading(self, slot):
		return bool(self._chan(self._statusChop(slot), 'component_loading'))

	def _componentError(self, slot):
		status = self._statusChop(slot)
		return bool(self._chan(status, 'engine_error') or self._chan(status, 'component_error'))

	def _announce(self, message):
		print(message)
		try:
			ui.status = message
		except Exception:
			pass
		return

	def Slots(self):
		slots = [c for c in self.ownerComp.children if c.name.startswith('slot') and c.type == 'engine']
		return sorted(slots, key=lambda x: x.name)

	def OnSlotReady(self, engineComp):
		slotName = engineComp.name if engineComp is not None else 'unknown'
		try:
			toxPath = engineComp.par.file.eval()
		except Exception:
			toxPath = ''
		self._announce('EngineRoom slot ready: {} {}'.format(slotName, toxPath).strip())
		self._announceAllSlotsReady()
		return

	def OnSlotError(self, engineComp):
		slotName = engineComp.name if engineComp is not None else 'unknown'
		self._announce('EngineRoom slot ERROR: {}'.format(slotName))
		return

	def _announceAllSlotsReady(self):
		slots = self.Slots()
		if not slots:
			return
		if not all(self._slotReady(slot) for slot in slots):
			return
		signature = '|'.join([slot.name for slot in slots])
		if self.ownerComp.fetch('engine_room_all_ready_logged', '') == signature:
			return
		self.ownerComp.store('engine_room_all_ready_logged', signature)
		self._announce('EngineRoom READY: {} slots ready for use'.format(len(slots)))
		return

	def _slotStoreKey(self, slot, key):
		return 'engine_slot_{}_{}'.format(slot.name, key)

	def _slotStore(self, slot, key, value):
		if slot is None:
			return
		self.ownerComp.store(self._slotStoreKey(slot, key), value)
		try:
			slot.store(key, value)
		except Exception:
			pass
		return

	def _slotFetch(self, slot, key, default=''):
		if slot is None:
			return default
		storeKey = self._slotStoreKey(slot, key)
		try:
			if storeKey in self.ownerComp.storage:
				return self.ownerComp.fetch(storeKey, default)
		except Exception:
			pass
		try:
			return slot.fetch(key, default)
		except Exception:
			return default

	def _slotByOwner(self, presetPath):
		for slot in self.Slots():
			if self._slotFetch(slot, 'engine_owner', '') == presetPath:
				return slot
		return None

	def _freeSlot(self):
		freeSlots = [slot for slot in self.Slots() if not self._slotFetch(slot, 'engine_owner', '')]
		for slot in freeSlots:
			if self._slotReady(slot):
				return slot
		for slot in freeSlots:
			if not self._componentError(slot) and not self._engineLaunching(slot) and not self._componentLoading(slot):
				return slot
		return None

	def _defaultToxPath(self, preset):
		return 'TOX/engine_presets/{}.tox'.format(preset.name)

	def _toxPath(self, preset):
		path = self._safePar(preset, 'Enginetoxpath', '')
		return path if path else self._defaultToxPath(preset)

	def _hostToxPath(self):
		path = self._safePar(self.ownerComp, 'Enginehosttoxpath', '')
		return path if path else HOST_TOX_PATH

	def _channelNamespace(self):
		namespace = self._safePar(self.ownerComp, 'Engineionamespace', '')
		namespace = str(namespace).strip() if namespace is not None else ''
		return namespace if namespace else DEFAULT_CHANNEL_NAMESPACE

	def _subcompName(self, preset):
		return self._safePar(preset, 'Enginesubcomp', '')

	def _useEngineMode(self, preset):
		if preset is None:
			return False
		if not bool(self._safePar(preset, 'Enginecapable', False)):
			return False
		return self._safePar(preset, 'Rendermode', 'native') == 'engine_room'

	def _engineInDat(self, preset):
		return preset.op('ENGINE_IN') if preset is not None else None

	def _engineOutDat(self, preset):
		return preset.op('ENGINE_OUT') if preset is not None else None

	def _legacyEngineIoDat(self, preset):
		return preset.op('ENGINE_IO') if preset is not None else None

	def _tableHeaders(self, dat):
		if dat is None or dat.numRows == 0:
			return []
		return [dat[0, col].val.strip() for col in range(dat.numCols)]

	def _tableRows(self, dat, requiredKey):
		headers = self._tableHeaders(dat)
		rows = []
		if not headers:
			return rows
		for rowIndex in range(1, dat.numRows):
			item = {}
			for col, key in enumerate(headers):
				item[key] = dat[rowIndex, col].val.strip() if col < dat.numCols else ''
			if item.get(requiredKey, ''):
				rows.append(item)
		return rows

	def _legacyEngineIoRows(self, preset):
		return self._tableRows(self._legacyEngineIoDat(preset), 'name')

	def _engineInRows(self, preset):
		rows = self._tableRows(self._engineInDat(preset), 'name')
		if rows:
			return rows
		legacy = []
		for row in self._legacyEngineIoRows(preset):
			if row.get('dir', '').lower() == 'in':
				legacy.append({
					'name': row.get('name', ''),
					'transmitter': row.get('transmitter', '') or 'tx_{}'.format(row.get('name', '')),
					'receiver': row.get('receiver', ''),
					'kind': row.get('kind', ''),
					'required': row.get('required', ''),
				})
		return legacy

	def _engineOutRows(self, preset):
		rows = self._tableRows(self._engineOutDat(preset), 'route')
		if rows:
			return rows
		legacy = []
		for row in self._legacyEngineIoRows(preset):
			if row.get('dir', '').lower() == 'out':
				legacy.append({
					'route': row.get('name', ''),
					'source_node': row.get('transmitter', ''),
					'kind': row.get('kind', ''),
					'required': row.get('required', ''),
				})
		return legacy

	def _required(self, value):
		return str(value).strip().lower() not in ['', '0', 'false', 'no', 'off']

	def _inputRows(self, preset):
		return self._engineInRows(preset)

	def _inputIndex(self, index):
		return index

	def _routePrefix(self, slot):
		return self._slotFetch(slot, 'engine_route_prefix', '') if slot is not None else ''

	def _makeRoutePrefix(self, slotName, runId):
		return '{}.{}.{}'.format(self._channelNamespace(), slotName, runId)

	def _presetEngineIo(self, preset):
		if preset is None:
			return None
		try:
			if hasattr(preset.ext, 'EngineIoClass'):
				return preset.ext.EngineIoClass
		except Exception:
			pass
		return None

	def _setPresetNativeRoute(self, preset):
		ext = self._presetEngineIo(preset)
		if ext is None:
			return False
		try:
			return ext.SetNativeRoute()
		except Exception:
			return False

	def _disablePresetIo(self, preset):
		ext = self._presetEngineIo(preset)
		if ext is None:
			return False
		try:
			ext.DisableTransmitters()
			return True
		except Exception:
			return False

	def _setPresetEngineRoute(self, preset, slot):
		ext = self._presetEngineIo(preset)
		if ext is None or slot is None:
			return False
		runId = self._slotFetch(slot, 'engine_run_id', '')
		if not runId:
			return False
		try:
			return ext.SetEngineRoute(slot.name, runId)
		except Exception:
			return False

	def _incrementPar(self, comp, parName):
		if comp is None or len(comp.pars(parName)) == 0:
			return False
		try:
			par = getattr(comp.par, parName)
			par.val = int(float(par.eval())) + 1
			return True
		except Exception:
			return False

	def _nextRunId(self):
		nextId = int(self.ownerComp.fetch('engine_next_run_id', 1))
		self.ownerComp.store('engine_next_run_id', nextId + 1)
		return 'run_{:04d}'.format(nextId)

	def _setPresetStatus(self, preset, state, slot=None, error=''):
		oldState = self._safePar(preset, 'Enginestate', '')
		oldSlot = self._safePar(preset, 'Engineslot', '')
		newSlot = slot.name if slot is not None else ''
		self._setPar(preset, 'Enginestate', state)
		self._setPar(preset, 'Engineslot', newSlot)
		if error:
			preset.store('engine_room_error', error)
		else:
			preset.unstore('engine_room_error')
		if oldState != state or oldSlot != newSlot:
			self.WriteStatus()

	def _finishSaveReloadStatus(self, preset):
		if preset is None or len(preset.pars('Enginesavestatus')) == 0:
			return
		try:
			status = str(preset.par.Enginesavestatus.eval())
		except Exception:
			return
		if status.startswith('saved/reloading:'):
			self._setPar(preset, 'Enginesavestatus', status.replace('saved/reloading:', 'saved/reloaded:', 1))
		return

	def _setPresetWarnings(self, preset, warning):
		if preset is None:
			return
		warning = str(warning or '')[:400]
		oldWarning = self._safePar(preset, 'Engineiowarnings', '')
		self._setPar(preset, 'Engineiowarnings', warning)
		if warning:
			preset.store('engine_room_warning', warning)
		else:
			preset.unstore('engine_room_warning')
		if warning and warning != oldWarning:
			self._announce('EngineRoom warning: {}: {}'.format(preset.path, warning))
		return

	def _connect(self, src, dst, inputIndex):
		if src is None or dst is None:
			return False
		if len(src.outputConnectors) < 1:
			return False
		if len(dst.inputConnectors) <= inputIndex:
			return False
		try:
			dst.inputConnectors[inputIndex].disconnect()
		except Exception:
			pass
		try:
			dst.inputConnectors[inputIndex].connect(src.outputConnectors[0])
		except Exception:
			return False
		return self._isConnectedInput(dst, inputIndex, src)

	def _isConnectedInput(self, dst, inputIndex, src):
		try:
			return len(dst.inputs) > inputIndex and dst.inputs[inputIndex] == src
		except Exception:
			return False

	def _datInputRows(self, preset):
		return [row for row in self._inputRows(preset) if row.get('kind', '').lower() == 'dat']

	def _emptyDatInputSource(self):
		dat = self.ownerComp.op('EMPTY_TX_DAT')
		if dat is None:
			try:
				dat = self.ownerComp.create(tableDAT, 'EMPTY_TX_DAT')
				dat.nodeX = -100
				dat.nodeY = -500
				dat.viewer = True
			except Exception:
				return None
		try:
			dat.clear()
		except Exception:
			pass
		return dat

	def _slotDatInputIndex(self, slot, inputName):
		if slot is None:
			return None
		try:
			for index, connector in enumerate(slot.inputConnectors):
				inOp = connector.inOP
				if inOp is None:
					continue
				if str(inOp.family) == 'DAT' and inOp.name == inputName:
					return index
		except Exception:
			pass
		return None

	def _datInputBridge(self, slot, name):
		if slot is None or not name:
			return None
		bridgeName = '{}_tx_{}_CONVERT'.format(slot.name, name)
		bridge = self.ownerComp.op(bridgeName)
		if bridge is None:
			try:
				bridge = self.ownerComp.create(convertDAT, bridgeName)
				bridge.nodeX = slot.nodeX - 250
				bridge.nodeY = slot.nodeY + 140
				bridge.viewer = True
			except Exception:
				return None
		try:
			bridge.allowCooking = True
		except Exception:
			pass
		try:
			if len(bridge.pars('how')) > 0:
				bridge.par.how = 'table'
		except Exception:
			pass
		return bridge

	def _datInputSelect(self, slot, name, source):
		if slot is None or not name or source is None:
			return None
		selectName = '{}_tx_{}_SELECT'.format(slot.name, name)
		select = self.ownerComp.op(selectName)
		if select is None:
			try:
				select = self.ownerComp.create(selectDAT, selectName)
				select.nodeX = slot.nodeX - 500
				select.nodeY = slot.nodeY + 140
				select.viewer = True
			except Exception:
				return None
		try:
			if len(select.pars('dat')) > 0:
				select.par.dat = source.path
		except Exception:
			return None
		try:
			select.allowCooking = True
		except Exception:
			pass
		return select

	def _connectDatInputSource(self, slot, inputIndex, name, source):
		select = self._datInputSelect(slot, name, source)
		bridge = self._datInputBridge(slot, name)
		if select is None or bridge is None:
			return False
		if not self._connect(select, bridge, 0):
			return False
		return self._connect(bridge, slot, inputIndex)

	def _setPresetInputWarnings(self, preset, warnings):
		text = '; '.join(warnings) if isinstance(warnings, list) else str(warnings or '')
		oldText = self._presetInputWarnings(preset)
		try:
			if text:
				preset.store('engine_room_input_warnings', text)
				if text != oldText:
					self._announce('EngineRoom input warning: {}: {}'.format(preset.path, text))
			else:
				preset.unstore('engine_room_input_warnings')
		except Exception:
			pass
		return text

	def _presetInputWarnings(self, preset):
		try:
			return preset.fetch('engine_room_input_warnings', '')
		except Exception:
			return ''

	def _hostInputWarnings(self, slot):
		try:
			return self._datValue(self._slotStatusDat(slot), 'input_warning', '')
		except Exception:
			return ''

	def _combinedInputWarnings(self, preset, slot):
		warnings = []
		for warning in [self._presetInputWarnings(preset), self._hostInputWarnings(slot)]:
			warning = str(warning or '').strip()
			if warning and warning not in warnings:
				warnings.append(warning)
		return '; '.join(warnings)

	def _connectDatInputs(self, slot, preset, writeWarnings=True):
		warnings = []
		ok = True
		empty = None
		datRows = self._datInputRows(preset)
		for row in datRows:
			name = row.get('name', '')
			inputName = row.get('transmitter', '')
			required = self._required(row.get('required', ''))
			source = preset.op(inputName) if preset is not None and inputName else None
			if source is None or str(source.family) != 'DAT':
				warnings.append('{} missing DAT source {}'.format(name, inputName))
				if required:
					ok = False
				empty = empty or self._emptyDatInputSource()
				source = empty
			inputIndex = self._slotDatInputIndex(slot, inputName)
			if inputIndex is None:
				warnings.append('{} missing Engine COMP DAT input {}'.format(name, inputName))
				if required:
					ok = False
				continue
			if source is None:
				continue
			if not self._connectDatInputSource(slot, inputIndex, name, source):
				warnings.append('{} failed to connect {}'.format(name, inputName))
				if required:
					ok = False
		if writeWarnings:
			self._setPresetInputWarnings(preset, warnings)
		return ok

	def _datInputsConnected(self, slot, preset):
		for row in self._datInputRows(preset):
			name = row.get('name', '')
			inputName = row.get('transmitter', '')
			required = self._required(row.get('required', ''))
			source = preset.op(inputName) if preset is not None and inputName else None
			if source is None or str(source.family) != 'DAT':
				if required:
					return False
				continue
			inputIndex = self._slotDatInputIndex(slot, inputName)
			if inputIndex is None:
				if required:
					return False
				continue
			bridge = self._datInputBridge(slot, name)
			select = self.ownerComp.op('{}_tx_{}_SELECT'.format(slot.name, name))
			if bridge is None or select is None:
				return False
			try:
				if len(select.pars('dat')) == 0 or str(select.par.dat.val).strip() != source.path:
					return False
			except Exception:
				return False
			if not self._isConnectedInput(bridge, 0, select):
				return False
			if not self._isConnectedInput(slot, inputIndex, bridge):
				return False
		return True

	def _clearSlotDatInputs(self, slot):
		empty = self._emptyDatInputSource()
		if slot is None or empty is None:
			return
		try:
			for index, connector in enumerate(slot.inputConnectors):
				inOp = connector.inOP
				if inOp is not None and str(inOp.family) == 'DAT':
					name = inOp.name[3:] if inOp.name.startswith('tx_') else inOp.name
					self._connectDatInputSource(slot, index, name, empty)
		except Exception:
			pass
		return

	def _routingOutputNames(self):
		table = self.ownerComp.parent().op('PresetsRoutingTable') if self.ownerComp is not None and self.ownerComp.parent() is not None else None
		if table is None or table.numRows < 2:
			return []
		headers = [table[0, col].val.strip() for col in range(table.numCols)]
		try:
			sourceCol = headers.index('Preset source')
		except Exception:
			sourceCol = 0
		try:
			parCol = headers.index('Composite par')
		except Exception:
			parCol = -1
		names = []
		for row in range(1, table.numRows):
			name = table[row, sourceCol].val.strip() if sourceCol < table.numCols else ''
			if not name:
				continue
			if parCol >= 0 and parCol < table.numCols:
				if table[row, parCol].val.strip().lower() != 'tops':
					continue
			if name not in names:
				names.append(name)
		return names

	def _defaultOutputName(self):
		names = self._routingOutputNames()
		return names[0] if names else ''

	def _selectorName(self, outputName):
		return '{}_SELECT'.format(outputName)

	def _engineSwitch(self, preset, outputName=None):
		if preset is None:
			return None
		outputName = outputName or self._defaultOutputName()
		selector = preset.op(self._selectorName(outputName))
		if selector is not None:
			return selector
		if outputName == self._defaultOutputName():
			return preset.op('ENGINE_ROOM_SELECT')
		return None

	def _black(self, preset):
		return preset.op('ENGINE_ROOM_BLACK') if preset is not None else None

	def _slotOutputTop(self, slot, outputName=None):
		if slot is None:
			return None
		outputName = outputName or self._defaultOutputName()
		outName = '{}_{}'.format(slot.name, outputName)
		out = self.ownerComp.op(outName)
		if out is None:
			try:
				out = self.ownerComp.create(nullTOP, outName)
				out.nodeX = slot.nodeX + 300
				out.nodeY = slot.nodeY
				out.viewer = True
			except Exception:
				return None
		connector = self._topOutputConnector(slot, outputName)
		if connector is None or len(out.inputConnectors) < 1:
			return None
		if not self._isConnectedInput(out, 0, slot):
			try:
				out.inputConnectors[0].disconnect()
			except Exception:
				pass
			try:
				out.inputConnectors[0].connect(connector)
			except Exception:
				return None
		return out

	def _topOutputConnector(self, slot, outputName=None):
		# the host exposes one root outTOP per contract lane, named exactly
		# like the lane; match strictly by name. No first-TOP fallback: an
		# unmatched lane must go black, never another lane's picture.
		if slot is None:
			return None
		outputName = outputName or self._defaultOutputName()
		if not outputName:
			return None
		for connector in slot.outputConnectors:
			outOp = connector.outOP
			if outOp is None:
				continue
			if str(outOp.family) != 'TOP':
				continue
			if outOp.name == outputName:
				return connector
		return None

	def _statusOutputConnector(self, slot):
		if slot is None:
			return None
		firstDat = None
		for connector in slot.outputConnectors:
			outOp = connector.outOP
			if outOp is None:
				continue
			if str(outOp.family) != 'DAT':
				continue
			if firstDat is None:
				firstDat = connector
			if outOp.name == 'STATUS_OUT':
				return connector
		return firstDat

	def _timelineStatusOutputConnector(self, slot):
		if slot is None:
			return None
		firstChop = None
		for connector in slot.outputConnectors:
			outOp = connector.outOP
			if outOp is None:
				continue
			try:
				if str(outOp.family) != 'CHOP':
					continue
			except Exception:
				continue
			if firstChop is None:
				firstChop = connector
			if outOp.name in ['STATUS_CHOP_OUT', 'TIMELINE_STATUS_OUT', 'out_Status']:
				return connector
		return firstChop

	def _emptyTimelineStatusChop(self):
		chop = self.ownerComp.op('EMPTY_TIMELINE_STATUS')
		if chop is None:
			try:
				chop = self.ownerComp.create(constantCHOP, 'EMPTY_TIMELINE_STATUS')
				chop.nodeX = -100
				chop.nodeY = -760
				chop.viewer = True
				chop.par.const0name = 'ready'
				chop.par.const0value = 0
			except Exception:
				return None
		return chop

	def _connectStatusChop(self, chop, source):
		if chop is None or source is None or len(chop.inputConnectors) < 1 or len(source.outputConnectors) < 1:
			return chop
		try:
			if len(chop.inputs) and chop.inputs[0] == source:
				return chop
		except Exception:
			pass
		try:
			chop.inputConnectors[0].disconnect()
		except Exception:
			pass
		try:
			chop.inputConnectors[0].connect(source.outputConnectors[0])
		except Exception:
			pass
		return chop

	def _slotTimelineStatusChop(self, slot):
		if slot is None:
			return None
		chop = self.ownerComp.op(slot.name + '_TIMELINE_STATUS')
		if chop is None:
			try:
				chop = self.ownerComp.create(nullCHOP, slot.name + '_TIMELINE_STATUS')
				chop.nodeX = slot.nodeX + 300
				chop.nodeY = slot.nodeY - 240
				chop.viewer = True
			except Exception:
				return None
		connector = self._timelineStatusOutputConnector(slot)
		if connector is None or len(chop.inputConnectors) < 1:
			return self._connectStatusChop(chop, self._emptyTimelineStatusChop())
		try:
			if len(chop.inputs) and chop.inputs[0] == slot:
				return chop
		except Exception:
			pass
		try:
			chop.inputConnectors[0].disconnect()
		except Exception:
			pass
		try:
			chop.inputConnectors[0].connect(connector)
		except Exception:
			pass
		return chop

	def _emptyStatusDat(self):
		dat = self.ownerComp.op('EMPTY_HOST_STATUS')
		if dat is None:
			try:
				dat = self.ownerComp.create(tableDAT, 'EMPTY_HOST_STATUS')
				dat.nodeX = -100
				dat.nodeY = -600
				dat.viewer = True
			except Exception:
				return None
		try:
			dat.clear()
			dat.appendRow(['key', 'value'])
			dat.appendRow(['status', 'empty'])
			dat.appendRow(['loaded_tox', ''])
			dat.appendRow(['loaded_path', ''])
			dat.appendRow(['loaded_exists', '0'])
			dat.appendRow(['loaded_out_input', ''])
			dat.appendRow(['route_prefix', ''])
		except Exception:
			pass
		return dat

	def _connectStatusDat(self, dat, source):
		if dat is None or source is None or len(dat.inputConnectors) < 1 or len(source.outputConnectors) < 1:
			return dat
		try:
			if len(dat.inputs) and dat.inputs[0] == source:
				return dat
		except Exception:
			pass
		try:
			dat.inputConnectors[0].disconnect()
		except Exception:
			pass
		try:
			dat.inputConnectors[0].connect(source.outputConnectors[0])
		except Exception:
			pass
		return dat

	def _slotStatusDat(self, slot):
		if slot is None:
			return None
		dat = self.ownerComp.op(slot.name + '_HOST_STATUS')
		if dat is None:
			try:
				dat = self.ownerComp.create(nullDAT, slot.name + '_HOST_STATUS')
				dat.nodeX = slot.nodeX + 300
				dat.nodeY = slot.nodeY - 120
				dat.viewer = True
			except Exception:
				return None
		connector = self._statusOutputConnector(slot)
		if connector is None or len(dat.inputConnectors) < 1:
			return self._connectStatusDat(dat, self._emptyStatusDat())
		try:
			if len(dat.inputs) and dat.inputs[0] == slot:
				return dat
		except Exception:
			pass
		try:
			dat.inputConnectors[0].disconnect()
		except Exception:
			pass
		try:
			dat.inputConnectors[0].connect(connector)
		except Exception:
			pass
		return dat

	def _datValue(self, dat, key, default=''):
		if dat is None:
			return default
		try:
			for row in range(1, dat.numRows):
				if dat[row, 0].val == key:
					return dat[row, 1].val
		except Exception:
			return default
		return default

	def _normPath(self, value):
		if not value:
			return ''
		value = str(value).replace('\\', '/')
		try:
			if not os.path.isabs(value):
				value = os.path.join(project.folder, value)
			return os.path.normcase(os.path.abspath(value)).replace('\\', '/')
		except Exception:
			return value.lower()

	def _hostPresetReady(self, slot, toxPath):
		dat = self._slotStatusDat(slot)
		status = self._datValue(dat, 'status', '')
		loadedTox = self._datValue(dat, 'loaded_tox', '')
		return status in ['ready', 'reset', 'output_only'] and self._normPath(loadedTox) == self._normPath(toxPath)

	def _resetSlotOutputTop(self, slot):
		if slot is None:
			return
		black = self.ownerComp.op('BLACK')
		if black is None:
			return
		outNames = ['{}_{}'.format(slot.name, name) for name in self._routingOutputNames()]
		outNames.append(slot.name + '_OUT')
		for outName in outNames:
			out = self.ownerComp.op(outName)
			if out is None:
				continue
			if self._isConnectedInput(out, 0, black):
				continue
			try:
				out.inputConnectors[0].disconnect()
			except Exception:
				pass
			try:
				out.inputConnectors[0].connect(black.outputConnectors[0])
			except Exception:
				pass
		status = self.ownerComp.op(slot.name + '_TIMELINE_STATUS')
		if status is not None:
			self._connectStatusChop(status, self._emptyTimelineStatusChop())
		return

	def _selectTop(self, selector, target):
		if selector is None or target is None or len(selector.pars('top')) == 0:
			return False
		try:
			current = selector.par.top.eval()
			if current == target or current == target.path or current == selector.relativePath(target):
				return True
		except Exception:
			pass
		try:
			selector.par.top = target
			return True
		except Exception:
			try:
				selector.par.top = target.path
				return True
			except Exception:
				return False

	def _nativeStorageKey(self, outputName):
		return 'engine_room_native_source_{}'.format(outputName)

	def _localOutputNames(self, preset, outputName):
		names = []
		topOutRows = [row for row in self._engineOutRows(preset) if row.get('kind', '').lower() == 'top']
		for row in topOutRows:
			rowName = row.get('route', '')
			localName = row.get('source_node', '')
			if rowName == outputName or localName == outputName:
				if localName and localName not in names:
					names.append(localName)
		if len(topOutRows) == 1 and outputName == self._defaultOutputName():
			localName = topOutRows[0].get('source_node', '')
			if localName and localName not in names:
				names.append(localName)
		if outputName and outputName not in names:
			names.append(outputName)
		return names

	def _outputRows(self, preset):
		rows = []
		for row in self._engineOutRows(preset):
			if row.get('kind', '').lower() != 'top':
				continue
			name = row.get('route', '')
			if not name:
				continue
			rows.append(row)
		return rows

	def _outputNames(self, preset):
		names = []
		for row in self._outputRows(preset):
			name = row.get('route', '')
			if name and name not in names:
				names.append(name)
		return names

	def _nativeSource(self, preset, outputName=None):
		if preset is None:
			return None
		outputName = outputName or self._defaultOutputName()
		nativePath = preset.fetch(self._nativeStorageKey(outputName), '')
		if not nativePath and outputName == self._defaultOutputName():
			nativePath = preset.fetch('engine_room_native_source', '')
		native = op(nativePath) if nativePath else None
		if native is not None:
			return self._asTopSource(preset, native, outputName)
		return self._asTopSource(preset, preset.op(preset.name), outputName)

	def _innerSource(self, preset):
		return preset.op(preset.name) if preset is not None else None

	# Unified content-init dispatch, native side (mirror of
	# EngineHostClass._runContentInit). The preset's PRESET_INIT module is
	# authored ONCE and runs identically in native and engine: onActivate on
	# every activation, onRelease on deactivation. Native runs it on the inner
	# source in the main process; engine runs the same module inside TouchEngine.
	# Legacy onNativeLoad is honored for backward compatibility.
	_NATIVE_INIT_HOOKS = {
		'activate': ('onActivate', ['onNativeLoad']),
		'release': ('onRelease', ['onNativeRelease']),
	}

	def _runNativeContentInit(self, preset, event):
		source = self._innerSource(preset)
		if source is None:
			return False
		try:
			if not source.allowCooking:
				return False
		except Exception:
			pass
		initDat = source.op('PRESET_INIT')
		if initDat is None:
			return True
		unified, legacy = self._NATIVE_INIT_HOOKS.get(event, (None, []))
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
		except Exception:
			return False
		if func is None:
			return True
		try:
			func({
				'event': event,
				'mode': 'native',
				'preset_path': preset.path,
				'source_path': source.path,
			})
			return True
		except Exception:
			return False

	def NativeActivationSync(self, preset):
		# Fire the content init hook on native arm/disarm transitions so native
		# behaves like engine. Called from the native branch of UpdatePreset.
		if preset is None:
			return
		armed = bool(self._safePar(preset, 'Armed', False))
		try:
			wasActive = bool(preset.fetch('preset_init_native_active', False))
		except Exception:
			wasActive = False
		if armed and not wasActive:
			self._runNativeContentInit(preset, 'activate')
			preset.store('preset_init_native_active', True)
		elif not armed and wasActive:
			self._runNativeContentInit(preset, 'release')
			preset.store('preset_init_native_active', False)
		return

	def _asTopSource(self, preset, source, outputName=None):
		if source is None:
			return None
		try:
			if str(source.family) == 'TOP':
				return source
		except Exception:
			pass
		for name in self._localOutputNames(preset, outputName or self._defaultOutputName()):
			try:
				out = source.op(name)
				if out is not None and str(out.family) == 'TOP':
					return out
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

	def _setOutputGate(self, preset, slot=None):
		# warnings are user-facing (announced + stored on Engineiowarnings) and
		# must flag only real faults. A slot that is simply not ready yet is the
		# expected load transition: gate to black silently, report not-fully-
		# gated via the return value, but do not warn the user.
		warnings = []
		gated = True
		usable = self._slotReady(slot)
		if usable:
			self._slotTimelineStatusChop(slot)
		outputNames = self._outputNames(preset)
		if not outputNames:
			warnings.append('no TOP output lanes declared in ENGINE_OUT')
		inputWarnings = self._combinedInputWarnings(preset, slot)
		if inputWarnings:
			warnings.append(inputWarnings)
		for outputName in outputNames:
			selector = self._engineSwitch(preset, outputName)
			if selector is None:
				warnings.append('missing selector for {}'.format(outputName))
				gated = False
				continue
			black = self._black(preset)
			if not usable:
				self._selectTop(selector, black)
				gated = False
				continue
			out = self._slotOutputTop(slot, outputName)
			if out is None:
				self._selectTop(selector, black)
				warnings.append('slot output missing for {}'.format(outputName))
				gated = False
				continue
			if not self._selectTop(selector, out):
				warnings.append('failed to select engine output for {}'.format(outputName))
				gated = False
		self._setPresetWarnings(preset, '; '.join(warnings))
		return gated and not warnings

	def _setNativeGate(self, preset):
		for outputName in self._outputNames(preset):
			selector = self._engineSwitch(preset, outputName)
			if selector is not None:
				self._selectTop(selector, self._nativeSource(preset, outputName))
		self._setPresetWarnings(preset, '')
		return

	def _inputSource(self, preset, name):
		if preset is None or not name:
			return None
		return preset.op(name)

	def ConnectInputs(self, slot, preset):
		routeOk = self._setPresetEngineRoute(preset, slot)
		datOk = self._connectDatInputs(slot, preset)
		return routeOk and datOk

	def InputsConnected(self, slot, preset):
		ext = self._presetEngineIo(preset)
		if ext is None:
			return False
		try:
			return ext.CurrentPrefix() == self._routePrefix(slot) and self._datInputsConnected(slot, preset)
		except Exception:
			return False

	def SyncParameters(self, slot, preset):
		if slot is None or preset is None:
			return
		for page in preset.customPages:
			for srcPar in page:
				if srcPar.name in MANAGED_PARS:
					continue
				dstPars = slot.pars(srcPar.name)
				if len(dstPars) == 0:
					continue
				dstPar = dstPars[0]
				if dstPar.isPulse:
					continue
				try:
					dstPar.val = srcPar.eval()
				except Exception:
					pass
		self._slotStore(slot, 'engine_params_synced', True)
		return

	def _loadSlot(self, slot, preset, toxPath):
		hostToxPath = self._hostToxPath()
		runId = self._nextRunId()
		routePrefix = ''
		slot.allowCooking = True
		self._slotStore(slot, 'engine_owner', preset.path)
		self._slotStore(slot, 'engine_tox', toxPath)
		self._slotStore(slot, 'engine_run_id', runId)
		routePrefix = self._makeRoutePrefix(slot.name, runId)
		self._slotStore(slot, 'engine_route_prefix', routePrefix)
		self._slotStore(slot, 'engine_host_tox', hostToxPath)
		self._slotStore(slot, 'engine_last_state', 'loading')
		self._slotStore(slot, 'engine_loaded_tox_request', '')
		self._slotStore(slot, 'engine_external_map_request', '')
		self._slotStore(slot, 'engine_tox_stamp', '')
		self._slotStore(slot, 'engine_params_synced', False)
		self._setPresetEngineRoute(preset, slot)
		self._configureSlotProcess(slot)
		if len(slot.pars('subcompname')) > 0:
			slot.par.subcompname = ''
		self._ensureHostComponent(slot)
		return

	def _ensureHostComponent(self, slot):
		if slot is None or self._componentError(slot):
			return False
		self._configureSlotProcess(slot)
		hostToxPath = self._slotFetch(slot, 'engine_host_tox', self._hostToxPath())
		if self._componentLoaded(slot):
			self._slotStatusDat(slot)
			if not self._hostParsReady(slot):
				if not self._componentLoading(slot):
					if len(slot.pars('unload')) > 0:
						try:
							slot.par.unload.pulse()
						except Exception:
							pass
					if len(slot.pars('initialize')) > 0:
						try:
							slot.par.initialize.pulse()
						except Exception:
							pass
				return False
			return True
		if len(slot.pars('file')) > 0 and slot.par.file.eval() != hostToxPath:
			slot.par.file = hostToxPath
		if not self._componentLoading(slot) and len(slot.pars('initialize')) > 0:
			try:
				slot.par.initialize.pulse()
			except Exception:
				return False
		return False

	def _hostParsReady(self, slot):
		return (
			slot is not None
			and len(slot.pars('Presettoxpath')) > 0
			and len(slot.pars('Loadrequest')) > 0
			and len(slot.pars('Clearrequest')) > 0
			and len(slot.pars('Resetrequest')) > 0
			and len(slot.pars('Routeprefix')) > 0
		)

	def _toxFileStamp(self, toxPath):
		try:
			path = self._normPath(toxPath)
			stat = os.stat(toxPath)
			mtime = getattr(stat, 'st_mtime_ns', None)
			if mtime is None:
				mtime = int(stat.st_mtime * 1000000000)
			return '{}|{}|{}'.format(path, int(mtime), int(stat.st_size))
		except Exception:
			return self._normPath(toxPath)

	def _requestHostPreset(self, slot, preset, toxPath):
		if not self._hostParsReady(slot):
			return False
		self._setPar(slot, 'Presettoxpath', toxPath)
		self._setPar(slot, 'Routeprefix', self._routePrefix(slot))
		routeOk = self.ConnectInputs(slot, preset)
		self.SyncParameters(slot, preset)
		statusDat = self._slotStatusDat(slot)
		status = self._datValue(statusDat, 'status', '')
		loadedTox = self._datValue(statusDat, 'loaded_tox', '')
		routeKey = self._routePrefix(slot)
		toxStamp = self._toxFileStamp(toxPath)
		needRequest = (
			self._slotFetch(slot, 'engine_loaded_tox_request', '') != toxPath
			or self._slotFetch(slot, 'engine_route_request', '') != routeKey
			or self._slotFetch(slot, 'engine_tox_stamp', '') != toxStamp
		)
		if (
			not needRequest
			and status in ['empty', 'tox_missing', 'no_output']
			and not loadedTox
		):
			needRequest = True
		if (
			not needRequest
			and loadedTox
			and self._normPath(loadedTox) != self._normPath(toxPath)
			and (
				status in ['ready', 'empty', 'output_only', 'no_output', 'tox_missing']
				or status.startswith('input_waiting')
			)
		):
			needRequest = True
		if needRequest:
			if not self._incrementPar(slot, 'Loadrequest'):
				return False
			self._slotStore(slot, 'engine_loaded_tox_request', toxPath)
			self._slotStore(slot, 'engine_route_request', routeKey)
			self._slotStore(slot, 'engine_tox_stamp', toxStamp)
		return routeOk

	def RequestSlot(self, presetPath):
		preset = op(presetPath) if isinstance(presetPath, str) else presetPath
		if preset is None:
			return False
		if not self._useEngineMode(preset):
			self.ReleaseSlot(preset.path)
			return False
		toxPath = self._toxPath(preset)
		if not toxPath or not os.path.exists(toxPath):
			self._setOutputGate(preset, None)
			self._setPresetStatus(preset, 'tox_missing', None, toxPath)
			return False
		slot = self._slotByOwner(preset.path)
		if slot is None:
			slot = self._freeSlot()
			if slot is None:
				self._setOutputGate(preset, None)
				self._setPresetStatus(preset, 'no_slot', None)
				return False
			self._loadSlot(slot, preset, toxPath)
		else:
			if self._slotFetch(slot, 'engine_tox', '') != toxPath:
				self.ReleaseSlot(preset.path)
				return self.RequestSlot(preset.path)
			if (
				self._safePar(preset, 'Enginestate', '') == 'ready'
				and self._slotFetch(slot, 'engine_loaded_tox_request', '') == toxPath
				and self._slotFetch(slot, 'engine_tox_stamp', '') == self._toxFileStamp(toxPath)
				and self.InputsConnected(slot, preset)
				and self._hostPresetReady(slot, toxPath)
			):
				self._setPresetWarnings(preset, self._combinedInputWarnings(preset, slot))
				self._finishSaveReloadStatus(preset)
				return True
			if len(slot.pars('play')) > 0:
				try:
					if not slot.par.play.eval():
						slot.par.play = True
				except Exception:
					slot.par.play = True
			self._ensureHostComponent(slot)
			if self._safePar(preset, 'Enginestate', '') == 'ready':
				self._requestHostPreset(slot, preset, toxPath)
				if self._hostPresetReady(slot, toxPath):
					self._setOutputGate(preset, slot)
					self._finishSaveReloadStatus(preset)
					return True
				self._setOutputGate(preset, None)
				self._setPresetStatus(preset, 'preset_loading', slot)
				return False
		state = self._slotState(slot)
		hostOk = False
		if self._ensureHostComponent(slot) and self._slotReady(slot):
			hostOk = self._requestHostPreset(slot, preset, toxPath)
		presetReady = self._hostPresetReady(slot, toxPath) if hostOk else False
		self._setOutputGate(preset, slot if presetReady else None)
		if self._slotReady(slot) and not hostOk:
			state = 'host_loading'
		elif self._slotReady(slot) and hostOk and not presetReady:
			hostStatus = self._datValue(self._slotStatusDat(slot), 'status', '')
			if hostStatus.startswith('input_waiting'):
				# surface which lanes the host is still waiting for
				state = hostStatus[:64]
			else:
				state = 'preset_loading'
		elif self._slotReady(slot) and hostOk:
			state = 'ready'
		self._setPresetStatus(preset, state, slot)
		if state == 'ready':
			self._finishSaveReloadStatus(preset)
		return self._slotReady(slot) and hostOk and presetReady

	def ReloadPresetFromDisk(self, presetPath):
		preset = op(presetPath) if isinstance(presetPath, str) else presetPath
		if preset is None or not self._useEngineMode(preset):
			return False
		slot = self._slotByOwner(preset.path)
		if slot is None:
			return False
		if self._hostParsReady(slot):
			self._clearSlotDatInputs(slot)
			self._incrementPar(slot, 'Clearrequest')
			self._setPar(slot, 'Presettoxpath', '')
			self._setPar(slot, 'Routeprefix', '')
		self._slotStore(slot, 'engine_loaded_tox_request', '')
		self._slotStore(slot, 'engine_route_request', '')
		self._slotStore(slot, 'engine_tox_stamp', '')
		self._slotStore(slot, 'engine_params_synced', False)
		self._setOutputGate(preset, None)
		self._setPresetStatus(preset, 'preset_loading', slot)
		try:
			run(
				"room = op({!r})\nif room is not None:\n\troom.ext.EngineRoomClass.RequestSlot({!r})".format(self.ownerComp.path, preset.path),
				delayFrames=2
			)
		except Exception:
			return False
		return True

	def ReleaseSlot(self, presetPath):
		preset = op(presetPath) if isinstance(presetPath, str) else presetPath
		slot = self._slotByOwner(preset.path if preset is not None else presetPath)
		if preset is not None:
			self._setNativeGate(preset)
			# engine-side release fires inside the host (ClearPreset -> onRelease);
			# native activate/release is handled by NativeActivationSync in the
			# native UpdatePreset branch, so nothing to fire here.
			self._setPresetStatus(preset, 'native', None)
			if bool(self._safePar(preset, 'Armed', False)):
				self._setPresetNativeRoute(preset)
			else:
				self._disablePresetIo(preset)
		if slot is None:
			return False
		if self._hostParsReady(slot):
			self._clearSlotDatInputs(slot)
			self._incrementPar(slot, 'Clearrequest')
			self._setPar(slot, 'Presettoxpath', '')
			self._setPar(slot, 'Routeprefix', '')
			self._setPar(slot, 'Windowtarget', '')
			self._setPar(slot, 'Windowtitle', '')
			self._setPar(slot, 'Windoww', 0)
			self._setPar(slot, 'Windowh', 0)
		if len(slot.pars('play')) > 0:
			slot.par.play = True
		slot.allowCooking = True
		self._slotStore(slot, 'engine_owner', '')
		self._slotStore(slot, 'engine_tox', '')
		self._slotStore(slot, 'engine_run_id', '')
		self._slotStore(slot, 'engine_route_prefix', '')
		self._slotStore(slot, 'engine_last_state', 'idle')
		self._slotStore(slot, 'engine_loaded_tox_request', '')
		self._slotStore(slot, 'engine_external_map_request', '')
		self._slotStore(slot, 'engine_route_request', '')
		self._slotStore(slot, 'engine_tox_stamp', '')
		self._slotStore(slot, 'engine_params_synced', False)
		self._resetSlotOutputTop(slot)
		self._ensureHostComponent(slot)
		self.WriteStatus()
		return True

	def ResetPreset(self, presetPath):
		slot = self._slotByOwner(presetPath)
		if slot is None:
			return False
		if len(slot.pars('Resetrequest')) > 0:
			return self._incrementPar(slot, 'Resetrequest')
		return False

	def OpenPresetWindow(self, presetPath):
		preset = op(presetPath) if isinstance(presetPath, str) else presetPath
		if preset is None:
			return False
		if not bool(self._safePar(preset, 'Hasenginewindow', False)):
			return False
		slot = self._slotByOwner(preset.path)
		if slot is None:
			return False
		if len(slot.pars('Openwindowrequest')) == 0:
			return False
		return self._incrementPar(slot, 'Openwindowrequest')

	def UpdatePreset(self, presetPath):
		preset = op(presetPath) if isinstance(presetPath, str) else presetPath
		if preset is None:
			return False
		if not self._useEngineMode(preset):
			if self._slotByOwner(preset.path) is not None:
				self.ReleaseSlot(preset.path)
			else:
				if bool(self._safePar(preset, 'Armed', False)):
					self._setPresetNativeRoute(preset)
				else:
					self._disablePresetIo(preset)
			self._setNativeGate(preset)
			# native content init runs the SAME PRESET_INIT.onActivate/onRelease
			# as engine, on arm/disarm transitions
			self.NativeActivationSync(preset)
			return False
		# leaving the native lifecycle for engine mode: clear the native-active
		# latch so a later return to native re-fires onActivate
		try:
			if bool(preset.fetch('preset_init_native_active', False)):
				preset.store('preset_init_native_active', False)
		except Exception:
			pass
		return self.RequestSlot(preset)

	def IsPresetActive(self, presetPath):
		return self._slotByOwner(presetPath) is not None

	def GetStatus(self, presetPath):
		slot = self._slotByOwner(presetPath)
		if slot is None:
			return {'state': 'idle', 'slot': '', 'ready': False}
		state = self._slotState(slot)
		return {'state': state, 'slot': slot.name, 'ready': self._slotReady(slot)}

	def WriteStatus(self):
		dat = self.ownerComp.op('slot_status')
		if dat is None:
			return
		dat.clear()
		dat.appendRow(['slot', 'run_id', 'owner', 'tox', 'state', 'ready'])
		for slot in self.Slots():
			state = self._slotState(slot)
			dat.appendRow([
				slot.name,
				self._slotFetch(slot, 'engine_run_id', ''),
				self._slotFetch(slot, 'engine_owner', ''),
				self._slotFetch(slot, 'engine_tox', ''),
				state,
				'1' if self._slotReady(slot) else '0',
			])
		self._announceAllSlotsReady()
		return
