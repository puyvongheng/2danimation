-- initialize the pseudo random number generator
math.randomseed(os.time())
math.random()
math.random()
math.random()

MOHO.UpdateTable = {}

MOHO.STR_NONE = 2000
MOHO.STR_RESET = 2001
MOHO.STR_AUTOWELD = 2002
MOHO.STR_AUTOFILL = 2003
MOHO.STR_AUTOOUTLINE = 2004
MOHO.STR_X = 2005
MOHO.STR_Y = 2006
MOHO.STR_Z = 2007

MOHO.disabledCursor = LM.GUI.Cursor("ScriptResources/disabled_cursor", 8, 8)
MOHO.moveCursor = LM.GUI.Cursor("ScriptResources/move_cursor", 1, 1)
MOHO.scaleCursor = LM.GUI.Cursor("ScriptResources/scale_cursor", 1, 1)
MOHO.rotateCursor = LM.GUI.Cursor("ScriptResources/rotate_cursor", 1, 1)
MOHO.crosshairCursor = LM.GUI.Cursor("ScriptResources/crosshair_cursor", 7, 7)

-- Some compatibility patching for older scripts
if type(math.atan2) == "nil" then
	math.atan2 = math.atan
end

function MOHO.bit(p)
	return 2 ^ (p - 1)  -- 1-based indexing
end

-- Typical call:  if hasbit(x, bit(3)) then ...
function MOHO.hasbit(x, p)
	return x % (p + p) >= p
end

function MOHO.setbit(x, p)
	return MOHO.hasbit(x, p) and x or x + p
end

function MOHO.clearbit(x, p)
	return MOHO.hasbit(x, p) and x - p or x
end

function MOHO.RunUpdateTable(moho)
	for i, func in ipairs(MOHO.UpdateTable) do
		func(moho)
	end
end

function MOHO.RandomRange(min, max)
	local f = math.random()
	return LM.Lerp(f, min, max)
end

function MOHO.RandomInt(min, max)
	local f = math.random()
	return LM.Round(LM.Lerp(f, min, max))
end

function MOHO.MultiplyColor(color, amount)
	local r = color.r * amount
	local g = color.g * amount
	local b = color.b * amount
	color.r = LM.Clamp(r, 0, 255)
	color.g = LM.Clamp(g, 0, 255)
	color.b = LM.Clamp(b, 0, 255)
end

function MOHO.FloatEqualToText(f, textControl, tolerance)
	tolerance = tolerance or 0.1
	if (math.abs(f - textControl:FloatValue()) < tolerance) then
		return true
	else
		return false
	end
end

function MOHO.LayerBounds(moho, layer, frame)
	local bbox = layer:Bounds(frame)
	if (bbox.fMin.x > bbox.fMax.x or bbox.fMin.y > bbox.fMax.y or (bbox.fMax.x - bbox.fMin.x < 0.0001 and bbox.fMax.y - bbox.fMin.y < 0.0001)) then
		local origin = layer:Origin()
		bbox.fMin:Set(origin.x - 0.5, origin.y - 0.5, 0.0)
		bbox.fMax:Set(origin.x + 0.5, origin.y + 0.5, 0.0)
	end
	return bbox
end

-- return a table containing a list of all the selected points in the specified mesh
function MOHO.SelectedPointList(mesh)
	local l = {}

	for i = 0, mesh:CountPoints() - 1 do
		local pt = mesh:Point(i)
		if (pt.fSelected) then
			table.insert(l, pt)
		end
	end

	return l
end

function MOHO.DeleteSelectedPoints(mesh)
	mesh:DeleteSelectedPoints()
end

function MOHO.BuildGroupMenu(menu, mesh, baseMsg, dummyMsg)
	menu:RemoveAllItems()
	if (mesh:CountGroups() == 0) then
		menu:AddItem(MOHO.Localize("/Scripts/Utility/None=<None>"), 0, dummyMsg)
		menu:SetEnabled(dummyMsg, false)
	else
		for i = 0, mesh:CountGroups() - 1 do
			menu:AddItem(mesh:Group(i):Name(), 0, baseMsg + i)
		end
	end
end

