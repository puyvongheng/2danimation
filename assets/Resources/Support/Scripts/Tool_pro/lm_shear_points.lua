-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_ShearPoints"

-- **************************************************
-- General information about this script
-- **************************************************

LM_ShearPoints = {}

LM_ShearPoints.BASE_STR = 2340

function LM_ShearPoints:Name()
	return "Shear Points"
end

function LM_ShearPoints:Version()
	return "6.0"
end

function LM_ShearPoints:Description()
	return MOHO.Localize("/Scripts/Tool/ShearPoints/Description=Skew selected points horizontally or vertically")
end

function LM_ShearPoints:Creator()
	return "Lost Marble LLC"
end

function LM_ShearPoints:UILabel()
	return(MOHO.Localize("/Scripts/Tool/ShearPoints/ShearPoints=Shear Points"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_ShearPoints.minVec = LM.Vector2:new_local()
LM_ShearPoints.maxVec = LM.Vector2:new_local()
LM_ShearPoints.center = LM.Vector2:new_local()

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_ShearPoints:IsEnabled(moho)
	if (moho:CountSelectedPoints() > 1) then
		return true
	end
	return false
end

function LM_ShearPoints:IsRelevant(moho)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_ShearPoints:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformPoints:OnInputDeviceEvent(moho, deviceEvent)
end

function LM_ShearPoints:OnMouseDown(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	moho.document:PrepUndo(moho.drawingLayer)
	moho.document:SetDirty()

	mesh:SelectedBounds(self.minVec, self.maxVec)
	self.center.x = (self.minVec.x + self.maxVec.x) / 2
	self.center.y = (self.minVec.y + self.maxVec.y) / 2

	self.selList = MOHO.SelectedPointList(mesh)
	mesh:PrepMovePoints()

	mouseEvent.view:DrawMe()
end

function LM_ShearPoints:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	local curVec = mouseEvent.drawingVec - mouseEvent.drawingStartVec

	if (math.abs(curVec.x) > math.abs(curVec.y)) then
		local divisor = self.maxVec.y - self.center.y
		for i, pt in ipairs(self.selList) do
			pt.fPos.x = pt.fTempPos.x + curVec.x * (pt.fTempPos.y - self.center.y) / divisor
			pt.fPos.y = pt.fTempPos.y
		end
	else
		local divisor = self.maxVec.x - self.center.x
		for i, pt in ipairs(self.selList) do
			pt.fPos.x = pt.fTempPos.x
			pt.fPos.y = pt.fTempPos.y + curVec.y * (pt.fTempPos.x - self.center.x) / divisor
		end
	end

	moho:AddPointKeyframe(moho.drawingFrame)
	mouseEvent.view:DrawMe()
end

function LM_ShearPoints:OnMouseUp(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	moho:AddPointKeyframe(moho.drawingFrame, nil, MOHO.MohoGlobals.EditMultipleKeys)
	moho:NewKeyframe(CHANNEL_POINT)
	moho:UpdateUI()

	self.selList = nil
end

function LM_ShearPoints:OnKeyDown(moho, keyEvent)
	LM_SelectPoints:OnKeyDown(moho, keyEvent)
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_ShearPoints.DUMMY = MOHO.MSG_BASE
LM_ShearPoints.RESET = MOHO.MSG_BASE + 1
LM_ShearPoints.SELECTITEM = MOHO.MSG_BASE + 2

function LM_ShearPoints:DoLayout(moho, layout)
	self.menu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/ShearPoints/SelectGroup=Select Group"))

	self.popup = LM.GUI.PopupMenu(128, false)
	self.popup:SetMenu(self.menu)
	layout:AddChild(self.popup)

	self.resetBut = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/ShearPoints/Reset=Reset"), self.RESET)
	layout:AddChild(self.resetBut)
end

function LM_ShearPoints:UpdateWidgets(moho)
	if (moho:CurrentTool() ~= "LM_ShearPoints") then
		return -- this could get called when doing a double-tap on a multitouch Wacom device with a different active tool
	end

	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	self.resetBut:Enable(moho.drawingFrame > 0)
	
	MOHO.BuildGroupMenu(self.menu, mesh, self.SELECTITEM, self.DUMMY)
end

function LM_ShearPoints:HandleMessage(moho, view, msg)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (msg == self.RESET) then
		if (moho.drawingFrame > 0) then
			moho.document:PrepUndo(moho.drawingLayer)
			moho.document:SetDirty()

			for i = 0, mesh:CountPoints() - 1 do
				local pt = mesh:Point(i)
				if (pt.fSelected) then
					pt:SetPos(pt.fAnimPos:GetValue(0), moho.drawingLayerFrame)
				end
			end
		end
		moho:NewKeyframe(CHANNEL_POINT)
		moho:UpdateUI()
	elseif (msg >= self.SELECTITEM) then
		mesh:SelectNone()
		local i = msg - self.SELECTITEM
		local name = mesh:Group(i):Name()
		mesh:SelectGroup(name)
		moho:UpdateUI()
	end
end
