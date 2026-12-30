-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_Shape"

-- **************************************************
-- General information about this script
-- **************************************************

LM_Shape = {}

LM_Shape.BASE_STR = 2225

function LM_Shape:Name()
	return "Draw Shape"
end

function LM_Shape:Version()
	return "6.0"
end

function LM_Shape:IsBeginnerScript()
	return true
end

function LM_Shape:Description()
	return MOHO.Localize("/Scripts/Tool/Shape/Description=Draw a shape (hold <shift> to constrain, <alt> to center)")
end

function LM_Shape:BeginnerDescription()
	return MOHO.Localize("/Scripts/Tool/Shape/BeginnerDescription=Select from Rectangle, Oval, Triangle, Star, Arrow, Spiral, and Grid in the Tool Options Bar above. Choose a color from the 'Style' window (Window > Style) and click and drag to create your shape in your selected color.")
end

function LM_Shape:BeginnerDisabledDescription()
	return MOHO.Localize("/Scripts/Tool/Shape/BeginnerDisabledDescription=A vector layer needs to be selected in the Layers window, and you need to be on Frame 0 in the Timeline to use this tool.")
end

function LM_Shape:Creator()
	return "Lost Marble LLC"
end

function LM_Shape:UILabel()
	return(MOHO.Localize("/Scripts/Tool/Shape/DrawShape=Draw Shape"))
end

function LM_Shape:LoadPrefs(prefs)
	self.autoFill = prefs:GetBool("LM_Shape.autoFill", true)
	self.autoOutline = prefs:GetBool("LM_Shape.autoOutline", true)
	self.shapeType = prefs:GetInt("LM_Shape.shapeType", self.RECTANGLE)
	self.gridCellsX = prefs:GetInt("LM_Shape.gridCellsX", 4)
	self.gridCellsY = prefs:GetInt("LM_Shape.gridCellsY", 4)
end

function LM_Shape:SavePrefs(prefs)
	prefs:SetBool("LM_Shape.autoFill", self.autoFill)
	prefs:SetBool("LM_Shape.autoOutline", self.autoOutline)
	prefs:SetInt("LM_Shape.shapeType", self.shapeType)
	prefs:SetInt("LM_Shape.gridCellsX", self.gridCellsX)
	prefs:SetInt("LM_Shape.gridCellsY", self.gridCellsY)
end

function LM_Shape:ResetPrefs()
	self.autoFill = true
	self.autoOutline = true
	self.shapeType = LM_Shape.RECTANGLE
	self.gridCellsX = 4
	self.gridCellsY = 4
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_Shape.dragging = false
LM_Shape.startVec = LM.Vector2:new_local()
LM_Shape.numSpiralPoints = 40
LM_Shape.maxSpiralAngle = math.rad(2000)--1440)
LM_Shape.spiralWidth = -1
LM_Shape.gridCellsX = 4
LM_Shape.gridCellsY = 4

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_Shape:IsEnabled(moho)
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
	return true
end