function MOHO.BuildBoneMenu(menu, skel, baseMsg, dummyMsg)
	menu:RemoveAllItems()
	for i = 0, skel:CountBones() - 1 do
		local bone = skel:Bone(i)
		if (bone:Name() ~= "") then
			menu:AddItem(bone:Name(), 0, baseMsg + i)
		end
	end
	if (menu:CountItems() == 0) then
		menu:AddItem(MOHO.Localize("/Scripts/Utility/None=<None>"), 0, dummyMsg)
		menu:SetEnabled(dummyMsg, false)
	end
end

function MOHO.BuildBoneChoiceMenu(menu, skel, baseMsg, exclude)
	menu:RemoveAllItems()
	menu:AddItem(MOHO.Localize("/Scripts/Utility/None=<None>"), 0, baseMsg)
	for i = 0, skel:CountBones() - 1 do
		local bone = skel:Bone(i)
		if (i ~= exclude and bone:Name() ~= "") then
			menu:AddItem(bone:Name(), 0, baseMsg + 1 + i)
		end
	end
end

function MOHO.WeldPoint(moho, layer, mesh, weldCurveID, weldPointID, view, layerMatrix)
	local weldCurve = mesh:Curve(weldCurveID)
	local v = LM.Vector2:new_local()
	local p = LM.Point:new_local()
	local curveID
	local segID

	LM_TransformPoints.selID = weldPointID
	LM_TransformPoints.numSel = 1
	-- try welding the selected point to the nearest other point
	if (not LM_TransformPoints:WeldPoints(moho, view, true)) then
		-- Failed to weld this endpoint to another point.
		-- Instead, try welding it to the middle of a nearby curve.
		local selID = weldPointID
		if (selID >= 0) then
			local pickWidth = 3

			v:Set(mesh:Point(selID).fPos)
			layerMatrix:Transform(v)
			view:Graphics():WorldToScreen(v, p)
			while (pickWidth < LM_TransformPoints.autoWeldRadius) do
				curveID = weldCurveID
				segID = -1
				--curveID, segID = mesh:Point(selID):GetEndpointEdge(curveID, segID)
				curveID, segID = moho.view:PickEdge(p, curveID, segID, pickWidth)
				if (curveID >= 0) then -- add a point in the middle of some curve
					if ((not mesh:Curve(curveID):IsPointOnSegment(selID, segID))) then -- don't weld the point back on itself
						local curve = mesh:Curve(curveID)
						mesh:AddPoint(curve:ClosestPointOnSegment(segID, mesh:Point(selID).fPos, true, true), curveID, segID, moho.drawingLayerFrame)
						mesh:WeldPoints(selID, mesh:CountPoints() - 1, moho.drawingLayerFrame)
						break
					end
				end
				pickWidth = pickWidth + 3
			end
		end
	end -- if weld failed
	LM_TransformPoints.selID = -1
	LM_TransformPoints.numSel = -1
end

