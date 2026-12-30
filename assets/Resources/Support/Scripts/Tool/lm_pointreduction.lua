-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_PointReduction"

-- **************************************************
-- General information about this script
-- **************************************************

LM_PointReduction = {}

LM_PointReduction.BASE_STR = 2145

function LM_PointReduction:Name()
	return "PointReduction"
end

function LM_PointReduction:Version()
	return "10.0"
end

function LM_PointReduction:Description()
	return MOHO.Localize("/Scripts/Tool/PointReduction/Description=Paint over a group of points to simplify that region of a curve")
end

function LM_PointReduction:Creator()
	return "Lost Marble LLC"
end

function LM_PointReduction:UILabel()
	return(MOHO.Localize("/Scripts/Tool/PointReduction/PointReduction=Point Reduction"))
end

function LM_PointReduction:LoadPrefs(prefs)
	self.brushRadius = prefs:GetFloat("LM_PointReduction.brushRadius", 0.25)
	self.simplifyAngle = prefs:GetFloat("LM_PointReduction.simplifyAngle", 20)
end

function LM_PointReduction:SavePrefs(prefs)
	prefs:SetFloat("LM_PointReduction.brushRadius", self.brushRadius)
	prefs:SetFloat("LM_PointReduction.simplifyAngle", self.simplifyAngle)
end

function LM_PointReduction:NonDragMouseMove()
	return true -- Call MouseMoved() even if the mouse button is not down
end