function LM_Shape:IsRelevant(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_Shape:OnMouseDown(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end
	self.dragging = true

	moho.document:PrepUndo(moho.drawingLayer)
	moho.document:SetDirty()
	mesh:SelectNone()

	if (self.shapeType == self.RECTANGLE) then
		self:OnMouseDown_Rectangle(moho, mouseEvent, mesh)
	elseif (self.shapeType == self.OVAL) then
		self:OnMouseDown_Oval(moho, mouseEvent, mesh)
	elseif (self.shapeType == self.TRIANGLE) then
		self:OnMouseDown_Triangle(moho, mouseEvent, mesh)
	elseif (self.shapeType == self.STAR) then
		self:OnMouseDown_Star(moho, mouseEvent, mesh)
	elseif (self.shapeType == self.ARROW) then
		self:OnMouseDown_Arrow(moho, mouseEvent, mesh)
	elseif (self.shapeType == self.SPIRAL) then
		self:OnMouseDown_Spiral(moho, mouseEvent, mesh)
	elseif (self.shapeType == self.GRID) then
		self:OnMouseDown_Grid(moho, mouseEvent, mesh)
	end

	mouseEvent.view:DrawMe()
end

function LM_Shape:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (self.shapeType == self.RECTANGLE) then
		self:OnMouseMoved_Rectangle(moho, mouseEvent, mesh)
	elseif (self.shapeType == self.OVAL) then
		self:OnMouseMoved_Oval(moho, mouseEvent, mesh)
	elseif (self.shapeType == self.TRIANGLE) then
		self:OnMouseMoved_Triangle(moho, mouseEvent, mesh)
	elseif (self.shapeType == self.STAR) then
		self:OnMouseMoved_Star(moho, mouseEvent, mesh)
	elseif (self.shapeType == self.ARROW) then
		self:OnMouseMoved_Arrow(moho, mouseEvent, mesh)
	elseif (self.shapeType == self.SPIRAL) then
		self:OnMouseMoved_Spiral(moho, mouseEvent, mesh)
	elseif (self.shapeType == self.GRID) then
		self:OnMouseMoved_Grid(moho, mouseEvent, mesh)
	end

	moho:AddPointKeyframe(0)
	mouseEvent.view:DrawMe()
end

function LM_Shape:OnMouseUp(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		self.dragging = false
		return
	end

	moho:AddPointKeyframe(0)
	moho:NewKeyframe(CHANNEL_POINT)
	moho:NewKeyframe(CHANNEL_CURVE)
	moho:UpdateSelectedChannels()
	moho:UpdateUI()
	
	self.dragging = false
end

function LM_Shape:OnKeyDown(moho, keyEvent)
	if (not self.dragging) then
		LM_SelectPoints:OnKeyDown(moho, keyEvent)
	end
end

function LM_Shape:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformPoints:OnInputDeviceEvent(moho, deviceEvent)
end

-- **************************************************
-- **************************************************
-- **************************************************

function LM_Shape:OnMouseDown_Rectangle(moho, mouseEvent, mesh)
	local n = mesh:CountPoints()

	self.startVec:Set(mouseEvent.drawingVec)
	if (moho.gridOn) then
		moho:SnapToGrid(self.startVec)
	end

	mesh:AddLonePoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)

	mesh:WeldPoints(n + 4, n, 0)

	mesh:Point(n):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 1):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 2):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 3):SetCurvature(MOHO.PEAKED, 0)

	mesh:SelectConnected()
	if (self.autoFill) then
		local shapeID = moho:CreateShape(true, false, 0)
		if (shapeID >= 0) then
			if (not self.autoOutline) then
				mesh:Shape(shapeID).fHasOutline = false
			end
		end
	elseif (self.autoOutline) then
		moho:CreateShape(false, false, 0)
	end
end

function LM_Shape:OnMouseMoved_Rectangle(moho, mouseEvent, mesh)
	local vec = LM.Vector2:new_local()
	vec:Set(mouseEvent.drawingVec)
	if (moho.gridOn) then
		moho:SnapToGrid(vec)
	end

	local x1 = self.startVec.x
	local x2 = vec.x
	local y1 = self.startVec.y
	local y2 = vec.y

	if (mouseEvent.shiftKey) then
		-- constrain width = height
		if (x2 > x1) then
			if (y2 > y1) then
				y2 = y1 + (x2 - x1)
			else
				y2 = y1 - (x2 - x1)
			end
		else
			if (y2 > y1) then
				y2 = y1 - (x2 - x1)
			else
				y2 = y1 + (x2 - x1)
			end
		end
	end
	if (mouseEvent.altKey) then
		-- draw from center point
		x1 = x1 - (x2 - x1)
		y1 = y1 - (y2 - y1)
	end

	local n = mesh:CountPoints()

	local pt = mesh:Point(n - 4)
	pt.fPos.x = x1
	pt.fPos.y = y1
	local pt = mesh:Point(n - 3)
	pt.fPos.x = x2
	pt.fPos.y = y1
	local pt = mesh:Point(n - 2)
	pt.fPos.x = x2
	pt.fPos.y = y2
	local pt = mesh:Point(n - 1)
	pt.fPos.x = x1
	pt.fPos.y = y2
end

-- **************************************************
-- **************************************************
-- **************************************************

function LM_Shape:OnMouseDown_Oval(moho, mouseEvent, mesh)
	local n = mesh:CountPoints()

	self.startVec:Set(mouseEvent.drawingVec)
	if (moho.gridOn) then
		moho:SnapToGrid(self.startVec)
	end

	mesh:AddLonePoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)

	mesh:WeldPoints(n + 4, n, 0)

	-- set all their curvatures appropriately (0.391379 is the magic number for a circle)
	mesh:Point(n):SetCurvature(0.391379, 0)
	mesh:Point(n + 1):SetCurvature(0.391379, 0)
	mesh:Point(n + 2):SetCurvature(0.391379, 0)
	mesh:Point(n + 3):SetCurvature(0.391379, 0)

	mesh:SelectConnected()
	if (LM_Shape.autoFill) then
		local shapeID = moho:CreateShape(true, false, 0)
		if (shapeID >= 0) then
			if (not LM_Shape.autoOutline) then
				mesh:Shape(shapeID).fHasOutline = false
			end
		end
	elseif (LM_Shape.autoOutline) then
		moho:CreateShape(false, false, 0)
	end
