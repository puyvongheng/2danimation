-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_PerspectivePoints"

-- **************************************************
-- General information about this script
-- **************************************************

LM_PerspectivePoints = {}

LM_PerspectivePoints.BASE_STR = 2210

function LM_PerspectivePoints:Name()
	return "Perspective Points H"
end

function LM_PerspectivePoints:Version()
	return "6.0"
end

function LM_PerspectivePoints:Description()
	return MOHO.Localize("/Scripts/Tool/PerspectivePoints/Description=Add horizontal or vertical perspective to selected points")
end

function LM_PerspectivePoints:Creator()
	return "Lost Marble LLC"
end

function LM_PerspectivePoints:UILabel()
	return(MOHO.Localize("/Scripts/Tool/PerspectivePoints/PerspectivePoints=Perspective Points"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_PerspectivePoints.minVec = LM.Vector2:new_local()
LM_PerspectivePoints.maxVec = LM.Vector2:new_local()
LM_PerspectivePoints.center = LM.Vector2:new_local()

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_PerspectivePoints:IsEnabled(moho)
	if (moho:CountSelectedPoints() > 1) then
		return true
	end
	return false
end

function LM_PerspectivePoints:IsRelevant(moho)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_PerspectivePoints:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformPoints:OnInputDeviceEvent(moho, deviceEvent)
end

function LM_PerspectivePoints:OnMouseDown(moho, mouseEvent)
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

function LM_PerspectivePoints:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	local curVec = mouseEvent.drawingVec - mouseEvent.drawingStartVec

	local m2 = LM.Matrix:new_local()
	if (math.abs(curVec.x) > math.abs(curVec.y)) then
		local f = curVec.x / (self.maxVec.x - self.minVec.x)
		local prepAngle = 0
		local angle = 0
		if (f >= 0) then
			prepAngle = math.pi / 2
			angle = LM.Lerp(f, 0.001, 89.9)
		else
			prepAngle = -math.pi / 2
			angle = LM.Lerp(-f, 0.001, 89.9)
		end
		angle = LM.Clamp(angle, 0.001, 89.9)
		angle = math.rad(angle)
	
		local vec = LM.Vector2:new_local()
		local m = LM.Matrix:new_local()
	
		local prepScale = self.maxVec.x - self.center.x
		f = self.maxVec.y - self.center.y
		prepScale = math.max(prepScale, f)
		local dist = 1 / math.tan(angle / 2)
		local nearr = dist - 1
		local farr = dist + 1
		m:Translate(self.center.x, self.center.y, 0)
		m:Scale(prepScale, prepScale, 1)
		m:Rotate(LM.Y_AXIS, -prepAngle)
		m:Perspective(angle, nearr, farr, 1)
		m:Translate(0, 0, -dist)
		m:Rotate(LM.Y_AXIS, prepAngle)
		m:Scale(1 / prepScale, 1 / prepScale, 1)
		m:Translate(-self.center.x, -self.center.y, 0)
		vec:Set(self.center)
		m:Transform(vec)
		m2:Translate(self.center.x - vec.x, self.center.y - vec.y, 0)
		m2:Multiply(m)
	else
		local f = -curVec.y / (self.maxVec.y - self.minVec.y)
		local prepAngle = 0
		local angle = 0
		if (f >= 0) then
			prepAngle = math.pi / 2
			angle = LM.Lerp(f, 0.001, 89.9)
		else
			prepAngle = -math.pi / 2
			angle = LM.Lerp(-f, 0.001, 89.9)
		end
		angle = LM.Clamp(angle, 0.001, 89.9)
		angle = math.rad(angle)
	
		local vec = LM.Vector2:new_local()
		local m = LM.Matrix:new_local()
	
		local prepScale = self.maxVec.x - self.center.x
		f = self.maxVec.y - self.center.y
		prepScale = math.max(prepScale, f)
		local dist = 1 / math.tan(angle / 2)
		local nearr = dist - 1
		local farr = dist + 1
		m:Translate(self.center.x, self.center.y, 0)
		m:Scale(prepScale, prepScale, 1)
		m:Rotate(LM.X_AXIS, -prepAngle)
		m:Perspective(angle, nearr, farr, 1)
		m:Translate(0, 0, -dist)
		m:Rotate(LM.X_AXIS, prepAngle)
		m:Scale(1 / prepScale, 1 / prepScale, 1)
		m:Translate(-self.center.x, -self.center.y, 0)
		vec:Set(self.center)
		m:Transform(vec)
		m2:Translate(self.center.x - vec.x, self.center.y - vec.y, 0)
		m2:Multiply(m)
	end

	for i, pt in ipairs(self.selList) do
		pt.fPos:Set(pt.fTempPos)
		m2:Transform(pt.fPos)
	end

	moho:AddPointKeyframe(moho.drawingFrame)
	mouseEvent.view:DrawMe()
end

function LM_PerspectivePoints:OnMouseUp(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	moho:AddPointKeyframe(moho.drawingFrame, nil, MOHO.MohoGlobals.EditMultipleKeys)
	moho:NewKeyframe(CHANNEL_POINT)

	self.selList = nil
end

function LM_PerspectivePoints:OnKeyDown(moho, keyEvent)
	LM_SelectPoints:OnKeyDown(moho, keyEvent)
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_PerspectivePoints.DUMMY = MOHO.MSG_BASE
LM_PerspectivePoints.RESET = MOHO.MSG_BASE + 1
LM_PerspectivePoints.SELECTITEM = MOHO.MSG_BASE + 2

function LM_PerspectivePoints:DoLayout(moho, layout)
	self.menu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/PerspectivePoints/SelectGroup=Select Group"))

	self.popup = LM.GUI.PopupMenu(128, false)
	self.popup:SetMenu(self.menu)
	layout:AddChild(self.popup)

	self.resetBut = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/PerspectivePoints/Reset=Reset"), self.RESET)
	layout:AddChild(self.resetBut)
end

function LM_PerspectivePoints:UpdateWidgets(moho)
	if (moho:CurrentTool() ~= "LM_PerspectivePoints") then
		return -- this could get called when doing a double-tap on a multitouch Wacom device with a different active tool
	end

	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	self.resetBut:Enable(moho.drawingFrame > 0)
	
	MOHO.BuildGroupMenu(self.menu, mesh, self.SELECTITEM, self.DUMMY)
end

function LM_PerspectivePoints:HandleMessage(moho, view, msg)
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
