-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_PaintBucket"

-- **************************************************
-- General information about this script
-- **************************************************

LM_PaintBucket = {}

LM_PaintBucket.BASE_STR = 2740

function LM_PaintBucket:Name()
	return "Paint Bucket"
end

function LM_PaintBucket:Version()
	return "6.0"
end

function LM_PaintBucket:IsBeginnerScript()
	return true
end

function LM_PaintBucket:Description()
	return MOHO.Localize("/Scripts/Tool/PaintBucket/Description=Click to fill a closed region with color (click-drag to preview the fill)")
end

function LM_PaintBucket:BeginnerDescription()
	return MOHO.Localize("/Scripts/Tool/PaintBucket/BeginnerDescription=Click inside a closed shape to fill it with the current combination of colors and styles. Only completely closed shapes can be filled. The Fill and Stroke color can be changed in the Style window (Window > Style).")
end

function LM_PaintBucket:BeginnerDisabledDescription()
	return MOHO.Localize("/Scripts/Tool/PaintBucket/BeginnerDisabledDescription=You need to create a vector drawing first using the 'Add Point', 'Freehand' or 'Draw Shape' tool before you can use this tool. You need to be on Frame 0 in the Timeline to use this tool.")
end

function LM_PaintBucket:Creator()
	return "Lost Marble LLC"
end

function LM_PaintBucket:UILabel()
	return(MOHO.Localize("/Scripts/Tool/PaintBucket/PaintBucket=Paint Bucket"))
end

function LM_PaintBucket:LoadPrefs(prefs)
	self.creationMode = prefs:GetInt("LM_PaintBucket.creationMode", 0)
	self.autoWeld = prefs:GetBool("LM_PaintBucket.autoWeld", true)
	self.simplifyValue = prefs:GetInt("LM_PaintBucket.simplifyValue", 10)
	-- self.extendEdges = prefs:GetBool("LM_PaintBucket.extendEdges", true)
	self.pixelExpansion = prefs:GetInt("LM_PaintBucket.pixelExpansion", 2)
end

function LM_PaintBucket:SavePrefs(prefs)
	prefs:SetInt("LM_PaintBucket.creationMode", self.creationMode)
	prefs:SetBool("LM_PaintBucket.autoWeld", self.autoWeld)
	prefs:SetInt("LM_PaintBucket.simplifyValue", self.simplifyValue)
	-- prefs:SetBool("LM_PaintBucket.extendEdges", self.extendEdges)
	prefs:SetInt("LM_PaintBucket.pixelExpansion", self.pixelExpansion)
end

