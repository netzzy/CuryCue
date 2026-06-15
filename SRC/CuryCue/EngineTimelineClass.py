TIMELINE_CHANNELS = [
	'frame',
	'seconds',
	'duration',
	'start',
	'end',
	'rate',
	'play',
	'speed',
	'loop',
	'seek_request',
	'seek_frame',
	'reset_request',
	'armed',
	'activefade',
]


class EngineTimelineClass:
	def __init__(self, ownerComp):
		self.ownerComp = ownerComp
		self._initCounters()
		return

	def _initCounters(self):
		for key, value in [
			('engine_timeline_seek_request', 0),
			('engine_timeline_seek_frame', 0),
			('engine_timeline_reset_request', 0),
			('engine_timeline_play_override', -1),
		]:
			try:
				if key not in self.ownerComp.storage:
					self.ownerComp.store(key, value)
			except Exception:
				pass
		return

	def _safePar(self, comp, parName, default=0):
		if comp is None or len(comp.pars(parName)) == 0:
			return default
		try:
			return getattr(comp.par, parName).eval()
		except Exception:
			return default

	def _chan(self, chopOp, channel, default=0):
		try:
			if chopOp is None or chopOp.numChans < 1:
				return default
			return float(chopOp[channel])
		except Exception:
			return default

	def _inner(self):
		return self.ownerComp.op(self.ownerComp.name)

	def _nativeStatusChop(self):
		inner = self._inner()
		if inner is None:
			return None
		status = inner.op('out_Status')
		if status is not None:
			return status
		status = inner.op('TIMELINE')
		if status is not None:
			return status
		timeline = inner.op('AnimationTimeControl/T/local/time')
		return timeline

	def _engineStatusChop(self):
		if self._safePar(self.ownerComp, 'Rendermode', 'native') != 'engine_room':
			return None
		slotName = str(self._safePar(self.ownerComp, 'Engineslot', '') or '').strip()
		if not slotName:
			return None
		room = self.ownerComp.parent().op('EngineRoom') if self.ownerComp.parent() is not None else None
		if room is None:
			return None
		return room.op(slotName + '_TIMELINE_STATUS')

	def StatusChop(self):
		engineStatus = self._engineStatusChop()
		if engineStatus is not None and engineStatus.numChans > 0:
			return engineStatus
		return self._nativeStatusChop()

	def StatusPath(self):
		status = self.StatusChop()
		try:
			return status.path if status is not None else ''
		except Exception:
			return ''

	def RequestSeek(self, frame):
		try:
			frame = max(0, int(float(frame)))
		except Exception:
			frame = 0
		current = int(self.ownerComp.fetch('engine_timeline_seek_request', 0))
		self.ownerComp.store('engine_timeline_seek_frame', frame)
		self.ownerComp.store('engine_timeline_seek_request', current + 1)
		return True

	def RequestReset(self):
		current = int(self.ownerComp.fetch('engine_timeline_reset_request', 0))
		self.ownerComp.store('engine_timeline_reset_request', current + 1)
		return True

	def RequestPlay(self, play):
		self.ownerComp.store('engine_timeline_play_override', 1 if bool(play) else 0)
		return True

	def TogglePlay(self):
		override = self.ownerComp.fetch('engine_timeline_play_override', -1)
		try:
			override = int(float(override))
		except Exception:
			override = -1
		current = override if override in [0, 1] else int(round(self._chan(self.StatusChop(), 'play', 0)))
		return self.RequestPlay(0 if current else 1)

	def TimelineValues(self):
		status = self.StatusChop()
		rate = self._chan(status, 'rate', 60)
		if rate <= 0:
			rate = 60
		start = self._chan(status, 'start', 1)
		end = self._chan(status, 'end', max(start, self._chan(status, 'duration', 0)))
		duration = self._chan(status, 'duration', max(0, end - start))
		frame = self._chan(status, 'frame', self.ownerComp.fetch('engine_timeline_seek_frame', start))
		seconds = self._chan(status, 'seconds', frame / rate if rate else 0)
		activefade = float(self._safePar(self.ownerComp, 'Activefade', 0) or 0)
		armed = 1 if bool(self._safePar(self.ownerComp, 'Armed', False)) else 0
		statusPlay = self._chan(status, 'play', 0)
		playOverride = self.ownerComp.fetch('engine_timeline_play_override', -1)
		try:
			playOverride = int(float(playOverride))
		except Exception:
			playOverride = -1
		# the manual play/pause override is session-scoped: it lasts only while
		# the preset is armed. Disarming clears it so the NEXT activation starts
		# from the armed default (play), instead of resuming the last pause.
		if not armed and playOverride != -1:
			self.ownerComp.store('engine_timeline_play_override', -1)
			playOverride = -1
		play = playOverride if playOverride in [0, 1] else (1 if armed or activefade > 0.001 else statusPlay)
		speed = float(self._safePar(self.ownerComp, 'Speed', self._chan(status, 'speed', 1)) or 0)
		if speed <= 0:
			speed = 1
		return {
			'frame': frame,
			'seconds': seconds,
			'duration': duration,
			'start': start,
			'end': end,
			'rate': rate,
			'play': play,
			'speed': speed,
			'loop': self._chan(status, 'loop', 1),
			'seek_request': int(self.ownerComp.fetch('engine_timeline_seek_request', 0)),
			'seek_frame': int(self.ownerComp.fetch('engine_timeline_seek_frame', frame)),
			'reset_request': int(self.ownerComp.fetch('engine_timeline_reset_request', 0)),
			'armed': armed,
			'activefade': activefade,
		}


def _timelineExt(ownerComp):
	try:
		if hasattr(ownerComp.ext, 'EngineTimelineClass'):
			return ownerComp.ext.EngineTimelineClass
	except Exception:
		pass
	return EngineTimelineClass(ownerComp)


def onCook(scriptOp):
	scriptOp.clear()
	ownerComp = scriptOp.parent()
	ext = _timelineExt(ownerComp)
	values = ext.TimelineValues()
	scriptOp.numSamples = 1
	try:
		rate = float(values.get('rate', 60))
		scriptOp.rate = rate if rate > 0 else 60
	except Exception:
		pass
	for name in TIMELINE_CHANNELS:
		chan = scriptOp.appendChan(name)
		chan[0] = float(values.get(name, 0) or 0)
	return


def onPulse(par):
	return


def onSetupParameters(scriptOp):
	return


def onGetCookLevel(scriptOp):
	return CookLevel.WHEN_USED
