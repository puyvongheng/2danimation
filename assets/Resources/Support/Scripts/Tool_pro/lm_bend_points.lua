-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_BendPoints"

-- **************************************************
-- General information about this script
-- **************************************************

LM_BendPoints = {}

LM_BendPoints.BASE_STR = 2035
LM_BendPoints.STR_LABEL = LM_BendPoints.BASE_STR
LM_BendPoints.STR_DESC = LM_BendPoints.BASE_STR + 1
LM_BendPoints.STR_SELECT = LM_BendPoints.BASE_STR + 2

function LM_BendPoints:Name()
	return "Bend Points H"
end

function LM_BendPoints:Version()
	return "6.0"
end

function LM_BendPoints:Description()
	return MOHO.Localize("/Scripts/Tool/BendPoints/Description=Bend selected points in a horizontal or vertical arc")
end

function LM_BendPoints:Creator()
	return "Lost Marble LLC"
end

function LM_BendPoints:UILabel()
	return(MOHO.Localize("/Scripts/Tool/BendPoints/BendPoints=Bend Points"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_BendPoints.minVec = LM.Vector2:new_local()
LM_BendPoints.maxVec = LM.Vector2:new_local()

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_BendPoints:IsEnabled(moho)
	if (moho:CountSelectedPoints() > 1) then
		return true
	end
	return false
end

function LM_BendPoints:IsRelevant(moho)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_BendPoints:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformPoints:OnInputDeviceEvent(moho, deviceEvent)
end

function LM_BendPoints:OnMouseDown(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	moho.document:PrepUndo(moho.drawingLayer)
	moho.document:SetDirty()

	mesh:SelectedBounds(self.minVec, self.maxVec)

	self.selList = MOHO.SelectedPointList(mesh)
	mesh:PrepMovePoints()

	self:OnMouseMoved(moho, mouseEvent)
end

function LM_BendPoints:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	local curVec = mouseEvent.drawingVec - mouseEvent.drawingStartVec

	if (math.abs(curVec.y) > math.abs(curVec.x)) then
		local reversed = false
		local maxRadius = 100
		local minCircumference = self.maxVec.x - self.minVec.x
		local minRadius = minCircumference / (2 * math.pi)
		local radius = maxRadius
		local bendCenter = LM.Vector2:new_local()
		local circleCenter = LM.Vector2:new_local()
		local percent = 2 * (mouseEvent.pt.y - mouseEvent.startPt.y) / mouseEvent.view:Graphics():Height()
	
		if (percent < 0) then
			percent = -percent
			reversed = true
		end
	
		percent = LM.Clamp(percent, 0, 1)
		percent = 1 - percent
		percent = percent * percent
		percent = percent * percent
		radius = LM.Lerp(percent, minRadius, maxRadius)
	
		if (reversed) then
			bendCenter.x = (self.minVec.x + self.maxVec.x) / 2
			bendCenter.y = self.maxVec.y
			circleCenter.x = bendCenter.x
			circleCenter.y = bendCenter.y + radius
		else
			bendCenter.x = (self.minVec.x + self.maxVec.x) / 2
			bendCenter.y = self.minVec.y
			circleCenter.x = bendCenter.x
			circleCenter.y = bendCenter.y - radius
		end
	
		for i, pt in ipairs(self.selList) do
			local arcLen = pt.fTempPos.x - bendCenter.x
			local angle = arcLen / radius -- radians = arc length of a circle / radius of that circle
			if (reversed) then
				local ptRadius = radius - pt.fTempPos.y + bendCenter.y
				pt.fPos:Set(0, -ptRadius)
				pt.fPos:Rotate(angle)
			else
				local ptRadius = radius + pt.fTempPos.y - bendCenter.y
				pt.fPos:Set(0, ptRadius)
				pt.fPos:Rotate(-angle)
			end
			pt.fPos.x = pt.fPos.x + circleCenter.x
			pt.fPos.y = pt.fPos.y + circleCenter.y
		end
	else
		local reversed = false
		local maxRadius = 100
		local minCircumference = self.maxVec.y - self.minVec.y
		local minRadius = minCircumference / (2 * math.pi)
		local radius = maxRadius
		local bendCenter = LM.Vector2:new_local()
		local circleCenter = LM.Vector2:new_local()
		local percent = 2 * (mouseEvent.pt.x - mouseEvent.startPt.x) / mouseEvent.view:Graphics():Width()
	
		if (percent < 0) then
			percent = -percent
			reversed = true
		end
	
		percent = LM.Clamp(percent, 0, 1)
		percent = 1 - percent
		percent = percent * percent
		percent = percent * percent
		radius = LM.Lerp(percent, minRadius, maxRadius)
	
		if (reversed) then
			bendCenter.y = (self.minVec.y + self.maxVec.y) / 2
			bendCenter.x = self.minVec.x
			circleCenter.y = bendCenter.y
			circleCenter.x = bendCenter.x - radius
		else
			bendCenter.y = (self.minVec.y + self.maxVec.y) / 2
			bendCenter.x = self.maxVec.x
			circleCenter.y = bendCenter.y
			circleCenter.x = bendCenter.x + radius
		end
	
		for i, pt in ipairs(self.selList) do
			local arcLen = pt.fTempPos.y - bendCenter.y
			local angle = arcLen / radius -- radians = arc length of a circle / radius of that circle
			if (reversed) then
				local ptRadius = radius + pt.fTempPos.x - bendCenter.x
				pt.fPos:Set(ptRadius, 0)
				pt.fPos:Rotate(angle)
			else
				local ptRadius = radius - pt.fTempPos.x + bendCenter.x
				pt.fPos:Set(-ptRadius, 0)
				pt.fPos:Rotate(-angle)
			end
			pt.fPos.x = pt.fPos.x + circleCenter.x
			pt.fPos.y = pt.fPos.y + circleCenter.y
		end
	end

	moho:AddPointKeyframe(moho.drawingFrame)
	mouseEvent.view:DrawMe()
end

function LM_BendPoints:OnMouseUp(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	moho:AddPointKeyframe(moho.drawingFrame, nil, MOHO.MohoGlobals.EditMultipleKeys)
	moho:NewKeyframe(CHANNEL_POINT)

	self.selList = nil
end

function LM_BendPoints:OnKeyDown(moho, keyEvent)
	LM_SelectPoints:OnKeyDown(moho, keyEvent)
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_BendPoints.DUMMY = MOHO.MSG_BASE
LM_BendPoints.RESET = MOHO.MSG_BASE + 1
LM_BendPoints.SELECTITEM = MOHO.MSG_BASE + 2

function LM_BendPoints:DoLayout(moho, layout)
	self.menu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/BendPoints/SelectGroup=Select Group"))

	self.popup = LM.GUI.PopupMenu(128, false)
	self.popup:SetMenu(self.menu)
	layout:AddChild(self.popup)

	self.resetBut = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/BendPoints/Reset=Reset"), self.RESET)
	layout:AddChild(self.resetBut)
end

function LM_BendPoints:UpdateWidgets(moho)
	if (moho:CurrentTool() ~= "LM_BendPoints") then
		return -- this could get called when doing a double-tap on a multitouch Wacom device with a different active tool
	end

	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	self.resetBut:Enable(moho.drawingFrame > 0)
	
	MOHO.BuildGroupMenu(self.menu, mesh, self.SELECTITEM, self.DUMMY)
end

function LM_BendPoints:HandleMessage(moho, view, msg)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (msg == self.RESET) then
		if (moho.drawingLayerFrame > 0) then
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
