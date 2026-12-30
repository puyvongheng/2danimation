-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_ScatterBrush"

-- **************************************************
-- General information about this script
-- **************************************************

LM_ScatterBrush = {}

LM_ScatterBrush.BASE_STR = 2105

function LM_ScatterBrush:Name()
	return "Scatter Brush"
end

function LM_ScatterBrush:Version()
	return "6.0"
end

function LM_ScatterBrush:Description()
	return MOHO.Localize("/Scripts/Tool/ScatterBrush/Description=Click and drag to create semi-random symbols")
end

function LM_ScatterBrush:Creator()
	return "Lost Marble LLC"
end

function LM_ScatterBrush:UILabel()
	return(MOHO.Localize("/Scripts/Tool/ScatterBrush/ScatterBrush=Scatter Brush"))
end

function LM_ScatterBrush:LoadPrefs(prefs)
	self.objectSpacing = prefs:GetFloat("LM_ScatterBrush.objectSpacing", 1)
	self.flipX = prefs:GetBool("LM_ScatterBrush.flipX", false)
	self.flipY = prefs:GetBool("LM_ScatterBrush.flipY", false)
	self.minWidth = prefs:GetFloat("LM_ScatterBrush.minWidth", 16)
	self.maxWidth = prefs:GetFloat("LM_ScatterBrush.maxWidth", 32)
	self.angleJitter = prefs:GetFloat("LM_ScatterBrush.angleJitter", 90)
	self.fillColorJitter = prefs:GetFloat("LM_ScatterBrush.fillColorJitter", 50)
	self.strokeColorJitter = prefs:GetFloat("LM_ScatterBrush.strokeColorJitter", 50)
end

function LM_ScatterBrush:SavePrefs(prefs)
	prefs:SetFloat("LM_ScatterBrush.objectSpacing", self.objectSpacing)
	prefs:SetBool("LM_ScatterBrush.flipX", self.flipX)
	prefs:SetBool("LM_ScatterBrush.flipY", self.flipY)
	prefs:SetFloat("LM_ScatterBrush.minWidth", self.minWidth)
	prefs:SetFloat("LM_ScatterBrush.maxWidth", self.maxWidth)
	prefs:SetFloat("LM_ScatterBrush.angleJitter", self.angleJitter)
	prefs:SetFloat("LM_ScatterBrush.fillColorJitter", self.fillColorJitter)
	prefs:SetFloat("LM_ScatterBrush.strokeColorJitter", self.strokeColorJitter)
end

