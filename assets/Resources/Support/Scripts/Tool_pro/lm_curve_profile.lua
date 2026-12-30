-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_CurveProfile"

-- **************************************************
-- General information about this script
-- **************************************************

LM_CurveProfile = {}

function LM_CurveProfile:Name()
	return "Curve Profile"
end

function LM_CurveProfile:Version()
	return "7.0"
end

function LM_CurveProfile:Description()
	return MOHO.Localize("/Scripts/Tool/CurveProfile/Description=Click to add a profile to the selected curve(s)")
end

function LM_CurveProfile:Creator()
	return "Lost Marble LLC"
end

function LM_CurveProfile:UILabel()
	return(MOHO.Localize("/Scripts/Tool/CurveProfile/CurveProfile=Curve Profile"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_CurveProfile.selID = -1

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_CurveProfile:IsEnabled(moho)
	if (moho:CountSelectedCurves() > 0) then
		return true
	end
	return false
end

function LM_CurveProfile:IsRelevant(moho)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_CurveProfile:OnMouseDown(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	moho.document:PrepUndo(moho.drawingLayer)
	moho.document:SetDirty()

	self:OnMouseMoved(moho, mouseEvent)
end

function LM_CurveProfile:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	local profileLayer = nil
	local curveID = -1
	local segID = -1

	profileLayer, curveID, segID = mouseEvent.view:PickGlobalEdge(mouseEvent.pt, curveID, segID)
	if (curveID >= 0) then
		local meshLayer = moho:LayerAsVector(profileLayer)
		local profileMesh = meshLayer:Mesh()
		if (moho.document:LayerAbsoluteID(moho.drawingLayer) == moho.document:LayerAbsoluteID(profileLayer)) then
			profileLayer = nil
		end
		local profileCurve = profileMesh:Curve(curveID)
		if (not profileCurve.fClosed) then
			for i = 0, mesh:CountCurves() - 1 do
				local curve = mesh:Curve(i)
				if (curve:IsSelected()) then-- and curve ~= profileCurve) then
					curve:SetProfileCurve(profileLayer, profileCurve)
				end
			end
		end
	else
		for i = 0, mesh:CountCurves() - 1 do
			local curve = mesh:Curve(i)
			if (curve:IsSelected()) then
				curve:SetProfileCurve(nil, nil)
			end
		end
	end

	mouseEvent.view:DrawMe()
end

function LM_CurveProfile:OnMouseUp(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end
end

function LM_CurveProfile:OnKeyDown(moho, keyEvent)
	LM_SelectPoints:OnKeyDown(moho, keyEvent)
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_CurveProfile.CHANGE = MOHO.MSG_BASE + 1
LM_CurveProfile.DUMMY = MOHO.MSG_BASE + 2
LM_CurveProfile.SELECTITEM = MOHO.MSG_BASE + 3

function LM_CurveProfile:DoLayout(moho, layout)
	self.menu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/CurveProfile/SelectGroup=Select Group"))

	self.popup = LM.GUI.PopupMenu(128, false)
	self.popup:SetMenu(self.menu)
	layout:AddChild(self.popup)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/CurveProfile/RepeatCount=Repeat count:")))
	self.repeatCount = LM.GUI.TextControl(0, "0000", self.CHANGE, LM.GUI.FIELD_UINT)
	layout:AddChild(self.repeatCount)
	
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/CurveProfile/Offset=Offset:")))
	self.offset = LM.GUI.TextControl(0, "0000.00", self.CHANGE, LM.GUI.FIELD_FLOAT)
	self.offset:SetPercentageMode(true)
	layout:AddChild(self.offset)
end

function LM_CurveProfile:UpdateWidgets(moho)
	if (moho:CurrentTool() ~= "LM_CurveProfile") then
		return -- this could get called when doing a double-tap on a multitouch Wacom device with a different active tool
	end

	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	for i = 0, mesh:CountCurves() - 1 do
		local curve = mesh:Curve(i)
		if (curve:IsSelected()) then
			self.repeatCount:SetValue(curve.fProfileRepeat)
			self.offset:SetValue(curve.fProfileOffset.value)
			break
		end
	end
	MOHO.BuildGroupMenu(self.menu, mesh, self.SELECTITEM, self.DUMMY)
end

function LM_CurveProfile:HandleMessage(moho, view, msg)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (msg == self.CHANGE) then
		moho.document:PrepMultiUndo()
		moho.document:SetDirty()

		local repeatCount = self.repeatCount:IntValue()
		if (repeatCount < 1) then
			repeatCount = 1
		end
		local offset = self.offset:FloatValue()
		for i = 0, mesh:CountCurves() - 1 do
			local curve = mesh:Curve(i)
			if (curve:IsSelected()) then
				curve.fProfileRepeat = repeatCount
				if (not MOHO.FloatEqualToText(curve.fProfileOffset.value, self.offset, 0.001)) then
					curve.fProfileOffset:SetValue(moho.layerFrame, offset)
					moho:NewKeyframe(CHANNEL_PROFILEOFFSET)
				end
			end
		end
	elseif (msg >= self.SELECTITEM) then
		mesh:SelectNone()
		local i = msg - self.SELECTITEM
		local name = mesh:Group(i):Name()
		mesh:SelectGroup(name)
		moho:UpdateUI()
	end
end