function MOHO.WeldFullCurve(moho, layer, mesh, weldCurveID, view)
	local matrix = LM.Matrix:new_local()
	local weldCurve = mesh:Curve(weldCurveID)
	local ptID = 0
	local nextPtID
	local lastPtID
	local lastWeldID = -1
	local v = LM.Vector2:new_local()
	local v1 = LM.Vector2:new_local()
	local v2 = LM.Vector2:new_local()
	local vcpt1 = LM.Vector2:new_local()
	local vcpt2 = LM.Vector2:new_local()
	local vcpt3 = LM.Vector2:new_local()
	local vcpt4 = LM.Vector2:new_local()
	local p1 = LM.Point:new_local()
	local p2 = LM.Point:new_local()
	local cpt1 = LM.Point:new_local()
	local cpt2 = LM.Point:new_local()
	local cpt3 = LM.Point:new_local()
	local cpt4 = LM.Point:new_local()
	local curveID
	local segID
	local pickPt
	local lastCurveID
	local lastSegID
	local curve
	local shortBeginning = false
	local shortEnd = false
	local emergencyStop = weldCurve:CountPoints() + 100

	layer:GetFullTransform(moho.frame, matrix, moho.document)

	-- Go through each point in the curve and try to weld it to a nearby point or curve
	for i = 1, weldCurve:CountPoints() - 2 do
		local point = weldCurve:Point(i)
		if (point:CountCurves() < 2 and weldCurve:Point(i - 1):CountCurves() < 2) then
			MOHO.WeldPoint(moho, layer, mesh, weldCurveID, mesh:PointID(point), view, matrix)
		end
	end -- for i

	ptID = 0
	lastPtID = weldCurve:CountPoints() - 1
	if (weldCurve.fClosed) then
		lastPtID = 0
	end
	while (ptID >= 0) do
		nextPtID = ptID + 1
		if (nextPtID >= weldCurve:CountPoints()) then
			if (weldCurve.fClosed) then
				nextPtID = 0
			else
				break
			end
		end
		lastPtID = weldCurve:CountPoints() - 1
		if (weldCurve.fClosed) then
			lastPtID = 0
		end

		weldCurve:GetControlPoints(ptID, vcpt1, vcpt2, vcpt3, vcpt4, true);
		matrix:Transform(vcpt1)
		view:Graphics():WorldToScreen(vcpt1, cpt1)
		matrix:Transform(vcpt2)
		view:Graphics():WorldToScreen(vcpt2, cpt2)
		matrix:Transform(vcpt3)
		view:Graphics():WorldToScreen(vcpt3, cpt3)
		matrix:Transform(vcpt4)
		view:Graphics():WorldToScreen(vcpt4, cpt4)

		-- shortBeginning = false
		-- shortEnd = false
		-- if (ptID == 0 or weldCurve:Point(ptID):CountCurves() > 1) then
		-- 	shortBeginning = true
		-- end
		-- if (nextPtID == lastPtID or weldCurve:Point(nextPtID):CountCurves() > 1) then
		-- 	shortEnd = true
		-- end
		shortBeginning = true
		shortEnd = true

		curveID = weldCurveID
		segID = -1
		pickPt, curveID, segID = moho.view:PickEdgeAlongCurve(cpt1, cpt2, cpt3, cpt4, curveID, segID, ptID, ptID, shortBeginning, shortEnd)
		if (weldCurve:Point(nextPtID):CountCurves() > 1) then
			local nextPoint = weldCurve:Point(nextPtID)
			if (nextPoint:IsPointOnCurve(curveID, segID) or nextPoint:IsPointOnCurve(curveID, segID + 1)) then
				curveID = -1
			end
		end
		if (ptID < lastWeldID + 1 and curveID == lastCurveID and (segID >= lastSegID - 1 and segID <= lastSegID + 1)) then
			curveID = -1
		end
		if (curveID >= 0) then
			lastWeldID = ptID + 1
			lastCurveID = curveID
			curve = mesh:Curve(curveID)
			v = view:Point2Vec(pickPt, matrix)
			--[[
			This is kind of a hack. I want to know where two curves cross. The way I'm doing it is to iterate several times, finding
			the closest point on one curve, and then the closest point on the other. After several iterations, the idea is that
			they should converge.
			]]
			for i = 1, 10 do
				v = weldCurve:ClosestPointOnSegment(ptID, v, true, true) -- refine the intersection point by finding a point on the welding curve that is close to the coarse intersection
				v = curve:ClosestPointOnSegment(segID, v, true, true) -- further refinement
			end

			-- Before adding a new point mid-curve, see if there's an existing point "close enough" to this intersection
			local addMidCurve = true
			-- test one end of the intersection segment
			v1:Set(curve:Point(segID).fPos)
			matrix:Transform(v1)
			view:Graphics():WorldToScreen(v1, p1)
			v1:Set(p1.x - pickPt.x, p1.y - pickPt.y)
			if (v1:Mag() < 3.0) then
				addMidCurve = false
				v1:Set(curve:Point(segID).fPos)
				mesh:AddPoint(v1, weldCurveID, ptID, moho.drawingLayerFrame)
				mesh:WeldPoints(mesh:CountPoints() - 1, mesh:PointID(curve:Point(segID)), moho.drawingLayerFrame)
				lastSegID = segID
			else
				-- test the other end of the intersection segment
				v1:Set(curve:Point(segID + 1).fPos)
				matrix:Transform(v1)
				view:Graphics():WorldToScreen(v1, p1)
				v1:Set(p1.x - pickPt.x, p1.y - pickPt.y)
				if (v1:Mag() < 3.0) then
					addMidCurve = false
					v1:Set(curve:Point(segID + 1).fPos)
					local weldToPt = curve:Point(segID + 1)
					mesh:AddPoint(v1, weldCurveID, ptID, moho.drawingLayerFrame)
					mesh:WeldPoints(mesh:CountPoints() - 1, mesh:PointID(weldToPt), moho.drawingLayerFrame)
					lastSegID = segID + 2
				end
			end
			
			if (addMidCurve) then
				mesh:AddPoint(v, curveID, segID, moho.drawingLayerFrame)
				mesh:AddPoint(v, weldCurveID, ptID, moho.drawingLayerFrame)
				local pt1 = mesh:Point(mesh:CountPoints() - 2)
				local pt2 = mesh:Point(mesh:CountPoints() - 1)
				if (pt2.fWidth.value > pt1.fWidth.value) then
					pt1.fWidth:SetValue(moho.drawingLayerFrame, pt2.fWidth.value)
				end
				mesh:WeldPoints(mesh:CountPoints() - 1, mesh:CountPoints() - 2, moho.drawingLayerFrame)
				lastSegID = segID + 1
			end
		end
		ptID = ptID + 1
		if (ptID >= weldCurve:CountPoints()) then
			break
		end
		if (ptID > emergencyStop) then -- This shouldn't happen, but here's a way out of an infinite welding loop
			break
		end
	end
