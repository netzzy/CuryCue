"""
Header pop-up menu callbacks.

This menu intentionally exposes only the safe global store action. Legacy
auto-switch modes were disconnected in the live patch and are kept out of this
source mirror to avoid accidentally reviving them.
"""

ITEM_WRITE_SELECTED = 'Write Selected Fields to Cue'
MENU_ITEMS = [ITEM_WRITE_SELECTED]


def onSelect(info):
	return


def onRollover(info):
	return


def onOpen(info):
	menu = info['ownerComp']
	menu.par.Items = repr(MENU_ITEMS)
	menu.par.Highlighteditems = repr([ITEM_WRITE_SELECTED])
	menu.par.Dividersafteritems = repr([])
	menu.par.Checkeditems = repr({})
	menu.par.Disableditems = repr([])
	return


def onClose(info):
	return


def onMouseDown(info):
	return


def onMouseUp(info):
	return


def onClick(info):
	if info.get('item') == ITEM_WRITE_SELECTED or info.get('index') == 0:
		parent.curycueui.dock.Storeselected()
	return


def onLostFocus(info):
	return