end

function LM_Shape:OnMouseMoved_Oval(moho, mouseEvent, mesh)
	local vec = LM.Vector2:new_local()
	vec:Set(mouseEvent.drawingVec)
	if (moho.gridOn) then
		moho:SnapToGrid(vec)
	end

	local x1 = self.startVec.x
	local x2 = vec.x
	local y1 = self.startVec.y
	local y2 = vec.y

	if (mouseEvent.shiftKey) then
		-- constrain width = height
		if (x2 > x1) then
			if (y2 > y1) then
				y2 = y1 + (x2 - x1)
			else
				y2 = y1 - (x2 - x1)
			end
		else
			if (y2 > y1) then
				y2 = y1 - (x2 - x1)
			else
				y2 = y1 + (x2 - x1)
			end
		end
	end
	if (mouseEvent.altKey) then
		-- draw from center point
		x1 = x1 - (x2 - x1)
		y1 = y1 - (y2 - y1)
	end

	local n = mesh:CountPoints()

	local pt = mesh:Point(n - 4)
	pt.fPos.x = (x1 + x2) / 2
	pt.fPos.y = y1
	local pt = mesh:Point(n - 3)
	pt.fPos.x = x2
	pt.fPos.y = (y1 + y2) / 2
	local pt = mesh:Point(n - 2)
	pt.fPos.x = (x1 + x2) / 2
	pt.fPos.y = y2
	local pt = mesh:Point(n - 1)
	pt.fPos.x = x1
	pt.fPos.y = (y1 + y2) / 2

	-- now set the proper curvature
	local f = math.abs(x2 - x1) - math.abs(y2 - y1)
	if (math.abs(f) > 1e-6) then
		local n = mesh:CountPoints()

		if (math.abs(y2 - y1) > 1e-6) then
			f = (x2 - x1) / (y2 - y1)
		else
			f = 1000
		end
		f = math.abs(f)
		f = LM.Clamp(f, 0, 0.66667 / 0.391379) * 0.391379
		mesh:Point(n - 4):SetCurvature(f, 0)
		mesh:Point(n - 2):SetCurvature(f, 0)

		if (math.abs(x2 - x1) > 1e-6) then
			f = (y2 - y1) / (x2 - x1)
		else
			f = 1000
		end
		f = math.abs(f)
		f = LM.Clamp(f, 0, 0.66667 / 0.391379) * 0.391379
		mesh:Point(n - 3):SetCurvature(f, 0)
		mesh:Point(n - 1):SetCurvature(f, 0)
	else
		mesh:Point(n - 4):SetCurvature(0.391379, 0)
		mesh:Point(n - 3):SetCurvature(0.391379, 0)
		mesh:Point(n - 2):SetCurvature(0.391379, 0)
		mesh:Point(n - 1):SetCurvature(0.391379, 0)
	end
end

-- **************************************************
-- **************************************************
-- **************************************************

function LM_Shape:OnMouseDown_Triangle(moho, mouseEvent, mesh)
	local n = mesh:CountPoints()

	self.startVec:Set(mouseEvent.drawingVec)
	if (moho.gridOn) then
		moho:SnapToGrid(self.startVec)
	end

	mesh:AddLonePoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)

	mesh:WeldPoints(n + 3, n, 0)

	mesh:Point(n):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 1):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 2):SetCurvature(MOHO.PEAKED, 0)

	mesh:SelectConnected()
	if (self.autoFill) then
		local shapeID = moho:CreateShape(true, false, 0)
		if (shapeID >= 0) then
			if (not self.autoOutline) then
				mesh:Shape(shapeID).fHasOutline = false
			end
		end
	elseif (self.autoOutline) then
		moho:CreateShape(false, false, 0)
	end
end