end

function MOHO.ReduceCurve(moho, mesh, curveID) -- This function Reduces points in a curve while maintaining shape
	-- ************************************************
	-- ************************************************
	-- ************************************************
	-- You can still use this function, but it may have been made obsolete by the new built-in mesh:AdvancedCurveSimplification function
	local curve = mesh:Curve(curveID)
	local vec = LM.Vector2:new_local()
	local segNum = curve:CountPoints()-1
	local points = {}
	local curvepts = {}
	local segID = 1
	local pt1,pt2,pt3
	local Angle
	local segLength,prevLength
	local curvature,curvepass

	while segID < segNum do
		pt1 = curve:Point(segID)
		pt2 = curve:Point(segID+1)
		pt3 = curve:Point(segID-1)
		curvepass = pt1:CountCurves()
		Angle = MOHO.AngleBetween(pt1.fPos,pt2.fPos,pt3.fPos)
		if ((Angle > 170) or (tostring(Angle)=="-1.#IND")) and (curvepass==1) then
			mesh:DeletePoint(mesh:PointID(curve:Point(segID)))
			segID = segID - 1
		elseif (Angle < 120) then
			pt1:SetCurvature(MOHO.PEAKED,moho.drawingLayerFrame)
		elseif (Angle < 155) then
			pt1:SetCurvature(MOHO.SMOOTH,moho.drawingLayerFrame)
		else
			pt1:SetCurvature(MOHO.SMOOTH,moho.drawingLayerFrame)
			segLength = curve:SegmentLength(segID)
			prevLength = curve:SegmentLength(segID-1)
			if ((segLength < 0.05) or (prevLength < 0.05)) and (curvepass==1) then
				mesh:DeletePoint(mesh:PointID(curve:Point(segID)))
				segID = segID - 1
			end
		end
		segID = segID + 1
		segNum = curve:CountPoints()-2
	end
end

function MOHO.AngleBetween(CenterVec, VecA, VecB)
	local A = LM.Vector2:new_local()
	local B = LM.Vector2:new_local()
	A = VecA - CenterVec
	B = VecB - CenterVec
	local Product = A:Dot(B)
	local MagA = A:Mag()
	local MagB = B:Mag()
	local Angle = math.acos(Product / (MagA * MagB)) * (180 / math.pi)
	return Angle
end

function MOHO.DrawToolSizeCircle(moho, view, centerVec, radius, fill)
	local g = view:Graphics()
	local matrix = LM.Matrix:new_local()

	moho.drawingLayer:GetFullTransform(moho.frame, matrix, moho.document)
	g:Push()
	g:ApplyMatrix(matrix)

	g:SetSmoothing(true)
	g:SetBezierTolerance(2)

	if (fill) then
		g:SetColor(MOHO.MohoGlobals.SelCol.r, MOHO.MohoGlobals.SelCol.g, MOHO.MohoGlobals.SelCol.b, 128)
		g:FillCircle(centerVec, radius)
	else
		if (g:GPUMode()) then
			g:SetColor(255 - MOHO.MohoGlobals.SelCol.r, 255 - MOHO.MohoGlobals.SelCol.g, 255 - MOHO.MohoGlobals.SelCol.b, 128)
			g:FrameCircle(centerVec, radius)
			g:SetColor(MOHO.MohoGlobals.SelCol.r, MOHO.MohoGlobals.SelCol.g, MOHO.MohoGlobals.SelCol.b, 128)
			g:FrameCircle(centerVec, radius)
		else
			g:SetColor(MOHO.MohoGlobals.SelCol.r, MOHO.MohoGlobals.SelCol.g, MOHO.MohoGlobals.SelCol.b, 255)
			g:FrameCircle(centerVec, radius)
			g:SetColor(255 - MOHO.MohoGlobals.SelCol.r, 255 - MOHO.MohoGlobals.SelCol.g, 255 - MOHO.MohoGlobals.SelCol.b, 220)
			g:FrameCircle(centerVec, radius)
		end
	end

	g:SetSmoothing(false)

	g:Pop()
