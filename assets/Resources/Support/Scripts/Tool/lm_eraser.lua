-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_Eraser"

-- **************************************************
-- General information about this script
-- **************************************************

LM_Eraser = {}

LM_Eraser.BASE_STR = 2145

function LM_Eraser:Name()
	return "Eraser"
end

function LM_Eraser:Version()
	return "10.0"
end

function LM_Eraser:Description()
	return MOHO.Localize("/Scripts/Tool/Eraser/Description=Draw on top of selected shapes to erase parts of them (hold <cmd/ctrl> to select a shape)")
end

function LM_Eraser:Creator()
	return "Lost Marble LLC"
end

function LM_Eraser:UILabel()
	return(MOHO.Localize("/Scripts/Tool/Eraser/Eraser=Eraser"))
end

function LM_Eraser:LoadPrefs(prefs)
	--self.eraserRadius = prefs:GetFloat("LM_Eraser.eraserRadius", 0.25)
end

function LM_Eraser:SavePrefs(prefs)
	--prefs:SetFloat("LM_Eraser.eraserRadius", self.eraserRadius)
end

function LM_Eraser:NonDragMouseMove()
	return true -- Call MouseMoved() even if the mouse button is not down
end

function LM_Eraser:ResetPrefs()
	LM_Brush.eraserRadius = 0.25
	LM_Brush.usePenPressure = true
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_Eraser.dragging = false
LM_Eraser.selectMode = false
LM_Eraser.incomingCtrlKey = false
LM_Eraser.startingSelectedFillShapes = 0
LM_Eraser.mergeStrokes = false

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_Eraser:IsEnabled(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	if (self.dragging) then
		return true
	end
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	if (mesh:CountShapes() < 1) then
		return false
	end
	return true
end

function LM_Eraser:IsRelevant(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_Eraser:HideConstructionCurves(moho)
	return true
end

function LM_Eraser:OnMouseDown(moho, mouseEvent)
	self.incomingCtrlKey = mouseEvent.ctrlKey
	self.startingSelectedFillShapes = moho:CountSelectedFilledShapes()
	self.mergeStrokes = LM_Brush.mergeStrokes
	self.selectMode = false
	-- In previous versions, the eraser would only operate on selected shapes.
	-- If none were selected, we would go into selection mode so that the user would select the first shape they hit.
	-- We no longer do this - the tool operates on all shapes it encounters.
	-- if (mouseEvent.ctrlKey or (self.startingSelectedFillShapes < 1 and not mouseEvent.altKey)) then
	-- 	self.selectMode = true
	-- end
	self.dragging = true
	if (self.selectMode) then
		mouseEvent.ctrlKey = false
		LM_SelectShape:OnMouseDown(moho, mouseEvent)
		if (not self.incomingCtrlKey and moho:CountSelectedFilledShapes() > 0) then
			LM_SelectShape:OnMouseUp(moho, mouseEvent)
			moho:UpdateUI()
			moho:PurgeTracingImage()
			self.selectMode = false
		end
	end
	if (not self.selectMode) then
		mouseEvent.ctrlKey = true
		if (self.startingSelectedFillShapes > 0) then
			LM_Brush.mergeStrokes = true
		else
			LM_Brush.mergeStrokes = false
		end
		LM_Brush.eraseMode = true
		LM_Brush:OnMouseDown(moho, mouseEvent)
		LM_Brush.eraseMode = false
	end
end

function LM_Eraser:OnMouseMoved(moho, mouseEvent)
	if (self.selectMode) then
		mouseEvent.ctrlKey = false
		LM_SelectShape:OnMouseMoved(moho, mouseEvent)
		if (not self.incomingCtrlKey and moho:CountSelectedFilledShapes() > 0) then
			LM_SelectShape:OnMouseUp(moho, mouseEvent)
			moho:UpdateUI()
			moho:PurgeTracingImage()
			self.selectMode = false
			mouseEvent.ctrlKey = true
			if (self.startingSelectedFillShapes > 0) then
				LM_Brush.mergeStrokes = true
			else
				LM_Brush.mergeStrokes = false
			end
			LM_Brush.eraseMode = true
			LM_Brush:OnMouseDown(moho, mouseEvent)
			LM_Brush.eraseMode = false
		end
	end
	if (not self.selectMode) then
		mouseEvent.ctrlKey = true
		LM_Brush.eraseMode = true
		LM_Brush:OnMouseMoved(moho, mouseEvent)
		LM_Brush.eraseMode = false
	end
end

function LM_Eraser:OnMouseUp(moho, mouseEvent)
	if (self.selectMode) then
		mouseEvent.ctrlKey = false
		LM_SelectShape:OnMouseUp(moho, mouseEvent)
		moho:UpdateUI()
		moho:PurgeTracingImage()
	else
		mouseEvent.ctrlKey = true
		LM_Brush.eraseMode = true
		LM_Brush:OnMouseUp(moho, mouseEvent)
		LM_Brush.eraseMode = false
	end
	self.dragging = false
	self.selectMode = false
	self.incomingCtrlKey = false
	self.startingSelectedFillShapes = 0
	LM_Brush.mergeStrokes = self.mergeStrokes
end

function LM_Eraser:OnKeyDown(moho, keyEvent)
	LM_Brush.eraseMode = true
	LM_SelectPoints:OnKeyDown(moho, keyEvent)
	LM_Brush.eraseMode = false
end

function LM_Eraser:DrawMe(moho, view)
	if (not self.selectMode) then
		local savedEraseMode = LM_Brush.eraseMode
		LM_Brush.eraseMode = true
		LM_Brush:DrawMe(moho, view)
		LM_Brush.eraseMode = savedEraseMode
	end
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_Eraser.CHANGE = MOHO.MSG_BASE
LM_Eraser.RESET = MOHO.MSG_BASE + 1

function LM_Eraser:DoLayout(moho, layout)
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Eraser/EraserRadius=Eraser radius")))
	self.radius = LM.GUI.TextControl(0, "0000", self.CHANGE, LM.GUI.FIELD_UFLOAT)
	self.radius:SetWheelInc(0.1)
	layout:AddChild(self.radius)
	self.pressureCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Brush/UsePenPressure=Use pen pressure"), self.CHANGE)
	layout:AddChild(self.pressureCheck)
end

function LM_Eraser:UpdateWidgets(moho)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	self.radius:SetValue(LM_Brush.eraserRadius)
	self.pressureCheck:SetValue(LM_Brush.usePenPressure)
end

function LM_Eraser:HandleMessage(moho, view, msg)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (msg == self.RESET) then
		LM_Brush.eraserRadius = 0.25
		moho:UpdateUI()
	elseif (msg == self.CHANGE) then
		LM_Brush.eraserRadius = self.radius:FloatValue()
		LM_Brush.eraserRadius = LM.Clamp(LM_Brush.eraserRadius, LM_Brush.minBrushSize, 100)
		self.radius:SetValue(LM_Brush.eraserRadius)
		LM_Brush.usePenPressure = self.pressureCheck:Value()
	end
end