function LM_ScatterBrush:ResetPrefs()
	self.objectSpacing = 1
	self.flipX = false
	self.flipY = false
	self.minWidth = 16
	self.maxWidth = 32
	self.angleJitter = 90
	self.fillColorJitter = 50
	self.strokeColorJitter = 50
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_ScatterBrush.startingPoint = 0
LM_ScatterBrush.objectWidth = 0
LM_ScatterBrush.previousVec = LM.Vector2:new_local()
LM_ScatterBrush.docsLoaded = false
LM_ScatterBrush.doc = nil
LM_ScatterBrush.docList = {}
LM_ScatterBrush.randomseed = LM.Round(math.random() * 1000000)

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_ScatterBrush:IsEnabled(moho)
	if (not self.docsLoaded) then
		local scatterDir = moho:AppDir(false) .. '/Scatter Brushes/'
		moho:BeginFileListing(scatterDir)
		local fileName = moho:GetNextFile()
		while fileName ~= nil do
			local docPath = scatterDir .. fileName
			self:LoadDocument(moho, docPath)
			fileName = moho:GetNextFile()
		end
		local scatterDir = moho:AppDir(true) .. '/Scatter Brushes/'
		moho:BeginFileListing(scatterDir)
		local fileName = moho:GetNextFile()
		while fileName ~= nil do
			local docPath = scatterDir .. fileName
			self:LoadDocument(moho, docPath)
			fileName = moho:GetNextFile()
		end
		local scatterDir = moho:UserAppDir()
		if (scatterDir ~= "") then
			scatterDir = scatterDir .. '/Scatter Brushes/'
			moho:BeginFileListing(scatterDir)
			local fileName = moho:GetNextFile()
			while fileName ~= nil do
				local docPath = scatterDir .. fileName
				self:LoadDocument(moho, docPath)
				fileName = moho:GetNextFile()
			end
		end
		self.docsLoaded = true
	end
	if (moho:DisableDrawingTools()) then
		return false
	end
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	if (moho.drawingLayer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	if ((not moho:IsPasteable()) and self.doc == nil) then
		return false
	end
	return true
end

function LM_ScatterBrush:IsRelevant(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_ScatterBrush:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformPoints:OnInputDeviceEvent(moho, deviceEvent)
end

function LM_ScatterBrush:HideConstructionCurves(moho)
	return true
end

function LM_ScatterBrush:OnMouseDown(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	moho.document:PrepUndo(moho.drawingLayer)
	moho.document:SetDirty()

	mesh:SelectNone()
	self.startingPoint = mesh:CountPoints()
	self.previousVec:Set(mouseEvent.drawingVec)

	self:PlaceObject(moho, mouseEvent)
	mouseEvent.view:DrawMe()
end

function LM_ScatterBrush:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	-- test if the mouse has moved far enough for a new point
	local d = (mouseEvent.drawingVec - self.previousVec):Mag()
	if (d > self.objectWidth * self.objectSpacing * 2) then -- add a new point
		self.previousVec:Set(mouseEvent.drawingVec)
		self:PlaceObject(moho, mouseEvent)
	end
	mouseEvent.view:DrawMe()
end

function LM_ScatterBrush:OnMouseUp(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	-- select the new points that were created
	for i = self.startingPoint, mesh:CountPoints() - 1 do
		mesh:Point(i).fSelected = true
	end

	moho:UpdateUI()
end

function LM_ScatterBrush:OnKeyDown(moho, keyEvent)
	LM_SelectPoints:OnKeyDown(moho, keyEvent)
end

function LM_ScatterBrush:PlaceObject(moho, mouseEvent)
	math.randomseed(self.randomseed)
	self.randomseed = LM.Round(math.random() * 1000000)

	local mesh = moho:DrawingMesh()
	local numPts = mesh:CountPoints()
	local numShapes = mesh:CountShapes()
	local center = LM.Vector2:new_local()
	local objWidth = LM.Lerp(math.random(), self.minWidth, self.maxWidth)
	if (mouseEvent.penPressure > 0) then
		objWidth = LM.Lerp(mouseEvent.penPressure, self.minWidth, self.maxWidth)
	end
	objWidth = moho:PixelToDoc(objWidth)

	if (self.doc) then
		local layer = self.doc:Layer(math.random(0, self.doc:CountLayers() - 1))
		local vectorLayer = moho:LayerAsVector(layer)
		if (vectorLayer ~= nil) then
			local mesh = vectorLayer:Mesh()
			mesh:SelectAll()
			moho:CopyAlternate(mesh)
			moho:PasteAlternate()
		end
	else
		moho:Paste()
	end
	for i = numPts, mesh:CountPoints() - 1 do
		center = center + mesh:Point(i).fPos
	end
	center = center / (mesh:CountPoints() - numPts)

	-- pass 1 through the points - determine the object's size
	self.objectWidth = 0
	for i = numPts, mesh:CountPoints() - 1 do
		local vecMag = (mesh:Point(i).fPos - center):SquaredMag()
		if (vecMag > self.objectWidth) then
			self.objectWidth = vecMag
		end
	end
	self.objectWidth = math.sqrt(self.objectWidth) * 2

	-- pass 2 through the points - scale and rotate the object
	local lineScale = 2 * (objWidth / self.objectWidth)
	local scaleX = 2 * (objWidth / self.objectWidth)
	local scaleY = scaleX
	if (self.flipX and math.random() > 0.5) then
		scaleX = -scaleX
	end
	if (self.flipY and math.random() > 0.5) then
		scaleY = -scaleY
	end
	local angle = -math.rad(self.angleJitter) / 2 + math.random() * math.rad(self.angleJitter)
	local keyShift = 0
	if (mesh:CountPoints() > 0) then
		for i = numPts, mesh:CountPoints() - 1 do
			local point = mesh:Point(i)
			if (point.fAnimPos:CountKeys() > 1) then
				local lastWhen = point.fAnimPos:GetKeyWhen(point.fAnimPos:CountKeys() - 1)
				if (lastWhen > keyShift) then
					keyShift = lastWhen
				end
			end
		end
		if (keyShift > 0) then
			keyShift = -keyShift - math.random(0, keyShift)
		end
	end
	for i = numPts, mesh:CountPoints() - 1 do
		local point = mesh:Point(i)
		for id = 0, point.fAnimPos:CountKeys() - 1 do
			local ptFrame = point.fAnimPos:GetKeyWhen(id)
			local vec = point.fAnimPos:GetValue(ptFrame) - center
			vec.x = vec.x * scaleX
			vec.y = vec.y * scaleY
			vec:Rotate(angle)
			point.fAnimPos:SetValue(ptFrame, vec + mouseEvent.drawingVec)
		end
		if (keyShift ~= 0) then
			local interp = MOHO.InterpSetting:new_local()
			point.fAnimPos:GetKeyInterpByID(point.fAnimPos:CountKeys() - 1, interp)
			interp.interpMode = MOHO.INTERP_CYCLE
			interp.val1 = point.fAnimPos:GetKeyWhen(point.fAnimPos:CountKeys() - 1) - 1
			if (interp.val1 < 1) then
				interp.val1 = 1
			end
			interp.val2 = -1
			point.fAnimPos:SetKeyInterpByID(point.fAnimPos:CountKeys() - 1, interp)
			for id = 0, point.fAnimPos:CountKeys() - 1 do
				point.fAnimPos:SetKeyWhen(id, point.fAnimPos:GetKeyWhen(id) + keyShift)
			end
			if (point.fWidth:CountKeys() > 1) then
				point.fWidth:GetKeyInterpByID(point.fWidth:CountKeys() - 1, interp)
				interp.interpMode = MOHO.INTERP_CYCLE
				interp.val1 = point.fWidth:GetKeyWhen(point.fWidth:CountKeys() - 1) - 1
				if (interp.val1 < 1) then
					interp.val1 = 1
				end
				interp.val2 = -1
				point.fWidth:SetKeyInterpByID(point.fWidth:CountKeys() - 1, interp)
				for id = 0, point.fWidth:CountKeys() - 1 do
					point.fWidth:SetKeyWhen(id, point.fWidth:GetKeyWhen(id) + keyShift)
				end
			end
			for curveID = 0, point:CountCurves() - 1 do
				local curve = nil
				local ptPos = -1
				curve, ptPos = point:Curve(curveID, ptPos)
				local curvature = curve:Curvature(ptPos)
				if (curvature:CountKeys() > 1) then
					curvature:GetKeyInterpByID(curvature:CountKeys() - 1, interp)
					interp.interpMode = MOHO.INTERP_CYCLE
					interp.val1 = curvature:GetKeyWhen(curvature:CountKeys() - 1) - 1
					if (interp.val1 < 1) then
						interp.val1 = 1
					end
					interp.val2 = -1
					curvature:SetKeyInterpByID(curvature:CountKeys() - 1, interp)
					for id = 0, curvature:CountKeys() - 1 do
						curvature:SetKeyWhen(id, curvature:GetKeyWhen(id) + keyShift)
					end
				end
			end
		end
		point.fPos:Set(point.fAnimPos:GetValue(moho.drawingLayerFrame))
	end
	self.objectWidth = objWidth

	-- Jitter the colors
	for i = numShapes, mesh:CountShapes() - 1 do
		local shape = mesh:Shape(i)
		shape.fMyStyle.fLineWidth = shape.fMyStyle.fLineWidth * lineScale
		if (self.fillColorJitter > 0.5) then
			local tempCol = 0
			local jit = LM.Lerp(math.random(), 1 / (1 + self.fillColorJitter / 100), 1 + self.fillColorJitter / 100)
	
			tempCol = shape.fMyStyle.fFillCol.value.r * jit
			if (tempCol > 255) then
				tempCol = 255
			end
			shape.fMyStyle.fFillCol.value.r = tempCol
			tempCol = shape.fMyStyle.fFillCol.value.g * jit
			if (tempCol > 255) then
				tempCol = 255
			end
			shape.fMyStyle.fFillCol.value.g = tempCol
			tempCol = shape.fMyStyle.fFillCol.value.b * jit
			if (tempCol > 255) then
				tempCol = 255
			end
			shape.fMyStyle.fFillCol.value.b = tempCol
			shape.fMyStyle.fFillCol:SetValue(moho.drawingLayerFrame, shape.fMyStyle.fFillCol.value)
		end
		
		if (self.strokeColorJitter > 0.5) then
			local tempCol = 0
			local jit = LM.Lerp(math.random(), 1 / (1 + self.strokeColorJitter / 100), 1 + self.strokeColorJitter / 100)
	
			tempCol = shape.fMyStyle.fLineCol.value.r * jit
			if (tempCol > 255) then
				tempCol = 255
			end
			shape.fMyStyle.fLineCol.value.r = tempCol
			tempCol = shape.fMyStyle.fLineCol.value.g * jit
			if (tempCol > 255) then
				tempCol = 255
			end
			shape.fMyStyle.fLineCol.value.g = tempCol
			tempCol = shape.fMyStyle.fLineCol.value.b * jit
			if (tempCol > 255) then
				tempCol = 255
			end
			shape.fMyStyle.fLineCol.value.b = tempCol
			shape.fMyStyle.fLineCol:SetValue(moho.drawingLayerFrame, shape.fMyStyle.fLineCol.value)
		end
	end
end

function LM_ScatterBrush:LoadDocument(moho, docPath)
	local doc = moho:LoadDocument(docPath)
	if (doc ~= nil) then
		table.insert(self.docList, doc)
		if (self.doc == nil) then
			self.doc = doc
		end
	end
end

-- **************************************************
-- Freehand dialog
-- **************************************************

local LM_ScatterBrushDialog = {}

function LM_ScatterBrushDialog:new()
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Tool/ScatterBrush/ScatterBrushOptions=Scatter Brush Options"), LM_ScatterBrushDialog)
	local l = d:GetLayout()

	l:PushH()
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ScatterBrush/AngleJitter=Angle jitter")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ScatterBrush/Spacing=Spacing")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ScatterBrush/ColorJitter=Fill color jitter")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ScatterBrush/StrokeColorJitter=Stroke color jitter")), LM.GUI.ALIGN_LEFT)
		l:Pop()
		l:PushV()
			d.angleText = LM.GUI.TextControl(0, "00.000", 0, LM.GUI.FIELD_UFLOAT)
			d.angleText:SetWheelInc(5)
			l:AddChild(d.angleText, LM.GUI.ALIGN_LEFT)
			d.spacingText = LM.GUI.TextControl(0, "00.000", 0, LM.GUI.FIELD_UFLOAT)
			l:AddChild(d.spacingText, LM.GUI.ALIGN_LEFT)
			d.fillColorText = LM.GUI.TextControl(0, "00.000", 0, LM.GUI.FIELD_UFLOAT)
			d.fillColorText:SetWheelInc(5)
			l:AddChild(d.fillColorText, LM.GUI.ALIGN_LEFT)
			d.strokeColorText = LM.GUI.TextControl(0, "00.000", 0, LM.GUI.FIELD_UFLOAT)
			d.strokeColorText:SetWheelInc(5)
			l:AddChild(d.strokeColorText, LM.GUI.ALIGN_LEFT)
		l:Pop()
	l:Pop()

	d.flipXCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/ScatterBrush/FlipX=Flip X"))
	l:AddChild(d.flipXCheck, LM.GUI.ALIGN_LEFT)

	d.flipYCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/ScatterBrush/FlipY=Flip Y"))
	l:AddChild(d.flipYCheck, LM.GUI.ALIGN_LEFT)

	l:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/ScatterBrush/Reset=Reset"), LM_ScatterBrush.RESET))

	return d