function LM_Shape:OnMouseMoved_Triangle(moho, mouseEvent, mesh)
	local vec = LM.Vector2:new_local()
	vec:Set(mouseEvent.drawingVec)
	if (moho.gridOn) then
		moho:SnapToGrid(vec)
	end

	local x1 = self.startVec.x
	local x2 = vec.x
	local y1 = self.startVec.y
	local y2 = vec.y

	if (mouseEvent.shiftKey) then
		-- constrain width = height
		if (x2 > x1) then
			if (y2 > y1) then
				y2 = y1 + (x2 - x1)
			else
				y2 = y1 - (x2 - x1)
			end
		else
			if (y2 > y1) then
				y2 = y1 - (x2 - x1)
			else
				y2 = y1 + (x2 - x1)
			end
		end
	end
	if (mouseEvent.altKey) then
		-- draw from center point
		x1 = x1 - (x2 - x1)
		y1 = y1 - (y2 - y1)
	end

	local n = mesh:CountPoints()

	local pt = mesh:Point(n - 3)
	pt.fPos.x = (x1 + x2) / 2
	pt.fPos.y = y1
	local pt = mesh:Point(n - 2)
	pt.fPos.x = x2
	pt.fPos.y = y2
	local pt = mesh:Point(n - 1)
	pt.fPos.x = x1
	pt.fPos.y = y2
	if (mouseEvent.shiftKey) then
		vec:Set(0, -math.abs(y2 - y1) / 2)
		vec:Rotate(math.pi / 3)
		local pt = mesh:Point(n - 2)
		pt.fPos.x = x1 + (x2 - x1) / 2 + vec.x
		pt.fPos.y = y1 + (y2 - y1) / 2 + vec.y

		vec:Set(0, -math.abs(y2 - y1) / 2)
		vec:Rotate(-math.pi / 3)
		local pt = mesh:Point(n - 1)
		pt.fPos.x = x1 + (x2 - x1) / 2 + vec.x
		pt.fPos.y = y1 + (y2 - y1) / 2 + vec.y
	end
end

-- **************************************************
-- **************************************************
-- **************************************************

function LM_Shape:OnMouseDown_Star(moho, mouseEvent, mesh)
	local n = mesh:CountPoints()

	self.startVec:Set(mouseEvent.drawingVec)
	if (moho.gridOn) then
		moho:SnapToGrid(self.startVec)
	end

	mesh:AddLonePoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)
	mesh:AppendPoint(self.startVec, 0)

	mesh:WeldPoints(n + 10, n, 0)

	mesh:Point(n):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 1):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 2):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 3):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 4):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 5):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 6):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 7):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 8):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(n + 9):SetCurvature(MOHO.PEAKED, 0)

	mesh:SelectConnected()
	if (self.autoFill) then
		local shapeID = moho:CreateShape(true, false, 0)
		if (shapeID >= 0) then
			if (not self.autoOutline) then
				mesh:Shape(shapeID).fHasOutline = false
			end
		end
	elseif (self.autoOutline) then
		moho:CreateShape(false, false, 0)
	end
end

function LM_Shape:OnMouseMoved_Star(moho, mouseEvent, mesh)
	local vec = LM.Vector2:new_local()
	vec:Set(mouseEvent.drawingVec)
	if (moho.gridOn) then
		moho:SnapToGrid(vec)
	end

	local x1 = self.startVec.x
	local x2 = vec.x
	local y1 = self.startVec.y
	local y2 = vec.y
	local squareProportions = mouseEvent.shiftKey
	local drawFromCenter = mouseEvent.altKey

	squareProportions = true
	if (squareProportions) then
		-- constrain width = height
		if (x2 > x1) then
			if (y2 > y1) then
				y2 = y1 + (x2 - x1)
			else
				y2 = y1 - (x2 - x1)
			end
		else
			if (y2 > y1) then
				y2 = y1 - (x2 - x1)
			else
				y2 = y1 + (x2 - x1)
			end
		end
	end

	drawFromCenter = true
	if (drawFromCenter) then
		-- draw from center point
		x1 = x1 - (x2 - x1)
		y1 = y1 - (y2 - y1)
	end

	local n = mesh:CountPoints()
	local numPoints = 5
	local ptID = n - numPoints * 2
	local angle = math.pi / 2 + math.atan(self.startVec.x - vec.x, vec.y - self.startVec.y)
	local dAngle = math.pi / numPoints
	local bigR = 1.0 --0.75
	local littleR = 0.381966 --0.2864745
	local scale = LM.Vector2:new_local()
	local offset = LM.Vector2:new_local()

	scale.x = math.abs(x2 - x1) / 2
	scale.y = math.abs(y2 - y1) / 2
	if (squareProportions) then
		local dragVec = vec - self.startVec
		scale.x = dragVec:Mag()
		scale.y = scale.x
	end
	offset.x = (x1 + x2) / 2
	offset.y = (y1 + y2) / 2

	for i = 1, numPoints do
		local pt = mesh:Point(ptID)
		ptID = ptID + 1
		pt.fPos.x = (bigR * math.cos(angle)) * scale.x + offset.x
		pt.fPos.y = (bigR * math.sin(angle)) * scale.y + offset.y
		angle = angle + dAngle

		local pt = mesh:Point(ptID)
		ptID = ptID + 1
		pt.fPos.x = (littleR * math.cos(angle)) * scale.x + offset.x
		pt.fPos.y = (littleR * math.sin(angle)) * scale.y + offset.y
		angle = angle + dAngle
	end
