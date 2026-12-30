-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_ColorPoints"

-- **************************************************
-- General information about this script
-- **************************************************

LM_ColorPoints = {}

function LM_ColorPoints:Name()
	return "ColorPoints"
end

function LM_ColorPoints:Version()
	return "11.0"
end

function LM_ColorPoints:Description()
	return MOHO.Localize("/Scripts/Tool/ColorPoints/Description=Drag side to side to adjust the color strength through the selected points (hold <ctrl/cmd> to select points)")
end

function LM_ColorPoints:Creator()
	return "Lost Marble LLC"
end

function LM_ColorPoints:UILabel()
	return MOHO.Localize("/Scripts/Tool/ColorPoints/ColorPoints=Color Points")
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_ColorPoints.numSel = 0
LM_ColorPoints.selID = -1
LM_ColorPoints.savedVal = 0
LM_ColorPoints.MIN_STRENGTH = 0.0
LM_ColorPoints.MAX_STRENGTH = 1000.0
LM_ColorPoints.selectMode = false

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_ColorPoints:IsEnabled(moho)
	if (moho:CountPoints() > 0) then
		return true
	end
	return false
end

function LM_ColorPoints:IsRelevant(moho)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_ColorPoints:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformPoints:OnInputDeviceEvent(moho, deviceEvent)
end

