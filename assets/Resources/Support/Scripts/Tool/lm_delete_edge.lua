-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_DeleteEdge"

-- **************************************************
-- General information about this script
-- **************************************************

LM_DeleteEdge = {}

LM_DeleteEdge.BASE_STR = 2075

function LM_DeleteEdge:Name()
	return "Delete Edge"
end

function LM_DeleteEdge:Version()
	return "8.0"
end

function LM_DeleteEdge:IsBeginnerScript()
	return true
end

function LM_DeleteEdge:Description()
	return MOHO.Localize("/Scripts/Tool/DeleteEdge/Description=Click on a curve segment to delete it, hold <alt> to disable smart trimming, <ctrl/cmd> to delete points")
end

function LM_DeleteEdge:BeginnerDescription()
	return MOHO.Localize("/Scripts/Tool/DeleteEdge/BeginnerDescription=Click on a point or curve segment to delete it. If you delete a curve segment on a filled shape, the fill and stroke of the shape will be removed. You can close the shape again using the 'Freehand' or 'Add Point' tools.")
end

function LM_DeleteEdge:BeginnerDisabledDescription()
	return MOHO.Localize("/Scripts/Tool/DeleteEdge/BeginnerDisabledDescription=You need to create a vector drawing on a Vector Layer first with the 'Add Point', 'Freehand' or 'Draw Shape' tool before being able to use this tool. To add a new vector layer, go to the Layers window and select New Layer > Vector.")
end

function LM_DeleteEdge:Creator()
	return "Lost Marble LLC"
end

