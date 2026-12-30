-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_Noise"

-- **************************************************
-- General information about this script
-- **************************************************

LM_Noise = {}

LM_Noise.BASE_STR = 2155

function LM_Noise:Name()
	return "Noise"
end

function LM_Noise:Version()
	return "6.0"
end

function LM_Noise:Description()
	return MOHO.Localize("/Scripts/Tool/Noise/Description=Randomly distort selected points (hold <ctrl/cmd> to select points)")
end

function LM_Noise:Creator()
	return "Lost Marble LLC"
end

function LM_Noise:UILabel()
	return(MOHO.Localize("/Scripts/Tool/Noise/Noise=Noise"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_Noise.dragging = false
LM_Noise.minVec = LM.Vector2:new_local()
LM_Noise.maxVec = LM.Vector2:new_local()
LM_Noise.randomZValue = 0.0
LM_Noise.selectMode = false

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_Noise:IsEnabled(moho)
	if (moho:CountSelectedPoints() > 1) then
		return true
	end
	return false
end

function LM_Noise:IsRelevant(moho)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_Noise:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformPoints:OnInputDeviceEvent(moho, deviceEvent)
end

function LM_Noise:OnMouseDown(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	self.randomZValue = math.random() * 20.0

	self.selectMode = false
	if (mouseEvent.ctrlKey) then
		self.selectMode = true
		mouseEvent.ctrlKey = false
		LM_SelectPoints:OnMouseDown(moho, mouseEvent)
		return
	end

	self.dragging = true
	moho.document:PrepUndo(moho.drawingLayer)
	moho.document:SetDirty()

	mesh:SelectedBounds(self.minVec, self.maxVec)
	self.ampScale = math.min(self.maxVec.x - self.minVec.x, self.maxVec.y - self.minVec.y) * 0.5
	local v = self.maxVec - self.minVec
	self.freqScale = 50 / v:Mag()

	self.selList = MOHO.SelectedPointList(mesh)
	mesh:PrepMovePoints()

	mouseEvent.view:DrawMe()
end

function LM_Noise:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (self.selectMode) then
		mouseEvent.ctrlKey = false
		LM_SelectPoints:OnMouseMoved(moho, mouseEvent)
		return
	end

	local amp = self.ampScale * (mouseEvent.pt.x - mouseEvent.startPt.x) / mouseEvent.view:Graphics():Width()
	local posVec = LM.Vector3:new_local()

	for i, pt in ipairs(self.selList) do
		posVec:Set(pt.fTempPos.x, pt.fTempPos.y, self.randomZValue)
		local noiseVec = moho:NoiseVector(posVec, amp, self.freqScale)
		pt.fPos.x = pt.fTempPos.x + noiseVec.x
		pt.fPos.y = pt.fTempPos.y + noiseVec.y
	end

	moho:AddPointKeyframe(moho.drawingFrame)
	mouseEvent.view:DrawMe()
end

function LM_Noise:OnMouseUp(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		self.dragging = false
		return
	end

	if (self.selectMode) then
		mouseEvent.ctrlKey = false
		LM_SelectPoints:OnMouseUp(moho, mouseEvent)
		self.selectMode = false
		self.selList = nil
		self.dragging = false
		if (mouseEvent.pt.x == mouseEvent.startPt.x and mouseEvent.pt.y == mouseEvent.startPt.y) then
			mouseEvent.shiftKey = false
			mouseEvent.ctrlKey = false
			mouseEvent.altKey = false
			LM_SelectPoints:SingleClickSelect(moho, mouseEvent, false, true)
		end
		mouseEvent.view:DrawMe()
		return
	end

	moho:AddPointKeyframe(moho.drawingFrame, nil, MOHO.MohoGlobals.EditMultipleKeys)
	moho:NewKeyframe(CHANNEL_POINT)
	moho:UpdateUI()

	self.selList = nil
	self.dragging = false
end

function LM_Noise:OnKeyDown(moho, keyEvent)
	if (not self.dragging) then
		LM_SelectPoints:OnKeyDown(moho, keyEvent)
	end
end

function LM_Noise:DrawMe(moho, view)
	if (moho:IsPlaying()) then
		return
	end
	if (self.selectMode) then
		LM_SelectPoints:DrawMe(moho, view)
	end
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_Noise.DUMMY = MOHO.MSG_BASE
LM_Noise.RESET = MOHO.MSG_BASE + 1
LM_Noise.SELECTITEM = MOHO.MSG_BASE + 2

function LM_Noise:DoLayout(moho, layout)
	self.menu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/Noise/SelectGroup=Select Group"))

	self.popup = LM.GUI.PopupMenu(128, false)
	self.popup:SetMenu(self.menu)
	layout:AddChild(self.popup)

	self.resetBut = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/Noise/Reset=Reset"), self.RESET)
	layout:AddChild(self.resetBut)
end

function LM_Noise:UpdateWidgets(moho)
	if (moho:CurrentTool() ~= "LM_Noise") then
		return -- this could get called when doing a double-tap on a multitouch Wacom device with a different active tool
	end

	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	self.resetBut:Enable(moho.drawingFrame > 0)
	
	MOHO.BuildGroupMenu(self.menu, mesh, self.SELECTITEM, self.DUMMY)
end

function LM_Noise:HandleMessage(moho, view, msg)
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
	elseif (msg >= self.SELECTITEM) then
		mesh:SelectNone()
		local i = msg - self.SELECTITEM
		local name = mesh:Group(i):Name()
		mesh:SelectGroup(name)
		moho:UpdateUI()
	end
end
