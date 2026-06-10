import os
import re
isDebugVerbose=False
from UtilsClass import IOP
from SceneObjectBase import *

class ContentMasterBase (SceneToggleObject, IOP):
	def __init__(self, ownerComp):
		self.ownerComp=ownerComp
		self.I = IOP(self)
		self.ActiveList=list()
#		BaseClassesLocation.SceneToggleObject.__init__(self)

		
		for myPreset in self.ownerComp.findChildren(tags=['ContentPreset']):
			myPreset.par.reinitextensions.pulse()
		self.SelectDevice()
		self.PrepareAllPresets(True)
		self.PresetsRoutingTable = self.ownerComp.op("PresetsRoutingTable").rows()[1:]


		return
	def Reinit (self):
		self.ownerComp.par.reinitextensions.pulse()

	def Customoperation(self):
		# for myPreset in self.ownerComp.findChildren(tags=['ContentPreset']):
		# 	print ("Processing {}".format(myPreset.path))
		# 	myPreset.copy(op(self.ownerComp.op("LocalPresetClass")))
		for myPreset in self.ownerComp.findChildren(tags=['ContentPreset']):
			myContent=myPreset.CheckContentComp()
			print ("Processing {}".format(myContent))
			if myContent.op("LocalPresetClass") is None:
				# myContent.copy(op(self.ownerComp.op("LocalPresetClass")))
				#myContent.par.extension1.val='op("./LocalPresetClass").module.LocalPresetClass(me)'
				#myContent.par.promoteextension1=True
				#myContent.op("LocalPresetClass").destroy()
				myContent.copy(op(self.ownerComp.op("LocalPresetClass")))
		pass
		

	def PrepareAllPresets(self, cookstate):
		i=0
		for myPreset in self.ownerComp.findChildren(tags=['ContentPreset']):
			myPreset.allowCooking=cookstate
			#myPreset.GarbadgeCollect()
			#myPreset.Copycustomparup()
			
		
			
	def GetActivePresetOutputs(self):

		
		haveOutput={}
		for row in self.ownerComp.op("PresetsRoutingTable").rows()[1:]:
			sourceNode=str(row[0])
			dstComp=str(row[1])
			parToConnect=str(row[2])
			nodesToConnect=[]
			haveouts=False
			for item in self.ActiveList:
				if self.ownerComp.op(item).op(sourceNode) is not None:
					nodesToConnect.append(self.ownerComp.op(item).op(sourceNode).path)
					if item not in haveOutput.keys():
						haveOutput[item]=[]
					haveOutput[item].append(True)


			dstOp=self.ownerComp.op(dstComp)
			if dstOp is not None and hasattr(dstOp, "par"):
				if hasattr(dstOp.par, parToConnect):
					dstPar=getattr(dstOp.par, parToConnect)
					newVal=" ".join(nodesToConnect)
					# write-on-change guard: only write when the value really
					# differs or the par left constant mode (assigning .val in
					# TD restores constant mode), so the routing still always
					# converges but the same string is not rewritten per frame
					if dstPar.mode != ParMode.CONSTANT or dstPar.val != newVal:
						dstPar.val=newVal

		haveOutputs=" ".join(haveOutput.keys())
		self.PushActiveToContentBar(haveOutputs)
		return

	def PushActiveToContentBar(self, haveOutputs):
		parentCuryCue=self.ownerComp.par.Parentcurycue
		curyCueOp=op(parentCuryCue)
		if curyCueOp is None:
			return
		sideUIBarOp=curyCueOp.par.Sideui
		sideUI=op(sideUIBarOp)
		if sideUI is None:
			return
		mode=self.ResolveContentBarMode(sideUI)
		self.EnsureContentBarMode(sideUI, mode)
		if mode=='off':
			return
		contentBarComp=sideUI.op('ContentSystemBarV2')
		self.PushActiveToContentBarComp(contentBarComp, haveOutputs)

	def ResolveContentBarMode(self, sideUI=None, mode=None):
		if mode is None:
			mode='v2'
			if sideUI is not None and hasattr(sideUI.par, 'Contentbarmode'):
				mode=sideUI.par.Contentbarmode.eval()
		mode=str(mode).strip().lower()
		if mode=='off':
			return 'off'
		return 'v2'

	def PushActiveToContentBarComp(self, contentBarComp, haveOutputs):
		if contentBarComp is None:
			return
		if hasattr(contentBarComp, 'Pushactive'):
			contentBarComp.Pushactive(haveOutputs)
			return
		if hasattr(contentBarComp, 'ext') and hasattr(contentBarComp.ext, 'ContentSystemBar'):
			contentBarExt=contentBarComp.ext.ContentSystemBar
			if hasattr(contentBarExt, 'Pushactive'):
				contentBarExt.Pushactive(haveOutputs)

	def EnsureContentBarMode(self, sideUI, mode):
		mode=self.ResolveContentBarMode(sideUI, mode)
		appliedMode=None
		try:
			appliedMode=sideUI.fetch('ContentBarAppliedMode', None)
		except Exception:
			pass
		if appliedMode == mode:
			return
		self.ApplyContentBarMode(sideUI, mode)
		try:
			sideUI.store('ContentBarAppliedMode', mode)
		except Exception:
			pass

	def ApplyContentBarMode(self, sideUI, mode=None):
		if sideUI is None:
			return
		mode=self.ResolveContentBarMode(sideUI, mode)
		if mode=='v2' and hasattr(sideUI.par, 'Contentbarmode'):
			try:
				if str(sideUI.par.Contentbarmode.eval()).strip().lower() not in ('v2', 'off'):
					sideUI.par.Contentbarmode='v2'
			except Exception:
				pass
		legacyBar=sideUI.op('ContentSystemBar')
		v2Bar=sideUI.op('ContentSystemBarV2')
		for bar, shouldCook in ((legacyBar, False), (v2Bar, mode=='v2')):
			if bar is None:
				continue
			bar.allowCooking=shouldCook
			for child in bar.children:
				if child.name.startswith('ContentModuleStatusbar') or child.name.startswith('ContentModuleStatusbarPool'):
					if not shouldCook:
						# rows that are still visible must cook one last time
						# after being hidden, otherwise their stale panel
						# render leaks into the parent UI
						needsHiddenCook=False
						try:
							needsHiddenCook=needsHiddenCook or bool(child.par.display.eval())
						except Exception:
							pass
						try:
							needsHiddenCook=needsHiddenCook or int(child.par.h.eval()) > 0
						except Exception:
							pass
						try:
							needsHiddenCook=needsHiddenCook or (child.par.bottomborder.eval() != 'off' and float(child.par.borderaalpha.eval()) > 0)
						except Exception:
							pass
						if needsHiddenCook:
							child.allowCooking=True
						if hasattr(child.par, 'display'):
							child.par.display=False
						if hasattr(child.par, 'enable'):
							child.par.enable=False
						if child.name.startswith('ContentModuleStatusbarPool') and hasattr(child.par, 'h'):
							child.par.h=0
						if child.name.startswith('ContentModuleStatusbarPool') and hasattr(child.par, 'alignallow'):
							child.par.alignallow='ignore'
						if hasattr(child.par, 'bottomborder'):
							child.par.bottomborder='off'
						if hasattr(child.par, 'borderaalpha'):
							child.par.borderaalpha=0
						if needsHiddenCook:
							try:
								child.cook(force=True, recurse=True)
							except Exception:
								pass
						child.allowCooking=False
					else:
						if child.name.startswith('ContentModuleStatusbar') and not child.name.startswith('ContentModuleStatusbarPool'):
							if hasattr(child.par, 'display'):
								child.par.display=True
							if hasattr(child.par, 'enable'):
								child.par.enable=True
						child.allowCooking=bool(child.par.display.eval())

	def GetContentSystemBarWidth(self):
		parentCuryCue=self.ownerComp.par.Parentcurycue
		sideUIBarOp=op(parentCuryCue).par.Sideui
		if op(sideUIBarOp) is not None:
			contentBarComp=op(sideUIBarOp).op("ContentSystemBar")
			if contentBarComp is not None:
				return contentBarComp.par.w
			
		return 400


	def GetActivePresetNames(self):
		return ", ".join(self.ActiveList)

	def SelectDevice(self):
		"""
		
		if op.vp_obj_picker.SelectedObject is not self.ownerComp:
			op.vp_obj_picker.SelectedObject=self.ownerComp
		else:
			op.vp_obj_picker.SelectedObject=None
		"""
	def Update(self):
		
		self.ActiveList=[] 
		# for myPreset_ in self.ownerComp.findChildren(tags=['ContentPreset']):
		for myPreset_ in self.ownerComp.op("FindContentPresets").rows()[1:]:
			myPreset=self.ownerComp.op(myPreset_[0])
			myPreset.Update()
			if myPreset.Armed == 1:
				self.ActiveList.append(myPreset.name)
		# self.Autoopencontentcomp()  # disabled: the branch targets the dead
		# /project1/VideoProjectorContent path and read ui.panes.current +
		# CompHistory every frame, which could hijack operator navigation
		self.ActivePresets=self.GetActivePresetNames()
		self.GetActivePresetOutputs()

		return 
	@property
	def CurrentTox(self):
		v=""
		try:
			v=self.ownerComp.I.SelectedTox[0,0]
		except:
			v=""
		return v
	@property
	def CycleIndex (self):
		v=0
		try:
			v=int(self.ownerComp.par.Index)
		except:
			v=0
		return float(v)
	@CycleIndex.setter
	def CycleIndex (self, v):
		self.ownerComp.par.Index=float(v)
		__CycleIndex=v
	@property
	def CycleMax(self):
		return self.ownerComp.par.Max
	@property
	def CycleDefVal(self):
		return self.ownerComp.par.Default

	def Cycle(self):
		# print ("Index: {}".format(self.CycleIndex))
		val=self.CycleIndex+1
		if val < self.CycleMax:
			self.CycleIndex=val


	def CycleBack(self):
		# print ("Index: {}".format(self.CycleIndex))
		val=self.CycleIndex-1
		if val >= 0:
			self.CycleIndex=val


	def CycleForwkSub(self):
		# print ("Index: {}".format(self.CycleIndex))
		val=self.CycleSubIndex+1
		if val < self.CycleSubMax:
			self.CycleSubIndex=val


	def CycleBackSub(self):
		# print ("Index: {}".format(self.CycleIndex))
		val=self.CycleSubIndex-1
		if val >= 0:
			self.CycleSubIndex=val

	def Default (self):
		self.CycleIndex=self.CycleDefVal

	def Autoopencontentcomp(self):
		# DISABLED. The condition is tied to the hard-coded dead path
		# /project1/VideoProjectorContent and the per-frame ui.panes access
		# could hijack operator navigation. Body kept for reference.
		return
		if hasattr(ui.panes, "current"):
			if hasattr(ui.panes.current, "owner"):
				if self.Isautoopencontentcomp:
					if "ContentPreset" in ui.panes.current.owner.tags and self.CompHistoryDat[0,0]=="/project1/VideoProjectorContent":
						newPath="{}/{}".format(ui.panes.current.owner.path, ui.panes.current.owner.name)
						ui.panes.current.owner=op(newPath)

	@property
	def CompHistoryDat(self):
		return self.ownerComp.op("CompHistory/COMP_HISTORY")

	@property
	def Isautoopencontentcomp(self):
		return self.ownerComp.par.Isautoopencontentcomp

	@property
	def ActivePresets(self):
		return self.ownerComp.par.Active
	@ActivePresets.setter
	def ActivePresets(self, v):
		self.ownerComp.par.Active=v
		__ActivePresets=v