STATUS_CHANNELS = [
	'ready',
	'frame',
	'seconds',
	'duration',
	'start',
	'end',
	'rate',
	'play',
	'speed',
	'loop',
	'error',
]


def _root():
	return parent()


def _chan(chopOp, channel, default=0):
	try:
		if chopOp is None or chopOp.numChans < 1:
			return default
		return float(chopOp[channel])
	except Exception:
		return default


def _par(comp, parName, default=0):
	if comp is None or len(comp.pars(parName)) == 0:
		return default
	try:
		return getattr(comp.par, parName).eval()
	except Exception:
		return default


def _setConstant(par, value):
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
	return


def _timeOp(root):
	ctrl = root.op('AnimationTimeControl') if root is not None else None
	return ctrl.op('T/local/time') if ctrl is not None else None


def _timelineOp(root):
	return root.op('TIMELINE') if root is not None else None


def _rx(root):
	return root.op('rx_timeline') if root is not None else None


def _control(root):
	return root.op('rx_control') if root is not None else None


def _controlSpeed(root, default=None):
	control = _control(root)
	speed = _chan(control, 'PlayerSpeed', None)
	if speed is None:
		return default
	try:
		speed = float(speed)
	except Exception:
		return default
	return max(0.001, speed)


def _nativeOuterPreset(root):
	try:
		outer = root.parent()
	except Exception:
		return False
	if outer is None or len(outer.pars('Rendermode')) == 0:
		return False
	try:
		return outer.par.Rendermode.eval() == 'native'
	except Exception:
		return False


def _holdFrame(root, default):
	try:
		return int(root.fetch('engine_timeline_hold_frame', default))
	except Exception:
		return default


def _storeHoldFrame(root, frame):
	try:
		root.store('engine_timeline_hold_frame', int(frame))
	except Exception:
		pass


def _pinLocalTimeFrame(root, timeOp, play):
	# Isolated engine tox has no global project timeline, so a STOPPED local
	# time (AnimationTimeControl/T/local/time) derives its frame from the ATC
	# chain -> self-reference -> cook dependency loop. A RUNNING time COMP is
	# already an independent source (advances from its own clock), so leave it
	# alone. The frame in rx_timeline is the engine's OWN status echoed back by
	# the room, not an external command, so we never follow it here (that would
	# chase the echo and freeze playback); explicit host commands arrive as
	# seek_request / reset_request and are handled in applyTimeline.
	#   - playing -> leave alone (source, no loop, self-advances)
	#   - stopped -> pin a held constant frame, which breaks the cycle
	# Generic; never inspects what the preset renders.
	if timeOp is None or len(timeOp.pars('frame')) == 0:
		return
	if play:
		return
	startFrame = int(float(_par(root.op('AnimationTimeControl'), 'Start', 1) or 1))
	frame = _holdFrame(root, startFrame)
	_storeHoldFrame(root, frame)
	try:
		if int(getattr(timeOp, 'frame', frame)) != frame:
			timeOp.frame = frame
	except Exception:
		try:
			timeOp.frame = frame
		except Exception:
			pass
	return


def applyTimeline(root=None):
	root = root or _root()
	nativeOuter = _nativeOuterPreset(root)
	rx = _rx(root)
	timeOp = _timeOp(root)
	if rx is None or timeOp is None:
		return False

	play = _chan(rx, 'play', None)
	if not nativeOuter and play is not None and len(timeOp.pars('play')) > 0:
		_setConstant(timeOp.par.play, bool(play))

	# in native mode the global project timeline is the frame authority; only
	# pin the isolated-tox local time when running under the engine
	if not nativeOuter:
		playing = bool(play) if play is not None else bool(_par(timeOp, 'play', False))
		_pinLocalTimeFrame(root, timeOp, playing)

	speed = _controlSpeed(root, _chan(rx, 'speed', None))
	if speed is not None and len(root.pars('Speed')) > 0 and root.par.Speed.mode != ParMode.EXPRESSION:
		_setConstant(root.par.Speed, max(0.001, float(speed)))

	resetRequest = int(_chan(rx, 'reset_request', 0))
	seenReset = int(root.fetch('engine_timeline_seen_reset_request', resetRequest))
	if resetRequest != seenReset and resetRequest > 0:
		startFrame = int(float(_par(root.op('AnimationTimeControl'), 'Start', 1) or 1))
		try:
			timeOp.frame = startFrame
		except Exception:
			pass
	root.store('engine_timeline_seen_reset_request', resetRequest)

	seekRequest = int(_chan(rx, 'seek_request', 0))
	seenSeek = int(root.fetch('engine_timeline_seen_seek_request', seekRequest))
	if seekRequest != seenSeek and seekRequest > 0:
		seekFrame = int(_chan(rx, 'seek_frame', 0))
		try:
			timeOp.frame = max(0, seekFrame)
		except Exception:
			pass
	root.store('engine_timeline_seen_seek_request', seekRequest)
	return True


def _statusValues(root):
	applyTimeline(root)
	timeline = _timelineOp(root)
	ctrl = root.op('AnimationTimeControl') if root is not None else None
	timeOp = _timeOp(root)
	rate = float(_par(ctrl, 'Rate', 60) or 60)
	if rate <= 0:
		rate = 60
	start = float(_par(ctrl, 'Start', 1) or 1)
	end = float(_par(ctrl, 'End', start) or start)
	frame = _chan(timeline, 'frame', getattr(timeOp, 'frame', start) if timeOp is not None else start)
	seconds = _chan(timeline, 'second', frame / rate if rate else 0)
	play = 1 if bool(_par(timeOp, 'play', _chan(timeline, 'isPlaying', 0))) else 0
	speed = float(_controlSpeed(root, _par(root, 'Speed', 1)) or 1)
	return {
		'ready': 1,
		'frame': frame,
		'seconds': seconds,
		'duration': max(0, end - start),
		'start': start,
		'end': end,
		'rate': rate,
		'play': play,
		'speed': speed,
		'loop': 1,
		'error': 0,
	}


def onCook(scriptOp):
	scriptOp.clear()
	root = scriptOp.parent()
	values = _statusValues(root)
	scriptOp.numSamples = 1
	try:
		scriptOp.rate = max(1, float(values.get('rate', 60)))
	except Exception:
		pass
	for name in STATUS_CHANNELS:
		chan = scriptOp.appendChan(name)
		chan[0] = float(values.get(name, 0) or 0)
	return


def onValueChange(channel, sampleIndex, val, prev):
	applyTimeline(_root())
	return


def onOffToOn(channel, sampleIndex, val, prev):
	applyTimeline(_root())
	return


def whileOn(channel, sampleIndex, val, prev):
	return


def onOnToOff(channel, sampleIndex, val, prev):
	applyTimeline(_root())
	return


def whileOff(channel, sampleIndex, val, prev):
	return


def onPulse(par):
	return


def onSetupParameters(scriptOp):
	return


def onGetCookLevel(scriptOp):
	return CookLevel.WHEN_USED
