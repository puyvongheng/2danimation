-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_Freehand"

-- **************************************************
-- General information about this script
-- **************************************************

LM_Freehand = {}

LM_Freehand.BASE_STR = 2105
LM_Freehand.defaultTaper = 0.2

function LM_Freehand:Name()
	return "Freehand"
end

function LM_Freehand:Version()
	return "8.0"
end

function LM_Freehand:IsBeginnerScript()
	return true
end

function LM_Freehand:Description()
	return MOHO.Localize("/Scripts/Tool/Freehand/Description=Freehand drawing (hold <alt> to adjust stroke width, <ctrl/cmd> to erase)")
end

function LM_Freehand:BeginnerDescription()
	return MOHO.Localize("/Scripts/Tool/Freehand/BeginnerDescription=Click and drag to draw complex shapes. Modify your shape using the Transform Points tool. The original placement of all your objects is stored at Frame 0. Change an original shape or add a new object at Frame 0.")
end

function LM_Freehand:BeginnerDisabledDescription()
	return MOHO.Localize("/Scripts/Tool/Freehand/BeginnerDisabledDescription=A vector layer needs to be selected in the Layers window, and you need to be on Frame 0 in the Timeline to use this tool.")
end

function LM_Freehand:Creator()
	return "Lost Marble LLC"
end

function LM_Freehand:UILabel()
	return(MOHO.Localize("/Scripts/Tool/Freehand/Freehand=Freehand"))
end

function LM_Freehand:LoadPrefs(prefs)
	self.pixelTolerance = prefs:GetInt("LM_Freehand.pixelTolerance", 2)--10)
	self.angleTolerance = prefs:GetInt("LM_Freehand.angleTolerance", 10)--10)
	self.autoClose = prefs:GetBool("LM_Freehand.autoClose", false)
	self.weldEndpoints = prefs:GetBool("LM_Freehand.weldEndpoints", false)
	self.hideAutoClosedSegment = prefs:GetBool("LM_Freehand.hideAutoClosedSegment", true)
	self.autoFill = prefs:GetBool("LM_Freehand.autoFill", false)
	self.autoOutline = prefs:GetBool("LM_Freehand.autoOutline", true)
	self.mergeStrokes = prefs:GetBool("LM_Freehand.mergeStrokes", false)
	self.trimStart = prefs:GetBool("LM_Freehand.trimStart", true)
	self.trimEnd = prefs:GetBool("LM_Freehand.trimEnd", true)
	self.widthMode = prefs:GetInt("LM_Freehand.widthMode", 1)
	self.widthVariation = prefs:GetFloat("LM_Freehand.widthVariation", 0.75)
	self.opacityMode = prefs:GetInt("LM_Freehand.opacityMode", 1)
	self.opacityVariation = prefs:GetFloat("LM_Freehand.opacityVariation", 1.0)
	self.colorDriftMode = prefs:GetInt("LM_Freehand.colorDriftMode", 1)
	self.colorDriftVariation = prefs:GetFloat("LM_Freehand.colorDriftVariation", 1.0)
	self.widthTaperStart = prefs:GetBool("LM_Freehand.widthTaperStart", false)
	self.widthTaperEnd = prefs:GetBool("LM_Freehand.widthTaperEnd", false)
	self.widthTaperPercent = prefs:GetFloat("LM_Freehand.widthTaperPercent", self.defaultTaper)
	self.opacityTaperStart = prefs:GetBool("LM_Freehand.opacityTaperStart", false)
	self.opacityTaperEnd = prefs:GetBool("LM_Freehand.opacityTaperEnd", false)
	self.opacityTaperPercent = prefs:GetFloat("LM_Freehand.opacityTaperPercent", self.defaultTaper)
	self.smoothingValue = prefs:GetFloat("LM_Freehand.smoothingValue", 0)
	self.simplifyValue = prefs:GetInt("LM_Freehand.simplifyValue", 15)

	-- removed/disabled options
	self.trimStart = false
	self.trimStart = false
	self.trimEnd = false
	self.autoWeld = false
	self.autoClose = false
	self.hideAutoClosedSegment = false
end

function LM_Freehand:SavePrefs(prefs)
	prefs:SetInt("LM_Freehand.pixelTolerance", self.pixelTolerance)
	prefs:SetInt("LM_Freehand.angleTolerance", self.angleTolerance)
	prefs:SetBool("LM_Freehand.autoClose", self.autoClose)
	prefs:SetBool("LM_Freehand.weldEndpoints", self.weldEndpoints)
	prefs:SetBool("LM_Freehand.hideAutoClosedSegment", self.hideAutoClosedSegment)
	prefs:SetBool("LM_Freehand.autoFill", self.autoFill)
	prefs:SetBool("LM_Freehand.autoOutline", self.autoOutline)
	prefs:SetBool("LM_Freehand.mergeStrokes", self.mergeStrokes)
	prefs:SetBool("LM_Freehand.trimStart", self.trimStart)
	prefs:SetBool("LM_Freehand.trimEnd", self.trimEnd)
	prefs:SetInt("LM_Freehand.widthMode", self.widthMode)
	prefs:SetFloat("LM_Freehand.widthVariation", self.widthVariation)
	prefs:SetInt("LM_Freehand.opacityMode", self.opacityMode)
	prefs:SetFloat("LM_Freehand.opacityVariation", self.opacityVariation)
	prefs:SetInt("LM_Freehand.colorDriftMode", self.colorDriftMode)
	prefs:SetFloat("LM_Freehand.colorDriftVariation", self.colorDriftVariation)
	prefs:SetBool("LM_Freehand.widthTaperStart", self.widthTaperStart)
	prefs:SetBool("LM_Freehand.widthTaperEnd", self.widthTaperEnd)
	prefs:SetFloat("LM_Freehand.widthTaperPercent", self.widthTaperPercent)
	prefs:SetBool("LM_Freehand.opacityTaperStart", self.opacityTaperStart)
	prefs:SetBool("LM_Freehand.opacityTaperEnd", self.opacityTaperEnd)
	prefs:SetFloat("LM_Freehand.opacityTaperPercent", self.opacityTaperPercent)
	prefs:SetFloat("LM_Freehand.smoothingValue", self.smoothingValue)
	prefs:SetInt("LM_Freehand.simplifyValue", self.simplifyValue)
end

function LM_Freehand:ResetPrefs()
	self.pixelTolerance = 2--10
	self.angleTolerance = 10--10
	self.simplifyValue = 15
	self.autoClose = false
	self.weldEndpoints = false
	self.hideAutoClosedSegment = true
	self.autoFill = false
	self.autoOutline = true
	self.mergeStrokes = false
	self.trimStart = true
	self.trimEnd = true
	self.widthMode = 1 -- 0: none, 1: pen pressure, 2: random
	self.widthVariation = 0.75
	self.opacityMode = 1 -- 0: none, 1: pen pressure, 2: random
	self.opacityVariation = 1.0
	self.colorDriftMode = 1 -- 0: none, 1: pen pressure, 2: random
	self.colorDriftVariation = 1.0
	self.widthTaperStart = false
	self.widthTaperEnd = false
	self.widthTaperPercent = self.defaultTaper
	self.opacityTaperStart = false
	self.opacityTaperEnd = false
	self.opacityTaperPercent = self.defaultTaper
	self.smoothingValue = 0
	self.autoWeld = false
	-- LM_TransformPoints.autoWeld = false
	LM_TransformPoints.autoWeldRadius = 12
	self.multiStrokeFill = false
	self.multiStrokeCurveID = -1
	self.multiStrokePointCount = -1

	-- removed/disabled options
	self.trimStart = false
	self.trimStart = false
	self.trimEnd = false
	self.autoClose = false
	self.hideAutoClosedSegment = false
end

function LM_Freehand:NonDragMouseMove()
	return true -- Call MouseMoved() even if the mouse button is not down
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_Freehand.startingPoint = 0
LM_Freehand.previousX = 0
LM_Freehand.previousY = 0
LM_Freehand.previousDrawX = 0
LM_Freehand.previousDrawY = 0
LM_Freehand.previewWidth = 1
LM_Freehand.nearWeldThreshold = 256
LM_Freehand.randScale = 1.5
LM_Freehand.bindStartTo = -1
LM_Freehand.disableTaperStart = false
LM_Freehand.disableTaperEnd = false
LM_Freehand.dragging = false
LM_Freehand.dragResize = false
LM_Freehand.simplifyValue = 15
LM_Freehand.startLineWidth = 1
LM_Freehand.startWeldVec = LM.Vector2:new_local()
LM_Freehand.startWeldVec:Set(-10000000, -10000000)
LM_Freehand.endWeldVec = LM.Vector2:new_local()
LM_Freehand.endWeldVec:Set(-10000000, -10000000)
LM_Freehand.prevWeldPt = LM.Point:new_local()
LM_Freehand.lastMouseVec = LM.Vector2:new_local()
LM_Freehand.widthFrame = 0
LM_Freehand.tempShape = nil
LM_Freehand.eraserMode = false
LM_Freehand.multiStrokeFill = false
LM_Freehand.multiStrokeCurveID = -1 -- the curve ID we're building onto
LM_Freehand.multiStrokePointCount = -1 -- the number of points the last time we tried to do a multi curve fill

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_Freehand:IsEnabled(moho)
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