end

-- **************************************************
-- **************************************************
-- **************************************************

function LM_Shape:OnMouseDown_Arrow(moho, mouseEvent, mesh)
	self.basePt = mesh:CountPoints()

	if (moho.gridOn) then
		moho:SnapToGrid(mouseEvent.drawingVec)
	end
	-- the main line
	mesh:AddPoint(mouseEvent.drawingVec, -1, 0)
	mesh:Point(self.basePt).fSelected = true
	mesh:Point(self.basePt + 1).fSelected = true
	moho:CreateShape(false, false, 0)

	-- the start arrow
	if (self.startArrow) then
		self.startPt = mesh:CountPoints()
		mesh:AddLonePoint(mouseEvent.drawingVec, 0)
		mesh:AppendPoint(mouseEvent.drawingVec, 0)
		mesh:AppendPoint(mouseEvent.drawingVec, 0)
		mesh:AppendPoint(mouseEvent.drawingVec, 0)
		mesh:AppendPoint(mouseEvent.drawingVec, 0)
		mesh:WeldPoints(self.startPt + 4, self.startPt, 0)
		-- peak the corners of the start arrow
		mesh:Point(self.startPt):SetCurvature(MOHO.PEAKED, 0)
		mesh:Point(self.startPt + 2):SetCurvature(MOHO.PEAKED, 0)
		mesh:Point(self.startPt + 3):SetCurvature(MOHO.PEAKED, 0)
		-- attach the start arrow to the main line
		mesh:WeldPoints(self.startPt + 3, self.basePt, 0)
		-- fill in the start arrowhead
		mesh:SelectNone()
		mesh:Point(self.basePt).fSelected = true
		mesh:Point(self.startPt).fSelected = true
		mesh:Point(self.startPt + 1).fSelected = true
		mesh:Point(self.startPt + 2).fSelected = true
		local shapeID = moho:CreateShape(true, false, 0)
		if (shapeID >= 0) then
			local shape = mesh:Shape(shapeID)
			shape.fMyStyle.fFillCol:SetValue(0, shape.fMyStyle.fLineCol:GetValue(0))
			shape.fMyStyle.fFillCol:SetValue(0, shape.fMyStyle.fLineCol:GetValue(0))
		end
	end

	-- the end arrow
	if (self.endArrow) then
		self.endPt = mesh:CountPoints()
		mesh:AddLonePoint(mouseEvent.drawingVec, 0)
		mesh:AppendPoint(mouseEvent.drawingVec, 0)
		mesh:AppendPoint(mouseEvent.drawingVec, 0)
		mesh:AppendPoint(mouseEvent.drawingVec, 0)
		mesh:AppendPoint(mouseEvent.drawingVec, 0)
		mesh:WeldPoints(self.endPt + 4, self.endPt, 0)
		-- peak the corners of the end arrow
		mesh:Point(self.endPt):SetCurvature(MOHO.PEAKED, 0)
		mesh:Point(self.endPt + 2):SetCurvature(MOHO.PEAKED, 0)
		mesh:Point(self.endPt + 3):SetCurvature(MOHO.PEAKED, 0)
		-- attach the end arrow to the main line
		mesh:WeldPoints(self.endPt + 3, self.basePt + 1, 0)
		-- fill in the end arrowhead
		mesh:SelectNone()
		mesh:Point(self.basePt + 1).fSelected = true
		mesh:Point(self.endPt).fSelected = true
		mesh:Point(self.endPt + 1).fSelected = true
		mesh:Point(self.endPt + 2).fSelected = true
		local shapeID = moho:CreateShape(true, false, 0)
		if (shapeID >= 0) then
			local shape = mesh:Shape(shapeID)
			shape.fMyStyle.fFillCol:SetValue(0, shape.fMyStyle.fLineCol:GetValue(0))
			shape.fMyStyle.fFillCol:SetValue(0, shape.fMyStyle.fLineCol:GetValue(0))
		end
	end

	mesh:Point(self.basePt).fSelected = true
	mesh:SelectConnected()
end

