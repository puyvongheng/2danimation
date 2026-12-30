-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_BindPoints"

-- **************************************************
-- General information about this script
-- **************************************************

LM_BindPoints = {}

LM_BindPoints.BASE_STR = 2050
LM_BindPoints.STR_LABEL = LM_BindPoints.BASE_STR
LM_BindPoints.STR_DESC = LM_BindPoints.BASE_STR + 1
LM_BindPoints.STR_SELECTBONE = LM_BindPoints.BASE_STR + 2
LM_BindPoints.STR_SELECTGROUP = LM_BindPoints.BASE_STR + 3
LM_BindPoints.STR_BINDPOINTS = LM_BindPoints.BASE_STR + 4
LM_BindPoints.STR_LASSOMODE = LM_BindPoints.BASE_STR + 5

function LM_BindPoints:Name()
	return "Bind Points"
end

function LM_BindPoints:Version()
	return "6.0"
end

function LM_BindPoints:Description()
	return string.format(
		MOHO.Localize("/Scripts/Tool/BindPoints/Description=Select/deselect points (press <%s> to bind points, hold <shift> to modify current selection, <ctrl/cmd> to toggle lasso mode, <alt> to select a new bone)"),
		MOHO.BindingKeyName()
	)
end

function LM_BindPoints:Creator()
	return "Lost Marble LLC"
end

function LM_BindPoints:UILabel()
	return MOHO.Localize("/Scripts/Tool/BindPoints/BindPoints=Bind Points")
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_BindPoints.startPt = LM.Point:new_local()

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_BindPoints:IsEnabled(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	if (moho:CountPoints() < 1) then
		return false
	end
	local skel = moho:ParentSkeleton()
	if (skel == nil) then
		return false
	end
	if (moho.layer:LayerParentBone() >= 0) then
		return false
	end
	return true
end

function LM_BindPoints:IsRelevant(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	local skel = moho:ParentSkeleton()
	if (skel == nil) then
		return false
	end
	return true
end

function LM_BindPoints:OnMouseDown(moho, mouseEvent)
	self.startPt:Set(mouseEvent.pt)
	LM_SelectPoints:OnMouseDown(moho, mouseEvent)
end

function LM_BindPoints:OnMouseMoved(moho, mouseEvent)
	LM_SelectPoints:OnMouseMoved(moho, mouseEvent)
end

function LM_BindPoints:OnMouseUp(moho, mouseEvent)
	LM_SelectPoints:OnMouseUp(moho, mouseEvent)
	if (mouseEvent.altKey) then
		local dist = self.startPt - mouseEvent.pt
		if ((math.abs(dist.x) < 3) and (math.abs(dist.y) < 3)) then
			LM_SelectBone:Select(moho, mouseEvent.pt, mouseEvent.drawingVec, mouseEvent.view, false, false)
		end
	end
end

function LM_BindPoints:OnKeyDown(moho, keyEvent)
	if (keyEvent.keyCode == LM.GUI.KEY_BIND) then
		self:HandleMessage(moho, keyEvent.view, self.BIND)
	elseif (keyEvent.keyCode == LM.GUI.KEY_UP) then
		LM_SelectBone:OnKeyDown(moho, keyEvent)
	elseif (keyEvent.keyCode == LM.GUI.KEY_DOWN) then
		LM_SelectBone:OnKeyDown(moho, keyEvent)
	end
end

function LM_BindPoints:DrawMe(moho, view)
	LM_SelectPoints:DrawMe(moho, view)
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_BindPoints.BIND = MOHO.MSG_BASE
LM_BindPoints.UNBIND = MOHO.MSG_BASE + 1
LM_BindPoints.LASSO = MOHO.MSG_BASE + 2
LM_BindPoints.DUMMY = MOHO.MSG_BASE + 3
LM_BindPoints.SELECTBONE = MOHO.MSG_BASE + 4
LM_BindPoints.SELECTITEM = MOHO.MSG_BASE + 300

function LM_BindPoints:DoLayout(moho, layout)
	self.boneMenu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/BindPoints/SelectBone=Select Bone"))

	self.bonePopup = LM.GUI.PopupMenu(128, false)
	self.bonePopup:SetMenu(self.boneMenu)
	layout:AddChild(self.bonePopup)

	self.pointMenu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/BindPoints/SelectGroup=Select Group"))

	self.pointPopup = LM.GUI.PopupMenu(128, false)
	self.pointPopup:SetMenu(self.pointMenu)
	layout:AddChild(self.pointPopup)

	self.bindBut = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/BindPoints/BindPoints=Bind Points"), self.BIND)
	layout:AddChild(self.bindBut)

	self.unbindBut = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/BindPoints/UnBindPoints=Un-Bind Points"), self.UNBIND)
	layout:AddChild(self.unbindBut)

	self.lassoCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/BindPoints/LassoMode=Lasso mode"), self.LASSO)
	layout:AddChild(self.lassoCheck)
end

function LM_BindPoints:UpdateWidgets(moho)
	if (moho:CurrentTool() ~= "LM_BindPoints") then
		return -- this could get called when doing a double-tap on a multitouch Wacom device with a different active tool
	end

	local skel = moho:ParentSkeleton()
	if (skel == nil) then
		return
	end
	local mesh = moho:Mesh()
	if (mesh == nil) then
		return
	end

	MOHO.BuildBoneMenu(self.boneMenu, skel, self.SELECTBONE, self.DUMMY)
	MOHO.BuildGroupMenu(self.pointMenu, mesh, self.SELECTITEM, self.DUMMY)
	self.lassoCheck:SetValue(LM_SelectPoints.lassoMode)
end

function LM_BindPoints:HandleMessage(moho, view, msg)
	local skel = moho:ParentSkeleton()
	if (skel == nil) then
		return
	end

	local mesh = moho:Mesh()
	if (mesh == nil) then
		return
	end

	if (msg == self.BIND) then
		moho.document:PrepUndo(moho.layer)
		moho.document:SetDirty()

		local boneID = -1
		for i = 0, skel:CountBones() - 1 do
			if (skel:Bone(i).fSelected) then
				boneID = i
				break
			end
		end
		for i = 0, mesh:CountPoints() - 1 do
			local pt = mesh:Point(i)
			if (pt.fSelected) then -- attach selected points
				pt.fParent = boneID
			end
		end
		moho.layer:UpdateCurFrame(true)
		view:DrawMe()
	elseif (msg == self.UNBIND) then
		moho.document:PrepUndo(moho.layer)
		moho.document:SetDirty()

		for i = 0, mesh:CountPoints() - 1 do
			local pt = mesh:Point(i)
			if (pt.fSelected) then -- un-bind selected points
				pt.fParent = -2
			end
		end
		moho.layer:UpdateCurFrame(true)
		view:DrawMe()
	elseif (msg == self.LASSO) then
		LM_SelectPoints.lassoMode = self.lassoCheck:Value()
	elseif (msg >= self.SELECTBONE and msg < self.SELECTITEM) then
		for i = 0, skel:CountBones() - 1 do
			skel:Bone(i).fSelected = (i == msg - self.SELECTBONE)
		end
		moho:UpdateBonePointSelection()
		moho:UpdateUI()
	elseif (msg >= self.SELECTITEM) then
		mesh:SelectNone()
		local i = msg - self.SELECTITEM
		local name = mesh:Group(i):Name()
		mesh:SelectGroup(name)
		moho:UpdateUI()
	end
end