function LM_Freehand:IsRelevant(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_Freehand:HideConstructionCurves(moho)
	-- return false
	if (self.autoWeld) then
		return false
	end
	return (self.autoFill or self.autoOutline or self.multiStrokeFill)
end

function LM_Freehand:SmoothCurve(moho)
	--[[
		Some ideas about smoothing algorithms
		http://jsfiddle.net/xup4T/
		http://www.reddit.com/comments/1avfz7
		http://twistedoakstudios.com/blog/Post3138_mouse-path-smoothing-for-jack-lumber
	]]
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (self.smoothingValue >= 1) then -- smoothing algorithm starts at level 2 on the slider
		-- since smoothing starts at level 2, level 1 would be the base level - a smoothing value of zero
		local smoothingValue = (self.smoothingValue - 1) / (self.maximumSmoothingValue - 1)
		local smoothingWindow = LM.Lerp(smoothingValue, 5, 20)
		smoothingValue = LM.Lerp(smoothingValue, 0.1, 0.5)
		local antiSmoothingValue = 1.0 - smoothingValue
		smoothingWindow = LM.Round(smoothingWindow)

		local pt = mesh:Point(self.startingPoint)
		pt.fPos:Set(pt.fTempPos)
		local prevPt = pt
		local j = 0

		for i = self.startingPoint + 1, mesh:CountPoints() - 2 do
			pt = mesh:Point(i)
			pt.fPos:Set(pt.fTempPos)
			for windowI = 0, smoothingWindow - 1 do
				j = i - windowI - 2
				if (j > self.startingPoint) then
					pt = mesh:Point(j)
					prevPt = mesh:Point(j - 1)
					pt.fPos.x = pt.fPos.x * antiSmoothingValue + prevPt.fPos.x * smoothingValue
					pt.fPos.y = pt.fPos.y * antiSmoothingValue + prevPt.fPos.y * smoothingValue
				end
			end
		end
	else
		-- reset points to raw positions
		for i = self.startingPoint, mesh:CountPoints() - 1 do
			local pt = mesh:Point(i)
			pt.fPos:Set(pt.fTempPos)
		end
	end

	-- record positions as keyframes
	for i = self.startingPoint, mesh:CountPoints() - 1 do
		local pt = mesh:Point(i)
		pt.fAnimPos:SetValue(0, pt.fPos)
	end
end

function LM_Freehand:NearestEndpoint(moho, mouseEvent, testVec, ignorePoint)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return -1
	end

	local closestID = mesh:ClosestPoint(testVec, ignorePoint, -1, true)
	if (closestID >= 0) then
		local point = mesh:Point(closestID)
		if (point:CountCurves() > 1 or (not point:IsEndpoint())) then
			return -1
		end

		local testVec1 = LM.Vector2:new_local()
		testVec1:Set(testVec)
		local testVec2 = LM.Vector2:new_local()
		testVec2:Set(mesh:Point(closestID).fPos)

		-- convert the two chosen points to pixel coordinates
		-- this is to make sure that they are actually close enough in screen space
		local p1 = LM.Point:new_local()
		local p2 = LM.Point:new_local()
		local m = LM.Matrix:new_local()
		moho.drawingLayer:GetFullTransform(moho.frame, m, moho.document)
		m:Transform(testVec1)
		m:Transform(testVec2)
		mouseEvent.view:Graphics():WorldToScreen(testVec1, p1)
		mouseEvent.view:Graphics():WorldToScreen(testVec2, p2)
		p1.x = p1.x - p2.x
		p1.y = p1.y - p2.y
		closest = (p1.x * p1.x) + (p1.y * p1.y)
		if (closest < LM_TransformPoints.autoWeldRadius * LM_TransformPoints.autoWeldRadius) then
			return closestID
		end
	end

	return -1
end

function LM_Freehand:OnMouseDown(moho, mouseEvent)
	if (mouseEvent.ctrlKey or mouseEvent.eraser) then
		self.eraserMode = true
		LM_Eraser:OnMouseDown(moho, mouseEvent)
		return
	end
	self.eraserMode = false

	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (not MOHO.IsMohoPro()) then
		self.opacityMode = 0
		self.colorDriftMode = 0
		self.opacityTaperStart = false
		self.opacityTaperEnd = false
	end

	if (mouseEvent.altKey and not mouseEvent.ctrlKey) then
		moho:DeselectShapes()
		self.dragResize = true
		self.startLineWidth = moho:NewShapeLineWidth()
		self.lastMouseVec:Set(mouseEvent.drawingVec)
		mouseEvent.view:DrawMe()
		return
	end

	if (self.multiStrokeFill) then
		if (not self:IsMultiStrokeFillAllowed(moho)) then
			moho:UpdateUI()
			return
		end
		if (self.multiStrokePointCount < 0) then
			self.multiStrokePointCount = mesh:CountPoints()
		end
		if (self.multiStrokeCurveID >= 0 and self.multiStrokeCurveID < mesh:CountCurves()) then
			self.multiStrokeStartingSegCount = mesh:Curve(self.multiStrokeCurveID):CountSegments()
		else
			self.multiStrokeStartingSegCount = 0
		end
	end

	self.tempShape = nil
	self.oldPressure = mouseEvent.penPressure
	self.widthFrame = 0 -- moho.drawingLayerFrame

	self.smoothingValue = LM.Round(self.smoothingValue)
	self.smoothingValue = LM.Clamp(self.smoothingValue, 0, self.maximumSmoothingValue)

	if (self.smoothingValue < 1) then
		self.pixelTolerance = 2
		self.angleTolerance = 5
	else
		self.pixelTolerance = 2 -- used to be 10 until I switched to a new curve simplification method
		self.angleTolerance = 10
	end

	local newPointsOnly = true
	if (self.weldEndpoints or self.autoWeld) then
		newPointsOnly = false
	end
	moho.document:PrepUndo(moho.drawingLayer, false, newPointsOnly)
	moho.document:SetDirty()
	mesh:EnableCleanup(false)

	mesh:SelectNone()
	self.startingPoint = mesh:CountPoints()

	local closestID = -1
	local curveID = -1
	local segID = -1

	self.bindStartTo = -1
	self.disableTaperStart = false
	self.disableTaperEnd = false
	if (self.multiStrokeFill) then
		if (self.multiStrokeCurveID < 0) then
			self.tempShape = nil
			self.multiStrokeCurveID = mesh:CountCurves()
			self.multiStrokeStartingCurvePtID = 0
			mesh:AddLonePoint(mouseEvent.drawingVec, 0)
		else
			if (mesh:CountShapes() > 0) then
				self.tempShape = mesh:Shape(mesh:CountShapes() - 1)
			end
			if (self.multiStrokeCurveID >= 0) then
				self.multiStrokeStartingCurvePtID = mesh:Curve(self.multiStrokeCurveID):CountPoints()
			end
		end
		-- if (mesh:CountCurves() == self.multiStrokeCurveID) then
		-- 	mesh:AddLonePoint(mouseEvent.drawingVec, 0)
		-- end
		mesh:AppendPoint(mouseEvent.drawingVec, 0)
		mouseEvent.view:DrawMe()
	elseif (self.autoClose) then -- no auto-welding on closed curves
		mesh:AddLonePoint(mouseEvent.drawingVec, 0)
		mesh:AppendPoint(mouseEvent.drawingVec, 0)
		mouseEvent.view:DrawMe()
	else
		if (self.weldEndpoints or self.autoWeld) then
			closestID = self:NearestEndpoint(moho, mouseEvent, mouseEvent.drawingVec, -1)
		end
		if (closestID >= 0) then -- attach to an existing point
			self.disableTaperStart = true
			self.bindStartTo = closestID
			mesh:AddLonePoint(mouseEvent.drawingVec, 0)
			mesh:AppendPoint(mouseEvent.drawingVec, 0)
			mouseEvent.view:DrawMe()
		elseif (curveID >= 0) then -- add a point in the middle of some curve
			self.disableTaperStart = true
			mesh:AddPoint(mouseEvent.drawingVec, curveID, segID, 0)
			mouseEvent.view:DrawMe()
			mesh:AddPoint(mouseEvent.drawingVec, -1, 0)
			mesh:WeldPoints(mesh:CountPoints() - 2, mesh:CountPoints() - 3, 0)
		else -- no auto-welding, just start a new curve
			mesh:AddLonePoint(mouseEvent.drawingVec, 0)
			mesh:AppendPoint(mouseEvent.drawingVec, 0)
			mouseEvent.view:DrawMe()
		end
	end

	local ptWidth = 1.0
	local ptOpacity = 1.0
	local ptColorDrift = 0.0
	if (self.widthMode == 1 and mouseEvent.penPressure > 0) then -- pen pressure line width
		ptWidth = LM.Lerp(mouseEvent.penPressure, 1.0 - self.widthVariation, 1.0 + self.widthVariation)
	elseif (self.widthMode == 2) then -- random line width
		local randomVec = LM.Vector3:new_local()
		randomVec:Set(mouseEvent.drawingVec.x, mouseEvent.drawingVec.y, 0.0)
		randomVec = moho:NoiseVector(randomVec, 1.0, self.randScale * mouseEvent.view:Graphics():CurrentScale(false))
		ptWidth = LM.Lerp(randomVec:Mag(), 1.0 - self.widthVariation, 1.0 + self.widthVariation)
	end
	self.previewWidth = ptWidth
	mesh:Point(mesh:CountPoints() - 1).fWidth:SetValue(self.widthFrame, ptWidth)
	mesh:Point(mesh:CountPoints() - 1).fWidth:SetValue(0, ptWidth)
	mesh:Point(mesh:CountPoints() - 1).fTempWidth = ptWidth
	mesh:Point(mesh:CountPoints() - 2).fWidth:SetValue(self.widthFrame, ptWidth)
	mesh:Point(mesh:CountPoints() - 2).fWidth:SetValue(0, ptWidth)
	mesh:Point(mesh:CountPoints() - 2).fTempWidth = ptWidth

	if (self.opacityMode == 1 and mouseEvent.penPressure > 0.001) then -- pen pressure opacity
		if (self.opacityVariation < 0.0) then
			ptOpacity = LM.Lerp(mouseEvent.penPressure, 1.0, 1.0 + self.opacityVariation)
		else
			ptOpacity = LM.Lerp(mouseEvent.penPressure, 1.0 - self.opacityVariation, 1.0)
		end
	elseif (self.opacityMode == 2) then -- random opacity
		local randomVec = LM.Vector3:new_local()
		randomVec:Set(mouseEvent.drawingVec.x, mouseEvent.drawingVec.y, 0.0)
		randomVec = moho:NoiseVector(randomVec, 1.0, self.randScale * mouseEvent.view:Graphics():CurrentScale(false))
		if (self.opacityVariation < 0.0) then
			ptOpacity = LM.Lerp(randomVec:Mag(), 1.0, 1.0 + self.opacityVariation)
		else
			ptOpacity = LM.Lerp(randomVec:Mag(), 1.0 - self.opacityVariation, 1.0)
		end
	end
	mesh:Point(mesh:CountPoints() - 1).fOpacity:SetValue(self.widthFrame, ptOpacity)
	mesh:Point(mesh:CountPoints() - 1).fOpacity:SetValue(0, ptOpacity)
	mesh:Point(mesh:CountPoints() - 1).fTempOpacity = ptOpacity
	mesh:Point(mesh:CountPoints() - 2).fOpacity:SetValue(self.widthFrame, ptOpacity)
	mesh:Point(mesh:CountPoints() - 2).fOpacity:SetValue(0, ptOpacity)
	mesh:Point(mesh:CountPoints() - 2).fTempOpacity = ptOpacity
	
	if (self.colorDriftMode == 1 and mouseEvent.penPressure > 0.001) then -- pen pressure color drift
		ptColorDrift = LM.Lerp(mouseEvent.penPressure, 0.0, self.colorDriftVariation)
	elseif (self.colorDriftMode == 2) then -- random color drift
		local randomVec = LM.Vector3:new_local()
		randomVec:Set(mouseEvent.drawingVec.x, mouseEvent.drawingVec.y, 0.0)
		randomVec = moho:NoiseVector(randomVec, 1.0, self.randScale * mouseEvent.view:Graphics():CurrentScale(false))
		ptColorDrift = LM.Lerp(randomVec:Mag(), 0.0, self.colorDriftVariation)
	end
	mesh:Point(mesh:CountPoints() - 1).fColorDrift:SetValue(self.widthFrame, ptColorDrift)
	mesh:Point(mesh:CountPoints() - 1).fColorDrift:SetValue(0, ptColorDrift)
	mesh:Point(mesh:CountPoints() - 1).fTempColorDrift = ptColorDrift
	mesh:Point(mesh:CountPoints() - 2).fColorDrift:SetValue(self.widthFrame, ptColorDrift)
	mesh:Point(mesh:CountPoints() - 2).fColorDrift:SetValue(0, ptColorDrift)
	mesh:Point(mesh:CountPoints() - 2).fTempColorDrift = ptColorDrift

	self.previousX = mouseEvent.startPt.x
	self.previousY = mouseEvent.startPt.y
	self.previousDrawX = mouseEvent.startPt.x
	self.previousDrawY = mouseEvent.startPt.y
	self.ptWidth = -1
	self.dragging = true
	self.movedFarEnoughToAutoClose = false
	self.prevWeldPt:Set(-1000, -1000)

	for i = self.startingPoint, mesh:CountPoints() - 1 do
		local pt = mesh:Point(i)
		pt.fTempPos:Set(pt.fPos)
	end
end

function LM_Freehand:OnMouseMoved(moho, mouseEvent)
	if (self.eraserMode) then
		local eraserMode = self.eraserMode
		self.eraserMode = true
		LM_Eraser:OnMouseMoved(moho, mouseEvent)
		self.eraserMode = eraserMode
		return
	end

	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	local endStrokeEarly = false

	if (self.dragging) then
		if (math.abs(mouseEvent.pt.x - mouseEvent.startPt.x) > LM_TransformPoints.autoWeldRadius * 2 or math.abs(mouseEvent.pt.y - mouseEvent.startPt.y) > LM_TransformPoints.autoWeldRadius * 2) then
			self.movedFarEnoughToAutoClose = true
		end
	end

	if (self.dragResize) then
		local lineWidth = self.startLineWidth + (mouseEvent.pt.x - mouseEvent.startPt.x) / 600
		local minWidth = moho:PixelToDoc(0.25)
		local maxWidth = moho:PixelToDoc(256.0)
		if (lineWidth < minWidth) then
			lineWidth = minWidth
		end
		if (lineWidth > maxWidth) then
			lineWidth = maxWidth
		end
		moho:SetNewShapeLineWidth(lineWidth)
		mouseEvent.view:DrawMe()
		return
	end

	self.lastMouseVec:Set(mouseEvent.drawingVec)

	if (not(self.autoClose) and not(mouseEvent.altKey) and self.autoWeld) then
		-- Display the upcoming weld points for the user's benefit
		local m = LM.Matrix:new_local()
		local testVec1 = LM.Vector2:new_local()
		local p1 = LM.Point:new_local()
		local dist = 0
		local curveID = -1
		local segID = -1
		local pickWidth = 3
		if (self.dragging) then
			self.endWeldVec:Set(-10000000, -10000000)
			testVec1:Set(mouseEvent.drawingVec)
			moho.drawingLayer:GetFullTransform(moho.frame, m, moho.document)
			m:Transform(testVec1)
			moho.view:Graphics():WorldToScreen(testVec1, p1)
	
			while (pickWidth < LM_TransformPoints.autoWeldRadius) do
				curveID = -1
				segID = -1
				curveID, segID = moho.view:PickEdge(p1, curveID, segID, pickWidth)
				if (curveID >= 0) then -- add a point in the middle of some curve
					local goodPoint = true
					if (curveID == mesh:CountCurves() - 1) then
						local curve = mesh:Curve(curveID)
						local numSegs = curve:CountPoints()
						if (segID > numSegs - 10) then
							goodPoint = false -- don't try to weld right back on myself
						end
					end
					if (goodPoint) then -- don't weld the point back on itself
						self.endWeldVec = mesh:Curve(curveID):ClosestPointOnSegment(segID, mouseEvent.drawingVec, true, true)
						break
					end
				end
				pickWidth = pickWidth + 3
			end
		else
			self.startWeldVec:Set(-10000000, -10000000)
			self.endWeldVec:Set(-10000000, -10000000)
			testVec1:Set(mouseEvent.drawingVec)
			moho.drawingLayer:GetFullTransform(moho.frame, m, moho.document)
			m:Transform(testVec1)
			moho.view:Graphics():WorldToScreen(testVec1, p1)
	
			while (pickWidth < LM_TransformPoints.autoWeldRadius) do
				curveID, segID = moho.view:PickEdge(p1, curveID, segID, pickWidth)
				if (curveID >= 0) then -- add a point in the middle of some curve
					self.startWeldVec = mesh:Curve(curveID):ClosestPointOnSegment(segID, mouseEvent.drawingVec, true, true)
					break
				end
				pickWidth = pickWidth + 3
			end
	
			mouseEvent.view:DrawMe()
		end
	elseif (not self.dragging) then
		if (self.weldEndpoints) then
			self.startWeldVec:Set(-10000000, -10000000)
			self.endWeldVec:Set(-10000000, -10000000)

			closestID = self:NearestEndpoint(moho, mouseEvent, mouseEvent.drawingVec, -1)
			if (closestID >= 0) then -- attach to an existing point
				self.startWeldVec:Set(mesh:Point(closestID).fPos)
			end

			mouseEvent.view:DrawMe()
		end
		mouseEvent.view:DrawMe()
	elseif (not(self.autoClose) and not(self.dragResize) and not(self.autoWeld) and self.weldEndpoints and not self.autoFill and not self.multiStrokeFill) then
		-- See if the end point is close enough to another endpoint so that we should weld them together.
		self.startWeldVec:Set(-10000000, -10000000)
		self.endWeldVec:Set(-10000000, -10000000)

		if (mesh:CountCurves() > 0) then
			local curve = mesh:Curve(mesh:CountCurves() - 1)
			local endPoint = mesh:PointID(curve:Point(curve:CountPoints() - 1))
			closestID = self:NearestEndpoint(moho, mouseEvent, mouseEvent.drawingVec, endPoint)
			if ((not self.weldEndpoints) and (mesh:PointID(curve:Point(0)) ~= closestID)) then
				closestID = -1 -- don't weld unless it closes the curve or weldEndpoints is on
			end
			if (closestID >= 0) then -- attach to an existing point
				self.endWeldVec:Set(mesh:Point(closestID).fPos)
				if (self.movedFarEnoughToAutoClose) then
					endStrokeEarly = true
				end
			end
		end
	-- elseif (not(self.autoClose) and not(self.dragResize) and not(self.autoWeld) and self.weldEndpoints) then
	-- 	if (self.dragging) then
	-- 		self.startWeldVec:Set(-10000000, -10000000)
	-- 		self.endWeldVec:Set(-10000000, -10000000)

	-- 		if (mesh:CountCurves() > 0) then
	-- 			local curve = mesh:Curve(mesh:CountCurves() - 1)
	-- 			local endPoint = mesh:PointID(curve:Point(curve:CountPoints() - 1))
	-- 			closestID = self:NearestEndpoint(moho, mouseEvent, mouseEvent.drawingVec, endPoint)
	-- 			if (closestID >= 0) then -- attach to an existing point
	-- 				self.endWeldVec:Set(mesh:Point(closestID).fPos)
	-- 				if (self.movedFarEnoughToAutoClose) then
	-- 					endStrokeEarly = true
	-- 				end
	-- 			end
	-- 		end
	-- 	else
	-- 		self.startWeldVec:Set(-10000000, -10000000)
	-- 		self.endWeldVec:Set(-10000000, -10000000)

	-- 		closestID = self:NearestEndpoint(moho, mouseEvent, mouseEvent.drawingVec, -1)
	-- 		if (closestID >= 0) then -- attach to an existing point
	-- 			self.startWeldVec:Set(mesh:Point(closestID).fPos)
	-- 		end

	-- 		mouseEvent.view:DrawMe()
	-- 	end
	end
	if (not self.dragging) then
		return
	end

	-- move the most recent point to the current position, and set its width
	local n = mesh:CountPoints()
	local pt = mesh:Point(n - 1)
	pt.fPos:Set(mouseEvent.drawingVec)
	pt.fTempPos:Set(pt.fPos)
	pt.fAnimPos:SetValue(0, mouseEvent.drawingVec)
	local ptWidth = 1.0
	local ptOpacity = 1.0
	local ptColorDrift = 0.0
	local pressure = mouseEvent.penPressure
	if (pressure <= 0.0001) then
		pressure = self.oldPressure
	end
	if (self.widthMode == 1 and pressure > 0) then -- pen pressure line width
		ptWidth = LM.Lerp(pressure, 1.0 - self.widthVariation, 1.0 + self.widthVariation)
		self.oldPressure = pressure
		self.previewWidth = ptWidth
		if (n > 0) then
			local oldPt = mesh:Point(mesh:CountPoints() - 1)
			oldPt.fWidth:SetValue(self.widthFrame, ptWidth)
			oldPt.fWidth:SetValue(0, ptWidth)
			oldPt.fTempWidth = ptWidth
			if (n > 1) then
				oldPt = mesh:Point(mesh:CountPoints() - 2)
				oldPt.fWidth:SetValue(self.widthFrame, ptWidth)
				oldPt.fWidth:SetValue(0, ptWidth)
				oldPt.fTempWidth = ptWidth
			end
		end
	elseif (self.widthMode == 2) then -- random line width
		local randomVec = LM.Vector3:new_local()
		randomVec:Set(mouseEvent.drawingVec.x, mouseEvent.drawingVec.y, 0.0)
		randomVec = moho:NoiseVector(randomVec, 1.0, self.randScale * mouseEvent.view:Graphics():CurrentScale(false))
		ptWidth = LM.Lerp(randomVec:Mag(), 1.0 - self.widthVariation, 1.0 + self.widthVariation)
	end
	pt.fWidth:SetValue(self.widthFrame, ptWidth)
	pt.fWidth:SetValue(0, ptWidth)
	pt.fTempWidth = ptWidth

	if (self.opacityMode == 1 and pressure > 0.001) then -- pen pressure opacity
		if (self.opacityVariation < 0.0) then
			ptOpacity = LM.Lerp(mouseEvent.penPressure, 1.0, 1.0 + self.opacityVariation)
		else
			ptOpacity = LM.Lerp(pressure, 1.0 - self.opacityVariation, 1.0)
		end
	elseif (self.opacityMode == 2) then -- random opacity
		local randomVec = LM.Vector3:new_local()
		randomVec:Set(mouseEvent.drawingVec.x, mouseEvent.drawingVec.y, 0.0)
		randomVec = moho:NoiseVector(randomVec, 1.0, self.randScale * mouseEvent.view:Graphics():CurrentScale(false))
		if (self.opacityVariation < 0.0) then
			ptOpacity = LM.Lerp(randomVec:Mag(), 1.0, 1.0 + self.opacityVariation)
		else
			ptOpacity = LM.Lerp(randomVec:Mag(), 1.0 - self.opacityVariation, 1.0)
		end
	end
	pt.fOpacity:SetValue(self.widthFrame, ptOpacity)
	pt.fOpacity:SetValue(0, ptOpacity)
	pt.fTempOpacity = ptOpacity
	if (n > 0) then
		local oldPt = mesh:Point(mesh:CountPoints() - 1)
		oldPt.fOpacity:SetValue(self.widthFrame, ptOpacity)
		oldPt.fOpacity:SetValue(0, ptOpacity)
		oldPt.fTempOpacity = ptOpacity
		if (n > 1) then
			oldPt = mesh:Point(mesh:CountPoints() - 2)
			oldPt.fOpacity:SetValue(self.widthFrame, ptOpacity)
			oldPt.fOpacity:SetValue(0, ptOpacity)
			oldPt.fTempOpacity = ptOpacity
		end
	end
	
	if (self.colorDriftMode == 1 and pressure > 0.001) then -- pen pressure color drift
		ptColorDrift = LM.Lerp(pressure, 0.0, self.colorDriftVariation)
	elseif (self.colorDriftMode == 2) then -- random color drift
		local randomVec = LM.Vector3:new_local()
		randomVec:Set(mouseEvent.drawingVec.x, mouseEvent.drawingVec.y, 0.0)
		randomVec = moho:NoiseVector(randomVec, 1.0, self.randScale * mouseEvent.view:Graphics():CurrentScale(false))
		ptColorDrift = LM.Lerp(randomVec:Mag(), 0.0, self.colorDriftVariation)
	end
	pt.fColorDrift:SetValue(self.widthFrame, ptColorDrift)
	pt.fColorDrift:SetValue(0, ptColorDrift)
	pt.fTempColorDrift = ptColorDrift
	if (n > 0) then
		local oldPt = mesh:Point(mesh:CountPoints() - 1)
		oldPt.fColorDrift:SetValue(self.widthFrame, ptColorDrift)
		oldPt.fColorDrift:SetValue(0, ptColorDrift)
		oldPt.fTempColorDrift = ptColorDrift
		if (n > 1) then
			oldPt = mesh:Point(mesh:CountPoints() - 2)
			oldPt.fColorDrift:SetValue(self.widthFrame, ptColorDrift)
			oldPt.fColorDrift:SetValue(0, ptColorDrift)
			oldPt.fTempColorDrift = ptColorDrift
		end
	end

	-- test if the mouse has moved far enough for a new point
	local testX = mouseEvent.pt.x - self.previousX
	local testY = mouseEvent.pt.y - self.previousY
	local d = (testX * testX) + (testY * testY)
	if (d > self.pixelTolerance * self.pixelTolerance) then -- add a new point
		if (self.autoFill or self.multiStrokeFill) then
			local curve = mesh:Curve(mesh:CountCurves() - 1)
			curve:SetSegmentOn(curve:CountSegments() - 1, true)
			local numSegs = curve:CountSegments()
			local endSeg = numSegs - 1
			if (self.multiStrokeFill) then
				endSeg = self.multiStrokeStartingSegCount
				if (endSeg < numSegs - 2) then
					endSeg = numSegs - 2
				end
			elseif (self.autoFill) then
				endSeg = numSegs - 2
			end
			for segID = numSegs - 1, endSeg, -1 do
				if (segID < 0) then
					break
				end
				curve:SetSegmentOn(segID, true)
			end
		end

		mesh:AppendPoint(mouseEvent.drawingVec, 0)
		pt = mesh:Point(mesh:CountPoints() - 1)
		pt.fTempPos:Set(mouseEvent.drawingVec)
		pt.fWidth:SetValue(self.widthFrame, ptWidth)
		pt.fWidth:SetValue(0, ptWidth)
		pt.fTempWidth = ptWidth
		pt.fOpacity:SetValue(self.widthFrame, ptOpacity)
		pt.fOpacity:SetValue(0, ptOpacity)
		pt.fTempOpacity = ptOpacity
		pt.fColorDrift:SetValue(self.widthFrame, ptColorDrift)
		pt.fColorDrift:SetValue(0, ptColorDrift)
		pt.fTempColorDrift = ptColorDrift
		self.previousX = mouseEvent.pt.x
		self.previousY = mouseEvent.pt.y
		self.previewWidth = ptWidth
		if (self.tempShape ~= nil) then
			local curveID = mesh:CountCurves() - 1
			local curve = mesh:Curve(curveID)
			for segID = 0, curve:CountSegments() - 1 do
				if (not self.tempShape:ContainsEdge(curveID, segID)) then
					self.tempShape:AddEdge(curveID, segID)
				end
			end
		end

		if (self.autoFill or self.multiStrokeFill) then
			local curve = mesh:Curve(mesh:CountCurves() - 1)
			curve:Point(0):SetCurvature(MOHO.PEAKED, 0)
			curve:Point(curve:CountPoints() - 1):SetCurvature(MOHO.PEAKED, 0)
			curve:Point(curve:CountPoints() - 2):SetCurvature(MOHO.SMOOTH, 0)
			curve:SetSegmentOn(curve:CountSegments() - 1, false)
			if (self.tempShape ~= nil) then
				self.tempShape.fHasFill = true
			end
		end
	end

	if (self.autoOutline or self.autoFill or self.multiStrokeFill) then
		if (self.tempShape == nil) then
			local filled = false
			local curve = mesh:Curve(mesh:CountCurves() - 1)
			if (self.autoFill or self.multiStrokeFill) then
				curve.fClosed = true
				filled = true
			end
			for i = 0, curve:CountPoints() - 1 do
				curve:Point(i).fSelected = true
			end
			local shapeID = moho:CreateShape(filled, false, 0)
			if (shapeID >= 0) then
				self.tempShape = mesh:Shape(shapeID)
				if (not self.autoOutline) then
					self.tempShape.fHasOutline = false
				end
			end
		end
	end

	self:SmoothCurve(moho)

	self:TaperCurve(moho, mesh)

	if (moho.frame ~= 0) then
		moho.drawingLayer:UpdateCurFrame()
	end
	mouseEvent.view:DrawMe()
	self.previousDrawX = mouseEvent.pt.x
	self.previousDrawY = mouseEvent.pt.y

	if (not(self.dragResize) and (self.autoFill or self.multiStrokeFill)) then
		-- See if the end point is close enough to the start of the curve to weld it closed.
		if (mesh:CountCurves() > 0 and self.movedFarEnoughToAutoClose) then
			local curve = mesh:Curve(mesh:CountCurves() - 1)
			local startPt = curve:Point(0)
			local endPt = curve:Point(curve:CountPoints() - 1)

			local testVec1 = LM.Vector2:new_local()
			testVec1:Set(startPt.fPos)
			local testVec2 = LM.Vector2:new_local()
			testVec2:Set(endPt.fPos)

			-- convert the two chosen points to pixel coordinates
			-- this is to make sure that they are actually close enough in screen space
			local p1 = LM.Point:new_local()
			local p2 = LM.Point:new_local()
			local m = LM.Matrix:new_local()
			moho.drawingLayer:GetFullTransform(moho.frame, m, moho.document)
			m:Transform(testVec1)
			m:Transform(testVec2)
			mouseEvent.view:Graphics():WorldToScreen(testVec1, p1)
			mouseEvent.view:Graphics():WorldToScreen(testVec2, p2)
			p1.x = p1.x - p2.x
			p1.y = p1.y - p2.y
			closest = (p1.x * p1.x) + (p1.y * p1.y)
			if (closest < LM_TransformPoints.autoWeldRadius * LM_TransformPoints.autoWeldRadius) then
				endStrokeEarly = true
				curve:SetSegmentOn(curve:CountSegments() - 1, true)
			end
		end
	end

	self.didEndStrokeEarly = false
	if (endStrokeEarly) then
		local wasPreviouslyActivated = self.multiStrokeFill

		self.didEndStrokeEarly = true
		local b = self.weldEndpoints
		self.weldEndpoints = true -- temporarily in order to weld the shape closed
		self:OnMouseUp(moho, mouseEvent)
		self.weldEndpoints = b
		self.multiStrokeFill = false
		
		if (not self.multiStrokeFill and wasPreviouslyActivated) then
			-- start a new fill if the previous shape auto-closed
			self.multiStrokeCurveID = -1
			self.multiStrokePointCount = -1
			self.multiStrokeFill = true
		end
	end
end

function LM_Freehand:OnMouseUp(moho, mouseEvent)
	if (self.eraserMode) then
		LM_Eraser:OnMouseUp(moho, mouseEvent)
		self.eraserMode = false
		return
	end

	if (self.dragResize) then
		self.dragResize = false
		mouseEvent.view:DrawMe()
		return
	end

	if (not self.dragging) then
		return
	end
	self.dragging = false
	self.startWeldVec:Set(-10000000, -10000000)
	self.endWeldVec:Set(-10000000, -10000000)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	moho:LayerAsVector(moho.drawingLayer):PauseContinuousTriangulation(true)

	if (self.tempShape ~= nil and not (self.autoFill or self.multiStrokeFill)) then
		mesh:DeleteShape(mesh:ShapeID(self.tempShape))
		self.tempShape = nil
	end

	local newShapeID = -1

	local n = mesh:CountPoints()
	if (mesh:CountPoints() > self.startingPoint + 2) then
		-- the last two points may lie on top of each other - if so, delete one
		local v = mesh:Point(n - 1).fPos - mesh:Point(n - 2).fPos
		if (v:Mag() < 1e-6) then
			mesh:Point(n - 2).fSelected = true
			if (mesh:Point(n - 1):CountCurves() < 2) then
				mesh:DeletePoint(n - 1, false)
			end
		end
	end

	mesh:SelectNone()

	self:TaperCurve(moho, mesh)

	if (self.autoClose and mesh:CountPoints() > self.startingPoint + 2) then
		-- close the shape
		local farOutVec = LM.Vector2:new_local()
		farOutVec = mesh:Point(mesh:CountPoints() - 1).fPos

		if (not (self.widthTaperStart and self.widthTaperEnd)) then
			-- equalize the widths at the endpoints, so they can be connected smoothly
			local tempW = mesh:Point(self.startingPoint + 1).fWidth.value
			mesh:Point(self.startingPoint).fWidth:SetValue(self.widthFrame, tempW)
			mesh:Point(self.startingPoint).fTempWidth = tempW
			tempW = mesh:Point(mesh:CountPoints() - 2).fWidth.value
			mesh:Point(mesh:CountPoints() - 1).fWidth:SetValue(self.widthFrame, tempW)
			mesh:Point(mesh:CountPoints() - 1).fTempWidth = tempW
		end
		
		if (not (self.opacityTaperStart and self.opacityTaperEnd)) then
			-- equalize the opacities at the endpoints, so they can be connected smoothly
			local tempO = mesh:Point(self.startingPoint + 1).fOpacity.value
			mesh:Point(self.startingPoint).fOpacity:SetValue(self.widthFrame, tempO)
			mesh:Point(self.startingPoint).fTempOpacity = tempO
			tempO = mesh:Point(mesh:CountPoints() - 2).fOpacity.value
			mesh:Point(mesh:CountPoints() - 1).fOpacity:SetValue(self.widthFrame, tempO)
			mesh:Point(mesh:CountPoints() - 1).fTempOpacity = tempO
		end

		mesh:AddPoint(farOutVec, -1, 0)
		mesh:Point(mesh:CountPoints() - 1).fPos = mesh:Point(self.startingPoint).fPos

		tempW = mesh:Point(mesh:CountPoints() - 3).fWidth.value
		mesh:Point(mesh:CountPoints() - 2).fWidth:SetValue(self.widthFrame, tempW)
		mesh:Point(mesh:CountPoints() - 2).fTempWidth = tempW

		local tempO = mesh:Point(mesh:CountPoints() - 3).fOpacity.value
		mesh:Point(mesh:CountPoints() - 2).fOpacity:SetValue(self.widthFrame, tempO)
		mesh:Point(mesh:CountPoints() - 2).fTempOpacity = tempO
		
		local tempD = mesh:Point(mesh:CountPoints() - 3).fColorDrift.value
		mesh:Point(mesh:CountPoints() - 2).fColorDrift:SetValue(self.widthFrame, tempD)
		mesh:Point(mesh:CountPoints() - 2).fTempColorDrift = tempD

		mesh:WeldPoints(mesh:CountPoints() - 2, mesh:CountPoints() - 3, 0)

		tempW = mesh:Point(self.startingPoint).fWidth.value
		mesh:Point(mesh:CountPoints() - 1).fWidth:SetValue(self.widthFrame, tempW)
		mesh:Point(mesh:CountPoints() - 1).fTempWidth = tempW
		
		tempO = mesh:Point(self.startingPoint).fOpacity.value
		mesh:Point(mesh:CountPoints() - 1).fOpacity:SetValue(self.widthFrame, tempO)
		mesh:Point(mesh:CountPoints() - 1).fTempOpacity = tempO
		
		tempD = mesh:Point(self.startingPoint).fColorDrift.value
		mesh:Point(mesh:CountPoints() - 1).fColorDrift:SetValue(self.widthFrame, tempD)
		mesh:Point(mesh:CountPoints() - 1).fTempColorDrift = tempD

		mesh:WeldPoints(mesh:CountPoints() - 1, self.startingPoint, 0)

		if (self.hideAutoClosedSegment and self.autoOutline) then
			local curve = mesh:Curve(mesh:CountCurves() - 1)
			curve:SetSegmentOn(curve:CountSegments() - 1, false)
		end
	end

	if ((self.autoFill or self.multiStrokeFill) and not self.didEndStrokeEarly) then
		local curve = mesh:Curve(mesh:CountCurves() - 1)
		curve:SetSegmentOn(curve:CountSegments() - 1, false)
	end

	-- Look for sharp angles that should be converted into corner points
	local cornerDistanceThreshold = 16 -- desired pixel distance to make corner points
	if (cornerDistanceThreshold > 0) then -- compute a world space distance to consider for corners
		local g = mouseEvent.view:Graphics()
		local matrix = LM.Matrix:new_local()

		moho.drawingLayer:GetFullTransform(moho.frame, matrix, moho.document)

		local v1 = LM.Vector2:new_local()
		v1 = mouseEvent.view:Point2Vec(mouseEvent.pt, matrix)
		local p2 = LM.Point:new_local()
		p2:Set(mouseEvent.pt.x + cornerDistanceThreshold, mouseEvent.pt.y)
		local v2 = LM.Vector2:new_local()
		v2 = mouseEvent.view:Point2Vec(p2, matrix)
		v1 = v1 - v2
		cornerDistanceThreshold = v1:SquaredMag()

		g:Pop()
	end
	local cornerAngleThreshold = math.cos(math.rad(70)) -- adjust this angle to make the script more or less sensitive to corners
	local curve = mesh:Curve(mesh:CountCurves() - 1)
	local startID = 0
	if (self.multiStrokeFill) then
		startID = self.multiStrokeStartingCurvePtID
	end
	for i = startID, curve:CountPoints() - 1 do
		if (curve.fClosed or (i > 0 and i < curve:CountPoints() - 1)) then
			local v1 = curve:Point(i + 1).fPos - curve:Point(i).fPos
			local v2 = curve:Point(i - 1).fPos - curve:Point(i).fPos
			if (v1:SquaredMag() < cornerDistanceThreshold and v1:SquaredMag() < cornerDistanceThreshold) then
				v1:NormMe()
				v2:NormMe()
				local dotProd = v1:Dot(v2)
				if (dotProd > -cornerAngleThreshold) then
					local curvature = curve:Curvature(i)
					curvature:SetValue(0, MOHO.PEAKED)
				end
			end
		end
	end

	mesh:EnableCleanup(true, true)

--	if (self.smoothingValue > 0 and (mesh:CountPoints() > self.startingPoint + 2)) then
	if (mesh:CountPoints() > self.startingPoint + 2) then
		-- adaptive freehand, remove "straight" sections of the curve
		-- this algorithm starts at level 1 on the slider
		local simplifyValue = self.simplifyValue
		if ((self.autoFill or self.multiStrokeFill) and simplifyValue >= 10) then
			simplifyValue = simplifyValue - 5
		end
		if (simplifyValue < 0) then
			simplifyValue = 0
		end
		local epsilon = MOHO.SimplifyEpsilon(simplifyValue)
		mesh:Curve(mesh:CountCurves() - 1):SelectCurvePoints()
		moho:AddPointKeyframe(0)
		if (self.multiStrokeFill) then
			mesh:SelectNone()
			-- print(self.startingPoint)
			for i = self.multiStrokeStartingCurvePtID, curve:CountPoints() - 1 do
				curve:Point(i).fSelected = true
			end
		end
--		mesh:SimplifyCurve(mesh:CountCurves() - 1, math.rad(self.angleTolerance))
		mesh:AdvancedCurveSimplification(mesh:CountCurves() - 1, 0, 0.0, epsilon, 0.01)
		if (self.multiStrokeFill) then
			self.multiStrokePointCount = mesh:CountPoints()
		end
	end

	if (mesh:CountPoints() > self.startingPoint + 1) then
		if ((not self.autoClose) and (self.widthTaperStart or self.widthTaperEnd or self.opacityTaperStart or self.opacityTaperEnd)) then
			local curve = mesh:Curve(mesh:CountCurves() - 1)
			if (curve:CountPoints() == 2) then
				mesh:AddPoint(curve:GetPercentLocation(0.5), mesh:CountCurves() - 1, 0, 0)
				local pt = mesh:Point(mesh:CountPoints() - 1)
				pt.fWidth:SetValue(self.widthFrame, 1.0)
				pt.fTempWidth = 1.0
				pt.fOpacity:SetValue(self.widthFrame, 1.0)
				pt.fTempOpacity = 1.0
				pt.fColorDrift:SetValue(self.widthFrame, 0.0)
				pt.fTempColorDrift = 0.0
			end
		end
	end

	if ((not self.autoWeld) and self.weldEndpoints) then
		moho:AddPointKeyframe(0)
		if (self.bindStartTo >= 0) then
			-- the initial point should be welded to an existing point
			-- we do this after drawing the curve to keep the two curves separate until done drawing
			mesh:WeldPoints(self.startingPoint, self.bindStartTo, 0)
		end
		local curve = mesh:Curve(mesh:CountCurves() - 1)
		local endPoint = mesh:PointID(curve:Point(curve:CountPoints() - 1))
		local bindEndTo = self:NearestEndpoint(moho, mouseEvent, mouseEvent.drawingVec, endPoint)
		if (bindEndTo >= 0 and bindEndTo ~= self.bindStartTo) then
			local pt = mesh:Point(endPoint - 1)
			local width = pt.fWidth.value
			local opacity = pt.fOpacity.value
			local colorDrift = pt.fColorDrift.value
			mesh:WeldPoints(endPoint, bindEndTo, 0)
			-- mesh:WeldPoints(bindEndTo, endPoint, 0) floop
			pt = mesh:Point(bindEndTo)
			pt.fWidth:SetValue(0, width)
			pt.fOpacity:SetValue(0, opacity)
			pt.fColorDrift:SetValue(0, colorDrift)
			pt:SetCurvature(MOHO.SMOOTH, 0)
			pt:ResetControlHandles(0)
		end
	end

	local savedFill = LM_TransformPoints.autoFill
	local savedStroke = LM_TransformPoints.autoStroke
	LM_TransformPoints.autoFill = self.autoFill
	LM_TransformPoints.autoStroke = self.autoOutline
	if (not(self.autoClose) and not(mouseEvent.altKey) and self.autoWeld) then
		local awr = LM_TransformPoints.autoWeldRadius
		LM_TransformPoints.autoWeldRadius = 3
		MOHO.WeldFullCurve(moho, moho.drawingLayer, mesh, mesh:CountCurves() - 1, mouseEvent.view)
		LM_TransformPoints.autoWeldRadius = awr
	end
	LM_TransformPoints.autoFill = savedFill
	LM_TransformPoints.autoStroke = savedStroke

	local curve = mesh:Curve(mesh:CountCurves() - 1)

	if ((self.autoFill or self.multiStrokeFill) and not self.didEndStrokeEarly) then
		curve:Point(0):SetCurvature(MOHO.PEAKED, 0)
		curve:Point(curve:CountPoints() - 1):SetCurvature(MOHO.PEAKED, 0)
	end

	-- auto-trim dangling ends
	if (self.autoWeld and (self.trimStart or self.trimEnd) and (not curve.fClosed)) then
		local firstPt = 0
		local lastPt = curve:CountPoints() - 1
		-- find the first welded point
		for i = 0, curve:CountPoints() - 1 do
			if (curve:Point(i):CountCurves() > 1) then
				firstPt = i
				break
			end
		end
		-- find the last welded point
		for i = curve:CountPoints() - 1, 0, -1 do
			if (curve:Point(i):CountCurves() > 1) then
				lastPt = i
				break
			end
		end
		if (self.trimStart and self.trimEnd and firstPt ~= lastPt) then
			-- trim both the start and end dangling segments
			for i = curve:CountPoints() - 1, lastPt + 1, -1 do
				local pt = curve:Point(i)
				mesh:DeletePoint(mesh:PointID(pt))
			end
			for i = 0, firstPt - 1 do
				local pt = curve:Point(0)
				mesh:DeletePoint(mesh:PointID(pt))
			end
		elseif (self.trimStart and self.trimEnd) then
			-- figure out which is shortest, the start or ending dangling end, and trim that
			local endlength, startlength = 0, 0
			for i = curve:CountSegments() - 1, lastPt, -1 do
				endlength = endlength + curve:SegmentLength(i)
			end
			for i = 0, firstPt - 1 do
				startlength = startlength + curve:SegmentLength(i)
			end
			
			if (startlength > endlength) then
				for i = curve:CountPoints() - 1, lastPt + 1, -1 do
					local pt = curve:Point(i)
					mesh:DeletePoint(mesh:PointID(pt))
				end
			else
				for i = 0, firstPt - 1 do
					local pt = curve:Point(0)
					mesh:DeletePoint(mesh:PointID(pt))
				end
			end
		elseif (self.trimStart and firstPt > 0) then
			-- trim just the starting dangling segment
			for i = 0, firstPt - 1 do
				local pt = curve:Point(0)
				mesh:DeletePoint(mesh:PointID(pt))
			end
		elseif (self.trimEnd and lastPt < curve:CountPoints() - 1) then
			-- trim just the ending dangling segment
			for i = curve:CountPoints() - 1, lastPt + 1, -1 do
				local pt = curve:Point(i)
				mesh:DeletePoint(mesh:PointID(pt))
			end
		end
	end

	-- select the points in this new curve
	for i = 0, curve:CountPoints() - 1 do
		curve:Point(i).fSelected = true
	end
	if (self.bindStartTo >= 0) then
		mesh:Point(self.bindStartTo).fSelected = true
	end

	-- remove extra point width keyframes
	if (moho.drawingLayerFrame ~= 0) then
		for i = 0, curve:CountPoints() - 1 do
			local pt = curve:Point(i)
			pt.fWidth:AddKey(0)
			if (pt.fWidth:CountKeys() > 1) then
				pt.fWidth:DeleteKey(moho.drawingLayerFrame)
			end
		end
	end

	-- create shapes if necessary
	local freestandingCurve = true
	if (self.autoFill or self.multiStrokeFill) then
		-- do not create any shape now
	elseif (self.autoClose) then
		-- first case, automatically closed outlines
		freestandingCurve = false
		if (self.autoFill or self.autoOutline) then
			local filled = self.autoFill
			if (self.multiStrokeFill) then
				filled = true
			end
			local shapeID = LM_TransformPoints:CreateShape(moho, mesh, mesh:CountPoints() - 1, filled)
			if (shapeID >= 0) then
				newShapeID = shapeID
				if (not self.autoFill) then
					mesh:Shape(shapeID).fHasFill = false
				else
					if (mesh:Shape(shapeID).fFillAllowed) then
						mesh:Shape(shapeID).fHasFill = true
					end
					moho:NewKeyframe(CHANNEL_FILL)
				end
				if (not self.autoOutline) then
					mesh:Shape(shapeID).fHasOutline = false
				else
					mesh:Shape(shapeID).fHasOutline = true
					moho:NewKeyframe(CHANNEL_LINE)
				end
			end
		end
	elseif (not(mouseEvent.altKey) and self.autoWeld) then
		-- second case, automatically welded outlines
		local testX = mouseEvent.pt.x - self.prevWeldPt.x
		local testY = mouseEvent.pt.y - self.prevWeldPt.y
		local d = (testX * testX) + (testY * testY)
		if (d > self.nearWeldThreshold) then -- don't try welding the end of the curve if we've recently welded a midpoint
			LM_PaintBucket.prepUndo = true
			if (LM_PaintBucket:AutoWeld(moho, mesh:CountCurves() - 1)) then
				freestandingCurve = false
				if (self.autoFill) then
					local shapeID = LM_TransformPoints:CreateShape(moho, mesh, mesh:CountPoints() - 1, true)
					if (shapeID >= 0) then
						newShapeID = shapeID
						if (mesh:Shape(shapeID).fFillAllowed) then
							mesh:Shape(shapeID).fHasFill = true
						end
						moho:NewKeyframe(CHANNEL_FILL)
						if (not self.autoOutline) then
							mesh:Shape(shapeID).fHasOutline = false
						else
							mesh:Shape(shapeID).fHasOutline = true
							moho:NewKeyframe(CHANNEL_LINE)
						end
						-- Check to see if an existing shape is already covered by this new one - if so, delete that existing shape
						for i = mesh:CountShapes() - 2, 0, -1 do
							local shape = mesh:Shape(i)
							if (shape:AllPointsSelected()) then
								mesh:DeleteShape(i)
								if (i < newShapeID) then
									newShapeID = newShapeID - 1
								elseif (i == newShapeID) then
									newShapeID = -1
								end
							end
						end
					else
						freestandingCurve = true
					end
				else
					freestandingCurve = true
				end
			else
				freestandingCurve = true
			end
		end
	end
	if (freestandingCurve and (self.autoFill or self.autoOutline) and (not self.multiStrokeFill)) then
		-- third case, a freestanding curve
		local curve = mesh:Curve(mesh:CountCurves() - 1)
		for i = 0, curve:CountPoints() - 1 do
			local pt = curve:Point(i)
			pt.fSelected = true
		end
		local filled = self.autoFill
		if (self.multiStrokeFill) then
			filled = true
		end
		local shapeID = moho:CreateShape(filled, false, 0, false)
		if (shapeID < 0 and self.autoOutline) then
			shapeID = moho:CreateShape(false, false, 0, false)
			if (shapeID >= 0) then
				mesh:Shape(shapeID).fFillAllowed = false
			end
		end
		if (shapeID >= 0) then
			if (not self.autoOutline) then
				mesh:Shape(shapeID).fHasOutline = false
			end
			newShapeID = shapeID
			-- Check to see if an existing shape is already covered by this new one - if so, delete that existing shape
			for i = mesh:CountShapes() - 2, 0, -1 do
				local shape = mesh:Shape(i)
				if (shape:AllPointsSelected()) then
					mesh:DeleteShape(i)
					if (i < newShapeID) then
						newShapeID = newShapeID - 1
					elseif (i == newShapeID) then
						newShapeID = -1
					end
				end
			end
		end
		moho:NewKeyframe(CHANNEL_LINE)
	end

	self.mergeStrokes = false
	if (self.mergeStrokes and mesh:CountShapes() >= 2 and newShapeID > mesh:CountShapes() - 2 and (not self.multiStrokeFill)) then -- try to merge strokes
		local oldShape = mesh:Shape(mesh:CountShapes() - 2)
		local newShape = mesh:Shape(newShapeID)

		if (newShape:ArePropertiesEqual(oldShape) and oldShape.fHasOutline and (not (oldShape.fHasFill or newShape.fHasFill))) then
			local curveID = -1
			local segID = -1
			for edgeID = 0, newShape:CountEdges() - 1 do
				curveID, segID = newShape:GetEdge(edgeID, curveID, segID)
				if (not oldShape:ContainsEdge(curveID, segID)) then
					oldShape:AddEdge(curveID, segID)
				end
			end
			mesh:DeleteShape(newShapeID)
		end
	end

	if (self.tempShape ~= nil and self.multiStrokeFill) then
		self.tempShape.fSelected = true
	end
	self.tempShape = nil

	moho:AddPointKeyframe(0)
	moho:NewKeyframe(CHANNEL_POINT)
	moho:NewKeyframe(CHANNEL_CURVE)
	moho:UpdateSelectedChannels()
	moho:LayerAsVector(moho.drawingLayer):PauseContinuousTriangulation(false)
	moho:UpdateUI()
end

function LM_Freehand:OnKeyDown(moho, keyEvent)
	if (self.dragging) then
		return
	end
	LM_SelectPoints:OnKeyDown(moho, keyEvent)
	--[[
	-- This is some test code used to reproduce problems with the WeldFullCurve function.
	-- It should not be enabled for production builds.
	moho.document:PrepUndo(moho.drawingLayer)
	local mesh = moho:DrawingMesh()
	MOHO.WeldFullCurve(moho, moho.drawingLayer, mesh, mesh:CountCurves() - 1, keyEvent.view)
	]]
end

function LM_Freehand:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformPoints:OnInputDeviceEvent(moho, deviceEvent)
end

function LM_Freehand:DrawMe(moho, view)
	if (self.eraserMode) then
		LM_Eraser:DrawMe(moho, view)
		return
	end

	if (not self.dragging and self.autoOutline) then
		MOHO.DrawToolSizeCircle(moho, view, self.lastMouseVec, moho:NewShapeLineWidth(), self.dragResize)
	end

	if (LM_TransformPoints.fillingShape) then
		local g = view:Graphics()
		local matrix = LM.Matrix:new_local()

		moho.drawingLayer:GetFullTransform(moho.frame, matrix, moho.document)
		g:Push()
		g:ApplyMatrix(matrix)

		view:DrawPreviewShape()

		g:Pop()
		return
	end

	local g = view:Graphics()
	local matrix = LM.Matrix:new_local()

	moho.drawingLayer:GetFullTransform(moho.frame, matrix, moho.document)
	g:Push()
	g:ApplyMatrix(matrix)

	g:SetColor(255, 0, 0, 128)
	g:SetSmoothing(true)
	g:SetBezierTolerance(2)
	g:FillCircle(self.startWeldVec, moho:PixelToDoc(LM_TransformPoints.autoWeldRadius) / g:CurrentScale(false))
	g:FillCircle(self.endWeldVec, moho:PixelToDoc(LM_TransformPoints.autoWeldRadius) / g:CurrentScale(false))
	g:SetSmoothing(false)

	g:Pop()
end

function LM_Freehand:TaperCurve(moho, mesh)
	for i = self.startingPoint, mesh:CountPoints() - 1 do
		local pt = mesh:Point(i)
		pt.fWidth.value = pt.fTempWidth
		pt.fWidth:SetValue(self.widthFrame, pt.fWidth.value)
		pt.fOpacity.value = pt.fTempOpacity
		pt.fOpacity:SetValue(self.widthFrame, pt.fOpacity.value)
	end

	local skipClosedCurve = self.autoClose
	if (self.autoClose and self.hideAutoClosedSegment and self.autoOutline) then
		skipClosedCurve = false
	end
	if ((self.widthTaperStart or self.widthTaperEnd or self.opacityTaperStart or self.opacityTaperEnd) and (not skipClosedCurve)) then
		local curve = mesh:Curve(mesh:CountCurves() - 1)
		if (curve:CountPoints() == 2) then
			return
		end

		-- taper the beginning and/or the end of the new line
		local f = 1.0
		local dist = 0
		local prevV = LM.Vector2:new_local()
		
		-- Old method: tapering happens over 1/4 of the curve
		prevV:Set(mesh:Point(self.startingPoint).fPos)
		for i = self.startingPoint + 1, mesh:CountPoints() - 1 do
			local pt = mesh:Point(i)
			dist = dist + (pt.fPos - prevV):Mag()
			prevV:Set(pt.fPos)
		end
		dist = dist / 4
		
		-- New method: Tapering length is based on the current stroke width
		local taperDist = moho:NewShapeLineWidth() * 4
		if (taperDist > dist) then
			taperDist = dist
		end
		dist = taperDist

		-- Width tapering
		if (self.widthTaperStart and not(self.disableTaperStart)) then
			-- beginning of the curve
			local n = 1
			local testDist = 0
			prevV:Set(mesh:Point(self.startingPoint).fPos)
			for i = self.startingPoint + 1, mesh:CountPoints() - 1 do
				local pt = mesh:Point(i)
				testDist = testDist + (pt.fPos - prevV):Mag()
				prevV:Set(pt.fPos)
				if (testDist >= dist) then
					break
				end
				n = n + 1
			end
			for i = self.startingPoint, self.startingPoint + n - 1 do
				f = (i - self.startingPoint) / n
				f = LM.Lerp(f, self.widthTaperPercent, 1.0)
				local pt = mesh:Point(i)
				pt.fWidth:SetValue(self.widthFrame, pt.fWidth.value * f)
			end
		end

		if (self.widthTaperEnd and not(self.disableTaperEnd)) then
			-- end of the curve
			local numP = mesh:CountPoints()
			local n = 1
			local testDist = 0
			prevV:Set(mesh:Point(numP - 1).fPos)
			for i = numP - 2, self.startingPoint, -1 do
				local pt = mesh:Point(i)
				testDist = testDist + (pt.fPos - prevV):Mag()
				prevV:Set(pt.fPos)
				if (testDist >= dist) then
					break
				end
				n = n + 1
			end
			for i = numP - 1, numP - n, -1 do
				f = (numP - 1 - i) / n
				f = LM.Lerp(f, self.widthTaperPercent, 1.0)
				local pt = mesh:Point(i)
				pt.fWidth:SetValue(self.widthFrame, pt.fWidth.value * f)
			end
		end

		-- Opacity tapering (or fading)
		if (self.opacityTaperStart and not(self.disableTaperStart)) then
			-- beginning of the curve
			local n = 1
			local testDist = 0
			prevV:Set(mesh:Point(self.startingPoint).fPos)
			for i = self.startingPoint + 1, mesh:CountPoints() - 1 do
				local pt = mesh:Point(i)
				testDist = testDist + (pt.fPos - prevV):Mag()
				prevV:Set(pt.fPos)
				if (testDist >= dist) then
					break
				end
				n = n + 1
			end
			for i = self.startingPoint, self.startingPoint + n - 1 do
				f = (i - self.startingPoint) / n
				f = LM.Lerp(f, self.opacityTaperPercent, 1.0)
				local pt = mesh:Point(i)
				pt.fOpacity:SetValue(self.widthFrame, pt.fOpacity.value * f)
			end
		end

		if (self.opacityTaperEnd and not(self.disableTaperEnd)) then
			-- end of the curve
			local numP = mesh:CountPoints()
			local n = 1
			local testDist = 0
			prevV:Set(mesh:Point(numP - 1).fPos)
			for i = numP - 2, self.startingPoint, -1 do
				local pt = mesh:Point(i)
				testDist = testDist + (pt.fPos - prevV):Mag()
				prevV:Set(pt.fPos)
				if (testDist >= dist) then
					break
				end
				n = n + 1
			end
			for i = numP - 1, numP - n, -1 do
				f = (numP - 1 - i) / n
				f = LM.Lerp(f, self.opacityTaperPercent, 1.0)
				local pt = mesh:Point(i)
				pt.fOpacity:SetValue(self.widthFrame, pt.fOpacity.value * f)
			end
		end
	end
end

function LM_Freehand:IsMultiStrokeFillAllowed(moho)
	local wasPreviouslyActivated = self.multiStrokeFill

	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		self.multiStrokeFill = false
	end
	if (not self.multiStrokeFill) then
		return false
	elseif (self.multiStrokeCurveID >= 0 and self.multiStrokeCurveID ~= mesh:CountCurves() - 1) then
		self.multiStrokeFill = false
	-- If I re-enable the test below, then the user won't be able to undo in the middle of a multi-stroke fill.
	-- It makes the tool more aggressive about exiting out of multi-stroke mode.
	-- elseif (self.multiStrokePointCount >= 0 and self.multiStrokePointCount ~= mesh:CountPoints()) then
	-- 	self.multiStrokeFill = false
	else
		local shapeID = mesh:CountShapes() - 1
		if (shapeID >= 0 and self.multiStrokeCurveID >= 0) then
			if (not mesh:Shape(shapeID).fSelected) then
				self.multiStrokeFill = false
			end
		end
	end

	if (not self.multiStrokeFill and wasPreviouslyActivated) then
		-- start a new fill if the escape key was pressed or the color was changed
		self.multiStrokeCurveID = -1
		self.multiStrokePointCount = -1
		self.multiStrokeFill = true
	end

	return self.multiStrokeFill
end

-- **************************************************
-- Freehand dialog
-- **************************************************

local LM_FreehandDialog = {}

function LM_FreehandDialog:new()
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Tool/Freehand/FreehandOptions=Freehand Options"), LM_FreehandDialog)
	local l = d:GetLayout()

--[[
	l:PushH()
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Freehand/PixelTolerance=Pixel tolerance")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Freehand/AngleTolerance=Angle tolerance")), LM.GUI.ALIGN_LEFT)
		l:Pop()
		l:PushV()
			d.pixelText = LM.GUI.TextControl(0, "000", 0, LM.GUI.FIELD_UINT)
			l:AddChild(d.pixelText, LM.GUI.ALIGN_LEFT)
			d.angleText = LM.GUI.TextControl(0, "000", 0, LM.GUI.FIELD_UINT)
			l:AddChild(d.angleText, LM.GUI.ALIGN_LEFT)
		l:Pop()
	l:Pop()
]]

	l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Freehand/PenPressureVariation=Pen pressure variation")), LM.GUI.ALIGN_LEFT)
	l:PushH()
		l:AddPadding()
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Freehand/Width=Width")), LM.GUI.ALIGN_LEFT)
			if (MOHO.IsMohoPro()) then
				l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Freehand/BrushOpacity=Brush opacity")), LM.GUI.ALIGN_LEFT)
				l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Freehand/BrushColorDrift=Brush color drift")), LM.GUI.ALIGN_LEFT)
			end
		l:Pop()
		l:PushV()
			d.widthVariationText = LM.GUI.TextControl(0, "100.00", 0, LM.GUI.FIELD_FLOAT)
			d.widthVariationText:SetPercentageMode(true)
			d.widthVariationText:SetWheelInc(10)
			l:AddChild(d.widthVariationText, LM.GUI.ALIGN_LEFT)
			
			if (MOHO.IsMohoPro()) then
				d.opacityVariationText = LM.GUI.TextControl(0, "100.00", 0, LM.GUI.FIELD_FLOAT)
				d.opacityVariationText:SetPercentageMode(true)
				d.opacityVariationText:SetWheelInc(10)
				l:AddChild(d.opacityVariationText, LM.GUI.ALIGN_LEFT)
				
				d.colorVariationText = LM.GUI.TextControl(0, "100.00", 0, LM.GUI.FIELD_FLOAT)
				d.colorVariationText:SetPercentageMode(true)
				d.colorVariationText:SetWheelInc(10)
				l:AddChild(d.colorVariationText, LM.GUI.ALIGN_LEFT)
			end
		l:Pop()
		l:PushV()
			l:PushH(LM.GUI.ALIGN_LEFT, 2)
				l:AddChild(LM.GUI.StaticText(" "), LM.GUI.ALIGN_LEFT) -- used to pad out the spacing
				d.widthPressureCheck = LM.GUI.ImageButton("ScriptResources/freehand/penpressure", MOHO.Localize("/Scripts/Tool/Freehand/UsePenPressure=Use pen pressure"), true, LM_Freehand.W_PRESSURE_0, true)
				l:AddChild(d.widthPressureCheck)
				d.widthRandomCheck = LM.GUI.ImageButton("ScriptResources/freehand/random", MOHO.Localize("/Scripts/Tool/Freehand/Random=Random"), true, LM_Freehand.W_PRESSURE_1, true)
				l:AddChild(d.widthRandomCheck)
				d.widthNoneCheck = LM.GUI.ImageButton("ScriptResources/freehand/nopressure", MOHO.Localize("/Scripts/Tool/Freehand/None=None"), true, LM_Freehand.W_PRESSURE_2, true)
				l:AddChild(d.widthNoneCheck)
			l:Pop()
			if (MOHO.IsMohoPro()) then
				l:PushH(LM.GUI.ALIGN_LEFT, 2)
					l:AddChild(LM.GUI.StaticText(" "), LM.GUI.ALIGN_LEFT) -- used to pad out the spacing
					d.opacityPressureCheck = LM.GUI.ImageButton("ScriptResources/freehand/penpressure", MOHO.Localize("/Scripts/Tool/Freehand/UsePenPressure=Use pen pressure"), true, LM_Freehand.O_PRESSURE_0, true)
					l:AddChild(d.opacityPressureCheck)
					d.opacityRandomCheck = LM.GUI.ImageButton("ScriptResources/freehand/random", MOHO.Localize("/Scripts/Tool/Freehand/Random=Random"), true, LM_Freehand.O_PRESSURE_1, true)
					l:AddChild(d.opacityRandomCheck)
					d.opacityNoneCheck = LM.GUI.ImageButton("ScriptResources/freehand/nopressure", MOHO.Localize("/Scripts/Tool/Freehand/None=None"), true, LM_Freehand.O_PRESSURE_2, true)
					l:AddChild(d.opacityNoneCheck)
				l:Pop()
				l:PushH(LM.GUI.ALIGN_LEFT, 2)
					l:AddChild(LM.GUI.StaticText(" "), LM.GUI.ALIGN_LEFT) -- used to pad out the spacing
					d.colorPressureCheck = LM.GUI.ImageButton("ScriptResources/freehand/penpressure", MOHO.Localize("/Scripts/Tool/Freehand/UsePenPressure=Use pen pressure"), true, LM_Freehand.C_PRESSURE_0, true)
					l:AddChild(d.colorPressureCheck)
					d.colorRandomCheck = LM.GUI.ImageButton("ScriptResources/freehand/random", MOHO.Localize("/Scripts/Tool/Freehand/Random=Random"), true, LM_Freehand.C_PRESSURE_1, true)
					l:AddChild(d.colorRandomCheck)
					d.colorNoneCheck = LM.GUI.ImageButton("ScriptResources/freehand/nopressure", MOHO.Localize("/Scripts/Tool/Freehand/None=None"), true, LM_Freehand.C_PRESSURE_2, true)
					l:AddChild(d.colorNoneCheck)
				l:Pop()
			end
		l:Pop()
	l:Pop()

	l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Freehand/StrokeEnds=Stroke ends")), LM.GUI.ALIGN_LEFT)
	l:PushH()
		l:AddPadding()
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Freehand/Width=Width")), LM.GUI.ALIGN_LEFT)
			if (MOHO.IsMohoPro()) then
				l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Freehand/BrushOpacity=Brush opacity")), LM.GUI.ALIGN_LEFT)
			end
		l:Pop()
		l:PushV()
			d.widthTaperPercent = LM.GUI.TextControl(0, "100.00", 0, LM.GUI.FIELD_UFLOAT)
			d.widthTaperPercent:SetPercentageMode(true)
			d.widthTaperPercent:SetWheelInc(10)
			l:AddChild(d.widthTaperPercent, LM.GUI.ALIGN_LEFT)
			
			if (MOHO.IsMohoPro()) then
				d.opacityTaperPercent = LM.GUI.TextControl(0, "100.00", 0, LM.GUI.FIELD_UFLOAT)
				d.opacityTaperPercent:SetPercentageMode(true)
				d.opacityTaperPercent:SetWheelInc(10)
				l:AddChild(d.opacityTaperPercent, LM.GUI.ALIGN_LEFT)
			end
		l:Pop()
		l:PushV()
			l:PushH(LM.GUI.ALIGN_LEFT, 2)
				l:AddChild(LM.GUI.StaticText(" "), LM.GUI.ALIGN_LEFT) -- used to pad out the spacing
				d.widthStartCheck = LM.GUI.ImageButton("ScriptResources/freehand/widthstart", MOHO.Localize("/Scripts/Tool/Freehand/TaperStart=Taper start"), true, LM_Freehand.TAPER, true)
				l:AddChild(d.widthStartCheck)
				d.widthEndCheck = LM.GUI.ImageButton("ScriptResources/freehand/widthend", MOHO.Localize("/Scripts/Tool/Freehand/TaperEnd=Taper end"), true, LM_Freehand.TAPER, true)
				l:AddChild(d.widthEndCheck)
			l:Pop()
			if (MOHO.IsMohoPro()) then
				l:PushH(LM.GUI.ALIGN_LEFT, 2)
					l:AddChild(LM.GUI.StaticText(" "), LM.GUI.ALIGN_LEFT) -- used to pad out the spacing
					d.opacityStartCheck = LM.GUI.ImageButton("ScriptResources/freehand/opacitystart", MOHO.Localize("/Scripts/Tool/Freehand/FadeStart=Fade start"), true, LM_Freehand.TAPER, true)
					l:AddChild(d.opacityStartCheck)
					d.opacityEndCheck = LM.GUI.ImageButton("ScriptResources/freehand/opacityend", MOHO.Localize("/Scripts/Tool/Freehand/FadeEnd=Fade end"), true, LM_Freehand.TAPER, true)
					l:AddChild(d.opacityEndCheck)
				l:Pop()
			end
		l:Pop()
	l:Pop()

	l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Freehand/Smoothing=Smoothing:")), LM.GUI.ALIGN_LEFT)
	d.smoothing = LM.GUI.Slider(64, false, true, LM_Freehand.SMOOTHING)
	d.smoothing:SetRange(0, 5)
	l:AddChild(d.smoothing, LM.GUI.ALIGN_FILL)

	l:PushH()
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/Freehand/PointReductionLabel=Point reduction")))
		d.simplifyText = LM.GUI.TextControl(0, "100.00", 0, LM.GUI.FIELD_UFLOAT)
		d.simplifyText:SetPercentageMode(true)
		d.simplifyText:SetWheelInc(10)
		l:AddChild(d.simplifyText)
	l:Pop()

	l:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/Freehand/Reset=Reset"), LM_Freehand.RESET))

	return d
