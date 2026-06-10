
_CUE_LABEL_BG_COLORS = {
	'red': (0.28, 0.07, 0.06, 1),
	'amber': (0.28, 0.18, 0.05, 1),
	'green': (0.07, 0.22, 0.10, 1),
	'blue': (0.06, 0.13, 0.28, 1),
	'violet': (0.20, 0.09, 0.28, 1),
}
_CUE_LABEL_COLOR_LAYER = 35

def onInitRow(info):
	row = info.get('row', 0)
	if row <= 0:
		return
	ownerComp = info.get('ownerComp')
	listerExt = getattr(ownerComp.ext, 'ListerExt', None) if ownerComp is not None else None
	if listerExt is None or row >= len(listerExt.Data):
		return
	rowData = listerExt.Data[row]
	color = str(rowData.get('label_color', '')).strip().lower()
	bgColor = _CUE_LABEL_BG_COLORS.get(color)
	if bgColor is None:
		for col in range(listerExt.nCols):
			listerExt.RemoveOverlay(row, col, _CUE_LABEL_COLOR_LAYER)
		return
	listerExt.SetRangeOverlay(row, 0, 1, listerExt.nCols, list(bgColor) + [_CUE_LABEL_COLOR_LAYER])

def onSelectRow(info):
#	print(info)
	me.parent.curycueui.SetSelectedCue(info['row'])
	pass

def onEditEnd(info):
    me.parent.curycueui.dock.Callback_cue_list_mode_list("edit", info)
    
#def onClick(info):

#	me.parent.curycueui.SetSelectedCue(info['row'])

def onClickRight(info):
	parent.curycueui.CueListItemRightClicked=info['row']
	parent.curycueui.UpdateCueLabelColorMenu(info['row'])
	me.parent(2).op('popMenu').Open(callback=onMenuChoice)
	
def onMenuChoice(info):
# 	debug(info)

	me.parent.curycueui.CuesMenuSelector(info)

