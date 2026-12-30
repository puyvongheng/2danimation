-- **************************************************
-- This script provided by Paul Chesire (hayasidist) - Thanks Paul!
-- **************************************************

-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "HS_FillMesh"

-- **************************************************
-- General information about this script
-- **************************************************

HS_FillMesh = {}


function HS_FillMesh:Name()
	return "HS_FillMesh"
end

function HS_FillMesh:Version()
	return "version 1.42"
end

function HS_FillMesh:Description()
	return ("Fill a quad or triangular mesh")
end

function HS_FillMesh:Creator()
	return "Hayaisdist"
end

function HS_FillMesh:UILabel()
	return ("Fill Quad Mesh")
end

function HS_FillMesh:ColorizeIcon()
	return true
end



function HS_FillMesh:IsEnabled(moho)
	local mesh =  moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	if mesh:CountPoints() < 3 then 
		return false
	end

	if (moho.layer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	return true
end


function HS_FillMesh:IsRelevant(moho)
	local rtx = false
	local vectorLayer = moho:LayerAsVector(moho.drawingLayer)
	if type (MOHO.ScriptInterface.AppVersion) == "function" then
		MohoVers = tonumber((string.gsub(moho:AppVersion(), "^(%d+)(%.%d+)(%..+)", "%1%2")))
	else
		MohoVers = 0
	end
	if MohoVers < 13.5 then 
		rtx = false
	elseif (moho:DisableDrawingTools()) then
		rtx = false
	elseif (vectorLayer) then
		rtx = true
	end
	return rtx
end



local thisUUT = "C"
 

function HS_FillMesh:Test()
--	return true
	return false
end

function HS_FillMesh:Run(moho)

--	HS_Test_harness:tracePrint (thisUUT, self:Name(), self:Version())
	

--	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()
	moho.document:PrepMultiUndo()
	
	local layer = moho.layer
	local mesh = moho:Mesh()

--[[
	if not mesh then
		LM.GUI.Alert(LM.GUI.ALERT_INFO, "No mesh in layer " .. layer:Name(), "", "", "OK", "", "")
		return
	end

	if mesh:CountPoints() < 3 then
--		HS_Test_harness:tracePrint (thisUUT, "too few points", mesh:CountPoints(), "in layer", layer:Name())
		LM.GUI.Alert(LM.GUI.ALERT_INFO, "Not enough points in layer " .. layer:Name(), "", "", "OK", "", "")
		return
	end
]]


	local i, j, k, m, n, p, w
	local level, limit
	local next, prev
	local s, t, h
	local Pos = LM.Vector2:new_local()

	local curve
	local ct, pt
	local cs, shape
	local ptNext, ptPrev

	local sp = {}
	local Pts = {}
	local conn = {}
	local faces = {}

	local str1, str2, str3, but1, but2, but3


	local function checkQuad (mesh, Pts, sp)
--		local thisUUT = "A"
		local i, j, c
		local goodQuad = true


		for i = 1, #sp do
			c = 0
			for j = i + 1, #sp do
				if i == j then
				else 
					if mesh:ArePointsAdjacent(sp[i], sp[j]) then
						c = c + 1
					end
				end
			end
--			HS_Test_harness:diagnosePrint (thisUUT, "mesh point", sp[i], "links to", c, "points in this shape")
			
			if c > 2 then
				goodQuad = false
				break
			end

		end

		return goodQuad

	end




	local function checkShape (mesh, shape)
--		local thisUUT = "A"
		local valid = true
		local i, j
		i = mesh:ShapeID(shape)

		if not mesh:IsShapeValid(shape) then
--			HS_Test_harness:diagnosePrint (thisUUT, "shape", i, shape:Name(), "is not valid")
			valid = false
		end

		if shape:CountEdges() < 3 or shape:CountEdges() > 4 then
--			HS_Test_harness:diagnosePrint (thisUUT, "shape", i, shape:Name(), "does not have 3 or 4 edges. It has", shape:CountEdges())
			valid = false
		end

		if shape:CountPoints() < 3 or shape:CountPoints() > 4 then
--			HS_Test_harness:diagnosePrint (thisUUT, "shape", i, shape:Name(), "does not have 3 or 4 points. It has", shape:CountPoints())
			valid = false
		end

		if shape:CountPoints() ~= shape:CountEdges() then
--			HS_Test_harness:diagnosePrint (thisUUT, "shape", i, shape:Name(), "has different number of points and edges", shape:CountPoints(), shape:CountEdges())
			valid = false
		end

		if not shape.fFillAllowed then
--			HS_Test_harness:diagnosePrint (thisUUT, "shape", i, shape:Name(), "is not fillable")
			valid = false
		end

		if not shape.fHasFill then
--			HS_Test_harness:diagnosePrint (thisUUT, "shape", i, shape:Name(), "is not filled")
			valid = false
		end

--[[
		if shape:CountPoints() == 4 then 
--			HS_Test_harness:diagnosePrint (thisUUT, "shape", i, shape:Name(), "is a quad")
			local qp = {}
			for j = 0, 3 do
				qp[j+1] = shape:GetPoint(j)
			end
--			HS_Test_harness:diagnosePrint (thisUUT, "quad shape", i, shape:Name(), "has mesh points", qp[1], qp[2], qp[3], qp[4])

			if not checkQuad (mesh, Pts, sp) then
				valid = false
--				HS_Test_harness:diagnosePrint (thisUUT, "shape", i, shape:Name(), "is a quad of two triangles")
			end

		end
]]

		return not valid
	end

	local function makeFace (moho, level, sp, faces)

--		local thisUUT = "F"

--		HS_Test_harness:tracePrint (thisUUT, ">>> Make face with", level-1, "points from mesh points", sp[1], sp[2], sp[3], sp[4])

		local i, j, gotShape, s, t, rtx
		local mesh = moho:Mesh()
		mesh:SelectNone()
		rtx = false
		for i = 1, level-1 do
			mesh:Point(sp[i]).fSelected = true
		end
		gotShape = false
		for i = 0, mesh:CountShapes()-1 do
			if mesh:Shape(i):CountPoints() == level - 1 then
				if mesh:Shape(i):AllPointsSelected() then
--					HS_Test_harness:diagnosePrint (thisUUT, "shape", i, mesh:Shape(i):Name(), "already in mesh")
					mesh:Shape(i).fHasOutline = false -- turn outline off
					gotShape = true
--					t = "found"
					break
				end
			end
		end
		
		if not gotShape then
			i = moho:CreateShape(true)
			if i >= 0 then
--				HS_Test_harness:diagnosePrint (thisUUT, "created shape", i)
				mesh:Shape(i).fHasOutline = false -- turn outline off
				for j = 1, level -1 do
					faces[sp[j]+1] = faces[sp[j]+1] - 1
				end
--				t = "made"
				rtx = true
			else
--				t = "failed to make"
--				HS_Test_harness:diagnosePrint (thisUUT, "Failed to create shape")
			end
		end



--[[
-- DIAGNOSTIC vvv

		local forms = {"lone pt", "line", "triangle", "quad", "pentagon"}

		if level - 1 > #forms then
			s = "unrecognised shape to make - request for shape of " .. tostring(level - 1) .. " points "
		else
			s = t .. forms[level - 1] .. ". On exit faces still to make are " 
		end

		for i = 1, level -1 do
			s = s .. tostring(faces[sp[i]+1]) .. " " 
		end
		HS_Test_harness:tracePrint (thisUUT, s)
-- ^^^
]]
		return rtx -- true if made a new shape

	end


	local function findCandidate (moho, sp, point, level, limit) -- point is mesh point
		local i, j, s
--		local thisUUT = "F"

		s = ""
		for j = 1, level do
			s = s .. tostring(sp[j]) .. " "
		end
--		HS_Test_harness:tracePrint (thisUUT, ">>>> Entry at level", level, "chain so far is", s)
--		HS_Test_harness:diagnosePrint (thisUUT, "candidate is mesh point", point, "Still to make", faces[point+1], "faces")

		if faces[point+1] <= 0 then
--			((done / no path remaining))
--			HS_Test_harness:diagnosePrint (thisUUT, "mesh point", point, "has all shapes accounted for")
--			HS_Test_harness:tracePrint (thisUUT, "<<<<< Exit - faces used - at level", level)
			return -- and do next at this level
		end



		if level > 2 and sp[level] == sp[level - 2] then
--			((not usable))
--[[
-- *** DIAGNOSTIC
			s = ""
			for j = 1, #sp do
				s = s .. tostring(sp[j]) .. " "
			end

			HS_Test_harness:diagnosePrint (thisUUT, "Two point loop", s)
]]
--			HS_Test_harness:tracePrint (thisUUT, "<<<<< Exit - two point loop - at level", level)
			return -- and do next at this level
		end


		if limit == 4 and level == 4 and sp[4] == sp[1] then 
--			((got a good triangle)) ** BUG >>> if triangle overlaps triangle e.g. sp1-sp2-xx-sp1 then not good tri <<<<<<<<<<<<<<<
--[[
-- *** DIAGNOSTIC
			s = ""
			for j = 1, #sp do
				s = s .. tostring(sp[j]) .. " "
			end

			HS_Test_harness:diagnosePrint (thisUUT, "level", level, "found candidate triangle shape", s)
]]
			s = makeFace (moho, level, sp, faces)
--			HS_Test_harness:tracePrint (thisUUT, "<<<<< Exit - tri made?", s, "at level", level)
			return -- and do next at this level
		end

		if limit == 5 and level == 5 and sp[5] == sp[1] then 
--			((maybe got a good quad)) 	** BUG >>> if triangle or quad --inside-- quad e.g. sp1-sp2-xx-sp1 then not good quad <<<<<<<<<<<<<<<
-- 							*** general problem is overlapping but otherwise legal shapes 

			local qp = {}
			for  j = 1, 4 do
				qp[j] = sp[j]
			end

--[[
-- *** DIAGNOSTIC
			local ok = checkQuad (moho:Mesh(), Pts, qp)

			s = ""
			for j = 1, #sp do
				s = s .. tostring(sp[j]) .. " "
			end
			HS_Test_harness:diagnosePrint (thisUUT, "level", level, "found candidate quad shape", s, "checked", ok)
--^^
]]
			if checkQuad (moho:Mesh(), Pts, qp) then -- the main points are ok ... >>>> BUG  need to check to see if other issues ...

				s = makeFace (moho, level, sp, faces)
			end

--			HS_Test_harness:tracePrint (thisUUT, "<<<<< Exit - quad made?", s, "at level", level)
			return -- and do next at this level
		end

		if level >= limit then
--			((done / finished))
--[[
-- *** DIAGNOSTIC
			s = ""
			for j = 1, limit do
				s = s .. tostring(sp[j]) .. " "
			end
			HS_Test_harness:diagnosePrint (thisUUT, "Reached limit -- got failed candidate points for shape", s)
]]
--			HS_Test_harness:tracePrint (thisUUT, "<<<<< Exit - reached the limit", level)
			return -- at limit
		end


-- if we've got here we have an incomplete but still possible chain - so look further ...

--[[
-- ** Diagnostic vvvvv
		s = ""
		for i = 1, #Pts[point+1] do
			s = s .. tostring(Pts[point+1][i]) .. " "
		end
		HS_Test_harness:diagnosePrint (thisUUT, "This candidate point", point, "is connected to mesh points", s)

--^^^^
]]
		level = level + 1
		for i = 1, #Pts[point+1] do
			sp[level] = Pts[point+1][i]
			findCandidate (moho, sp, sp[level], level, limit)
--[[
-- ** Diagnostic vvvvv
			s = ""
			for j = 1, level do
				s = s .. tostring(sp[j]) .. " "
			end

			HS_Test_harness:tracePrint (thisUUT, "returned from find at level", level, "with chain", s)

]]
		end

--		HS_Test_harness:tracePrint (thisUUT, "<<<<< Exit -- finished level", level)
		return -- finished this level
	end



	local function checkOverlaps (moho, view)

		local ptInShape = {}
		local shapeAtPt = {}
		local mesh = moho:Mesh()
		local layer = moho.layer

		local ct = mesh:CountShapes()
--		HS_Test_harness:tracePrint (thisUUT, "Check Overlaps: mesh has", ct, "shapes") -- shape 0 is at the bottom; shape (ct-1) is at the top

		local mat = LM.Matrix:new_local()
		layer:GetFullTransform(moho.frame, mat, moho.document)
		local Pos = LM.Vector2:new_local()
		local p1 = LM.Point:new_local()

		local goDeeper = true
		local highest, found


		for i = 0, ct-1 do
			shape = mesh:Shape(i)


			for q = 0, shape:CountPoints()-1 do

				ptInShape = {}
				k = 1

				shapeAtPt = {}
				m = 1

				pt = mesh:Point(shape:GetPoint(q))
				Pos:Set(pt.fPos)
				p = mesh:PointID(pt)

				for j = 0, ct-1 do
					if mesh:Shape(j):ContainsPoint(p) then
						ptInShape[k] = j
						k = k + 1
					end
				end

				mat:Transform(Pos)
				view:Graphics():WorldToScreen(Pos, p1)

				goDeeper = true
				highest = ct


				while goDeeper do
					found = view:PickShape(p1, highest, 1)
					if found >=0 then
						highest = found - 1
						shapeAtPt[m] = found
						m = m + 1
					end
					if found < 0 or highest < 0 then
						goDeeper = false
					end
				end

				local ps
--				HS_Test_harness:diagnosePrint (thisUUT, "Mesh point", p, "is in", #ptInShape, "shapes; there are",  #shapeAtPt, "shapes at that location")

				if #shapeAtPt > #ptInShape then
					table.sort (ptInShape)

					ps = ""
					for k = 1, #ptInShape do
						ps = ps .. tostring(ptInShape[k]) .. " "
					end
--					HS_Test_harness:diagnosePrint (thisUUT, "point is in shapes",  ps)



					table.sort (shapeAtPt)
					ps = ""
					for k = 1, #shapeAtPt do
						ps = ps .. tostring(shapeAtPt[k]) .. " "
					end
--					HS_Test_harness:diagnosePrint (thisUUT, "shapes at point:",  ps)

					k = 1
					m = 1
					r = 1
					local rogue = {}

					while m <= #shapeAtPt do
						if ptInShape[k] == shapeAtPt[m] then
							k = k + 1
							m = m + 1
						else
							rogue[r] = shapeAtPt[m]
							m = m + 1
							r = r + 1
						end
					end
					ps = ""
					for k = 1, #rogue do
--						HS_Test_harness:diagnosePrint (thisUUT, ">>>> selected shape ", rogue[k])
						mesh:Shape(rogue[k]).fSelected = true
						ps = ps .. tostring(rogue[k]) .. " "
					end
--					HS_Test_harness:diagnosePrint (thisUUT, "Shapes at point not in point", p, ":", ps)

				end

			end
		end
	end

-- *******************************************************
-- ** 	Mainline starts here......
-- *******************************************************

	ct = mesh:CountPoints()
	mesh:SelectNone()

--	HS_Test_harness:tracePrint (thisUUT, "mesh has", ct, "points")


	for i = 0, ct-1 do

		pt = mesh:Point(i)
		p = pt:CountCurves()
		pt:SetCurvature(MOHO.PEAKED, 0) -- no curvature ...

--[[
-- ** Diagnostic vvvv
		Pos:Set(pt.fPos)
		HS_Test_harness:tracePrint (thisUUT, ">>> Mesh point", i, "is at", HS_Test_harness:diagnoseVec2 (Pos), "It has", p, "curves. Endpoint?", pt:IsEndpoint())
-- ^^^^
]]
		k = 0
		conn = {}
		if pt:IsEndpoint() then
--			HS_Test_harness:diagnosePrint (thisUUT, "Ignoring endpoint", i)
			p=0
		end
		for j = 0, p-1 do
			w = -1
			curve, w = pt:Curve(j, w)
--			HS_Test_harness:diagnosePrint (thisUUT, "This point's sequence in its curve", j, "is", w, "Curve has", curve:CountPoints(), "Closed?", curve.fClosed)

			next = w + 1
			prev = w - 1
			if curve.fClosed then
				if w == 0 then
					prev = curve:CountPoints()-1
				end
				if w == curve:CountPoints()-1 then
					next = 0
				end
			else
				if w == 0 then
					prev = -1
				end
				if w == curve:CountPoints()-1 then
					next = -1
				end
			end
--			HS_Test_harness:diagnosePrint (thisUUT, "Neighbouring points' sequence numbers are: Prev:", prev, "Next", next)

			ptPrev = nil
			if prev < 0 then
			else
				ptPrev = mesh:PointID(curve:Point(prev))
				if mesh:Point(ptPrev):IsEndpoint() then
--					HS_Test_harness:diagnosePrint (thisUUT, "Ignoring connected endpoint", ptPrev)
				else
					k = k + 1
					conn [k] = ptPrev
				end
			end

			ptNext = nil
			if next < 0 then
			else
				ptNext = mesh:PointID(curve:Point(next))
				if mesh:Point(ptNext):IsEndpoint() then
--					HS_Test_harness:diagnosePrint (thisUUT, "Ignoring connected endpoint", ptNext)
				else
					k = k + 1
					conn [k] = ptNext
				end
			end
--			HS_Test_harness:diagnosePrint (thisUUT, "Neighbouring points' mesh numbers: Prev:", ptPrev, "Next", ptNext)
		end
		Pts[i+1] = conn
		faces[i+1] = #conn -- how many shapes this might be in




--[[						

-- vvvvv **DIAGNOSTIC only 

		if #conn == 0 then
			s = "has no loop connections"
		else
			s = "is connected to mesh points "
		end
		for k = 1, #conn do
			s = s .. conn[k] .. " "
		end
		HS_Test_harness:diagnosePrint (thisUUT, "Mesh point", i,  s)
			
-- ^^^^^^^
]]
	end



--	HS_Test_harness:tracePrint (thisUUT, ">>>>> Mesh point connectvity")

--[[
-- ** Diagnostic vvvvv
	for i = 1, #Pts do
		s = ""
		for j = 1, #Pts[i] do
			s = s .. tostring(Pts[i][j]) .. " "
		end
		HS_Test_harness:diagnosePrint (thisUUT, "Mesh point", i-1, "is connected to mesh points", s)
	end
--^^^^
]]


--	thisUUT = "A"
--	HS_Test_harness:tracePrint (thisUUT, ">>>>> Checking shapes already there...")
	mesh:SelectNone()

	cs = mesh:CountShapes()
	for i = 0, cs-1 do

		shape = mesh:Shape(i)

--		HS_Test_harness:diagnosePrint (thisUUT, "shape", i, "internal Id:", shape:ShapeID(), shape:Name())

		shape.fSelected = checkShape (mesh, shape) -- select invalid shapes

--		HS_Test_harness:diagnosePrint (thisUUT, "Shape is invalid in smart mesh?", shape.fSelected)
	end

	checkOverlaps (moho, moho.view) -- select shapes that are overlapped

	str2 = ""
	for i = cs-1, 0, -1 do
		shape = mesh:Shape(i)
		if shape.fSelected then 
--			HS_Test_harness:diagnosePrint (thisUUT, "shape", i, "internal Id:", shape:ShapeID(), shape:Name(), "is invalid in smart mesh") --ALERT
			for j = 0, shape:CountPoints()-1 do
				mesh:Point(shape:GetPoint(j)).fSelected = true
			end
--			mesh:DeleteShape(i)
			str2 = "One or more shapes are not valid in a smart mesh" .. "\n"
		end
	end

	str3 = ""
	for i = 0, ct-1 do
		for j = 1, #conn do
			for k = j + 1, #conn do
				if j == k then
				else
					if conn[j] == conn[k] then
--						HS_Test_harness:diagnosePrint (thisUUT, "Point", i, "has multiple paths to point", conn[j]) --ALERT
						str3 = "One or more points have multiple paths to neighbouring points"
						pt.fSelected = true
					end
				end
			end
		end
	end




	if moho:CountSelectedPoints() > 0 then
		LM.GUI.Alert(LM.GUI.ALERT_INFO, "Mesh errors found - check the selected points before re-running", str2, str3, "OK", "", "")
--		LM.GUI.Alert(LM.GUI.ALERT_INFO, "Mesh errors found - check the selected points", "str2", "str3", "OK", "", "")
--		HS_Test_harness:diagnosePrint (thisUUT, "mesh errors found - check the selected points before re-running") --ALERT
		return
	end





--	HS_Test_harness:tracePrint (thisUUT, ">>>>> Build Shapes")

--	HS_Test_harness:tracePrint (thisUUT, ">>>>> Triangles")

	mesh:SelectNone()
	sp = {}
	level = 1
	limit = 4 -- stop at tris: L1=origin, L2...L(n-1) = intermediates, L(n) = origin or not

	for i = 1, #Pts do  -- for each mesh point
		sp[1] = i - 1 -- first mesh point
		findCandidate (moho, sp, sp[1], level, limit)
	end


--	HS_Test_harness:tracePrint (thisUUT, ">>>>> Quads")
	mesh:SelectNone()
	sp = {}
	level = 1
	limit = 5 -- stop at quads: L1=origin, L2...L(n-1) = intermediates, L(n) = origin or not

	for i = 1, #Pts do  -- for each mesh point
		sp[1] = i - 1 -- first mesh point
		findCandidate (moho, sp, sp[1], level, limit)
	end



-- finally select all the shapes that are still not valid ?? will there be any??? turned out yes - because the shapes were "ok" but the mesh has multiple paths

--	HS_Test_harness:tracePrint (thisUUT, ">>>>> Validate")

	mesh:SelectNone()

	checkOverlaps (moho, moho.view) -- select shapes that have been built in error
--	HS_Test_harness:tracePrint (thisUUT, ">>>>> Overlaps done")

	cs = mesh:CountShapes()
	for i = cs-1, 0, -1 do
		shape = mesh:Shape(i)
		if shape.fSelected then 
--			HS_Test_harness:diagnosePrint (thisUUT, "shape", i, "internal Id:", shape:ShapeID(), shape:Name(), "overlaps")
			mesh:DeleteShape(i)
		end
	end


	local lastCheck = true
	local usedPoint = false

	for i = 0, mesh:CountPoints()-1 do
		usedPoint = false
		for j = 0, mesh:CountShapes()-1 do
			if mesh:Shape(j):ContainsPoint(i) then
				usedPoint = true
				break
			end
		end
		if not usedPoint then 
--			HS_Test_harness:diagnosePrint (thisUUT, "point", i, "is not in any shape")
			lastCheck = false
			mesh:Point(i).fSelected = true
		end
	end


	cs = mesh:CountShapes()
	for i = 0, cs-1 do
		shape = mesh:Shape(i)
		shape.fSelected = checkShape (mesh, shape) -- select invalid shapes
		if shape.fSelected then
			lastCheck = false
			for j = 0, shape:CountPoints()-1 do
				mesh:Point(shape:GetPoint(j)).fSelected = true
			end
--			HS_Test_harness:diagnosePrint (thisUUT, "shape", i, "internal Id:", shape:ShapeID(), shape:Name(), "Shape is invalid in smart mesh")
		end

	end

	MOHO.Redraw()
	moho:UpdateUI()


	if not lastCheck then
		LM.GUI.Alert(LM.GUI.ALERT_INFO, "Mesh inconsistencies found", "Please check the selected points/shapes", "", "OK", "", "")
	end

--	MOHO.Redraw()
--	moho:UpdateUI()

end