end

function LM_FreehandDialog:UpdateWidgets()
	--self.pixelText:SetValue(LM_Freehand.pixelTolerance)
	--self.angleText:SetValue(LM_Freehand.angleTolerance)

	--
	if (LM_Freehand.widthMode == 1) then
		self.widthPressureCheck:SetValue(true)
		self.widthRandomCheck:SetValue(false)
		self.widthNoneCheck:SetValue(false)
	elseif (LM_Freehand.widthMode == 2) then
		self.widthPressureCheck:SetValue(false)
		self.widthRandomCheck:SetValue(true)
		self.widthNoneCheck:SetValue(false)
	else
		self.widthPressureCheck:SetValue(false)
		self.widthRandomCheck:SetValue(false)
		self.widthNoneCheck:SetValue(true)
	end
	
	if (MOHO.IsMohoPro()) then
		if (LM_Freehand.opacityMode == 1) then
			self.opacityPressureCheck:SetValue(true)
			self.opacityRandomCheck:SetValue(false)
			self.opacityNoneCheck:SetValue(false)
		elseif (LM_Freehand.opacityMode == 2) then
			self.opacityPressureCheck:SetValue(false)
			self.opacityRandomCheck:SetValue(true)
			self.opacityNoneCheck:SetValue(false)
		else
			self.opacityPressureCheck:SetValue(false)
			self.opacityRandomCheck:SetValue(false)
			self.opacityNoneCheck:SetValue(true)
		end
		
		if (LM_Freehand.colorDriftMode == 1) then
			self.colorPressureCheck:SetValue(true)
			self.colorRandomCheck:SetValue(false)
			self.colorNoneCheck:SetValue(false)
		elseif (LM_Freehand.colorDriftMode == 2) then
			self.colorPressureCheck:SetValue(false)
			self.colorRandomCheck:SetValue(true)
			self.colorNoneCheck:SetValue(false)
		else
			self.colorPressureCheck:SetValue(false)
			self.colorRandomCheck:SetValue(false)
			self.colorNoneCheck:SetValue(true)
		end
	end

	--
	self.widthVariationText:SetValue(LM_Freehand.widthVariation)
	self.widthVariationText:Enable(LM_Freehand.widthMode > 0)
	
	if (MOHO.IsMohoPro()) then
		self.opacityVariationText:SetValue(LM_Freehand.opacityVariation)
		self.opacityVariationText:Enable(LM_Freehand.opacityMode > 0)
		
		self.colorVariationText:SetValue(LM_Freehand.colorDriftVariation)
		self.colorVariationText:Enable(LM_Freehand.colorDriftMode > 0)
	end

	--
	self.widthStartCheck:SetValue(LM_Freehand.widthTaperStart)
	self.widthEndCheck:SetValue(LM_Freehand.widthTaperEnd)
	self.widthTaperPercent:SetValue(LM_Freehand.widthTaperPercent)
	self.widthTaperPercent:Enable(LM_Freehand.widthTaperStart or LM_Freehand.widthTaperEnd)
	
	if (MOHO.IsMohoPro()) then
		self.opacityStartCheck:SetValue(LM_Freehand.opacityTaperStart)
		self.opacityEndCheck:SetValue(LM_Freehand.opacityTaperEnd)
		self.opacityTaperPercent:SetValue(LM_Freehand.opacityTaperPercent)
		self.opacityTaperPercent:Enable(LM_Freehand.opacityTaperStart or LM_Freehand.opacityTaperEnd)
	end

	--
	LM_Freehand.smoothingValue = LM.Round(LM_Freehand.smoothingValue)
	LM_Freehand.smoothingValue = LM.Clamp(LM_Freehand.smoothingValue, 0, LM_Freehand.maximumSmoothingValue)
	self.smoothing:SetValue(LM_Freehand.smoothingValue)
	self.simplifyText:SetValue(LM_Freehand.simplifyValue / 100.0)