function LM_PointReduction:ResetPrefs()
	self.brushRadius = 0.25
	self.simplifyAngle = 20
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_PointReduction.brushRadius = 0.25
LM_PointReduction.simplifyAngle = 20
LM_PointReduction.dragging = false
LM_PointReduction.dragVec = LM.Vector2:new_local()
LM_PointReduction.dragVec:Set(10000.0, 10000.0)
LM_PointReduction.dragResize = false
LM_PointReduction.startRadius = 0
LM_PointReduction.ptList = {}

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_PointReduction:IsEnabled(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_PointReduction:IsRelevant(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_PointReduction:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformPoints:OnInputDeviceEvent(moho, deviceEvent)
end

function LM_PointReduction:OnMouseDown(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (mouseEvent.altKey) then
		self.dragResize = true
		self.startRadius = self.brushRadius
		self.dragVec:Set(mouseEvent.drawingVec)
		mouseEvent.view:DrawMe()
		return
	end

	self.dragging = true
	self.dragVec:Set(mouseEvent.drawingVec)

	moho.document:PrepUndo(moho.drawingLayer)
	moho.document:SetDirty()

	self.ptList = {}
	local v = LM.Vector2:new_local()
	v:Set(mouseEvent.drawingVec.x, mouseEvent.drawingVec.y)
	table.insert(self.ptList, v)

	mouseEvent.view:DrawMe()
end

function LM_PointReduction:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (self.dragResize) then
		self.brushRadius = self.startRadius + (mouseEvent.pt.x - mouseEvent.startPt.x) / 600
		if (self.brushRadius < 0.01) then
			self.brushRadius = 0.01
		end
		if (self.brushRadius > 100.0) then
			self.brushRadius = 100.0
		end
		mouseEvent.view:DrawMe()
		return
	end

	self.dragVec:Set(mouseEvent.drawingVec)

	if (not self.dragging) then
		mouseEvent.view:DrawMe()
		return
	end

	local v = LM.Vector2:new_local()
	v:Set(mouseEvent.drawingVec.x, mouseEvent.drawingVec.y)
	table.insert(self.ptList, v)

	mouseEvent.view:DrawMe()
end

function LM_PointReduction:OnMouseUp(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	self.dragging = false
	self.dragVec:Set(mouseEvent.drawingVec)

	if (self.dragResize) then
		self.dragResize = false
		mouseEvent.view:DrawMe()
		return
	end

	local g = mouseEvent.view:Graphics()
	local matrix = LM.Matrix:new_local()

	moho.drawingLayer:GetFullTransform(moho.frame, matrix, moho.document)

	-- First, draw the painted region as white on a black background
	g:Clear(0, 0, 0)
	g:BeginDraw()
	g:Push()
	g:ApplyMatrix(matrix)
	local pixelRadius = self.brushRadius * g:Height() * g:CurrentScale(false) / 2
	g:SetSmoothing(false)
	g:SetBezierTolerance(2)
	g:SetColor(255, 255, 255)
	local oldV = nil
	for i, v in ipairs(self.ptList) do
		g:FillCirclePixelRadius(v, pixelRadius)
		if (i > 1) then
			g:DrawFatLine(2.0 * pixelRadius, oldV.x, oldV.y, v.x, v.y)
		end
		oldV = v
	end

	-- Next, check each vector point to see if the background underneath is white
--	local v = LM.Vector2:new_local()
	local screenPt = LM.Point:new_local()

	for i = 0, mesh:CountPoints() - 1 do
		local pt = mesh:Point(i)
--		v:Set(pt.fPos)
--		matrix:Transform(v)
		g:WorldToScreen(pt.fPos, screenPt)
		if (g:IsFullWhite(screenPt)) then
			pt.fSelected = true
		else
			pt.fSelected = false
		end
	end

	g:Pop()
	g:EndDraw()

	-- Finally, perform simplification on selected curves
	for curveID = 0, mesh:CountCurves() - 1 do
		local curve = mesh:Curve(curveID)
		if (curve:IsPartiallySelected()) then
			--mesh:SimplifyCurve(curveID, math.rad(self.simplifyAngle))
			mesh:AdvancedCurveSimplification(curveID, moho.drawingFrame, 0.0, 0.0001, 0.01)
		end
	end

	--moho:SelectWhitePixels(moho.drawingFrame)
	moho:UpdateSelectedChannels()

	self.ptList = nil
end

function LM_PointReduction:OnKeyDown(moho, keyEvent)
	if (not self.dragging) then
		LM_SelectPoints:OnKeyDown(moho, keyEvent)
	end
end

function LM_PointReduction:DrawMe(moho, view)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	local g = view:Graphics()
	local matrix = LM.Matrix:new_local()

	moho.drawingLayer:GetFullTransform(moho.frame, matrix, moho.document)
	g:Push()
	g:ApplyMatrix(matrix)

	local pixelRadius = self.brushRadius * g:Height() * g:CurrentScale(false) / 2

	g:SetSmoothing(true)
	g:SetBezierTolerance(2)
	if (self.dragging) then
		local oldV = nil
		g:SetColor(MOHO.MohoGlobals.SelCol.r, MOHO.MohoGlobals.SelCol.g, MOHO.MohoGlobals.SelCol.b, 8)
		for i, v in ipairs(self.ptList) do
			g:FillCirclePixelRadius(v, pixelRadius)
			if (i > 1) then
				g:DrawFatLine(2.0 * pixelRadius, oldV.x, oldV.y, v.x, v.y)
			end
			oldV = v
		end
	end
	g:SetSmoothing(false)

	g:Pop()

	MOHO.DrawToolSizeCircle(moho, view, self.dragVec, self.brushRadius, self.dragResize)
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_PointReduction.CHANGE = MOHO.MSG_BASE
LM_PointReduction.RESET = MOHO.MSG_BASE + 1

function LM_PointReduction:DoLayout(moho, layout)
	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/PointReduction/BrushRadius=Brush radius")))
	self.radius = LM.GUI.TextControl(0, "0000", self.CHANGE, LM.GUI.FIELD_UFLOAT)
	self.radius:SetWheelInc(0.1)
	layout:AddChild(self.radius)
end

function LM_PointReduction:UpdateWidgets(moho)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	self.radius:SetValue(self.brushRadius)
end

function LM_PointReduction:HandleMessage(moho, view, msg)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (msg == self.RESET) then
		self.brushRadius = 0.25
		self.simplifyAngle = 20
		moho:UpdateUI()
	elseif (msg == self.CHANGE) then
		self.brushRadius = self.radius:FloatValue()
		self.brushRadius = LM.Clamp(self.brushRadius, 0.01, 100)
		self.radius:SetValue(self.brushRadius)
	end
end