end

function LM_ScatterBrushDialog:UpdateWidgets()
	self.angleText:SetValue(LM_ScatterBrush.angleJitter)
	self.spacingText:SetValue(LM_ScatterBrush.objectSpacing)
	self.fillColorText:SetValue(LM_ScatterBrush.fillColorJitter)
	self.strokeColorText:SetValue(LM_ScatterBrush.strokeColorJitter)
	self.flipXCheck:SetValue(LM_ScatterBrush.flipX)
	self.flipYCheck:SetValue(LM_ScatterBrush.flipY)
end

function LM_ScatterBrushDialog:OnValidate()
	local b = true
	if (not self:Validate(self.angleText, 0, 360)) then
		b = false
	end
	if (not self:Validate(self.spacingText, 0, 100)) then
		b = false
	end
	if (not self:Validate(self.fillColorText, 0, 100)) then
		b = false
	end
	if (not self:Validate(self.strokeColorText, 0, 100)) then
		b = false
	end
	return b
end

function LM_ScatterBrushDialog:OnOK()
	LM_ScatterBrush.angleJitter = self.angleText:FloatValue()
	LM_ScatterBrush.objectSpacing = self.spacingText:FloatValue()
	LM_ScatterBrush.fillColorJitter = self.fillColorText:FloatValue()
	LM_ScatterBrush.strokeColorJitter = self.strokeColorText:FloatValue()
	LM_ScatterBrush.flipX = self.flipXCheck:Value()
	LM_ScatterBrush.flipY = self.flipYCheck:Value()