end

function LM_FreehandDialog:OnValidate()
	local b = true
--[[
	if (not self:Validate(self.pixelText, 2, 1000)) then
		b = false
	end
	if (not self:Validate(self.angleText, 0, 60)) then
		b = false
	end
]]

	if (not self:Validate(self.widthTaperPercent, 0, 2)) then
		b = false
	end

	if (MOHO.IsMohoPro()) then
		if (not self:Validate(self.opacityTaperPercent, 0, 2)) then
			b = false
		end
	end

	if (not self:Validate(self.simplifyText, 0, 1)) then
		b = false
	end
	return b
end

function LM_FreehandDialog:OnOK()
	--LM_Freehand.pixelTolerance = self.pixelText:IntValue()
	--LM_Freehand.angleTolerance = self.angleText:IntValue()

	if (self.widthPressureCheck:Value()) then
		LM_Freehand.widthMode = 1
	elseif (self.widthRandomCheck:Value()) then
		LM_Freehand.widthMode = 2
	else
		LM_Freehand.widthMode = 0
	end
	
	if (MOHO.IsMohoPro()) then
		if (self.opacityPressureCheck:Value()) then
			LM_Freehand.opacityMode = 1
		elseif (self.opacityRandomCheck:Value()) then
			LM_Freehand.opacityMode = 2
		else
			LM_Freehand.opacityMode = 0
		end
		
		if (self.colorPressureCheck:Value()) then
			LM_Freehand.colorDriftMode = 1
		elseif (self.colorRandomCheck:Value()) then
			LM_Freehand.colorDriftMode = 2
		else
			LM_Freehand.colorDriftMode = 0
		end
	end

	LM_Freehand.widthVariation = self.widthVariationText:FloatValue()
	if (MOHO.IsMohoPro()) then
		LM_Freehand.opacityVariation = self.opacityVariationText:FloatValue()
		LM_Freehand.colorDriftVariation = self.colorVariationText:FloatValue()
	end

	LM_Freehand.widthTaperStart = self.widthStartCheck:Value()
	LM_Freehand.widthTaperEnd = self.widthEndCheck:Value()
	LM_Freehand.widthTaperPercent = self.widthTaperPercent:FloatValue()
	
	if (MOHO.IsMohoPro()) then
		LM_Freehand.opacityTaperStart = self.opacityStartCheck:Value()
		LM_Freehand.opacityTaperEnd = self.opacityEndCheck:Value()
		LM_Freehand.opacityTaperPercent = self.opacityTaperPercent:FloatValue()
	end

	LM_Freehand.simplifyValue = self.simplifyText:FloatValue() * 100.0
