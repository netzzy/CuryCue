META_CHANNELS = [
	'movie_start',
	'movie_length',
	'movie_sample_rate',
	'timeline_rate',
	'start_frame',
	'speed',
	'duration_frames',
	'end_frame',
]

INDEX_CHANNELS = [
	'movie_index',
	'elapsed_frames',
	'elapsed_seconds',
]


def _chan(chopOp, channel, default=None):
	try:
		if chopOp is None or chopOp.numChans < 1:
			return default
		value = chopOp[channel]
		if value is None:
			return default
		return float(value)
	except Exception:
		return default


def _par(comp, parName, default=None):
	if comp is None or len(comp.pars(parName)) == 0:
		return default
	try:
		return float(getattr(comp.par, parName).eval())
	except Exception:
		return default


def _positive(value, default=1.0):
	try:
		value = float(value)
	except Exception:
		value = default
	return max(0.001, value)


def _root(scriptOp):
	try:
		return scriptOp.parent()
	except Exception:
		return None


def _speed(root):
	speedOp = root.op('Speed') if root is not None else None
	speed = _chan(speedOp, 'Speed', None)
	if speed is None:
		speed = _par(root, 'Speed', 1.0)
	return _positive(speed, 1.0)


def _timelineRate(root):
	ctrl = root.op('AnimationTimeControl') if root is not None else None
	return max(1.0, float(_par(ctrl, 'Rate', 60.0) or 60.0))


def _startFrame(root):
	ctrl = root.op('AnimationTimeControl') if root is not None else None
	return float(_par(ctrl, 'Start', 1.0) or 1.0)


def _metaValues(root):
	# Read the delayed/null movieInfo CHOP, not raw movieInfo_, so the movie index
	# calculation does not directly depend on the moviefilein TOP in the same cook.
	info = root.op('movieInfo') if root is not None else None
	timelineRate = _timelineRate(root)
	movieStart = float(_chan(info, 'start', 0.0) or 0.0)
	movieLength = max(1.0, float(_chan(info, 'length', _chan(info, 'true_length', 1.0)) or 1.0))
	movieSampleRate = max(1.0, float(_chan(info, 'sample_rate', timelineRate) or timelineRate))
	speed = _speed(root)
	startFrame = _startFrame(root)
	durationFrames = max(1.0, float(round(((movieLength - 1.0) * timelineRate / movieSampleRate) / speed)))
	endFrame = startFrame + durationFrames
	return {
		'movie_start': movieStart,
		'movie_length': movieLength,
		'movie_sample_rate': movieSampleRate,
		'timeline_rate': timelineRate,
		'start_frame': startFrame,
		'speed': speed,
		'duration_frames': durationFrames,
		'end_frame': endFrame,
	}


def _metaChan(meta, name, default):
	return _chan(meta, name, default)


def _indexValues(root):
	meta = root.op('moviePlaybackMeta') if root is not None else None
	timeline = root.op('TIMELINE') if root is not None else None
	movieStart = _metaChan(meta, 'movie_start', 0.0)
	movieLength = max(1.0, _metaChan(meta, 'movie_length', 1.0))
	movieSampleRate = max(1.0, _metaChan(meta, 'movie_sample_rate', 60.0))
	timelineRate = max(1.0, _metaChan(meta, 'timeline_rate', 60.0))
	startFrame = _metaChan(meta, 'start_frame', 1.0)
	speed = _positive(_metaChan(meta, 'speed', 1.0), 1.0)
	timelineFrame = _chan(timeline, 'frame', startFrame)
	elapsedFrames = max(0.0, float(timelineFrame or startFrame) - startFrame)
	elapsedSeconds = elapsedFrames / timelineRate
	relativeIndex = elapsedSeconds * movieSampleRate * speed
	movieIndex = movieStart + (relativeIndex % movieLength)
	return {
		'movie_index': movieIndex,
		'elapsed_frames': elapsedFrames,
		'elapsed_seconds': elapsedSeconds,
	}


def _writeChannels(scriptOp, values, channelNames, rate):
	scriptOp.clear()
	scriptOp.numSamples = 1
	try:
		scriptOp.rate = max(1.0, float(rate))
	except Exception:
		pass
	for name in channelNames:
		chan = scriptOp.appendChan(name)
		chan[0] = float(values.get(name, 0.0) or 0.0)
	return


def onCook(scriptOp):
	root = _root(scriptOp)
	if scriptOp.name == 'moviePlaybackIndex':
		values = _indexValues(root)
		rate = _metaChan(root.op('moviePlaybackMeta') if root is not None else None, 'timeline_rate', 60.0)
		_writeChannels(scriptOp, values, INDEX_CHANNELS, rate)
		return
	values = _metaValues(root)
	_writeChannels(scriptOp, values, META_CHANNELS, values.get('timeline_rate', 60.0))
	return


def onPulse(par):
	return


def onSetupParameters(scriptOp):
	return


def onGetCookLevel(scriptOp):
	return CookLevel.ALWAYS