function LM_Shape:OnMouseMoved_Arrow(moho, mouseEvent, mesh)
	if (moho.gridOn) then
		moho:SnapToGrid(mouseEvent.drawingStartVec)
		moho:SnapToGrid(mouseEvent.drawingVec)
	end

	-- line up the endpoints
	local startPt = mesh:Point(self.basePt)
	startPt.fPos:Set(mouseEvent.drawingStartVec)
	local endPt = mesh:Point(self.basePt + 1)
	endPt.fPos:Set(mouseEvent.drawingVec)

	if (mouseEvent.shiftKey) then
		if (math.abs(endPt.fPos.x - startPt.fPos.x) > math.abs(endPt.fPos.y - startPt.fPos.y)) then
			endPt.fPos.y = startPt.fPos.y
		else
			endPt.fPos.x = startPt.fPos.x
		end
	end

	-- line up the start arrow
	if (self.startArrow) then
		local v = startPt.fPos - endPt.fPos
		v = v:Norm() * 0.075
		mesh:Point(self.startPt + 1).fPos:Set(startPt.fPos - v)
		v = v * 1.5
		v:Rotate(math.rad(20))
		mesh:Point(self.startPt).fPos:Set(startPt.fPos - v)
		v:Rotate(math.rad(-40))
		mesh:Point(self.startPt + 2).fPos:Set(startPt.fPos - v)
	end

	-- line up the end arrow
	if (self.endArrow) then
		local v = endPt.fPos - startPt.fPos
		v = v:Norm() * 0.075
		mesh:Point(self.endPt + 1).fPos:Set(endPt.fPos - v)
		v = v * 1.5
		v:Rotate(math.rad(20))
		mesh:Point(self.endPt).fPos:Set(endPt.fPos - v)
		v:Rotate(math.rad(-40))
		mesh:Point(self.endPt + 2).fPos:Set(endPt.fPos - v)
	end
end

-- **************************************************
-- **************************************************
-- **************************************************

function LM_Shape:OnMouseDown_Spiral(moho, mouseEvent, mesh)
	local n = mesh:CountPoints()

	self.startVec:Set(mouseEvent.drawingVec)
	if (moho.gridOn) then
		moho:SnapToGrid(self.startVec)
	end

	mesh:AddLonePoint(self.startVec, 0)
	for i = 0, self.numSpiralPoints - 2 do
		mesh:AppendPoint(self.startVec, 0)
	end

	for i = 0, self.numSpiralPoints - 1 do
		mesh:Point(n + i):SetCurvature(0.356476, 0)
	end

	mesh:Point(n):SetCurvature(MOHO.PEAKED, 0)
	mesh:Point(mesh:CountPoints() - 1):SetCurvature(MOHO.PEAKED, 0)

	mesh:SelectConnected()
	self.spiralWidth = -1
	if (LM_Shape.autoOutline) then
		local shapeID = moho:CreateShape(false, false, 0)
		if (shapeID >= 0) then
			self.spiralWidth = mesh:Shape(shapeID).fMyStyle.fLineWidth
		end
	end
end

function LM_Shape:OnMouseMoved_Spiral(moho, mouseEvent, mesh)
	local vec = LM.Vector2:new_local()
	vec:Set(mouseEvent.drawingVec)
	if (moho.gridOn) then
		moho:SnapToGrid(vec)
	end

	local radius = (vec - self.startVec):Mag()
	local totalAngle = radius * math.rad(720)
	--if (mouseEvent.ctrlKey) then
	--	totalAngle = totalAngle * 2
	--end
	if (totalAngle > self.maxSpiralAngle) then
		totalAngle = self.maxSpiralAngle
	end
	if (mouseEvent.altKey) then
		totalAngle = -totalAngle
	end
	local offsetAngle = math.atan(vec.y - self.startVec.y, vec.x - self.startVec.x)
	local offset = LM.Vector2:new_local()
	offset:Set(self.startVec)
	if (mouseEvent.ctrlKey) then
		offset:Set(vec)
		offsetAngle = offsetAngle + math.pi
	end
	local n = mesh:CountPoints()
	for i = 1, self.numSpiralPoints do
		local percent = (i - 1) / (self.numSpiralPoints - 1)
		local spiralPercent = LM.Slerp(percent, 0, 1)
		--local widthPercent = 1 - (1 - percent) * (1 - percent)
		local widthPercent = percent
		local pt = mesh:Point(n - i)
		pt.fPos.x = radius * (1 - spiralPercent)
		pt.fPos.y = 0
		pt.fPos:Rotate(totalAngle * spiralPercent + offsetAngle)
		pt.fPos.x = pt.fPos.x + offset.x
		pt.fPos.y = pt.fPos.y + offset.y
		if (self.spiralWidth > 0) then
			if (mouseEvent.shiftKey) then
				pt.fWidth.value = widthPercent
			else
				pt.fWidth.value = 1 - widthPercent
			end
			pt.fWidth:SetValue(0, pt.fWidth.value)
		end
	end
end

-- **************************************************
-- **************************************************
-- **************************************************