end

function LM_FreehandDialog:HandleMessage(msg)
	if (msg == LM_Freehand.W_PRESSURE_0) then
		self.widthPressureCheck:SetValue(true)
		self.widthRandomCheck:SetValue(false)
		self.widthNoneCheck:SetValue(false)
		self.widthVariationText:Enable(true)
	elseif (msg == LM_Freehand.W_PRESSURE_1) then
		self.widthPressureCheck:SetValue(false)
		self.widthRandomCheck:SetValue(true)
		self.widthNoneCheck:SetValue(false)
		self.widthVariationText:Enable(true)
	elseif (msg == LM_Freehand.W_PRESSURE_2) then
		self.widthPressureCheck:SetValue(false)
		self.widthRandomCheck:SetValue(false)
		self.widthNoneCheck:SetValue(true)
		self.widthVariationText:Enable(false)

	elseif (msg == LM_Freehand.O_PRESSURE_0) then
		self.opacityPressureCheck:SetValue(true)
		self.opacityRandomCheck:SetValue(false)
		self.opacityNoneCheck:SetValue(false)
		self.opacityVariationText:Enable(true)
	elseif (msg == LM_Freehand.O_PRESSURE_1) then
		self.opacityPressureCheck:SetValue(false)
		self.opacityRandomCheck:SetValue(true)
		self.opacityNoneCheck:SetValue(false)
		self.opacityVariationText:Enable(true)
	elseif (msg == LM_Freehand.O_PRESSURE_2) then
		self.opacityPressureCheck:SetValue(false)
		self.opacityRandomCheck:SetValue(false)
		self.opacityNoneCheck:SetValue(true)
		self.opacityVariationText:Enable(false)
		
	elseif (msg == LM_Freehand.C_PRESSURE_0) then
		self.colorPressureCheck:SetValue(true)
		self.colorRandomCheck:SetValue(false)
		self.colorNoneCheck:SetValue(false)
		self.colorVariationText:Enable(true)
	elseif (msg == LM_Freehand.C_PRESSURE_1) then
		self.colorPressureCheck:SetValue(false)
		self.colorRandomCheck:SetValue(true)
		self.colorNoneCheck:SetValue(false)
		self.colorVariationText:Enable(true)
	elseif (msg == LM_Freehand.C_PRESSURE_2) then
		self.colorPressureCheck:SetValue(false)
		self.colorRandomCheck:SetValue(false)
		self.colorNoneCheck:SetValue(true)
		self.colorVariationText:Enable(false)
		
	elseif (msg == LM_Freehand.TAPER) then
		LM_Freehand.widthTaperStart = self.widthStartCheck:Value()
		LM_Freehand.widthTaperEnd = self.widthEndCheck:Value()
		self.widthTaperPercent:Enable(LM_Freehand.widthTaperStart or LM_Freehand.widthTaperEnd)

		if (MOHO.IsMohoPro()) then
			LM_Freehand.opacityTaperStart = self.opacityStartCheck:Value()
			LM_Freehand.opacityTaperEnd = self.opacityEndCheck:Value()
			self.opacityTaperPercent:Enable(LM_Freehand.opacityTaperStart or LM_Freehand.opacityTaperEnd)
		end
	elseif (msg == LM_Freehand.SMOOTHING) then
		LM_Freehand.smoothingValue = self.smoothing:Value()
		LM_Freehand.smoothingValue = LM.Round(LM_Freehand.smoothingValue)
		LM_Freehand.smoothingValue = LM.Clamp(LM_Freehand.smoothingValue, 0, LM_Freehand.maximumSmoothingValue)
	elseif (msg == LM_Freehand.RESET) then
		LM_Freehand.pixelTolerance = 2--10
		LM_Freehand.angleTolerance = 10--10
		LM_Freehand.widthMode = 1 -- 0: none, 1: pen pressure, 2: random
		LM_Freehand.widthVariation = 0.75
		LM_Freehand.opacityMode = 1 -- 0: none, 1: pen pressure, 2: random
		LM_Freehand.opacityVariation = 1.0
		LM_Freehand.colorDriftMode = 1 -- 0: none, 1: pen pressure, 2: random
		LM_Freehand.colorDriftVariation = 1.0
		LM_Freehand.widthTaperStart = false
		LM_Freehand.widthTaperEnd = false
		LM_Freehand.widthTaperPercent = LM_Freehand.defaultTaper
		LM_Freehand.opacityTaperStart = false
		LM_Freehand.opacityTaperEnd = false
		LM_Freehand.opacityTaperPercent = LM_Freehand.defaultTaper
		LM_Freehand.smoothingValue = 0
		LM_Freehand.simplifyValue = 15
		self:UpdateWidgets()
	end
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_Freehand.AUTOCLOSE = MOHO.MSG_BASE
LM_Freehand.WELDENDS = MOHO.MSG_BASE + 1
LM_Freehand.AUTOFILL = MOHO.MSG_BASE + 2
LM_Freehand.AUTOOUTLINE = MOHO.MSG_BASE + 3
LM_Freehand.MULTISTROKEFILL = MOHO.MSG_BASE + 4
LM_Freehand.MERGESTROKES = MOHO.MSG_BASE + 5
LM_Freehand.HIDEAUTOCLOSE = MOHO.MSG_BASE + 6
LM_Freehand.AUTOWELD = MOHO.MSG_BASE + 7
LM_Freehand.TRIMSTART = MOHO.MSG_BASE + 8
LM_Freehand.TRIMEND = MOHO.MSG_BASE + 9
LM_Freehand.W_PRESSURE_0 = MOHO.MSG_BASE + 10
LM_Freehand.W_PRESSURE_1 = MOHO.MSG_BASE + 11
LM_Freehand.W_PRESSURE_2 = MOHO.MSG_BASE + 12
LM_Freehand.O_PRESSURE_0 = MOHO.MSG_BASE + 13
LM_Freehand.O_PRESSURE_1 = MOHO.MSG_BASE + 14
LM_Freehand.O_PRESSURE_2 = MOHO.MSG_BASE + 15
LM_Freehand.C_PRESSURE_0 = MOHO.MSG_BASE + 16
LM_Freehand.C_PRESSURE_1 = MOHO.MSG_BASE + 17
LM_Freehand.C_PRESSURE_2 = MOHO.MSG_BASE + 18
LM_Freehand.TAPER = MOHO.MSG_BASE + 19
LM_Freehand.SMOOTHING = MOHO.MSG_BASE + 20
LM_Freehand.RESET = MOHO.MSG_BASE + 21

