-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_CreateShape"

-- **************************************************
-- General information about this script
-- **************************************************

LM_CreateShape = {}

LM_CreateShape.BASE_STR = 2065
LM_CreateShape.STR_LABEL = LM_CreateShape.BASE_STR
LM_CreateShape.STR_DESC = LM_CreateShape.BASE_STR + 1
LM_CreateShape.STR_SELECT = LM_CreateShape.BASE_STR + 2
LM_CreateShape.STR_CREATE = LM_CreateShape.BASE_STR + 3
LM_CreateShape.STR_LASSO = LM_CreateShape.BASE_STR + 4

function LM_CreateShape:Name()
	return "Create Shape"
end

function LM_CreateShape:Version()
	return "6.0"
end

function LM_CreateShape:IsBeginnerScript()
	return true
end

function LM_CreateShape:Description()
	return string.format(
		MOHO.Localize("/Scripts/Tool/CreateShape/Description=Select edges to define a shape (press <%s> to create shape, hold <shift> to modify current selection, hold <ctrl/cmd> to toggle lasso mode)"),
		MOHO.BindingKeyName()
	)
end

function LM_CreateShape:BeginnerDescription()
	return MOHO.Localize("/Scripts/Tool/CreateShape/BeginnerDescription=Drag your mouse over all the points that form the outer border of the shape you want to create. Press the Create button or the spacebar to finalize the shape and fill it or set a stroke color for the edges.")
end

function LM_CreateShape:BeginnerDisabledDescription()
	return MOHO.Localize("/Scripts/Tool/CreateShape/BeginnerDisabledDescription=You need to create a vector drawing first using the 'Add Point', 'Freehand' or 'Draw Shape' tool before you can use this tool. You need to be on Frame 0 in the Timeline to use this tool.")
end

function LM_CreateShape:Creator()
	return "Lost Marble LLC"
end

function LM_CreateShape:UILabel()
	return(MOHO.Localize("/Scripts/Tool/CreateShape/CreateShape=Create Shape"))
end

function LM_CreateShape:LoadPrefs(prefs)
	self.creationMode = prefs:GetInt("LM_CreateShape.creationMode", 2)
end

function LM_CreateShape:SavePrefs(prefs)
	prefs:SetInt("LM_CreateShape.creationMode", self.creationMode)
end

function LM_CreateShape:ResetPrefs()
	self.creationMode = 2
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_CreateShape.creationMode = 2

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_CreateShape:IsEnabled(moho)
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