function LM_Shape:OnMouseDown_Grid(moho, mouseEvent, mesh)
	local n = mesh:CountPoints()

	self.startVec:Set(mouseEvent.drawingVec)
	if (moho.gridOn) then
		moho:SnapToGrid(self.startVec)
	end

	if (self.gridCellsX < 1) then
		self.gridCellsX = 1
	end
	if (self.gridCellsY < 1) then
		self.gridCellsY = 1
	end

	-- horizontal lines
	for y = 0, self.gridCellsY do
		mesh:AddLonePoint(self.startVec, 0)
		for x = 1, self.gridCellsX do
			mesh:AppendPoint(self.startVec, 0)
		end
	end

	-- vertical lines
	for x = 0, self.gridCellsX do
		mesh:AddLonePoint(self.startVec, 0)
		for y = 1, self.gridCellsY do
			mesh:AppendPoint(self.startVec, 0)
		end
		for y = 0, self.gridCellsY do
			mesh:WeldPoints(mesh:CountPoints() - 1, n + y * (self.gridCellsX + 1) + x, 0)
		end
	end

	-- fill shapes
	if (self.autoFill) then
		for y = 0, self.gridCellsY - 1 do
			for x = 0, self.gridCellsX - 1 do
				mesh:SelectNone()
				mesh:Point(n + (y) * (self.gridCellsX + 1) + (x)).fSelected = true
				mesh:Point(n + (y) * (self.gridCellsX + 1) + (x + 1)).fSelected = true
				mesh:Point(n + (y + 1) * (self.gridCellsX + 1) + (x)).fSelected = true
				mesh:Point(n + (y + 1) * (self.gridCellsX + 1) + (x + 1)).fSelected = true
				local shapeID = moho:CreateShape(true, false, 0)
				if (shapeID >= 0) then
					if ((not self.autoOutline) or (self.gridCellsX > 1 or self.gridCellsX > 1)) then
						mesh:Shape(shapeID).fHasOutline = false
					end
					mesh:Shape(shapeID).fSelected = false
				end
			end
		end
	end

	for i = n, mesh:CountPoints() - 1 do
		local pt = mesh:Point(i)
		pt.fSelected = true
		pt:SetCurvature(MOHO.PEAKED, 0)
	end

	-- stroke shape
	if (self.autoOutline) then
		mesh:SelectConnected()
		local shapeID = moho:CreateShape(false, false, 0)
		if (shapeID >= 0) then
			mesh:Shape(shapeID).fSelected = false
		end
	end
end

function LM_Shape:OnMouseMoved_Grid(moho, mouseEvent, mesh)
	local vec = LM.Vector2:new_local()
	vec:Set(mouseEvent.drawingVec)
	if (moho.gridOn) then
		moho:SnapToGrid(vec)
	end

	local x1 = self.startVec.x
	local x2 = vec.x
	local y1 = self.startVec.y
	local y2 = vec.y

	if (mouseEvent.shiftKey) then
		-- constrain width = height
		if (x2 > x1) then
			if (y2 > y1) then
				y2 = y1 + (x2 - x1)
			else
				y2 = y1 - (x2 - x1)
			end
		else
			if (y2 > y1) then
				y2 = y1 - (x2 - x1)
			else
				y2 = y1 + (x2 - x1)
			end
		end
	end
	if (mouseEvent.altKey) then
		-- draw from center point
		x1 = x1 - (x2 - x1)
		y1 = y1 - (y2 - y1)
	end

	local n = mesh:CountPoints()
	local basePt = n - (self.gridCellsX + 1) * (self.gridCellsY + 1)

	for y = 0, self.gridCellsY do
		for x = 0, self.gridCellsX do
			local pt = mesh:Point(basePt)
			pt.fSelected = true
			pt.fPos.x = x1 + (x2 - x1) * x / self.gridCellsX
			pt.fPos.y = y1 + (y2 - y1) * y / self.gridCellsY
			basePt = basePt + 1
		end
	end
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_Shape.CHANGE = MOHO.MSG_BASE
LM_Shape.AUTOFILL = MOHO.MSG_BASE + 1
LM_Shape.AUTOOUTLINE = MOHO.MSG_BASE + 2
LM_Shape.RECTANGLE = MOHO.MSG_BASE + 3
LM_Shape.OVAL = MOHO.MSG_BASE + 4
LM_Shape.TRIANGLE = MOHO.MSG_BASE + 5
LM_Shape.STAR = MOHO.MSG_BASE + 6
LM_Shape.ARROW = MOHO.MSG_BASE + 7
LM_Shape.SPIRAL = MOHO.MSG_BASE + 8
LM_Shape.GRID = MOHO.MSG_BASE + 9
LM_Shape.autoFill = true
LM_Shape.autoOutline = true
LM_Shape.shapeType = LM_Shape.RECTANGLE
LM_Shape.startArrow = false
LM_Shape.endArrow = true