function LM_PaintBucket:ResetPrefs()
	self.creationMode = 0
	self.autoWeld = true
	self.simplifyValue = 10
	self.pixelExpansion = 2
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_PaintBucket.dragging = false
LM_PaintBucket.prepUndo = false
LM_PaintBucket.creationMode = 0 -- 0:fill, 1:outline, 2:both
LM_PaintBucket.simplifyValue = 10
LM_PaintBucket.autoWeld = true
LM_PaintBucket.extendEdges = false
LM_PaintBucket.pixelExpansion = 2

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_PaintBucket:IsEnabled(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	if (moho.drawingLayer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	if (moho:CountEdges() > 0) then
		return true
	end
	return false
end

function LM_PaintBucket:IsRelevant(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_PaintBucket:OnMouseDown(moho, mouseEvent)
	--local selShape = mouseEvent.view:PickShape(mouseEvent.pt)
	--if (selShape >= 0) then
	--	local mesh = moho:DrawingMesh()
	--	return
	--end
	self.prepUndo = false
	self.dragging = true
	self:OnMouseMoved(moho, mouseEvent)
end

function LM_PaintBucket:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	mesh:SelectNone()
	local curveID = -1
	local segID = -1
	curveID, segID = self:SelectEdge(mesh, mouseEvent)
	if (curveID >= 0) then
		local curve = mesh:Curve(curveID)
		if (curve.fClosed) then
		else
			self:AutoWeld(moho, curveID)
			mesh:SelectConnected()
		end
	else
		local extension = 0
		if (self.extendEdges) then
			extension = 20
		end
		mouseEvent.view:FloodSelect(mouseEvent.pt, 1, true, extension)
	end
	mouseEvent.view:DrawMe()
end

function LM_PaintBucket:OnMouseUp(moho, mouseEvent)
	local extension = 0
	if (self.extendEdges) then
		extension = 20
	end
	local mesh = moho:DrawingMesh()
	mesh:SelectNone()
	local traceableFill = false
	local curveID = -1
	local segID = -1
	curveID, segID = self:SelectEdge(mesh, mouseEvent)
	if (curveID >= 0) then
		local curve = mesh:Curve(curveID)
		if (not curve.fClosed) then
			mesh:SelectConnected()
		end
	else
		-- First try - fill based on strokes
		traceableFill = mouseEvent.view:FloodSelect(mouseEvent.pt, 1, true, extension, true, self.pixelExpansion)

		if (not traceableFill) then
			-- Next try to fill based on construction curves
			mouseEvent.view:FloodSelect(mouseEvent.pt, 1, true, extension)
			
			if (moho:CountSelectedEdges() < 1) then
				-- Reset the view to make the selected shape fully visible, then try filling it again
				mouseEvent.view:FloodSelect(mouseEvent.pt, 1, false, extension)
				mesh:SelectConnected()
				mouseEvent.view:ResetView(1)
				MOHO.Redraw()
	
				local g = mouseEvent.view:Graphics()
				local matrix = LM.Matrix:new_local()
				moho.drawingLayer:GetFullTransform(moho.frame, matrix, moho.document)
				g:BeginDraw()
				g:Push()
				g:ApplyMatrix(matrix)
				moho.view:Graphics():WorldToScreen(mouseEvent.drawingVec, mouseEvent.pt)
				g:Pop()
				g:EndDraw()
				
				-- Now try a stroke fill again
				traceableFill = mouseEvent.view:FloodSelect(mouseEvent.pt, 1, true, extension, true, self.pixelExpansion)
				if (not traceableFill) then
					-- And finally one last try at a construction curve fill
					mouseEvent.view:FloodSelect(mouseEvent.pt, 1, true, extension)
				end
			end
		end
	end

	if (moho:CountSelectedEdges(true) > 0 or traceableFill) then
		local mesh = moho:DrawingMesh()
		if (not self.prepUndo) then
			self.prepUndo = true
			moho.document:PrepUndo(moho.drawingLayer)
			moho.document:SetDirty()
		end
		local shapeID = -1
		--shapeID = mouseEvent.view:PickShape(mouseEvent.pt)
		if (shapeID < 0) then
			local fillable = false
			-- first try to create a fill no matter what to see if it's valid
			local existingShapeID = mouseEvent.view:PickShape(mouseEvent.pt) -- see if there is already a shape at the clicked location
			local fillCol = nil
			local lineCol = nil
			if (existingShapeID >= 0) then -- try to create a fill normally
				if (self.creationMode == 0) then -- fill only
					shapeID = moho:CreateShape(true, false, 0, true, false, false, true)
				elseif (self.creationMode == 1) then -- stroke only
					shapeID = moho:CreateShape(true, false, 0, true, true, true, false)
				else -- both fill and stroke
					shapeID = moho:CreateShape(true, false, 0)
				end
			else -- try to create a fill behind the neighboring shapes
				shapeID = moho:CreateShape(true, true, 0)
			end
			if (shapeID >= 0) then
				fillable = true
			end
			if (existingShapeID >= 0 and existingShape == shapeID) then
				-- modifying an existing shape, don't change fill/stroke status
			else
				if (shapeID >= 0 and self.creationMode == 0) then
					local shape = mesh:Shape(shapeID)
					shape.fHasOutline = false
				end
				if (shapeID >= 0 and self.creationMode == 1) then
					local shape = mesh:Shape(shapeID)
					shape.fHasFill = false
				end
			end
			if (shapeID < 0 and curveID >= 0) then
				shapeID = moho:CreateShape(false, false, 0) -- try to create an outline
				if (shapeID >= 0) then
					local shape = mesh:Shape(shapeID)
					if (self.creationMode == 0) then
						shape.fHasOutline = false
					elseif (self.creationMode == 1) then
						shape.fHasFill = false
					end
				end
			end
			if (shapeID < 0) then -- create a shape by tracing the flood fill
				local tracingNeeded = true
				if (self.autoWeld) then
					-- Weld curves together, then fill them
					tracingNeeded = false

					local sourcePoints = {}
					local existingShapeID = mouseEvent.view:PickShape(mouseEvent.pt)
					mouseEvent.view:FloodSelect(mouseEvent.pt, 1, true, extension)
					mesh:SelectConnected()

					self:Weld(moho, mesh)
					mouseEvent.view:FloodSelect(mouseEvent.pt, 1, true, extension)
					local frame = moho.drawingLayerFrame

					for a = 0, mesh:CountCurves() - 1 do
						local curve = mesh:Curve(a)
						for i = 0, curve:CountPoints() - 1 do
							local point = curve:Point(i)
							local curvature = curve:Curvature(i):GetValue(frame)
							local handle1 = curve:GetControlHandle(i, frame, true)
							local handle2 = curve:GetControlHandle(i, frame, false)
							table.insert(sourcePoints, {point = point, curvature = curvature, handle1 = handle1, handle2 = handle2, ptID = i, curve = curve})
						end
					end

					self:Split(moho, mesh)
					mouseEvent.view:FloodSelect(mouseEvent.pt, 1, true, extension)	

					if (self.creationMode == 0) then -- fill only
						shapeID = moho:CreateShape(true, false, 0, true, false, false, true)
					elseif (self.creationMode == 1) then -- stroke only
						shapeID = moho:CreateShape(true, false, 0, true, true, true, false)
					else -- both fill and stroke
						shapeID = moho:CreateShape(true, false, 0)
					end
					if (shapeID >= 0) then
						local shape = mesh:Shape(shapeID)
						if (self.creationMode == 0) then
							shape.fHasOutline = false
						elseif (self.creationMode == 1) then
							shape.fHasFill = false
						end
						if (existingShapeID >= 0) then
							mesh:PlaceShapeAbove(shapeID, existingShapeID)
						else
							mesh:LowerShape(shapeID, true)
						end

						mesh:SelectNone()

						for i, point in ipairs(sourcePoints) do
							point['point'].fSelected = true
						end

						mesh:SelectInverse()
						MOHO.DeleteSelectedPoints(mesh)

						-- if (shape ~= nil) then
							shape:SelectAllPoints()
						-- end

						for i, point in ipairs(sourcePoints) do
							point['curve']:SetCurvature(point['ptID'], point['curvature'], frame)
							point['curve']:SetControlHandle(point['ptID'], point['handle1'], frame, true, false)
							point['curve']:SetControlHandle(point['ptID'], point['handle2'], frame, false, false)
						end
					else
						-- Welding or shape construction failed. Undo, and try tracing instead.
						tracingNeeded = true
						moho.document:Undo()
						moho.document:PrepUndo(moho.drawingLayer)
					end
				end
				if (tracingNeeded) then
					-- Trace the closed region
					local existingShapeID = mouseEvent.view:PickShape(mouseEvent.pt)
					mouseEvent.view:FloodSelect(mouseEvent.pt, 1, true, extension, traceableFill, self.pixelExpansion)
					mesh:SelectNone()
					shapeID = moho:TraceWhitePixels(0, 1)
					if (shapeID >= 0) then
						--[[
						Simplify the traced curves a bit.
						Actually, maybe we shouldn't do this here.
						Users can use the new simplify tool later on if they want to.
						We should provide the most accurate curves possible and let
						users do what they want afterwards.]]
						if (self.simplifyValue > 0) then
							local epsilon = MOHO.SimplifyEpsilon(self.simplifyValue)
							for curveID = 0, mesh:CountCurves() - 1 do
								local curve = mesh:Curve(curveID)
								if (curve:IsPartiallySelected()) then
									--mesh:SimplifyCurve(curveID, math.rad(7))
									mesh:AdvancedCurveSimplification(curveID, moho.drawingFrame, 0.0, epsilon, 0.01)
								end
							end
						end

						local shape = mesh:Shape(shapeID)
						if (self.creationMode == 0) then
							shape.fHasOutline = false
						elseif (self.creationMode == 1) then
							shape.fHasFill = false
						end
						if (existingShapeID >= 0) then
							mesh:PlaceShapeAbove(shapeID, existingShapeID)
						else
							mesh:LowerShape(shapeID, true)
						end
					end
				end
			end
			if (shapeID >= 0) then
				moho:NewKeyframe(CHANNEL_FILL)
				moho:NewKeyframe(CHANNEL_LINE)
				moho:UpdateSelectedChannels()
				moho:UpdateUI()
			end
		else
			for i = 0, mesh:CountShapes() - 1 do
				mesh:Shape(i).fSelected = false
			end
			mesh:Shape(shapeID).fSelected = true
			mesh:Shape(shapeID):CopyStyleProperties(moho:NewShapeProperties())
			moho:UpdateSelectedChannels()
			moho:UpdateUI()
		end
	end

	self.dragging = false
end

function LM_PaintBucket:OnKeyDown(moho, keyEvent)
	LM_SelectPoints:OnKeyDown(moho, keyEvent)
end

function LM_PaintBucket:DrawMe(moho, view)
	if (self.dragging) then
		local g = view:Graphics()
		local matrix = LM.Matrix:new_local()

		moho.drawingLayer:GetFullTransform(moho.frame, matrix, moho.document)
		g:Push()
		g:ApplyMatrix(matrix)

		view:DrawPreviewShape()

		g:Pop()
	end
end

function LM_PaintBucket:Weld(moho, mesh)
	for i = 0, mesh:CountCurves() - 1 do
		local curve = mesh:Curve(i)
		if (curve:IsSelected()) then
			local awr = LM_TransformPoints.autoWeldRadius
			LM_TransformPoints.autoWeldRadius = 3
			MOHO.WeldFullCurve(moho, moho.drawingLayer, mesh, i, moho.view)
			LM_TransformPoints.autoWeldRadius = awr
		end
	end
end

function LM_PaintBucket:Split(moho, mesh)
	for i = 0, mesh:CountPoints() - 1 do
		local point = mesh:Point(i)
		if (point.fSelected and point:CountCurves() < 2) then
			point.fSelected = false
		end
	end
	MOHO:SplitSelectedSegments(mesh, 1, moho.drawingLayerFrame)
	mesh:SelectNone()
end

function LM_PaintBucket:SelectEdge(mesh, mouseEvent)
	local curveID = -1
	local segID = -1
	curveID, segID = mouseEvent.view:PickEdge(mouseEvent.pt, curveID, segID)
	if (curveID >= 0 and segID >= 0) then -- an edge was clicked on
		self.selMode = SELMODE_EDGE
		local curve = mesh:Curve(curveID)

		-- new method - select the points in the curve that was clicked on
		if (mouseEvent.shiftKey) then
			local isCurveSelected = true
			for i = 0, curve:CountPoints() - 1 do
				if (not curve:Point(i).fSelected) then
					isCurveSelected = false
					break
				end
			end
			for i = 0, curve:CountPoints() - 1 do
				local point = curve:Point(i)
				if ((not isCurveSelected) or (point:CountCurves() < 2)) then
					point.fSelected = not isCurveSelected
				end
			end
		else
			for i = 0, curve:CountPoints() - 1 do
				local point = curve:Point(i)
				point.fSelected = true
			end
		end
	end
	return curveID, segID
end

function LM_PaintBucket:AutoWeld(moho, selCurveID)
	-- returns true if a weld occurred, otherwise false
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end

	if (not self.prepUndo) then
		self.prepUndo = true
		moho.document:PrepUndo(moho.drawingLayer)
		moho.document:SetDirty()
	end

	local didWeld = false
	local m = LM.Matrix:new_local()
	local testVec1 = LM.Vector2:new_local()
	local testVec2 = LM.Vector2:new_local()
	local p1 = LM.Point:new_local()
	local p2 = LM.Point:new_local()
	local dist = 0

	moho.drawingLayer:GetFullTransform(moho.frame, m, moho.document)

	-- First see if we can close an open curve. That's the cleanest auto-weld possible.
	local curve = mesh:Curve(selCurveID)
	if (not curve.fClosed and curve:CountPoints() > 2) then
		local pt1 = curve:Point(0)
		local pt2 = curve:Point(curve:CountPoints() - 1)
		testVec1:Set(pt1.fPos)
		testVec2:Set(pt2.fPos)
		m:Transform(testVec1)
		m:Transform(testVec2)
		moho.view:Graphics():WorldToScreen(testVec1, p1)
		moho.view:Graphics():WorldToScreen(testVec2, p2)
		p1.x = p1.x - p2.x
		p1.y = p1.y - p2.y
		dist = (p1.x * p1.x) + (p1.y * p1.y)
		if (dist < LM_TransformPoints.autoWeldRadius * LM_TransformPoints.autoWeldRadius) then -- found one close enough to weld
			if ((mesh:PointID(pt1) ~= mesh:PointID(pt2)) and mesh:WeldPoints(mesh:PointID(pt1), mesh:PointID(pt2), 0)) then
				return true
			end
		end
	end

	-- Next, try welding curve endpoints
	local doAgain = true
	while doAgain do
		doAgain = false
		for i = 0, mesh:CountPoints() - 1 do
			local pt1 = mesh:Point(i)
			if (pt1.fSelected and pt1:IsEndpoint() and (not pt1.fHidden)) then
				for j = 0, mesh:CountPoints() - 1 do
					if (j ~= i) then
						local pt2 = mesh:Point(j)
						if (pt2:IsEndpoint() and (not pt2.fHidden)) then
							testVec1:Set(pt1.fPos)
							testVec2:Set(pt2.fPos)
							m:Transform(testVec1)
							m:Transform(testVec2)
							moho.view:Graphics():WorldToScreen(testVec1, p1)
							moho.view:Graphics():WorldToScreen(testVec2, p2)
							p1.x = p1.x - p2.x
							p1.y = p1.y - p2.y
							dist = (p1.x * p1.x) + (p1.y * p1.y)
							if (dist < LM_TransformPoints.autoWeldRadius * LM_TransformPoints.autoWeldRadius) then -- found one close enough to weld
								if ((mesh:PointID(pt1) ~= mesh:PointID(pt2)) and mesh:WeldPoints(mesh:PointID(pt1), mesh:PointID(pt2), 0)) then
									didWeld = true
									doAgain = true
									break
								end
							end
						end
					end
					if (doAgain) then
						break
					end
				end
			end
			if (doAgain) then
				break
			end
		end
	end

	-- Next, try welding any overlapping points.
	-- Actually, don't do this. It's better to weld to a curve midpoint, since welding to a point may distort the shape.
--[[
	local doAgain = true
	while doAgain do
		doAgain = false
		local id1 = 0
		while id1 < mesh:CountPoints() do
			local pt1 = mesh:Point(id1)
			if (pt1.fSelected) then
				local id2 = mesh:ClosestPoint(pt1.fPos, id1)
				local pt2 = mesh:Point(id2)
--				if (id2 > id1 and (pt1:IsEndpoint() or pt2:IsEndpoint())) then
				if (pt1:IsEndpoint() or pt2:IsEndpoint()) then
					testVec1:Set(pt1.fPos)
					testVec2:Set(pt2.fPos)
					m:Transform(testVec1)
					m:Transform(testVec2)
					moho.view:Graphics():WorldToScreen(testVec1, p1)
					moho.view:Graphics():WorldToScreen(testVec2, p2)
					p1.x = p1.x - p2.x
					p1.y = p1.y - p2.y
					dist = (p1.x * p1.x) + (p1.y * p1.y)
					print(id1 .. " " .. id2 .. " " .. dist)
					if (dist < LM_TransformPoints.autoWeldRadius * LM_TransformPoints.autoWeldRadius) then -- found one close enough to weld
						if (not mesh:ArePointsAdjacent(id1, id2)) then
							if (mesh:WeldPoints(id1, id2, moho.drawingLayerFrame)) then
								doAgain = true
								didWeld = true
							end
						end
					end
				end
			end
			id1 = id1 + 1
		end
	end
]]

	-- Finally, try welding dead-end points to the middle of a nearby curve.
	local curveID = -1
	local segID = -1
	local doAgain = true

	while doAgain do
		doAgain = false
		for i = 0, mesh:CountPoints() - 1 do
			local pt1 = mesh:Point(i)
			if (pt1.fSelected and pt1:IsEndpoint()) then
				local id2 = mesh:ClosestPoint(pt1.fPos, i)
				if (id2 >= 0) then
					local pt2 = mesh:Point(id2)
		
					testVec1:Set(pt1.fPos)
					testVec2:Set(pt2.fPos)
					m:Transform(testVec1)
					m:Transform(testVec2)
					moho.view:Graphics():WorldToScreen(testVec1, p1)
					moho.view:Graphics():WorldToScreen(testVec2, p2)
					p2.x = p1.x - p2.x
					p2.y = p1.y - p2.y
					dist = (p2.x * p2.x) + (p2.y * p2.y)
		
					local pickWidth = 3
					while (pickWidth < LM_TransformPoints.autoWeldRadius) do
						curveID, segID = pt1:GetEndpointEdge(curveID, segID)
						curveID, segID = moho.view:PickEdge(p1, curveID, segID, pickWidth)
						if (curveID >= 0) then -- add a point in the middle of some curve
							if ((not mesh:Curve(curveID):IsPointOnSegment(i, segID)) and
								(not mesh:Curve(curveID):IsPointOnSegment(i, segID - 1)) and
								(not mesh:Curve(curveID):IsPointOnSegment(i, segID - 2)) and
								(not mesh:Curve(curveID):IsPointOnSegment(i, segID + 1)) and
								(not mesh:Curve(curveID):IsPointOnSegment(i, segID + 2)) and
								(i ~= mesh:CountPoints() - 1)) then -- don't weld the point back on itself
								local curve = mesh:Curve(curveID)
								mesh:AddPoint(curve:ClosestPointOnSegment(segID, pt1.fPos, true, true), curveID, segID, 0)
								mesh:WeldPoints(i, mesh:CountPoints() - 1, 0)
								didWeld = true
								doAgain = true
								break
							end
						end
						pickWidth = pickWidth + 3
					end
	
				end
			end
			if (doAgain) then
				break
			end
		end
	end

	return didWeld
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_PaintBucket.FILL = MOHO.MSG_BASE
LM_PaintBucket.OUTLINE = MOHO.MSG_BASE + 1
LM_PaintBucket.FILLOUTLINE = MOHO.MSG_BASE + 2
LM_PaintBucket.AUTOWELD = MOHO.MSG_BASE + 3
LM_PaintBucket.CHANGE = MOHO.MSG_BASE + 4
LM_PaintBucket.CLOSEGAPS = MOHO.MSG_BASE + 5

function LM_PaintBucket:DoLayout(moho, layout)
	self.fillRadio = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Tool/PaintBucket/Fill=Fill"), self.FILL)
	layout:AddChild(self.fillRadio)

	self.outlineRadio = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Tool/PaintBucket/Stroke=Stroke"), self.OUTLINE)
	layout:AddChild(self.outlineRadio)

	self.fillOutlineRadio = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Tool/PaintBucket/Both=Both"), self.FILLOUTLINE)
	layout:AddChild(self.fillOutlineRadio)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/PaintBucket/PointReduction=Point reduction (0-100):")))
	self.simplifyText = LM.GUI.TextControl(0, "0000", self.CHANGE, LM.GUI.FIELD_UINT)
	layout:AddChild(self.simplifyText)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/PaintBucket/PixelExpansion=Pixel expansion:")))
	self.pixelExpansionText = LM.GUI.TextControl(0, "0000", self.CHANGE, LM.GUI.FIELD_INT)
	self.pixelExpansionText:SetUnits(LM.GUI.UNIT_PIXELS)
	layout:AddChild(self.pixelExpansionText)

	self.autoWeldCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/PaintBucket/WeldCrossings=Weld crossings"), self.AUTOWELD)
	layout:AddChild(self.autoWeldCheck)

	-- self.extendEdgesCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/PaintBucket/CloseGaps=Close gaps"), self.CLOSEGAPS)
	-- layout:AddChild(self.extendEdgesCheck)
end

function LM_PaintBucket:UpdateWidgets(moho)
	self.fillRadio:SetValue(self.creationMode == 0)
	self.outlineRadio:SetValue(self.creationMode == 1)
	self.fillOutlineRadio:SetValue(self.creationMode == 2)
	self.autoWeldCheck:SetValue(self.autoWeld)
	self.simplifyText:SetValue(self.simplifyValue)
	-- self.extendEdgesCheck:SetValue(self.extendEdges)
	self.pixelExpansionText:SetValue(self.pixelExpansion)

	self.simplifyText:Enable(not self.autoWeld)
	self.pixelExpansionText:Enable(not self.autoWeld)
end

function LM_PaintBucket:HandleMessage(moho, view, msg)
	if (msg == self.FILL) then
		self.creationMode = 0
	elseif (msg == self.OUTLINE) then
		self.creationMode = 1
	elseif (msg == self.FILLOUTLINE) then
		self.creationMode = 2
	elseif (msg == self.AUTOWELD) then
		self.autoWeld = self.autoWeldCheck:Value()
		self:UpdateWidgets()
	elseif (msg == self.CHANGE) then
		self.simplifyValue = LM.Clamp(self.simplifyText:Value(), 0, 100)
		self.pixelExpansion = LM.Clamp(self.pixelExpansionText:Value(), -8, 8)
	-- elseif (msg == self.CLOSEGAPS) then
	-- 	self.extendEdges = self.extendEdgesCheck:Value()
	end
end