function LM_DeleteEdge:UILabel()
	return(MOHO.Localize("/Scripts/Tool/DeleteEdge/DeleteEdge=Delete Edge"))
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_DeleteEdge:IsEnabled(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	if (moho:CountEdges() > 0) then
		return true
	end
	return false
end

function LM_DeleteEdge:IsRelevant(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_DeleteEdge:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformPoints:OnInputDeviceEvent(moho, deviceEvent)
end


function LM_DeleteEdge:OnMouseDown(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	moho.document:PrepUndo(moho.drawingLayer)
	moho.document:SetDirty()

	self:OnMouseMoved(moho, mouseEvent)
end

function LM_DeleteEdge:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (mouseEvent.ctrlKey or mouseEvent.eraser) then
		local ptID = mouseEvent.view:PickPoint(mouseEvent.pt, 6)
		if (ptID >= 0) then
			mesh:DeletePoint(ptID)
		end
	else
		self:DeleteEdge(moho, mouseEvent, true)
	end
	mouseEvent.view:DrawMe()
end

function LM_DeleteEdge:OnMouseUp(moho, mouseEvent)
	moho:UpdateUI()
end

function LM_DeleteEdge:OnKeyDown(moho, keyEvent)
	LM_SelectPoints:OnKeyDown(moho, keyEvent)
end

function LM_DeleteEdge:DeleteEdge(moho, mouseEvent, mergeCurves)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	local curveCount = mesh:CountCurves()
	local curveID = -1
	local segID = -1
	curveID, segID = mouseEvent.view:PickEdge(mouseEvent.pt, curveID, segID)
	if (curveID >= 0 and segID >= 0) then -- an edge was clicked on
		local deleteEdge = true
		local curve = mesh:Curve(curveID)
		if (not curve.fClosed and not mouseEvent.altKey) then -- try deleting stray branches
			local ptID = -1
			if (curve:Point(segID):CountCurves() == 1) then
				ptID = segID
			elseif (curve:Point(segID + 1):CountCurves() == 1) then
				ptID = segID + 1
			end
			if (ptID >= 0) then
				local minPtID = -1
				local maxPtID = -1
				local preservedPtID = -1
				for i = ptID, curve:CountPoints() - 1 do
					if (curve:Point(i):CountCurves() > 1) then
						preservedPtID = i
						break
					end
					maxPtID = i
				end
				for i = ptID, 0, -1 do
					if (curve:Point(i):CountCurves() > 1) then
						preservedPtID = i
						break
					end
					minPtID = i
				end
				local preservedPt = nil
				local preservedHandle1 = nil
				local preservedHandle2 = nil
				if (preservedPtID >= 0) then
					preservedPt = curve:Point(preservedPtID)
					preservedHandle1 = curve:GetControlHandle(preservedPtID, moho.drawingLayerFrame, true)
					preservedHandle2 = curve:GetControlHandle(preservedPtID, moho.drawingLayerFrame, false)
				end
				if ((minPtID >= 0 and maxPtID >= 0) and (minPtID == 0 or maxPtID == curve:CountPoints() - 1) and not(minPtID == 0 and maxPtID == curve:CountPoints() - 1)) then
					-- instead of deleting just an edge, we're going to delete an entire dangling end of a curve
					deleteEdge = false
					for i = maxPtID, minPtID, -1 do
						local point = curve:Point(i)
						mesh:DeletePoint(mesh:PointID(point))
					end
					if (preservedPtID >= 0 and mesh:IsCurveValid(curve) >= 0) then
						preservedPtID = curve:PointID(preservedPt)
						if (preservedPtID >= 0) then
							if (maxPtID > preservedPtID and minPtID > preservedPtID) then
								curve:SetControlHandle(preservedPtID, preservedHandle1, moho.drawingLayerFrame, true, false)
							else
								curve:SetControlHandle(preservedPtID, preservedHandle2, moho.drawingLayerFrame, false, false)
							end
						end
					end

					-- (Actually, don't do this curve joining. It messes up a drawing workflow that we'd like to continue supporting.)
					-- after deleting a dangling edge, take the point that two curves share and see if we can weld the two curves into one
					-- if (curveCount == mesh:CountCurves() and mergeCurves == true) then
					-- 	mesh:SelectNone()
					-- 	local sharedPt = nil
					-- 	-- we must determine which point to use. The point must be the end-point for two curves.
					-- 	if (curve:Point(0):CountCurves() == 2) then
					-- 		sharedPt = curve:Point(0)
					-- 	end
					-- 	if (curve:Point(-1):CountCurves() == 2) then
					-- 		local sharedPt2 = curve:Point(-1)
					-- 		local endptID = -1
					-- 		local curveB, endptID = sharedPt2:Curve(0, endptID)
					-- 		if (curve == curveB) then
					-- 			curveB, endptID = sharedPt2:Curve(1, endptID)
					-- 		end
					-- 		local EndB1 = curveB:Point(0)
					-- 		local EndB2 = curveB:Point(-1)
							
					-- 		if (sharedPt2 == EndB1 or sharedPt2 == EndB2) then
					-- 			sharedPt = curve:Point(-1)
					-- 		end
					-- 	end
						
					-- 	if (sharedPt ~= nil) then
					-- 		sharedPt.fSelected = true
					-- 		local vecA = sharedPt.fPos
					-- 		local endptID = -1
							
					-- 		-- Here I'm checking for the curve that was crossed. I'm looking for the shared point.
					-- 		local curveB, endptID = sharedPt:Curve(0, endptID)
					-- 		if (curve == curveB) then
					-- 			curveB, endptID = sharedPt:Curve(1, endptID)
					-- 		end

					-- 		local curveBid = mesh:CurveID(curveB)
							
					-- 		if ((endptID == 0 or endptID == curveB:CountPoints() - 1) and not (curve.fClosed or curveB.fClosed)) then
					-- 			sharedPt:SetCurvature(MOHO.PEAKED, moho.drawingLayerFrame)
					-- 			if (curveB:Point(0).fSelected) then
					-- 				mesh:AddPoint(vecA, curveBid, 0, moho.drawingLayerFrame)
					-- 				mesh:DeleteEdge(curveBid, 0, moho.drawingLayerFrame)
					-- 			elseif (curveB:Point(-1).fSelected) then
					-- 				mesh:AddPoint(vecA, curveBid, curveB:CountSegments() - 1, moho.drawingLayerFrame)
					-- 				mesh:DeleteEdge(curveBid, curveB:CountSegments() - 1, moho.drawingLayerFrame)
					-- 			end
					-- 			mesh:WeldPoints(mesh:CountPoints() - 1, mesh:PointID(sharedPt), moho.drawingLayerFrame)
					-- 		end
					-- 	end
					-- end -- join ends of curves that have dangling ends deleted

				end
			end
		end
		if (deleteEdge) then
			mesh:DeleteEdge(curveID, segID, moho.drawingLayerFrame)
		end
--[[ The following code has some problems. It causes weird welding and sometimes closing of curves that the user tried to open by deleting an edge.
		if (deleteEdge) then
			-- deleting a segment mid-curve, not a dangling end
			-- first, select the two points on the sides of the segment if they are welded to other curves
			mesh:SelectNone()
			local ptCount = mesh:CountPoints()
			local ptA = curve:Point(segID)
			local ptIDA = -1
			local ptB = curve:Point(segID + 1)
			local ptIDB = -1
			if (ptA:CountCurves() > 1) then
				ptIDA = mesh:PointID(ptA)
				ptA.fSelected = true
			end
			if (ptB:CountCurves() > 1) then
				ptIDB = mesh:PointID(ptB)
				ptB.fSelected = true
			end

			-- now delete the actual segment
			mesh:DeleteEdge(curveID, segID, moho.drawingLayerFrame)

			-- make sure the overall point count has not changed, otherwise the previously selected points might not be valid anymore
			if (ptCount == mesh:CountPoints()) then
				if (ptIDA > -1 and ptA:CountCurves() > 1) then
					local vecA = ptA.fPos
					local endptIDA = -1
					local endptIDB = -1
					local curveA = nil
					local curveB = nil
					curveA, endptIDA = ptA:Curve(0, endptIDA)
					curveB, endptIDB = ptA:Curve(1, endptIDB)
					local ptCountA = curveA:CountPoints() - 1
					local ptCountB = curveB:CountPoints() - 1
					local curveBid = mesh:CurveID(curveB)
					-- Check if both points are endpoints
					if (endptIDA == 0 or endptIDA == ptCountA) and (endptIDB == 0 or endptIDB == ptCountB) and not (curveA.fClosed or curveB.fClosed) then
						ptA:SetCurvature(MOHO.PEAKED, moho.drawingLayerFrame)
						if (endptIDB == 0) then
							mesh:AddPoint(vecA, curveBid, 0, moho.drawingLayerFrame)
							mesh:DeleteEdge(curveBid, 0, moho.drawingLayerFrame)
						elseif (endptIDB == ptCountB) then
							mesh:AddPoint(vecA, curveBid, curveB:CountSegments() - 1, moho.drawingLayerFrame)
							mesh:DeleteEdge(curveBid, curveB:CountSegments() - 1, moho.drawingLayerFrame)
						end
						mesh:WeldPoints(mesh:CountPoints() - 1, mesh:PointID(ptA), moho.drawingLayerFrame)
					end
				end

				-- This second weld may be unnecessary.
				-- The first weld (just above) may have already created a closed curve.
				-- We can tell if this is the case by testing whether ptB still has multiple curves going through it.
				if (ptIDB > -1 and ptB:CountCurves() > 1) then
					local vecA = ptB.fPos
					local endptIDA = -1
					local endptIDB = -1
					local curveA = nil
					local curveB = nil
					curveA, endptIDA = ptB:Curve(0, endptIDA)
					curveB, endptIDB = ptB:Curve(1, endptIDB)
					local ptCountA = curveA:CountPoints() - 1
					local ptCountB = curveB:CountPoints() - 1
					local curveBid = mesh:CurveID(curveB)
					-- Check if both points are endpoints
					if (endptIDA == 0 or endptIDA == ptCountA) and (endptIDB == 0 or endptIDB == ptCountB) and not (curveA.fClosed or curveB.fClosed) then
						ptB:SetCurvature(MOHO.PEAKED, moho.drawingLayerFrame)
						if (endptIDA == 0) then
							mesh:AddPoint(vecA, curveBid, 0, moho.drawingLayerFrame)
							mesh:DeleteEdge(curveBid, 0, moho.drawingLayerFrame)
						elseif (endptIDA == ptCountA) then
							mesh:AddPoint(vecA, curveBid, curveB:CountSegments() - 1, moho.drawingLayerFrame)
							mesh:DeleteEdge(curveBid, curveB:CountSegments() - 1, moho.drawingLayerFrame)
						end
						mesh:WeldPoints(mesh:CountPoints() - 1, mesh:PointID(ptB), moho.drawingLayerFrame)
					end
				end
			end
		end]]
	end
end
