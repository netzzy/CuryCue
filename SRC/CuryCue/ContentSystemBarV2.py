import re
import time


TIMELINE_TRAY_DEFAULT_ORDER = [
	'base1',
	'EngineBadge',
	'EngineWindowIndicator',
	'len',
	'frame1',
	'frame',
	'isPlay',
	'ActiveFade',
]


class ContentSystemBarClone:
	def __init__(self, ownerComp):
		self.ownerComp = ownerComp
		self._cachedModulePath = ''
		self._cachedModuleOp = None
		self._cachedContentOp = None
		self._cachedPanelOp = None
		return

	def _panelOpFromModule(self, moduleOp):
		if moduleOp is None:
			return None
		panelOp = moduleOp.op('PRESET_UI')
		try:
			if panelOp is not None and panelOp.isPanel:
				return panelOp
		except Exception:
			pass
		return moduleOp.op(moduleOp.name)

	def _refreshCache(self):
		modulePath = str(self.ownerComp.par.Contentmodule.eval()) if hasattr(self.ownerComp.par, 'Contentmodule') else ''
		if modulePath != self._cachedModulePath:
			self._cachedModulePath = modulePath
			self._cachedModuleOp = op(modulePath) if modulePath else None
			self._cachedContentOp = None
			self._cachedPanelOp = None
			if self._cachedModuleOp is not None:
				self._cachedContentOp = self._cachedModuleOp.op(self._cachedModuleOp.name)
				self._cachedPanelOp = self._panelOpFromModule(self._cachedModuleOp)

	def GetModuleOp(self, frame=None):
		self._refreshCache()
		return self._cachedModuleOp

	def GetContentOp(self, frame=None):
		self._refreshCache()
		return self._cachedContentOp

	def GetContentPanelPath(self, frame=None):
		self._refreshCache()
		return self._cachedPanelOp.path if self._cachedPanelOp is not None else ''

	def GetTimelinePath(self, frame=None):
		contentOp = self.GetContentOp(frame)
		if contentOp is None:
			return None
		moduleOp = self.GetModuleOp(frame)
		try:
			if moduleOp is not None and hasattr(moduleOp.ext, 'EngineTimelineClass'):
				status = moduleOp.ext.EngineTimelineClass.StatusChop()
				if status is not None:
					return status
		except Exception:
			pass
		return contentOp.op('AnimationTimeControl/T/local/time')

	def GetTimelineCurrentFrame(self, frame=None):
		timelineOp = self.GetTimelinePath(frame)
		try:
			if timelineOp is not None and str(timelineOp.family) == 'CHOP':
				return timelineOp
		except Exception:
			pass
		if timelineOp is not None and timelineOp.op('clock') is not None:
			return timelineOp.op('clock')
		return ''

	def SetAnimationCursor(self):
		timelineOp = self.GetTimelinePath(1)
		cursor = self.ownerComp.op('TimelineHeader/CursorToSet')
		if timelineOp is not None and cursor is not None and cursor.numChans > 0:
			frameToSet = cursor[0]
			moduleOp = self.GetModuleOp(1)
			try:
				if moduleOp is not None and hasattr(moduleOp.ext, 'EngineTimelineClass'):
					moduleOp.ext.EngineTimelineClass.RequestSeek(frameToSet)
					return
			except Exception:
				pass
			timelineOp.frame = int(frameToSet)