LM_Freehand.pixelTolerance = 4
LM_Freehand.angleTolerance = 10
LM_Freehand.autoClose = false
LM_Freehand.weldEndpoints = false
LM_Freehand.hideAutoClosedSegment = true
LM_Freehand.autoWeld = false
LM_Freehand.autoFill = false
LM_Freehand.autoOutline = true
LM_Freehand.trimStart = true
LM_Freehand.trimEnd = true
LM_Freehand.widthMode = 1 -- 0: none, 1: pen pressure, 2: random
LM_Freehand.widthVariation = 0.75
LM_Freehand.opacityMode = 1 -- 0: none, 1: pen pressure, 2: random
LM_Freehand.opacityVariation = 1.0
LM_Freehand.colorDriftMode = 1 -- 0: none, 1: pen pressure, 2: random
LM_Freehand.colorDriftVariation = 1.0
LM_Freehand.widthTaperStart = false
LM_Freehand.widthTaperEnd = false
LM_Freehand.widthTaperPercent = LM_Freehand.defaultTaper
LM_Freehand.opacityTaperStart = false
LM_Freehand.opacityTaperEnd = false
LM_Freehand.opacityTaperPercent = LM_Freehand.defaultTaper
LM_Freehand.smoothingValue = 0 -- 0:off, 5:maximum
LM_Freehand.maximumSmoothingValue = 5
LM_Freehand.mergeStrokes = false

