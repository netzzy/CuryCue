DEFAULT_CHANNEL_NAMESPACE = 'EngineIo'


class EngineIoClass:
	def __init__(self, ownerComp):
		self.ownerComp = ownerComp
		return

	def _dat(self):
		return self.ownerComp.op('ENGINE_IO')

	def _headers(self):
		dat = self._dat()
		if dat is None or dat.numRows == 0:
			return []
		return [dat[0, col].val.strip() for col in range(dat.numCols)]

	def Rows(self):
		dat = self._dat()
		headers = self._headers()
		rows = []
		if dat is None or not headers:
			return rows
		for rowIndex in range(1, dat.numRows):
			item = {}
			for col, key in enumerate(headers):
				item[key] = dat[rowIndex, col].val.strip() if col < dat.numCols else ''
			if item.get('name', ''):
				rows.append(item)
		return rows

	def _inputRows(self):
		return [row for row in self.Rows() if row.get('dir', '').lower() == 'in']

	def _namespace(self):
		namespace = ''
		try:
			room = self.ownerComp.parent().op('EngineRoom')
			if room is not None and len(room.pars('Engineionamespace')):
				namespace = room.par.Engineionamespace.eval()
		except Exception:
			namespace = ''
		namespace = str(namespace).strip()
		return namespace if namespace else DEFAULT_CHANNEL_NAMESPACE

	def NativePrefix(self):
		return self.ownerComp.fetch('engine_io_native_prefix', self._nativeBasePrefix())

	def _nativeBasePrefix(self):
		return '{}.{}.native'.format(self._namespace(), self.ownerComp.name)

	def EnginePrefix(self, slotName, runId):
		return '{}.{}.{}'.format(self._namespace(), slotName, runId)

	def CurrentPrefix(self):
		return self.ownerComp.fetch('engine_io_prefix', self.NativePrefix())

	def ChannelName(self, row, prefix=None):
		prefix = prefix or self.CurrentPrefix()
		return '{}.{}'.format(prefix, row.get('name', ''))

	def _nextSerial(self, key):
		storageKey = 'engine_io_{}_serial'.format(key)
		try:
			serial = int(self.ownerComp.fetch(storageKey, 0)) + 1
		except Exception:
			serial = 1
		self.ownerComp.store(storageKey, serial)
		return serial

	def _releaseName(self, row):
		return '{}.__release__.{}.{}.{}'.format(
			self._namespace(),
			self.ownerComp.name,
			row.get('name', 'stream'),
			self._nextSerial('release'),
		)

	def _recoverNativePrefix(self):
		prefix = '{}.recover_{:04d}'.format(self._nativeBasePrefix(), self._nextSerial('native_recover'))
		self.ownerComp.store('engine_io_native_prefix', prefix)
		return prefix

	def _errors(self, opObj):
		if opObj is None:
			return ''
		try:
			return str(opObj.errors())
		except Exception:
			return ''

	def _hasSharedMemNameConflict(self, opObj):
		return 'Shared Memory Info with given name already exists' in self._errors(opObj)

	def _setActive(self, opObj, active):
		if opObj is None or len(opObj.pars('active')) == 0:
			return
		try:
			opObj.par.active = active
		except Exception:
			return
		try:
			opObj.cook(force=True)
		except Exception:
			pass
		return

	def _setRawChannelName(self, opObj, kind, channelName):
		if opObj is None:
			return False
		kind = kind.lower()
		try:
			if kind == 'top' and len(opObj.pars('sendername')):
				opObj.par.sendername = channelName
				if len(opObj.pars('usespoutactivesender')):
					opObj.par.usespoutactivesender = False
				return True
			if kind == 'chop' and len(opObj.pars('name')):
				if len(opObj.pars('memtype')):
					opObj.par.memtype = 'local'
				opObj.par.name = channelName
				return True
		except Exception:
			return False
		return False

	def _releasePairName(self, tx, rx, row):
		kind = row.get('kind', '').lower()
		releaseName = self._releaseName(row)
		self._setActive(tx, False)
		self._setActive(rx, False)
		self._setRawChannelName(tx, kind, releaseName)
		self._setRawChannelName(rx, kind, releaseName)
		try:
			if tx is not None:
				tx.cook(force=True)
		except Exception:
			pass
		try:
			if rx is not None:
				rx.cook(force=True)
		except Exception:
			pass
		return

	def _sameFamily(self, opObj, kind):
		if opObj is None:
			return False
		expected = {'top': 'TOP', 'chop': 'CHOP', 'dat': 'DAT'}.get(str(kind).lower(), '')
		try:
			return str(opObj.family) == expected
		except Exception:
			return False

	def _source(self, row):
		name = row.get('source_op', '')
		return self.ownerComp.op(name) if name else None

	def _tx(self, row):
		return self.ownerComp.op('tx_{}'.format(row.get('name', '')))

	def _hasInput(self, opObj):
		try:
			return opObj is not None and len(opObj.inputs) > 0 and opObj.inputs[0] is not None
		except Exception:
			return False

	def _inner(self):
		return self.ownerComp.op(self.ownerComp.name)

	def _receiverParent(self):
		return self._inner()

	def _createTx(self, row):
		name = 'tx_{}'.format(row.get('name', ''))
		kind = row.get('kind', '').lower()
		tx = self.ownerComp.op(name)
		created = False
		if tx is None:
			if kind == 'top':
				tx = self.ownerComp.create(syphonspoutoutTOP, name)
			elif kind == 'chop':
				tx = self.ownerComp.create(sharedmemoutCHOP, name)
			else:
				return None
			created = True
			txLayout = {
				'control': (-675, 825),
				'timeline': (-650, -50),
			}
			tx.nodeX, tx.nodeY = txLayout.get(
				row.get('name', ''),
				(-250, 700 - 140 * len([c for c in self.ownerComp.children if c.name.startswith('tx_')]))
			)
			tx.viewer = True
		if created:
			source = self._source(row)
			if source is not None and self._sameFamily(source, row.get('kind', '')):
				self._connect(source, tx)
		return tx

	def _createRx(self, row):
		parentOp = self._receiverParent()
		if parentOp is None:
			return None
		name = row.get('local_op', '')
		kind = row.get('kind', '').lower()
		rx = parentOp.op(name) if name else None
		if rx is None:
			if kind == 'top':
				rx = parentOp.create(syphonspoutinTOP, name)
				if len(rx.pars('usespoutactivesender')):
					rx.par.usespoutactivesender = False
			elif kind == 'chop':
				rx = parentOp.create(sharedmeminCHOP, name)
			else:
				return None
			rx.nodeX = -900
			rx.nodeY = 650 - 140 * len([c for c in parentOp.children if c.name.startswith('rx_')])
			rx.viewer = True
		return rx

	def _connect(self, src, dst):
		if src is None or dst is None or len(dst.inputConnectors) < 1 or len(src.outputConnectors) < 1:
			return False
		try:
			if len(dst.inputs) and dst.inputs[0] == src:
				return True
		except Exception:
			pass
		try:
			dst.inputConnectors[0].disconnect()
		except Exception:
			pass
		try:
			dst.inputConnectors[0].connect(src.outputConnectors[0])
			return True
		except Exception:
			return False

	def _setChannel(self, opObj, kind, channelName):
		if opObj is None:
			return False
		kind = kind.lower()
		try:
			if kind == 'top':
				if len(opObj.pars('sendername')):
					if len(opObj.pars('active')):
						opObj.par.active = False
						try:
							opObj.cook(force=True)
						except Exception:
							pass
					opObj.par.sendername = channelName
					if len(opObj.pars('active')):
						opObj.par.active = True
					if len(opObj.pars('usespoutactivesender')):
						opObj.par.usespoutactivesender = False
					return True
			elif kind == 'chop':
				if len(opObj.pars('name')):
					if len(opObj.pars('active')):
						opObj.par.active = False
						try:
							opObj.cook(force=True)
						except Exception:
							pass
					if len(opObj.pars('memtype')):
						opObj.par.memtype = 'local'
					opObj.par.name = channelName
					if len(opObj.pars('active')):
						opObj.par.active = True
						try:
							opObj.cook(force=True)
						except Exception:
							pass
					return True
		except Exception:
			return False
		return False

	def _setChannelPair(self, tx, rx, row, channelName):
		kind = row.get('kind', '').lower()
		if kind != 'chop':
			ok = self._setChannel(tx, kind, channelName)
			ok = self._setChannel(rx, kind, channelName) and ok
			return ok, False

		if tx is None or rx is None:
			return False, False

		self._releasePairName(tx, rx, row)
		self._setRawChannelName(rx, kind, channelName)
		self._setRawChannelName(tx, kind, channelName)
		self._setActive(tx, True)
		self._setActive(rx, True)
		conflict = self._hasSharedMemNameConflict(tx) or self._hasSharedMemNameConflict(rx)
		return not conflict, conflict

	def EnsureOps(self):
		ok = True
		for row in self._inputRows():
			tx = self._createTx(row)
			rx = self._createRx(row)
			if tx is None or rx is None:
				ok = False
				continue
			if not self._hasInput(tx):
				ok = False
				continue
			try:
				if not self._sameFamily(tx.inputs[0], row.get('kind', '')):
					ok = False
			except Exception:
				ok = False
		return ok

	def _setRoute(self, prefix):
		self.ownerComp.store('engine_io_prefix', prefix)
		ok = self.EnsureOps()
		conflict = False
		for row in self._inputRows():
			channelName = self.ChannelName(row, prefix)
			tx = self.ownerComp.op('tx_{}'.format(row.get('name', '')))
			rxParent = self._receiverParent()
			rx = rxParent.op(row.get('local_op', '')) if rxParent is not None else None
			rowOk, rowConflict = self._setChannelPair(tx, rx, row, channelName)
			ok = rowOk and ok
			conflict = rowConflict or conflict
		return ok, conflict

	def SetRoute(self, prefix, allowNativeRecovery=False):
		ok, conflict = self._setRoute(prefix)
		if ok:
			return True
		if allowNativeRecovery and conflict:
			return self._setRoute(self._recoverNativePrefix())[0]
		return False

	def SetNativeRoute(self):
		return self.SetRoute(self.NativePrefix(), allowNativeRecovery=True)

	def SetEngineRoute(self, slotName, runId):
		return self.SetRoute(self.EnginePrefix(slotName, runId))

	def DisableTransmitters(self):
		for row in self._inputRows():
			tx = self.ownerComp.op('tx_{}'.format(row.get('name', '')))
			if tx is not None and len(tx.pars('active')):
				try:
					tx.par.active = False
				except Exception:
					pass
		return