function LM_ColorPoints:OnMouseDown(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	self.selectMode = false
	if (mouseEvent.ctrlKey) then
		self.selectMode = true
		mouseEvent.ctrlKey = false
		LM_SelectPoints:OnMouseDown(moho, mouseEvent)
		return
	end

	moho.document:PrepUndo(moho.drawingLayer)
	moho.document:SetDirty()

	self.selID = -1
	self.selList = MOHO.SelectedPointList(mesh)
	self.numSel = #self.selList

	if (self.numSel < 2) then -- work with only the closest selection
		-- find the closest point here
		self.selID = mesh:ClosestPoint(mouseEvent.startVec)
		if (self.selID >= 0) then
			self.numSel = 1
			mesh:SelectNone()
			local pt = mesh:Point(self.selID)
			pt.fSelected = true
			moho:UpdateSelectedChannels()
		end
	end

	if (self.numSel == 1) then
		local pt = mesh:Point(self.selID)
		pt.fColorStrength:SetValue(moho.drawingLayerFrame, pt.fColorStrength.value)
	else
		for i, pt in ipairs(self.selList) do
			pt.fColorStrength:SetValue(moho.drawingLayerFrame, pt.fColorStrength.value)
		end
	end

	self.savedVal = 0
	moho.drawingLayer:UpdateCurFrame()
	mouseEvent.view:DrawMe()
end

function LM_ColorPoints:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (self.selectMode) then
		mouseEvent.ctrlKey = false
		LM_SelectPoints:OnMouseMoved(moho, mouseEvent)
		return
	end

	local newVal = 2.0 * (mouseEvent.pt.x - mouseEvent.startPt.x) / mouseEvent.view:Graphics():Width()

	if (self.numSel == 1) then
		local pt = mesh:Point(self.selID)
		local strength = pt.fColorStrength.value - self.savedVal + newVal
		strength = LM.Clamp(strength, self.MIN_STRENGTH, self.MAX_STRENGTH)
		pt.fColorStrength:SetValue(moho.drawingLayerFrame, strength)
	else
		for i, pt in ipairs(self.selList) do
			local strength = pt.fColorStrength.value - self.savedVal + newVal
			strength = LM.Clamp(strength, self.MIN_STRENGTH, self.MAX_STRENGTH)
			pt.fColorStrength:SetValue(moho.drawingLayerFrame, strength)
		end
	end

	self.savedVal = newVal
	moho.drawingLayer:UpdateCurFrame()
	mouseEvent.view:DrawMe()
end

function LM_ColorPoints:OnMouseUp(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (self.selectMode) then
		mouseEvent.ctrlKey = false
		LM_SelectPoints:OnMouseUp(moho, mouseEvent)
		self.selectMode = false
		if (mouseEvent.pt.x == mouseEvent.startPt.x and mouseEvent.pt.y == mouseEvent.startPt.y) then
			mouseEvent.shiftKey = false
			mouseEvent.ctrlKey = false
			mouseEvent.altKey = false
			LM_SelectPoints:SingleClickSelect(moho, mouseEvent, false, true)
		end
		mouseEvent.view:DrawMe()
		return
	end

	moho.drawingLayer:UpdateCurFrame()
	moho:NewKeyframe(CHANNEL_POINTSTRENGTH)
	self.selList = nil
end

function LM_ColorPoints:OnKeyDown(moho, keyEvent)
	LM_SelectPoints:OnKeyDown(moho, keyEvent)
end

function LM_ColorPoints:DrawMe(moho, view)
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

LM_ColorPoints.STRENGTH = MOHO.MSG_BASE
LM_ColorPoints.COLOR = MOHO.MSG_BASE + 1
LM_ColorPoints.BEGIN_COLOR = MOHO.MSG_BASE + 2
LM_ColorPoints.END_COLOR = MOHO.MSG_BASE + 3
LM_ColorPoints.CLEAR = MOHO.MSG_BASE + 4
LM_ColorPoints.DUMMY = MOHO.MSG_BASE + 5
LM_ColorPoints.SELECTITEM = MOHO.MSG_BASE + 6

function LM_ColorPoints:DoLayout(moho, layout)
	self.menu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/ColorPoints/SelectGroup=Select Group"))

	self.popup = LM.GUI.PopupMenu(128, false)
	self.popup:SetMenu(self.menu)
	layout:AddChild(self.popup)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ColorPoints/ColorStrength=Color strength:")))
	self.strengthText = LM.GUI.TextControl(0, "00.0000", self.STRENGTH, LM.GUI.FIELD_UFLOAT)
	self.strengthText:SetWheelInc(0.01)
	layout:AddChild(self.strengthText)

	self.colorSwatch = LM.GUI.ShortColorSwatch(true, self.COLOR)
	self.colorSwatch:SetConstantMessages(true)
	self.colorSwatch:SetModalMessages(self.BEGIN_COLOR, self.END_COLOR)
	layout:AddChild(self.colorSwatch)
	self.editingColor = false

	layout:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/ColorPoints/Clear=Clear"), self.CLEAR))
end

function LM_ColorPoints:UpdateWidgets(moho)
	if (moho:CurrentTool() ~= "LM_ColorPoints") then
		return -- this could get called when doing a double-tap on a multitouch Wacom device with a different active tool
	end

	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	MOHO.BuildGroupMenu(self.menu, mesh, self.SELECTITEM, self.DUMMY)

	local strength = 0
	local count = 0
	local selList = MOHO.SelectedPointList(mesh)
	local cv = LM.ColorVector:new_local()

	cv:Set(0, 0, 0, 0)
	for i, pt in ipairs(selList) do
		strength = strength + pt.fColorStrength:GetValue(moho.drawingLayerFrame)
		local ptCol = pt.fColor:GetValue(moho.drawingLayerFrame)
		cv.r = cv.r + ptCol.r
		cv.g = cv.g + ptCol.g
		cv.b = cv.b + ptCol.b
		cv.a = cv.a + ptCol.a
		count = count + 1
	end
	if (count < 1) then
		self.strengthText:SetValue("")
		self.colorSwatch:SetValue(cv:AsColorStruct())
	else
		strength = strength / count
		self.strengthText:SetValue(strength)
		cv.r = cv.r / count
		cv.g = cv.g / count
		cv.b = cv.b / count
		cv.a = cv.a / count
		self.colorSwatch:SetValue(cv:AsColorStruct())
	end
end

function LM_ColorPoints:HandleMessage(moho, view, msg)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (msg == self.STRENGTH) then
		moho.document:PrepUndo(moho.drawingLayer)
		moho.document:SetDirty()
	
		local strength = self.strengthText:FloatValue()
		strength = LM.Clamp(strength, self.MIN_STRENGTH, self.MAX_STRENGTH)
		for i = 0, mesh:CountPoints() - 1 do
			local pt = mesh:Point(i)
			if (pt.fSelected) then
				pt.fColorStrength:SetValue(moho.drawingLayerFrame, strength)
			end
		end
		moho:NewKeyframe(CHANNEL_POINTSTRENGTH)
		moho:UpdateUI()
	elseif (msg == self.COLOR) then
		if (not self.editingColor) then
			moho.document:PrepUndo(moho.drawingLayer)
			moho.document:SetDirty()
		end
	
		local ptCol = self.colorSwatch:Value()
		for i = 0, mesh:CountPoints() - 1 do
			local pt = mesh:Point(i)
			if (pt.fSelected) then
				pt.fColored = true
				pt.fColor:SetValue(moho.drawingLayerFrame, ptCol)
			end
		end
		if (not self.editingColor) then
			moho:NewKeyframe(CHANNEL_POINTCOL)
			moho:UpdateUI()
		end
	elseif (msg == self.BEGIN_COLOR) then
		self.editingColor = true
		self.coloredTable = {}
		for i = 0, mesh:CountPoints() - 1 do
			local pt = mesh:Point(i)
			if (pt.fSelected) then
				local ptCol = LM.rgb_color:new_local()
				ptCol.r = pt.fColor.value.r
				ptCol.g = pt.fColor.value.g
				ptCol.b = pt.fColor.value.b
				ptCol.a = pt.fColor.value.a
				table.insert(self.coloredTable, {pt.fColored, ptCol, pt.fColor:HasKey(moho.drawingLayerFrame)})
			end
		end
		self:HandleMessage(moho, view, self.COLOR)
	elseif (msg == self.END_COLOR) then
		self.editingColor = false
		local tableID = 1
		for i = 0, mesh:CountPoints() - 1 do
			local pt = mesh:Point(i)
			if (pt.fSelected) then
				pt.fColored = self.coloredTable[tableID][1]
				pt.fColor:SetValue(moho.drawingLayerFrame, self.coloredTable[tableID][2])
				if (not self.coloredTable[tableID][3]) then
					pt.fColor:DeleteKey(moho.drawingLayerFrame)
				end
				tableID = tableID + 1
			end
		end
		self.coloredTable = {}
	elseif (msg == self.CLEAR) then
		moho.document:PrepUndo(moho.drawingLayer)
		moho.document:SetDirty()
		for i = 0, mesh:CountPoints() - 1 do
			local pt = mesh:Point(i)
			if (pt.fSelected) then
				pt.fColored = false
				pt.fColor:Clear(0)
			end
		end
		moho:UpdateUI()
	elseif (msg >= self.SELECTITEM) then
		mesh:SelectNone()
		local i = msg - self.SELECTITEM
		local name = mesh:Group(i):Name()
		mesh:SelectGroup(name)
		moho:UpdateUI()
	end
end