function LM_Freehand:DoLayout(moho, layout)
	self.dlog = LM_FreehandDialog:new()
	self.popup = LM.GUI.PopupDialog(MOHO.Localize("/Scripts/Tool/Freehand/FreehandOptions=Freehand Options"))
	self.popup:SetDialog(self.dlog)
	layout:AddChild(self.popup)

--	self.autoWeldCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Freehand/AutoWeld=Auto-weld"), self.AUTOWELD)
--	layout:AddChild(self.autoWeldCheck)

--	self.trimStartCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Freehand/TrimStart=Trim start"), self.TRIMSTART)
--	layout:AddChild(self.trimStartCheck)

--	self.trimEndCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Freehand/TrimEnd=Trim end"), self.TRIMEND)
--	layout:AddChild(self.trimEndCheck)

	self.weldEndpointsCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Freehand/WeldEnds=Weld ends"), self.WELDENDS)
	layout:AddChild(self.weldEndpointsCheck)
	
	layout:AddChild(LM.GUI.Divider(true), LM.GUI.ALIGN_FILL)

--	self.autoCloseCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Freehand/AutoClose=Auto close"), self.AUTOCLOSE)
--	layout:AddChild(self.autoCloseCheck)

	self.autoFillCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Freehand/AutoFill=Auto-fill"), self.AUTOFILL)
	layout:AddChild(self.autoFillCheck)

	self.autoOutlineCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Freehand/AutoStroke=Auto-stroke"), self.AUTOOUTLINE)
	layout:AddChild(self.autoOutlineCheck)

	if (MOHO.IsMohoPro()) then
		self.multiStrokeFillCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Freehand/MultiStrokeFill=Multi-stroke fill"), self.MULTISTROKEFILL)
		layout:AddChild(self.multiStrokeFillCheck)
	end

	-- self.mergeStrokeCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Freehand/MergeStrokes=Merge strokes"), self.MERGESTROKES)
	-- layout:AddChild(self.mergeStrokeCheck)

--	self.hideAutoCloseSegmentCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/Freehand/HideAutoClosedSegment=Hide auto-closed segment"), self.HIDEAUTOCLOSE)
--	layout:AddChild(self.hideAutoCloseSegmentCheck)
end

function LM_Freehand:UpdateWidgets(moho)
	if (moho:CurrentTool() ~= "LM_Freehand") then
		return
	end

	local multiStroke = self.multiStrokeFill
	self:IsMultiStrokeFillAllowed(moho)
	if (multiStroke and not self.multiStrokeFill) then
		moho:UpdateUI()
	end

	if (self.multiStrokeFill) then
		self.weldEndpointsCheck:SetValue(true)
		self.weldEndpointsCheck:Enable(false)
		self.autoFillCheck:SetValue(true)
		self.autoFillCheck:Enable(false)
	elseif (self.autoFill) then
		self.weldEndpointsCheck:SetValue(true)
		self.weldEndpointsCheck:Enable(false)
		self.autoFillCheck:SetValue(true)
		self.autoFillCheck:Enable(true)
	else
		self.weldEndpointsCheck:SetValue(self.weldEndpoints)
		self.weldEndpointsCheck:Enable(true)
		self.autoFillCheck:SetValue(self.autoFill)
		self.autoFillCheck:Enable(true)
	end

--	self.autoCloseCheck:SetValue(LM_Freehand.autoClose)
	self.autoOutlineCheck:SetValue(LM_Freehand.autoOutline)
	if (MOHO.IsMohoPro()) then
		self.multiStrokeFillCheck:SetValue(LM_Freehand.multiStrokeFill)
	end
	-- self.mergeStrokeCheck:SetValue(LM_Freehand.mergeStrokes)
--	self.hideAutoCloseSegmentCheck:SetValue(LM_Freehand.hideAutoClosedSegment)
--	self.hideAutoCloseSegmentCheck:Enable(LM_Freehand.autoClose and LM_Freehand.autoOutline)

--	self.autoWeldCheck:SetValue(self.autoWeld)
--	self.autoWeldCheck:Enable(not self.autoClose)

--	self.trimStartCheck:SetValue(self.trimStart)
--	self.trimEndCheck:SetValue(self.trimEnd)
--	self.trimStartCheck:Enable(self.autoWeld and (not self.autoClose))
--	self.trimEndCheck:Enable(self.autoWeld and (not self.autoClose))
end

function LM_Freehand:HandleMessage(moho, view, msg)
--	if (msg == self.AUTOCLOSE) then
--		self.autoClose = self.autoCloseCheck:Value()
--		self.autoWeldCheck:Enable(not self.autoClose)
--		self.trimStartCheck:Enable(self.autoWeld and (not self.autoClose))
--		self.trimEndCheck:Enable(self.autoWeld and (not self.autoClose))
--		self.hideAutoCloseSegmentCheck:Enable(self.autoClose)
--		moho:UpdateUI()
	if (msg == self.WELDENDS) then
		self.weldEndpoints = self.weldEndpointsCheck:Value()
		moho:UpdateUI()
	elseif (msg == self.AUTOFILL) then
		self.autoFill = self.autoFillCheck:Value()
		moho:UpdateUI()
	elseif (msg == self.AUTOOUTLINE) then
		self.autoOutline = self.autoOutlineCheck:Value()
		moho:UpdateUI()
	elseif (msg == self.MULTISTROKEFILL) then
		if (MOHO.IsMohoPro()) then
			self.multiStrokeFill = self.multiStrokeFillCheck:Value()
			self.multiStrokeCurveID = -1
			self.multiStrokePointCount = -1
			self:IsMultiStrokeFillAllowed(moho)
			moho:UpdateUI()
		end
	-- elseif (msg == self.MERGESTROKES) then
	-- 	self.mergeStrokes = self.mergeStrokeCheck:Value()
	-- 	moho:UpdateUI()
--	elseif (msg == self.HIDEAUTOCLOSE) then
--		self.hideAutoClosedSegment = self.hideAutoCloseSegmentCheck:Value()
--		moho:UpdateUI()
--	elseif (msg == self.AUTOWELD) then
--		self.autoWeld = self.autoWeldCheck:Value()
--		moho:UpdateUI()
--	elseif (msg == self.TRIMSTART) then
--		self.trimStart = self.trimStartCheck:Value()
--		moho:UpdateUI()
--	elseif (msg == self.TRIMEND) then
--		self.trimEnd = self.trimEndCheck:Value()
--		moho:UpdateUI()
	end
end