end

function LM_ScatterBrushDialog:HandleMessage(msg)
	if (msg == LM_ScatterBrush.RESET) then
		LM_ScatterBrush.objectSpacing = 1
		LM_ScatterBrush.flipX = false
		LM_ScatterBrush.flipY = false
		LM_ScatterBrush.angleJitter = 90
		LM_ScatterBrush.fillColorJitter = 50
		LM_ScatterBrush.strokeColorJitter = 50
		self:UpdateWidgets()
	end
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_ScatterBrush.CHANGE = MOHO.MSG_BASE
LM_ScatterBrush.RESET = MOHO.MSG_BASE + 1
LM_ScatterBrush.SELECTCOPY = MOHO.MSG_BASE + 2
LM_ScatterBrush.SELECTBRUSH = MOHO.MSG_BASE + 3
LM_ScatterBrush.objectSpacing = 1
LM_ScatterBrush.flipX = false
LM_ScatterBrush.flipY = false
LM_ScatterBrush.minWidth = 16
LM_ScatterBrush.maxWidth = 32
LM_ScatterBrush.angleJitter = 90
LM_ScatterBrush.fillColorJitter = 50
LM_ScatterBrush.strokeColorJitter = 50

function LM_ScatterBrush:DoLayout(moho, layout)
	self.dlog = LM_ScatterBrushDialog:new()
	self.optionsPopup = LM.GUI.PopupDialog(MOHO.Localize("/Scripts/Tool/ScatterBrush/ScatterBrushOptions=Scatter Brush Options"))
	self.optionsPopup:SetDialog(self.dlog)
	layout:AddChild(self.optionsPopup)

	self.menu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/ScatterBrush/SelectBrush=Select Brush"))
	for i, doc in ipairs(self.docList) do
		self.menu:AddItem(doc:Name(), 0, self.SELECTBRUSH + i)
	end
	self.menu:AddItem(nil, 0, 0)
	self.menu:AddItem(MOHO.Localize("/Scripts/Tool/ScatterBrush/UseClipboard=Use Clipboard"), 0, self.SELECTCOPY)

	self.popup = LM.GUI.PopupMenu(180, true)
	self.popup:SetMenu(self.menu)
	layout:AddChild(self.popup)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ScatterBrush/MinWidth=Min width:")))
	self.minText = LM.GUI.TextControl(0, "00.000", self.CHANGE, LM.GUI.FIELD_UFLOAT)
	self.minText:SetUnits(LM.GUI.UNIT_PIXELS)
	self.minText:SetWheelInc(1)
	layout:AddChild(self.minText, LM.GUI.ALIGN_LEFT)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ScatterBrush/MaxWidth=Max width:")))
	self.maxText = LM.GUI.TextControl(0, "00.000", self.CHANGE, LM.GUI.FIELD_UFLOAT)
	self.maxText:SetUnits(LM.GUI.UNIT_PIXELS)
	self.maxText:SetWheelInc(1)
	layout:AddChild(self.maxText, LM.GUI.ALIGN_LEFT)
end

function LM_ScatterBrush:UpdateWidgets(moho)
	if (moho:CurrentTool() ~= "LM_ScatterBrush") then
		return
	end

	self.menu:UncheckAll()
	self.menu:SetEnabled(self.SELECTCOPY, moho:IsPasteable())
	if (self.doc == nil) then
		self.menu:SetChecked(self.SELECTCOPY, true)
	else
		self.menu:SetCheckedLabel(self.doc:Name(), true)
	end
	self.popup:Redraw()
	self.minText:SetValue(self.minWidth)
	self.maxText:SetValue(self.maxWidth)
end

function LM_ScatterBrush:HandleMessage(moho, view, msg)
	if (msg == self.CHANGE) then
		self.minWidth = self.minText:FloatValue()
		self.minWidth = LM.Clamp(self.minWidth, 0, 256)
		self.maxWidth = self.maxText:FloatValue()
		self.maxWidth = LM.Clamp(self.maxWidth, self.minWidth, 256)
	elseif (msg == self.SELECTCOPY) then
		self.doc = nil
	elseif (msg >= self.SELECTBRUSH) then
		self.doc = self.docList[msg - self.SELECTBRUSH]
	end
end