end

function MOHO:SplitSelectedSegments(mesh, splitCount, frame)
	local edgeShape = mesh:UserEdgeShape()
	for curveID = 0, mesh:CountCurves() - 1 do
		local curve = mesh:Curve(curveID)
		local ptCount = curve:CountSegments() * splitCount
		local pts = {}

		for segID = curve:CountSegments() - 1, 0, -1 do
			if (curve:IsSegmentSelected(segID)) then
				if (not edgeShape or edgeShape:ContainsEdge(curveID, segID)) then
					for i = splitCount, 1, -1 do
						local v = curve:PointOnSegment(segID, i / (splitCount + 1))
						table.insert(pts, v)
					end
				end
			end
		end

		local ptID = 1

		for segID = curve:CountSegments() - 1, 0, -1 do
			if (curve:IsSegmentSelected(segID)) then
				if (not edgeShape or edgeShape:ContainsEdge(curveID, segID)) then
					for i = 0, splitCount - 1 do
						local oldPtCount = mesh:CountPoints()
						mesh:AddPoint(pts[ptID], curveID, segID, frame, true, true)
						if (mesh:CountPoints() > oldPtCount) then
							mesh:MakePointConsistentWithNeighbors(mesh:CountPoints() - 1, frame)
						end
						ptID = ptID + 1
					end
				end
			end
		end
	end
end

function MOHO.SimplifyEpsilon(userValue)
	-- converts a user value from 0..100 to a curve simplification epsilon value
	local epsilon = 0.0001
	userValue = LM.Clamp(userValue, 0, 100)
	if (userValue < 1) then
		epsilon = 0.0
	else
		local f = (userValue - 1.0) / 99.0
		f = f * f
		epsilon = LM.Lerp(f, 0.0000001, 0.001)
	end
	return epsilon
end

function MOHO:ConnectSelectedCurves(mesh, frame)
	local madeConnections = false

	mesh:EnableCleanup(false)

	local endPts = {}

	for cID = 0, mesh:CountCurves() - 1 do
		local curve = mesh:Curve(cID)
		if (not curve.fClosed and curve:IsSelected()) then
			local point = curve:Point(0)
			point:SetCurvature(MOHO.PEAKED, frame)
			local pID = mesh:PointID(point)
			table.insert(endPts, pID)
			
			local point = curve:Point(curve:CountPoints() - 1)
			point:SetCurvature(MOHO.PEAKED, frame)
			pID = mesh:PointID(point)
			table.insert(endPts, pID)
		end
	end

	local dummyPos = LM.Vector2:new_local()

	for i, pID1 in ipairs(endPts) do
		local minD = 1000000.0
		local closestID = -1
		local closestJ = -1
		for j, pID2 in ipairs(endPts) do
			if (j ~= i and pID1 >= 0 and pID2 >= 0) then
				local d = (mesh:Point(pID1).fPos - mesh:Point(pID2).fPos):SquaredMag()
				if (d < minD) then
					minD = d
					closestID = pID2
					closestJ = j
				end
			end
		end
		if (closestID >= 0) then
			-- print(pID1 .. " close to " .. closestID)
			mesh:AddPoint(dummyPos, pID1, frame)
			local pt = mesh:Point(mesh:CountPoints() - 1)
			pt.fPos = mesh:Point(closestID).fPos
			mesh:WeldPoints(mesh:CountPoints() - 1, closestID, frame)
			madeConnections = true
			endPts[i] = -1
			endPts[closestJ] = -1
		end
	end

	mesh:EnableCleanup(true)

	return madeConnections
end