function LM_CreateShape:IsRelevant(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_CreateShape:OnMouseDown(moho, mouseEvent)
	LM_SelectPoints.allowShapePicking = false
	LM_SelectPoints:OnMouseDown(moho, mouseEvent)
end

function LM_CreateShape:OnMouseMoved(moho, mouseEvent)
	LM_SelectPoints:OnMouseMoved(moho, mouseEvent)
end

function LM_CreateShape:OnMouseUp(moho, mouseEvent)
	LM_SelectPoints:OnMouseUp(moho, mouseEvent)
end

function LM_CreateShape:OnKeyDown(moho, keyEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (keyEvent.keyCode == LM.GUI.KEY_BIND) then
		if (keyEvent.shiftKey) then
			self:HandleMessage(moho, keyEvent.view, self.CREATE_CONNECTED)
		else
			self:HandleMessage(moho, keyEvent.view, self.CREATE)
		end
	elseif (keyEvent.keyCode == LM.GUI.KEY_UP) then
		if (keyEvent.shiftKey) then -- raise shape to top
			moho.document:PrepUndo(moho.drawingLayer)
			moho.document:SetDirty()
			for i = 0, mesh:CountShapes() - 1 do
				if (mesh:Shape(i).fSelected) then
					mesh:RaiseShape(i, true)
					break
				end
			end
		else -- raise shape
			moho.document:PrepUndo(moho.drawingLayer)
			moho.document:SetDirty()
			for i = 0, mesh:CountShapes() - 1 do
				if (mesh:Shape(i).fSelected) then
					mesh:RaiseShape(i, false)
					break
				end
			end
		end
		keyEvent.view:DrawMe()
	elseif (keyEvent.keyCode == LM.GUI.KEY_DOWN) then
		if (keyEvent.shiftKey) then -- lower shape to bottom
			moho.document:PrepUndo(moho.drawingLayer)
			moho.document:SetDirty()
			for i = 0, mesh:CountShapes() - 1 do
				if (mesh:Shape(i).fSelected) then
					mesh:LowerShape(i, true)
					break
				end
			end
		else -- lower shape
			moho.document:PrepUndo(moho.drawingLayer)
			moho.document:SetDirty()
			for i = 0, mesh:CountShapes() - 1 do
				if (mesh:Shape(i).fSelected) then
					mesh:LowerShape(i, false)
					break
				end
			end
		end
		keyEvent.view:DrawMe()
	else
		LM_SelectShape:OnKeyDown(moho, keyEvent)
	end
end

function LM_CreateShape:DrawMe(moho, view)
	local g = view:Graphics()
	local matrix = LM.Matrix:new_local()

	moho.drawingLayer:GetFullTransform(moho.frame, matrix, moho.document)
	g:Push()
	g:ApplyMatrix(matrix)

	if (self.creationMode == 0) then -- fill only
		view:DrawPreviewShape(true, true)
	elseif (self.creationMode == 1) then -- stroke only
		view:DrawPreviewShape(false, true)
	else -- both fill and stroke
		view:DrawPreviewShape(true, true)
	end

	g:Pop()

	if (LM_SelectPoints.isMouseDragging and LM_SelectPoints.selMode == LM_SelectPoints.SELMODE_GROUP_PTS) then
		local g = view:Graphics()
		local lassoMode = false
		if (LM_SelectPoints.lassoMode) then
			if (not(LM_SelectPoints.ctrlKeySelection)) then
				lassoMode = true
			end
		else
			if (LM_SelectPoints.ctrlKeySelection) then
				lassoMode = true
			end
		end

		if (lassoMode) then
			g:SetSmoothing(true)
			g:Push()
			local m = g:CurrentTransform()
			m:Invert()
			g:ApplyMatrix(m)
			g:SetColor(MOHO.MohoGlobals.SelCol)
			g:MoveTo(LM_SelectPoints.lassoList[1][1], LM_SelectPoints.lassoList[1][2])
			for i = 2, #LM_SelectPoints.lassoList do
				g:LineTo(LM_SelectPoints.lassoList[i][1], LM_SelectPoints.lassoList[i][2])
			end
			g:Pop()
			g:SetSmoothing(false)
		else
			g:SelectionRect(LM_SelectPoints.selRect)
		end
	end
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_CreateShape.CREATE = MOHO.MSG_BASE
LM_CreateShape.CREATE_CONNECTED = MOHO.MSG_BASE + 1
LM_CreateShape.LASSO = MOHO.MSG_BASE + 2
LM_CreateShape.FILL = MOHO.MSG_BASE + 3
LM_CreateShape.OUTLINE = MOHO.MSG_BASE + 4
LM_CreateShape.FILLOUTLINE = MOHO.MSG_BASE + 5
LM_CreateShape.DUMMY = MOHO.MSG_BASE + 6
LM_CreateShape.SELECTITEM = MOHO.MSG_BASE + 7

function LM_CreateShape:DoLayout(moho, layout)
	self.menu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/CreateShape/SelectGroup=Select Group"))

	self.popup = LM.GUI.PopupMenu(128, false)
	self.popup:SetMenu(self.menu)
	layout:AddChild(self.popup)

	self.createBut = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/CreateShape/CreateShape=Create Shape"), self.CREATE)
	layout:AddChild(self.createBut)

	if (MOHO.IsMohoPro()) then
		self.createConnectedBut = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/CreateShape/ConnectAndCreate=Connect And Create"), self.CREATE_CONNECTED)
		layout:AddChild(self.createConnectedBut)
	end

	self.lassoCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/CreateShape/LassoMode=Lasso mode"), self.LASSO)
	layout:AddChild(self.lassoCheck)

	self.fillRadio = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Tool/CreateShape/Fill=Fill"), self.FILL)
	layout:AddChild(self.fillRadio)

	self.outlineRadio = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Tool/CreateShape/Stroke=Stroke"), self.OUTLINE)
	layout:AddChild(self.outlineRadio)

	self.fillOutlineRadio = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Tool/CreateShape/Both=Both"), self.FILLOUTLINE)
	layout:AddChild(self.fillOutlineRadio)
end

function LM_CreateShape:UpdateWidgets(moho)
	if (moho:CurrentTool() ~= "LM_CreateShape") then
		return -- this could get called when doing a double-tap on a multitouch Wacom device with a different active tool
	end

	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	MOHO.BuildGroupMenu(self.menu, mesh, self.SELECTITEM, self.DUMMY)

	self.createBut:Enable(moho:CountSelectedEdges() > 0)
	if (MOHO.IsMohoPro()) then
		self.createConnectedBut:Enable(moho:CountSelectedPoints() > 0)
	end

	self.lassoCheck:SetValue(LM_SelectPoints.lassoMode)

	self.fillRadio:SetValue(self.creationMode == 0)
	self.outlineRadio:SetValue(self.creationMode == 1)
	self.fillOutlineRadio:SetValue(self.creationMode == 2)
end

function LM_CreateShape:HandleMessage(moho, view, msg)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (msg == self.CREATE) then
		if (moho:CountSelectedEdges() > 0) then
			moho.document:PrepUndo(moho.drawingLayer)
			moho.document:SetDirty()
			
			local shapeID = -1
			local shape = nil
			if (self.creationMode == 0) then -- fill only
				shapeID = moho:CreateShape(true, false, 0) -- filled shape
				if (shapeID >= 0) then
					shape = mesh:Shape(shapeID)
					shape.fHasOutline = false
				end
			elseif (self.creationMode == 1) then -- stroke only
				shapeID = moho:CreateShape(true, false, 0) -- filled shape
				if (shapeID < 0) then
					shapeID = moho:CreateShape(false, false, 0) -- just an outline
					if (shapeID >= 0) then
						mesh:SelectNone()
						mesh:Shape(shapeID).fFillAllowed = false
					end
				end
				if (shapeID >= 0) then
					shape = mesh:Shape(shapeID)
					shape.fHasFill = false
				end
			else -- both fill and stroke
				shapeID = moho:CreateShape(true, false, 0) -- filled shape
				if (shapeID < 0) then
					shapeID = moho:CreateShape(false, false, 0) -- just an outline
					if (shapeID >= 0) then
						mesh:SelectNone()
						mesh:Shape(shapeID).fFillAllowed = false
					end
				end
				if (shapeID >= 0) then
					shape = mesh:Shape(shapeID)
				end
			end

			if (shapeID >= 0) then
				mesh:SelectNone()
				shape.fSelected = true
				if (shape.fHasFill) then
					moho:NewKeyframe(CHANNEL_FILL)
				end
				if (shape.fHasOutline) then
					moho:NewKeyframe(CHANNEL_LINE)
				end
				moho:UpdateSelectedChannels()
				moho:UpdateUI()
			end
			view:DrawMe()
		end
	elseif (msg == self.CREATE_CONNECTED) then
		if (moho:CountSelectedPoints() > 0) then
			moho.document:PrepUndo(moho.drawingLayer)
			moho.document:SetDirty()
			
			local shapeID = -1
			local shape = nil
			local deleteExistingStrokes = false

			mesh:SelectConnected()
			if (MOHO:ConnectSelectedCurves(mesh, 0)) then
				if (self.creationMode == 0) then -- fill only
					shapeID = moho:CreateShape(true, false, 0) -- filled shape
					if (shapeID >= 0) then
						shape = mesh:Shape(shapeID)
						shape.fHasOutline = false
					end
				elseif (self.creationMode == 1) then -- stroke only
					shapeID = moho:CreateShape(true, false, 0) -- filled shape
					if (shapeID < 0) then
						shapeID = moho:CreateShape(false, false, 0) -- just an outline
						if (shapeID >= 0) then
							mesh:SelectNone()
							mesh:Shape(shapeID).fFillAllowed = false
						end
					end
					if (shapeID >= 0) then
						shape = mesh:Shape(shapeID)
						shape.fHasFill = false
						deleteExistingStrokes = true
					end
				else -- both fill and stroke
					shapeID = moho:CreateShape(true, false, 0) -- filled shape
					if (shapeID < 0) then
						shapeID = moho:CreateShape(false, false, 0) -- just an outline
						if (shapeID >= 0) then
							mesh:SelectNone()
							mesh:Shape(shapeID).fFillAllowed = false
						end
					end
					if (shapeID >= 0) then
						shape = mesh:Shape(shapeID)
						deleteExistingStrokes = true
					end
				end
			end

			if (shapeID >= 0) then
				if (deleteExistingStrokes) then
					-- hide all segments, and then turn them back on only if they're part of a stroke shape
					for curveID = 0, mesh:CountCurves() - 1 do
						local curve = mesh:Curve(curveID)
						if (curve:IsSelected()) then
							local hideCurve = false
							for i = shapeID - 1, 0, -1 do
								local testShape = mesh:Shape(i)
								if (testShape.fHasOutline and testShape:ContainsCurve(curveID)) then
									hideCurve = true
									break
								end
							end
							if (hideCurve) then
								for segID = 0, curve:CountSegments() - 1 do
									curve:SetSegmentOn(segID, false)
								end
							end
						end
					end
					for i = shapeID - 1, 0, -1 do
						local testShape = mesh:Shape(i)
						if (testShape:AllPointsSelected()) then
							if (testShape.fHasOutline) then
								for edgeID = 0, testShape:CountEdges() -1 do
									local curveID = -1
									local segID = -1
									curveID, segID = testShape:GetEdge(edgeID, curveID, segID)
									if (curveID >= 0) then
										mesh:Curve(curveID):SetSegmentOn(segID, true)
									end
								end
							end
							if (not testShape.fHasFill) then
								mesh:DeleteShape(i)
							end
						end
					end
				else
					-- Move behind existing strokes
					local lowestStrokeShape = nil
					for i = shapeID - 1, 0, -1 do
						local testShape = mesh:Shape(i)
						if (testShape.fHasFill or not testShape:AllPointsSelected()) then
							break
						else
							lowestStrokeShape = testShape
						end
					end
					if (lowestStrokeShape ~= nil) then
						local behindID = mesh:IsShapeValid(lowestStrokeShape)
						if (behindID >= 0) then
							mesh:PlaceShapeBehind(shapeID, behindID)
						end
					end
				end

				mesh:SelectNone()
				shape.fSelected = true
				if (shape.fHasFill) then
					moho:NewKeyframe(CHANNEL_FILL)
				end
				if (shape.fHasOutline) then
					moho:NewKeyframe(CHANNEL_LINE)
				end
				moho:UpdateSelectedChannels()
				moho:UpdateUI()
			end
			view:DrawMe()
		end
	elseif (msg == self.LASSO) then
		LM_SelectPoints.lassoMode = self.lassoCheck:Value()
	elseif (msg == self.FILL) then
		self.creationMode = 0
	elseif (msg == self.OUTLINE) then
		self.creationMode = 1
	elseif (msg == self.FILLOUTLINE) then
		self.creationMode = 2
	elseif (msg >= self.SELECTITEM) then
		mesh:SelectNone()
		local i = msg - self.SELECTITEM
		local name = mesh:Group(i):Name()
		mesh:SelectGroup(name)
		moho:UpdateUI()
	end
end
