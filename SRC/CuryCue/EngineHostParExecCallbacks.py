def _host():
	return parent().ext.EngineHostClass


def _changed(par, prev):
	try:
		return par.eval() != prev
	except Exception:
		return True


def onPulse(par):
	host = _host()
	if par.name == 'Loadpreset':
		host.LoadPreset()
	elif par.name == 'Clearpreset':
		host.ClearPreset()
	elif par.name == 'Resetpreset':
		host.ResetLoadedPreset()
	return


def onValueChange(par, prev):
	if not _changed(par, prev):
		return
	host = _host()
	if par.name == 'Loadrequest' and host.ConsumeCommand('Loadrequest', allowEqual=True):
		host.LoadPreset()
	elif par.name == 'Clearrequest' and host.ConsumeCommand('Clearrequest'):
		host.ClearPreset()
	elif par.name == 'Resetrequest' and host.ConsumeCommand('Resetrequest'):
		host.ResetLoadedPreset()
	elif par.name == 'Openwindowrequest' and host.ConsumeCommand('Openwindowrequest'):
		host.OpenPresetWindow()
	return