function LM_Shape:DoLayout(moho, layout)
	self.autoFillCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Shape/AutoFill=Auto-fill"), self.AUTOFILL)
	layout:AddChild(self.autoFillCheck)

	self.autoOutlineCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Shape/AutoStroke=Auto-stroke"), self.AUTOOUTLINE)
	layout:AddChild(self.autoOutlineCheck)

	self.shapeButtons = {}
	table.insert(self.shapeButtons, LM.GUI.ImageButton("ScriptResources/rectangle", MOHO.Localize("/Scripts/Tool/Shape/Rectangle=Rectangle"), true, self.RECTANGLE, true))
	table.insert(self.shapeButtons, LM.GUI.ImageButton("ScriptResources/oval", MOHO.Localize("/Scripts/Tool/Shape/Oval=Oval"), true, self.OVAL, true))
	table.insert(self.shapeButtons, LM.GUI.ImageButton("ScriptResources/triangle", MOHO.Localize("/Scripts/Tool/Shape/Triangle=Triangle"), true, self.TRIANGLE, true))
	table.insert(self.shapeButtons, LM.GUI.ImageButton("ScriptResources/star", MOHO.Localize("/Scripts/Tool/Shape/Star=Star"), true, self.STAR, true))
	table.insert(self.shapeButtons, LM.GUI.ImageButton("ScriptResources/arrow", MOHO.Localize("/Scripts/Tool/Shape/Arrow=Arrow"), true, self.ARROW, true))
	table.insert(self.shapeButtons, LM.GUI.ImageButton("ScriptResources/spiral", MOHO.Localize("/Scripts/Tool/Shape/Spiral=Spiral"), true, self.SPIRAL, true))
	table.insert(self.shapeButtons, LM.GUI.ImageButton("ScriptResources/grid", MOHO.Localize("/Scripts/Tool/Shape/Grid=Grid"), true, self.GRID, true))

	layout:PushH(LM.GUI.ALIGN_TOP, 0)
	for i, but in ipairs(self.shapeButtons) do
		layout:AddChild(but)
	end
	layout:Pop()

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Shape/Horizontal=Horizontal:")))
	self.cellsXText = LM.GUI.TextControl(0, "000", self.CHANGE, LM.GUI.FIELD_UINT)
	self.cellsXText:SetWheelInc(1)
	layout:AddChild(self.cellsXText)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Shape/Vertical=Vertical:")))
	self.cellsYText = LM.GUI.TextControl(0, "000", self.CHANGE, LM.GUI.FIELD_UINT)
	self.cellsYText:SetWheelInc(1)
	layout:AddChild(self.cellsYText)
end

function LM_Shape:UpdateWidgets(moho)
	self.autoFillCheck:SetValue(self.autoFill)
	self.autoOutlineCheck:SetValue(self.autoOutline)

	for i, but in ipairs(self.shapeButtons) do
		but:SetValue(self.shapeType == LM_Shape.RECTANGLE + i - 1)
	end
	
	self.cellsXText:SetValue(self.gridCellsX)
	self.cellsYText:SetValue(self.gridCellsY)
	self.cellsXText:Enable(self.shapeType == LM_Shape.GRID)
	self.cellsYText:Enable(self.shapeType == LM_Shape.GRID)
end

function LM_Shape:HandleMessage(moho, view, msg)
	if (msg == self.AUTOFILL) then
		self.autoFill = self.autoFillCheck:Value()
	elseif (msg == self.AUTOOUTLINE) then
		self.autoOutline = self.autoOutlineCheck:Value()
	elseif (msg >= self.RECTANGLE and msg <= self.GRID) then
		self.shapeType = msg
		for i, but in ipairs(self.shapeButtons) do
			but:SetValue(self.shapeType == LM_Shape.RECTANGLE + i - 1)
		end
		self.cellsXText:Enable(self.shapeType == LM_Shape.GRID)
		self.cellsYText:Enable(self.shapeType == LM_Shape.GRID)
	elseif (msg == self.CHANGE) then
		self.gridCellsX = self.cellsXText:IntValue()
		if (self.gridCellsX < 1 or self.gridCellsX > 20) then
			self.gridCellsX = LM.Clamp(self.gridCellsX, 1, 20)
			self.cellsXText:SetValue(self.gridCellsX)
		end
		self.gridCellsY = self.cellsYText:IntValue()
		if (self.gridCellsY < 1 or self.gridCellsY > 20) then
			self.gridCellsY = LM.Clamp(self.gridCellsY, 1, 20)
			self.cellsYText:SetValue(self.gridCellsY)
		end
	end
end