class ContentSystemBar:
	def __init__(self, ownerComp):
		self.ownerComp = ownerComp
		self.activeModulesFromContentSystem = ''
		self.pendingModulesFromContentSystem = ''
		self.updateScheduled = False
		self.lastUpdateMs = 0
		self.lastVisibleCount = 0
		self.lastOverflowCount = 0
		self._ensureServiceControls()
		return

	def Pushactive(self, myactivemods):
		newValue = ' '.join([x for x in re.split(r'\s+', str(myactivemods).strip()) if x])
		if newValue != self.pendingModulesFromContentSystem:
			self.pendingModulesFromContentSystem = newValue
			self._writePending()
			self.ScheduleUpdate()

	def ScheduleUpdate(self):
		if self.updateScheduled:
			return
		self.updateScheduled = True
		run("op('{}').Update()".format(self.ownerComp.path), delayFrames=1)

	def Update(self):
		start = time.perf_counter()
		self.updateScheduled = False
		self.activeModulesFromContentSystem = self.pendingModulesFromContentSystem
		modules = self._resolveModules(self.activeModulesFromContentSystem)
		self._writeModel(modules)
		self._bindRows(modules)
		self._prepareFallbackPanels()
		self.lastUpdateMs = (time.perf_counter() - start) * 1000.0
		self._writeMetrics(len(modules))

	def ForceRefresh(self):
		self.pendingModulesFromContentSystem = self.activeModulesFromContentSystem
		self.Update()

	def SetMode(self, mode):
		# Mode gate owned by the bar itself: the content master only decides
		# WHICH mode is active; how pooled rows are shown, hidden and cleaned
		# up lives here, next to the row pool. The actual transition is
		# deferred one frame (same coalescing pattern as ScheduleUpdate) so
		# row force-cooks never run inside the content master's own cook.
		# NOTE: the bar container itself is never cook-gated — its own
		# service parexec lives inside and gating the host creates cook
		# dependency loops; "off" hides and gates the pooled rows instead.
		mode = str(mode).strip().lower()
		if not self.ownerComp.allowCooking:
			self.ownerComp.allowCooking = True
		if mode == 'off':
			run("op('{}').ApplyOffMode()".format(self.ownerComp.path), delayFrames=1)
			return
		self.ScheduleUpdate()

	def ApplyOffMode(self):
		# deferred half of SetMode('off'); ignore stale calls if the mode
		# flipped back to v2 within the same frame
		try:
			sideUI = self.ownerComp.parent()
			if str(sideUI.par.Contentbarmode.eval()).strip().lower() != 'off':
				return
		except Exception:
			pass
		self.updateScheduled = False
		self._writeModel([])
		self._bindRows([])
		self._prepareFallbackPanels()
		self._writeMetrics(0)

	def SyncRowPoolFrom01(self):
		template = self.ownerComp.op('ContentModuleStatusbarPool01')
		if template is None:
			return 'ContentSystemBarV2 row-pool sync failed: Pool01 is missing'
		templateHeader = template.op('TimelineHeader')
		if templateHeader is not None:
			self._storeTimelineTrayOrderFrom(templateHeader)
			templateHeader.tags.add('forceCook')
			templateHeader.store('contentbar_forcecook_timeline_key', '')
		created = 1
		for index in range(2, 25):
			name = 'ContentModuleStatusbarPool{:02d}'.format(index)
			oldRow = self.ownerComp.op(name)
			if oldRow is not None:
				oldRow.destroy()
			newRow = self.ownerComp.copy(template, name=name)
			newRow.nodeX = template.nodeX
			newRow.nodeY = template.nodeY - (index - 1) * 160
			header = newRow.op('TimelineHeader')
			if header is not None:
				header.tags.add('forceCook')
				header.store('contentbar_forcecook_timeline_key', '')
			created += 1
		self.Update()
		return 'ContentSystemBarV2 row pool synced from Pool01: {} rows'.format(created)

	def _ensureServiceControls(self):
		page = self._customPage('Settings')
		if page is not None and not hasattr(self.ownerComp.par, 'Syncrowpoolfrom01'):
			page.appendPulse('Syncrowpoolfrom01', label='Sync Row Pool From 01', replace=True)
		pex = self.ownerComp.op('ContentSystemBarV2ServiceExec')
		if pex is None:
			pex = self.ownerComp.create(parameterexecuteDAT, 'ContentSystemBarV2ServiceExec')
		pex.nodeX = -500
		pex.nodeY = 320
		pex.viewer = True
		pex.par.op = '..'
		pex.par.pars = 'Update Syncrowpoolfrom01'
		pex.par.valuechange = False
		pex.par.valueschanged = False
		pex.par.onpulse = True
		pex.par.custom = True
		pex.par.builtin = False
		pex.text = """def onPulse(par):
\tbar = me.parent()
\tif par.name == 'Update':
\t\tbar.ext.ContentSystemBar.Update()
\t\tui.status = 'ContentSystemBarV2 updated'
\t\treturn
\tif par.name == 'Syncrowpoolfrom01':
\t\tui.status = bar.ext.ContentSystemBar.SyncRowPoolFrom01()
\t\treturn
"""

	def _customPage(self, name):
		for page in self.ownerComp.customPages:
			if page.name == name:
				return page
		return self.ownerComp.appendCustomPage(name)

	def _contentRoot(self):
		try:
			return op(self.ownerComp.par.Contentsystempath.eval())
		except Exception:
			return None

	def _fallbackModule(self):
		contentRoot = self._contentRoot()
		if contentRoot is None:
			return None
		return contentRoot.op('presetTemplate')

	def _modulePathFromRow(self, rowOrPath):
		if rowOrPath is None:
			return ''
		if isinstance(rowOrPath, str):
			return rowOrPath
		if hasattr(rowOrPath, 'pars') and len(rowOrPath.pars('Contentmodule')) > 0:
			try:
				value = rowOrPath.par.Contentmodule.eval()
				return value.path if hasattr(value, 'path') else str(value)
			except Exception:
				return ''
		if hasattr(rowOrPath, 'path'):
			return rowOrPath.path
		return str(rowOrPath)

	def _moduleOpFor(self, rowOrPath):
		modulePath = self._modulePathFromRow(rowOrPath)
		moduleOp = op(modulePath) if modulePath else None
		return moduleOp if moduleOp is not None else self._fallbackModule()

	def _contentOpFor(self, rowOrPath):
		moduleOp = self._moduleOpFor(rowOrPath)
		if moduleOp is None:
			return None
		contentOp = moduleOp.op(moduleOp.name)
		return contentOp if contentOp is not None else None

	def _panelOpFor(self, rowOrPath):
		moduleOp = self._moduleOpFor(rowOrPath)
		if moduleOp is None:
			return None
		panelOp = moduleOp.op('PRESET_UI')
		try:
			if panelOp is not None and panelOp.isPanel:
				return panelOp
		except Exception:
			pass
		return moduleOp.op(moduleOp.name)

	def _fallbackContentOp(self):
		moduleOp = self._fallbackModule()
		if moduleOp is None:
			return None
		return moduleOp.op(moduleOp.name)

	def GetModuleOpFor(self, rowOrPath, frame=None):
		return self._moduleOpFor(rowOrPath)

	def GetContentPanelPathFor(self, rowOrPath, frame=None):
		panelOp = self._panelOpFor(rowOrPath)
		if panelOp is not None:
			return panelOp.path
		fallback = self.ownerComp.op('EmptyContentPanel')
		return fallback.path if fallback is not None else ''

	def _realTimelinePathFor(self, rowOrPath):
		moduleOp = self._moduleOpFor(rowOrPath)
		try:
			if moduleOp is not None and hasattr(moduleOp.ext, 'EngineTimelineClass'):
				status = moduleOp.ext.EngineTimelineClass.StatusChop()
				if status is not None:
					return status
		except Exception:
			pass
		contentOp = self._contentOpFor(rowOrPath)
		return contentOp.op('AnimationTimeControl/T/local/time') if contentOp is not None else None

	def GetTimelinePathFor(self, rowOrPath, frame=None):
		timelineOp = self._realTimelinePathFor(rowOrPath)
		if timelineOp is not None:
			return timelineOp
		fallbackContentOp = self._fallbackContentOp()
		return fallbackContentOp.op('AnimationTimeControl/T/local/time') if fallbackContentOp is not None else None

	def GetTimelineCurrentFrameFor(self, rowOrPath, frame=None):
		timelineOp = self.GetTimelinePathFor(rowOrPath, frame)
		try:
			if timelineOp is not None and str(timelineOp.family) == 'CHOP':
				return timelineOp
		except Exception:
			pass
		clockOp = timelineOp.op('clock') if timelineOp is not None else None
		return clockOp if clockOp is not None else ''

	def GetAudioWaveformPathFor(self, rowOrPath, frame=None):
		contentOp = self._contentOpFor(rowOrPath)
		waveformOp = contentOp.op('AUDIO_WAVEFORM') if contentOp is not None else None
		if waveformOp is not None:
			return waveformOp.path
		fallback = self.ownerComp.op('EmptyWaveform')
		return fallback.path if fallback is not None else ''

	def GetRowHeightFor(self, rowOrPath, frame=None):
		panelOp = self._panelOpFor(rowOrPath)
		if panelOp is not None and hasattr(panelOp.par, 'h'):
			try:
				return panelOp.par.h.eval() + 55
			except Exception:
				pass
		return 355

	def GetRowAlignOrderFor(self, rowOrPath, frame=None):
		panelOp = self._panelOpFor(rowOrPath)
		if panelOp is not None and hasattr(panelOp.par, 'alignorder'):
			try:
				return panelOp.par.alignorder.eval()
			except Exception:
				pass
		return 0

	def _chopValue(self, chopOp, channel, default=0):
		try:
			if chopOp is None or chopOp.numChans < 1 or chopOp.numSamples < 1:
				return default
			return float(chopOp[channel])
		except Exception:
			return default

	def _timelineParValue(self, rowOrPath, parName, default=0):
		timelineOp = self.GetTimelinePathFor(rowOrPath, 1)
		try:
			if timelineOp is not None and str(timelineOp.family) == 'CHOP':
				return self._chopValue(timelineOp, parName.lower(), default)
		except Exception:
			pass
		if timelineOp is None or not hasattr(timelineOp.par, parName):
			return default
		try:
			return timelineOp.par[parName].eval()
		except Exception:
			return default

	def GetTimelineTextFor(self, rowOrPath, label, frame=None):
		rate = int(self._timelineParValue(rowOrPath, 'rate', 60) or 60)
		if rate <= 0:
			rate = 60
		if label == 'frame':
			timelineOp = self.GetTimelinePathFor(rowOrPath, frame)
			try:
				if timelineOp is not None and str(timelineOp.family) == 'CHOP':
					value = self._chopValue(timelineOp, 'frame', 0)
				else:
					value = getattr(timelineOp, 'frame', 0) if timelineOp is not None else 0
			except Exception:
				value = 0
			prefix = '$T'
		else:
			value = self._timelineParValue(rowOrPath, 'end', 0)
			prefix = 'len'
		minutes, seconds = divmod(int(value) // rate, 60)
		return '{}\n{:02d}:{:02d}'.format(prefix, minutes, seconds)

	def GetTimelineActiveFor(self, rowOrPath, frame=None):
		row = rowOrPath if hasattr(rowOrPath, 'op') else None
		activeOp = row.op('TimelineHeader/TIMELINE_ACTIVE') if row is not None else None
		return self._chopValue(activeOp, 'r', 0)

	def GetEngineBadgeTextFor(self, rowOrPath, frame=None):
		moduleOp = self._moduleOpFor(rowOrPath)
		if moduleOp is None:
			return ''
		if not self._moduleUsesEngineRoom(moduleOp):
			return ''
		try:
			slot = str(moduleOp.par.Engineslot.eval()).strip() if len(moduleOp.pars('Engineslot')) > 0 else ''
		except Exception:
			slot = ''
		if not slot:
			return 'TEG\n?'
		digits = ''.join([c for c in slot if c.isdigit()])
		try:
			slotLabel = str(int(digits)) if digits else slot
		except Exception:
			slotLabel = digits if digits else slot
		return 'TEG\n{}'.format(slotLabel)

	def GetEngineBadgeModeFor(self, rowOrPath, frame=None):
		moduleOp = self._moduleOpFor(rowOrPath)
		if moduleOp is None:
			return 0
		return 1 if self._moduleUsesEngineRoom(moduleOp) else 0

	def _moduleUsesEngineRoom(self, moduleOp):
		if moduleOp is None:
			return False
		try:
			if len(moduleOp.pars('Enginecapable')) > 0 and not bool(moduleOp.par.Enginecapable.eval()):
				return False
		except Exception:
			return False
		try:
			return len(moduleOp.pars('Rendermode')) > 0 and moduleOp.par.Rendermode.eval() == 'engine_room'
		except Exception:
			return False

	def GetEngineWindowAvailableFor(self, rowOrPath, frame=None):
		moduleOp = self._moduleOpFor(rowOrPath)
		if moduleOp is None or len(moduleOp.pars('Hasenginewindow')) == 0:
			return False
		try:
			return bool(moduleOp.par.Hasenginewindow.eval())
		except Exception:
			return False

	def OpenEngineWindowFor(self, rowOrPath):
		moduleOp = self._moduleOpFor(rowOrPath)
		if moduleOp is None:
			return False
		if not self.GetEngineWindowAvailableFor(rowOrPath):
			return False
		room = op('/project1/Content/EngineRoom')
		if room is None or not hasattr(room.ext, 'EngineRoomClass'):
			ui.status = 'Engine window skipped: EngineRoom is missing'
			return False
		ok = room.ext.EngineRoomClass.OpenPresetWindow(moduleOp.path)
		ui.status = 'Engine window {}'.format('requested' if ok else 'not available')
		return ok

	def GetTimelineRolloverFor(self, rowOrPath, frame=None):
		row = rowOrPath if hasattr(rowOrPath, 'op') else None
		rolloverOp = row.op('TimelineHeader/rollover') if row is not None else None
		return self._chopValue(rolloverOp, 0, 0)

	def SetAnimationCursorFor(self, rowOrPath):
		timelineOp = self.GetTimelinePathFor(rowOrPath, 1)
		row = rowOrPath if hasattr(rowOrPath, 'op') else None
		cursor = row.op('TimelineHeader/CursorToSet') if row is not None else None
		if timelineOp is not None and cursor is not None and cursor.numChans > 0:
			frameToSet = cursor[0]
			moduleOp = self._moduleOpFor(rowOrPath)
			try:
				if moduleOp is not None and hasattr(moduleOp.ext, 'EngineTimelineClass'):
					moduleOp.ext.EngineTimelineClass.RequestSeek(frameToSet)
					return
			except Exception:
				pass
			timelineOp.frame = int(frameToSet)

	def _animationTimeControlFor(self, moduleOp):
		if moduleOp is None:
			return None
		contentOp = moduleOp.op(moduleOp.name)
		return contentOp.op('AnimationTimeControl') if contentOp is not None else None

	def _isEngineTimelineMode(self, moduleOp):
		if moduleOp is None:
			return False
		try:
			return (
				len(moduleOp.pars('Rendermode')) > 0
				and moduleOp.par.Rendermode.eval() == 'engine_room'
				and hasattr(moduleOp.ext, 'EngineTimelineClass')
			)
		except Exception:
			return False

	def PlayOrStopFor(self, rowOrPath):
		moduleOp = self._moduleOpFor(rowOrPath)
		if self._isEngineTimelineMode(moduleOp):
			return moduleOp.ext.EngineTimelineClass.TogglePlay()
		timeComp = self._animationTimeControlFor(moduleOp)
		if timeComp is None:
			return False
		timeComp.PlayOrStop()
		return True

	def RewindFor(self, rowOrPath):
		moduleOp = self._moduleOpFor(rowOrPath)
		if self._isEngineTimelineMode(moduleOp):
			return moduleOp.ext.EngineTimelineClass.RequestReset()
		timeComp = self._animationTimeControlFor(moduleOp)
		if timeComp is None:
			return False
		timeComp.Rewind()
		return True

	def NudgeTimelineFor(self, rowOrPath, delta):
		try:
			delta = int(float(delta))
		except Exception:
			return False
		if delta == 0:
			return False
		moduleOp = self._moduleOpFor(rowOrPath)
		if self._isEngineTimelineMode(moduleOp):
			timelineOp = self.GetTimelinePathFor(rowOrPath, 1)
			frame = self._chopValue(timelineOp, 'frame', 0)
			return moduleOp.ext.EngineTimelineClass.RequestSeek(frame + delta)
		timeComp = self._animationTimeControlFor(moduleOp)
		if timeComp is None:
			return False
		frame = timeComp.GetCurrentFrame()
		if frame < 0:
			return False
		timeComp.SetTimeFrame(frame + delta)
		return True

	def ReleasePresetFor(self, rowOrPath):
		modulePath = self._modulePathFromRow(rowOrPath)
		moduleOp = op(modulePath) if modulePath else None
		if moduleOp is None:
			ui.status = "Release skipped: content row is not bound"
			return False
		curycue = getattr(op, 'curycue', None)
		if curycue is None or not hasattr(curycue, 'ReleaseContentPreset'):
			ui.status = "Release skipped: CuryCue release API is missing"
			return False
		return curycue.ReleaseContentPreset(moduleOp.path)

	def _resolveModules(self, moduleString):
		contentRoot = op(self.ownerComp.par.Contentsystempath.eval())
		modules = []
		if contentRoot is None:
			return modules
		seen = set()
		for moduleName in [x for x in re.split(r'\s+', str(moduleString).strip()) if x]:
			if moduleName in seen:
				continue
			moduleOp = contentRoot.op(moduleName)
			if moduleOp is None:
				continue
			seen.add(moduleName)
			modules.append((moduleName, moduleOp))
		return modules

	def _moduleInfo(self, moduleName, moduleOp, visible):
		contentOp = moduleOp.op(moduleOp.name) if moduleOp is not None else None
		timelineOp = self._realTimelinePathFor(moduleOp.path if moduleOp is not None else '')
		waveformPath = self.GetAudioWaveformPathFor(moduleOp.path if moduleOp is not None else '')
		panelPath = self.GetContentPanelPathFor(moduleOp.path if moduleOp is not None else '')
		armed = '1' if (hasattr(moduleOp.par, 'Armed') and bool(moduleOp.par.Armed.eval())) else '0'
		active = ('%g' % float(moduleOp.par.Active.eval())) if hasattr(moduleOp.par, 'Active') else ''
		activefade = ('%g' % float(moduleOp.par.Activefade.eval())) if hasattr(moduleOp.par, 'Activefade') else ''
		return [moduleName, moduleOp.path if moduleOp is not None else '', moduleOp.name if moduleOp is not None else moduleName, armed, active, activefade, '1', '1' if timelineOp is not None else '0', timelineOp.path if timelineOp is not None else '', panelPath, waveformPath, '1' if visible else '0']

	def _writePending(self):
		dat = self.ownerComp.op('ContentUIModel_pending')
		if dat is not None:
			dat.clear()
			dat.appendRow(['pending_modules'])
			dat.appendRow([self.pendingModulesFromContentSystem])

	def _writeModel(self, modules):
		dat = self.ownerComp.op('ContentUIModel')
		if dat is None:
			return
		dat.clear()
		dat.appendRow(['name', 'path', 'display_name', 'armed', 'active', 'activefade', 'has_output', 'timeline_available', 'timeline_path', 'panel_path', 'waveform_path', 'visible'])
		rows = self.Rows
		for i, (moduleName, moduleOp) in enumerate(modules):
			dat.appendRow(self._moduleInfo(moduleName, moduleOp, i < len(rows)))

	def _setConstant(self, par, value):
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
			try:
				par = value
			except Exception:
				pass

	def _setExpression(self, par, expr):
		if par is None:
			return
		try:
			par.expr = expr
			par.mode = ParMode.EXPRESSION
		except Exception:
			pass

	def _safePar(self, ownerOp, parName, default=0):
		if ownerOp is None or not hasattr(ownerOp.par, parName):
			return default
		try:
			return ownerOp.par[parName].eval()
		except Exception:
			return default

	def _contentHeight(self, contentOp):
		try:
			return max(0, int(contentOp.par.h.eval())) if contentOp is not None and hasattr(contentOp.par, 'h') else 0
		except Exception:
			return 0

	def _timelineInfo(self, moduleOp):
		contentOp = moduleOp.op(moduleOp.name) if moduleOp is not None else None
		timelineOp = self._realTimelinePathFor(moduleOp.path if moduleOp is not None else '')
		try:
			clockOp = timelineOp if timelineOp is not None and str(timelineOp.family) == 'CHOP' else timelineOp.op('clock')
		except Exception:
			clockOp = None
		waveformOp = contentOp.op('AUDIO_WAVEFORM') if contentOp is not None else None
		return contentOp, timelineOp, clockOp, waveformOp

	def _bindTimelineHeader(self, row, moduleOp, timelineOp, clockOp, waveformOp, active):
		header = row.op('TimelineHeader')
		if header is None:
			return
		self._ensureEngineBadge(header)
		self._ensureEngineWindowIndicator(header)
		self._ensureEngineWindowClick(header)
		hasTimeline = active and timelineOp is not None
		showHeader = active
		self._setConstant(header.par.display, showHeader)
		self._setConstant(header.par.enable, showHeader)
		if hasattr(header.par, 'w'):
			self._setExpression(header.par.w, 'parent().par.w')
		self._setConstant(header.par.h, 50 if showHeader else 0)
		header.allowCooking = showHeader
		if hasattr(header.par, 'alignallow'):
			self._setConstant(header.par.alignallow, 'allow' if showHeader else 'ignore')
		bindings = [
			('switch1', 'index', 0 if timelineOp is not None else 1),
			('myModulePars', 'ops', moduleOp.path if moduleOp is not None else ''),
			('getTimelineData', 'ops', timelineOp.path if timelineOp is not None else ''),
			('getCurFrame', 'chops', clockOp.path if clockOp is not None else ''),
			('select4', 'top', self._waveformPath(waveformOp)),
		]
		for childName, parName, value in bindings:
			child = header.op(childName)
			if child is not None and hasattr(child.par, parName):
				self._setConstant(child.par[parName], value)
		getCurFrame = header.op('getCurFrame')
		if getCurFrame is not None:
			if hasattr(getCurFrame.par, 'channames'):
				self._setConstant(getCurFrame.par.channames, 'frame end rate play seconds duration start speed loop error')
			if hasattr(getCurFrame.par, 'renameto'):
				self._setConstant(getCurFrame.par.renameto, '')
		self._patchTimelineTextExpressions(header, hasTimeline)
		showEngineBadge = self._patchEngineBadge(header, active)
		showEngineWindow = self._patchEngineWindowIndicator(header, active)
		self._applyTimelineTrayOrder(header, {
			'EngineBadge': showEngineBadge,
			'EngineWindowIndicator': showEngineWindow,
		})
		self._setTimelineCursorVisible(header, hasTimeline)
		self._forceCookTaggedTimelineOpsOnce(header, timelineOp, hasTimeline)

	def _ensureEngineWindowIndicator(self, header):
		oldButton = header.op('EngineWindowButton')
		if oldButton is not None:
			try:
				oldButton.destroy()
			except Exception:
				pass
		indicator = header.op('EngineWindowIndicator')
		if indicator is None:
			source = header.op('ActiveFade')
			if source is None:
				return None
			try:
				indicator = header.copy(source, name='EngineWindowIndicator')
			except Exception:
				return None
			indicator.nodeX = source.nodeX
			indicator.nodeY = source.nodeY - 240
		return indicator

	def _ensureEngineWindowClick(self, header):
		execDat = header.op('onEngineWindowLclick')
		if execDat is None:
			try:
				execDat = header.create(panelexecuteDAT, 'onEngineWindowLclick')
			except Exception:
				return None
		execDat.nodeX = -200
		execDat.nodeY = 0
		self._setExpression(execDat.par.fromop, 'parent()')
		self._setExpression(execDat.par.panels, 'parent()')
		if hasattr(execDat.par, 'panelvalue'):
			self._setConstant(execDat.par.panelvalue, 'select')
		if hasattr(execDat.par, 'offtoon'):
			self._setConstant(execDat.par.offtoon, True)
		if hasattr(execDat.par, 'whileon'):
			self._setConstant(execDat.par.whileon, False)
		if hasattr(execDat.par, 'ontooff'):
			self._setConstant(execDat.par.ontooff, False)
		if hasattr(execDat.par, 'valuechange'):
			self._setConstant(execDat.par.valuechange, False)
		execDat.text = """def onOffToOn(panelValue):
\theader = parent()
\trow = header.parent()
\tbar = row.parent().ext.ContentSystemBar
\tbar.OpenEngineWindowFor(row)
\treturn
"""
		return execDat

	def _ensureEngineBadge(self, header):
		badge = header.op('EngineBadge')
		if badge is None:
			source = header.op('ActiveFade')
			if source is None:
				return None
			try:
				badge = header.copy(source, name='EngineBadge')
			except Exception:
				return None
			badge.nodeX = source.nodeX
			badge.nodeY = source.nodeY - 120
		base = header.op('base1')
		if base is not None:
			if hasattr(base.par, 'resolutionw'):
				self._setExpression(base.par.resolutionw, 'parent().par.w')
			if hasattr(base.par, 'resolutionh'):
				self._setConstant(base.par.resolutionh, 30)
		comp = header.op('comp2')
		if comp is not None:
			for parName, value in {
				'justifyh': 'right',
				'tstepx': -1.18,
			}.items():
				if hasattr(comp.par, parName):
					self._setConstant(comp.par[parName], value)
		return badge

	def _timelineTrayInputOwnerName(self, header, inputOp):
		if header is None or inputOp is None:
			return ''
		try:
			if inputOp.parent() == header:
				return inputOp.name
			parentOp = inputOp.parent()
			if parentOp is not None and parentOp.parent() == header:
				return parentOp.name
		except Exception:
			return ''
		return ''

	def _timelineTrayOrderFrom(self, header):
		comp = header.op('comp2') if header is not None else None
		if comp is None:
			return []
		order = []
		try:
			for inputOp in comp.inputs:
				name = self._timelineTrayInputOwnerName(header, inputOp)
				if name and name not in order:
					order.append(name)
		except Exception:
			return []
		return order

	def _normalizeTimelineTrayOrder(self, order):
		result = []
		for name in order:
			if name and name not in result:
				result.append(name)
		for name in TIMELINE_TRAY_DEFAULT_ORDER:
			if name in result:
				continue
			defaultIndex = TIMELINE_TRAY_DEFAULT_ORDER.index(name)
			insertAt = len(result)
			for laterName in TIMELINE_TRAY_DEFAULT_ORDER[defaultIndex + 1:]:
				if laterName in result:
					insertAt = result.index(laterName)
					break
			result.insert(insertAt, name)
		return result

	def _storeTimelineTrayOrderFrom(self, header):
		order = self._normalizeTimelineTrayOrder(self._timelineTrayOrderFrom(header))
		if order:
			self.ownerComp.store('contentbar_timeline_tray_order', order)
		return order

	def _timelineTrayOrderFor(self, header):
		try:
			stored = self.ownerComp.fetch('contentbar_timeline_tray_order', None)
			if isinstance(stored, (list, tuple)) and stored:
				return self._normalizeTimelineTrayOrder(list(stored))
		except Exception:
			pass
		templateHeader = self.ownerComp.op('ContentModuleStatusbarPool01/TimelineHeader')
		if templateHeader is not None:
			order = self._timelineTrayOrderFrom(templateHeader)
			if order:
				return self._normalizeTimelineTrayOrder(order)
		order = self._timelineTrayOrderFrom(header)
		return self._normalizeTimelineTrayOrder(order if order else list(TIMELINE_TRAY_DEFAULT_ORDER))

	def _timelineTraySourceConnector(self, header, childName):
		child = header.op(childName) if header is not None else None
		if child is None or len(child.outputConnectors) < 1:
			return None
		return child.outputConnectors[0]

	def _applyTimelineTrayOrder(self, header, optionalVisible=None):
		comp = header.op('comp2') if header is not None else None
		if comp is None:
			return
		optionalVisible = optionalVisible or {}
		fullOrder = self._timelineTrayOrderFor(header)
		visibleOrder = [name for name in fullOrder if optionalVisible.get(name, True)]
		for index, childName in enumerate(visibleOrder):
			if len(comp.inputConnectors) <= index:
				continue
			connector = self._timelineTraySourceConnector(header, childName)
			if connector is None:
				continue
			try:
				inputOp = comp.inputs[index] if len(comp.inputs) > index else None
				connected = self._timelineTrayInputOwnerName(header, inputOp) == childName
			except Exception:
				connected = False
			if connected:
				continue
			try:
				comp.inputConnectors[index].disconnect()
			except Exception:
				pass
			try:
				comp.inputConnectors[index].connect(connector)
			except Exception:
				pass
		ownedNames = set(fullOrder + list(TIMELINE_TRAY_DEFAULT_ORDER))
		for index in range(len(visibleOrder), len(comp.inputConnectors)):
			try:
				inputOp = comp.inputs[index] if len(comp.inputs) > index else None
				ownerName = self._timelineTrayInputOwnerName(header, inputOp)
			except Exception:
				ownerName = ''
			if ownerName not in ownedNames:
				continue
			try:
				comp.inputConnectors[index].disconnect()
			except Exception:
				pass
		return

	def _setTrayIconCooking(self, icon, enabled):
		if icon is None:
			return
		try:
			icon.allowCooking = True
			icon.cook(force=True, recurse=True)
		except Exception:
			pass
		try:
			icon.allowCooking = bool(enabled)
		except Exception:
			pass

	def _patchEngineBadge(self, header, active):
		badge = self._ensureEngineBadge(header)
		if badge is None:
			return False
		moduleOp = self._moduleOpFor(header.parent())
		showBadge = active and self._moduleUsesEngineRoom(moduleOp)
		if hasattr(badge.par, 'Text'):
			if showBadge:
				self._setExpression(badge.par.Text, "op('{}').ext.ContentSystemBar.GetEngineBadgeTextFor(parent(2), absTime.frame)".format(self.ownerComp.path))
			else:
				self._setConstant(badge.par.Text, '')
		if hasattr(badge.par, 'Mode'):
			if showBadge:
				self._setExpression(badge.par.Mode, "op('{}').ext.ContentSystemBar.GetEngineBadgeModeFor(parent(2), absTime.frame)".format(self.ownerComp.path))
			else:
				self._setConstant(badge.par.Mode, 0)
		colorValues = {
			'Or': 0.18,
			'Og': 0.18,
			'Ob': 0.18,
			'Er': 0.0,
			'Eg': 0.85,
			'Eb': 1.0,
		}
		for parName, value in colorValues.items():
			if hasattr(badge.par, parName):
				self._setConstant(badge.par[parName], value)
		indicator = badge.op('indicator') if hasattr(badge, 'op') else None
		if indicator is not None and hasattr(indicator.par, 'text'):
			self._setExpression(indicator.par.text, "parent().par.Text.eval() + ('' if absTime.frame >= 0 else '')")
		self._setTrayIconCooking(badge, showBadge)
		return showBadge

	def _patchEngineWindowIndicator(self, header, active):
		indicator = self._ensureEngineWindowIndicator(header)
		if indicator is None:
			return False
		showIndicator = active and self.GetEngineWindowAvailableFor(header.parent())
		if showIndicator:
			availableExpr = "op('{}').ext.ContentSystemBar.GetEngineWindowAvailableFor(parent(2), absTime.frame)".format(self.ownerComp.path)
			if hasattr(indicator.par, 'Text'):
				self._setConstant(indicator.par.Text, 'WIN')
			if hasattr(indicator.par, 'Mode'):
				self._setExpression(indicator.par.Mode, "1 if {} else 0".format(availableExpr))
		else:
			if hasattr(indicator.par, 'Text'):
				self._setConstant(indicator.par.Text, '')
			if hasattr(indicator.par, 'Mode'):
				self._setConstant(indicator.par.Mode, 0)
		self._setTrayIconCooking(indicator, showIndicator)
		return showIndicator

	def _patchTimelineTextExpressions(self, header, hasTimeline):
		timelineControls = ['frame', 'frame1', 'len', 'isPlay']
		if not hasTimeline:
			for childName in timelineControls:
				child = header.op(childName)
				if child is not None:
					if hasattr(child.par, 'Mode'):
						self._setConstant(child.par.Mode, 0)
					if hasattr(child.par, 'Text'):
						self._setConstant(child.par.Text, '')
					indicator = child.op('indicator') if hasattr(child, 'op') else None
					if indicator is not None and hasattr(indicator.par, 'text'):
						self._setExpression(indicator.par.text, "parent().par.Text.eval() + ('' if absTime.frame >= 0 else '')")
			return
		textExpressions = {
			'frame': '"$F\\n"+str(int(op("timelineData")["frame"])) if op("timelineData").numChans > 0 and op("timelineData")["frame"] is not None else "$F\\n0"',
			'frame1': "'$T\\n" + "'+'{:02d}:{:02d}'.format(*divmod(int(op(\"timelineData\")[\"frame\"])//max(1,int(op(\"timelineData\")[\"rate\"] or 1)), 60)) if op(\"timelineData\").numChans > 0 and op(\"timelineData\")[\"frame\"] is not None and op(\"timelineData\")[\"rate\"] is not None else '$T\\n00:00'",
			'len': "'len\\n" + "'+'{:02d}:{:02d}'.format(*divmod(int(op(\"timelineData\")[\"end\"])//max(1,int(op(\"timelineData\")[\"rate\"] or 1)), 60)) if op(\"timelineData\").numChans > 0 and op(\"timelineData\")[\"end\"] is not None and op(\"timelineData\")[\"rate\"] is not None else 'len\\n00:00'",
			'isPlay': "('PLAY\\nING' if bool(op(\"timelineData\")[\"play\"]) else 'stand\\nby') if op(\"timelineData\").numChans > 0 else ''",
		}
		modeExpressions = {
			'frame': "'1' if op(\"timelineData\").numChans > 0 else '0'",
			'frame1': "'1' if op(\"timelineData\").numChans > 0 else '0'",
			'len': "'1' if op(\"timelineData\").numChans > 0 else '0'",
			'isPlay': "(1 if op(\"timelineData\")[\"frame\"] == 1 else 3) if op(\"timelineData\").numChans > 0 and op(\"timelineData\")[\"play\"] == 0 else (2 if op(\"timelineData\").numChans > 0 else 0)",
		}
		for childName, expr in textExpressions.items():
			child = header.op(childName)
			if child is not None and hasattr(child.par, 'Text'):
				self._setExpression(child.par.Text, expr)
			if child is not None and hasattr(child.par, 'Mode') and childName in modeExpressions:
				self._setExpression(child.par.Mode, modeExpressions[childName])
			indicator = child.op('indicator') if child is not None and hasattr(child, 'op') else None
			if indicator is not None and hasattr(indicator.par, 'text'):
				self._setExpression(indicator.par.text, "parent().par.Text.eval() + ('' if absTime.frame >= 0 else '')")

	def _setTimelineCursorVisible(self, header, hasTimeline):
		cursor = header.op('timeline_cursor')
		if cursor is None:
			return
		if hasattr(cursor.par, 'fillalpha'):
			self._setConstant(cursor.par.fillalpha, 0.548 if hasTimeline else 0)
		if hasattr(cursor.par, 'borderalpha'):
			self._setConstant(cursor.par.borderalpha, 1 if hasTimeline else 0)

	def _forceCookTaggedTimelineOpsOnce(self, header, timelineOp, hasTimeline):
		storeKey = 'contentbar_forcecook_timeline_key'
		if not hasTimeline or timelineOp is None:
			if header.fetch(storeKey, ''):
				header.store(storeKey, '')
			return
		try:
			targets = []
			if 'forceCook' in header.tags:
				targets.append(header)
			for target in header.findChildren(tags=['forceCook']):
				if target not in targets:
					targets.append(target)
		except Exception:
			targets = []
		if not targets:
			return
		targetPaths = [target.path for target in targets]
		key = '{}|{}'.format(timelineOp.path, '|'.join(targetPaths))
		if header.fetch(storeKey, '') == key:
			return
		header.store(storeKey, key)
		for target in targets:
			try:
				target.cook(force=True, recurse=True)
			except Exception:
				pass

	def _waveformPath(self, waveformOp):
		if waveformOp is not None:
			return waveformOp.path
		fallback = self.ownerComp.op('EmptyWaveform')
		return fallback.path if fallback is not None else ''

	def _bindPresetPanel(self, row, contentOp, contentHeight, active):
		panel = row.op('GetPresetPanel')
		if panel is None:
			return
		showPanel = active and contentOp is not None and contentHeight > 0
		self._setConstant(panel.par.display, showPanel)
		self._setConstant(panel.par.enable, showPanel)
		self._setConstant(panel.par.h, contentHeight if showPanel else 0)
		panel.allowCooking = showPanel
		self._setConstant(panel.par.y, 50)
		if hasattr(panel.par, 'alignallow'):
			self._setConstant(panel.par.alignallow, 'allow' if showPanel else 'ignore')
		if hasattr(panel.par, 'borderaalpha') and not showPanel:
			self._setConstant(panel.par.borderaalpha, 0)
		if hasattr(panel.par, 'selectpanel'):
			self._setConstant(panel.par.selectpanel, contentOp.path if showPanel else '')

	def _prepareFallbackPanels(self):
		fallbackPanel = self.ownerComp.op('EmptyContentPanel')
		if fallbackPanel is not None:
			self._setConstant(fallbackPanel.par.display, False)
			self._setConstant(fallbackPanel.par.enable, False)
			self._setConstant(fallbackPanel.par.h, 0)
			if hasattr(fallbackPanel.par, 'alignallow'):
				self._setConstant(fallbackPanel.par.alignallow, 'ignore')
			if hasattr(fallbackPanel.par, 'borderaalpha'):
				self._setConstant(fallbackPanel.par.borderaalpha, 0)
			fallbackPanel.allowCooking = False

	def _rowNeedsHiddenCook(self, row):
		try:
			if bool(row.par.display.eval()):
				return True
		except Exception:
			pass
		try:
			if int(row.par.h.eval()) > 0:
				return True
		except Exception:
			pass
		try:
			if row.par.bottomborder.eval() != 'off' and float(row.par.borderaalpha.eval()) > 0:
				return True
		except Exception:
			pass
		return False

	def _cookHiddenRowOnce(self, row, shouldCook):
		if not shouldCook:
			row.allowCooking = False
			return
		row.allowCooking = True
		childStates = []
		for child in row.children:
			try:
				childStates.append((child, child.allowCooking))
				child.allowCooking = True
			except Exception:
				pass
		try:
			row.cook(force=True, recurse=True)
		except Exception:
			pass
		for child, previousState in childStates:
			try:
				child.allowCooking = previousState
			except Exception:
				pass
		row.allowCooking = False

	def _bindRows(self, modules):
		rows = self.Rows
		fallback = ''
		fallbackModule = self._fallbackModule()
		if fallbackModule is not None:
			fallback = fallbackModule.path
		totalHeight = 0
		for i, row in enumerate(rows):
			if i < len(modules):
				moduleName, moduleOp = modules[i]
				contentOp, timelineOp, clockOp, waveformOp = self._timelineInfo(moduleOp)
				panelOp = self._panelOpFor(moduleOp.path)
				contentHeight = self._contentHeight(panelOp)
				totalHeight += 55 + contentHeight
				self._setConstant(row.par.Contentmodule, moduleOp.path)
				self._setConstant(row.par.display, True)
				self._setConstant(row.par.enable, True)
				self._setConstant(row.par.h, 55 + contentHeight)
				self._setConstant(row.par.alignorder, self._safePar(panelOp, 'alignorder', 0))
				if hasattr(row.par, 'alignallow'):
					self._setConstant(row.par.alignallow, 'allow')
				if hasattr(row.par, 'crop'):
					self._setConstant(row.par.crop, 'on')
				if hasattr(row.par, 'borderaalpha'):
					self._setConstant(row.par.borderaalpha, 0.921)
				if hasattr(row.par, 'bottomborder'):
					self._setConstant(row.par.bottomborder, 'bordera')
				row.allowCooking = True
				self._bindTimelineHeader(row, moduleOp, timelineOp, clockOp, waveformOp, True)
				self._bindPresetPanel(row, panelOp, contentHeight, True)
			else:
				needsHiddenCook = self._rowNeedsHiddenCook(row)
				self._setConstant(row.par.display, False)
				self._setConstant(row.par.enable, False)
				self._setConstant(row.par.h, 0)
				if hasattr(row.par, 'alignallow'):
					self._setConstant(row.par.alignallow, 'ignore')
				if hasattr(row.par, 'crop'):
					self._setConstant(row.par.crop, 'on')
				if hasattr(row.par, 'borderaalpha'):
					self._setConstant(row.par.borderaalpha, 0)
				if hasattr(row.par, 'bottomborder'):
					self._setConstant(row.par.bottomborder, 'off')
				if fallback:
					self._setConstant(row.par.Contentmodule, fallback)
				self._bindTimelineHeader(row, fallbackModule, None, None, None, False)
				self._bindPresetPanel(row, None, 0, False)
				self._cookHiddenRowOnce(row, needsHiddenCook)
		self._setConstant(self.ownerComp.par.phscrollbar, 'off')
		try:
			self._setConstant(self.ownerComp.par.pvscrollbar, 'on' if totalHeight > self.ownerComp.par.h.eval() else 'off')
		except Exception:
			self._setConstant(self.ownerComp.par.pvscrollbar, 'off')
		self.lastVisibleCount = min(len(modules), len(rows))
		self.lastOverflowCount = max(0, len(modules) - len(rows))

	def _writeMetrics(self, activeCount):
		dat = self.ownerComp.op('metrics')
		if dat is None:
			return
		dat.clear()
		dat.appendRow(['metric', 'value'])
		dat.appendRow(['mode', 'v2'])
		dat.appendRow(['active_count', activeCount])
		dat.appendRow(['visible_count', self.lastVisibleCount])
		dat.appendRow(['overflow_count', self.lastOverflowCount])
		dat.appendRow(['last_update_ms', '{:.4f}'.format(self.lastUpdateMs)])
		dat.appendRow(['row_pool_count', len(self.Rows)])
		dat.appendRow(['operator_create_on_update', 0])
		dat.appendRow(['operator_destroy_on_update', 0])

	def GetModuleById(self, myid):
		rows = self.Rows
		idx = int(myid)
		if idx < 0 or idx >= len(rows):
			return ''
		moduleOp = op(rows[idx].par.Contentmodule.eval())
		return moduleOp.path if moduleOp is not None else ''

	@property
	def Contentsystempath(self):
		return self.ownerComp.par.Contentsystempath

	@property
	def ActiveModules(self):
		return self.ownerComp.op('activeModules')

	@property
	def Rows(self):
		return sorted([c for c in self.ownerComp.children if c.name.startswith('ContentModuleStatusbarPool')], key=lambda o: o.name)
