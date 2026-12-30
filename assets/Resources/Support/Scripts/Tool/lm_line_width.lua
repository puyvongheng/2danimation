-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_LineWidth"

-- **************************************************
-- General information about this script
-- **************************************************

LM_LineWidth = {}

LM_LineWidth.BASE_STR = 2135

function LM_LineWidth:Name()
	return "Line Width"
end

function LM_LineWidth:Version()
	return "8.0"
end

function LM_LineWidth:Description()
	if (MOHO.IsMohoPro()) then
		return MOHO.Localize("/Scripts/Tool/LineWidth/Description2=Drag side to side to adjust the line width through the selected points (hold <ctrl/cmd> to select points, <alt> to resize entire curve, <shift> for opacity, <shift>+<alt> for color drift)")
	else
		return MOHO.Localize("/Scripts/Tool/LineWidth/DescriptionDebut=Drag side to side to adjust the line width through the selected points (hold <ctrl/cmd> to select points)")
	end
end

function LM_LineWidth:Creator()
	return "Lost Marble LLC"
end

function LM_LineWidth:UILabel()
	return(MOHO.Localize("/Scripts/Tool/LineWidth/LineWidth=Line Width"))
end

function LM_LineWidth:LoadPrefs(prefs)
	self.magnetMode = prefs:GetBool("LM_LineWidth.magnetMode", false)
	self.magnetRadius = prefs:GetFloat("LM_LineWidth.magnetRadius", 0.5)
end

function LM_LineWidth:SavePrefs(prefs)
	prefs:SetBool("LM_LineWidth.magnetMode", self.magnetMode)
	prefs:SetFloat("LM_LineWidth.magnetRadius", self.magnetRadius)
end

function LM_LineWidth:NonDragMouseMove()
	return true -- Call MouseMoved() even if the mouse button is not down
end

function LM_LineWidth:ResetPrefs()
	self.magnetMode = false
	self.magnetRadius = 0.5
end


-- **************************************************
-- Recurring values
-- **************************************************

LM_LineWidth.numSel = 0
LM_LineWidth.selID = -1
LM_LineWidth.magnetMode = false
LM_LineWidth.magnetRadius = 0.5
LM_LineWidth.dragging = false
LM_LineWidth.dragVec = LM.Vector2:new_local()
LM_LineWidth.dragVec:Set(10000.0, 10000.0)
LM_LineWidth.dragResize = false
LM_LineWidth.selectMode = false
LM_LineWidth.resizeFullPath = false

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_LineWidth:IsEnabled(moho)
	if (moho:CountPoints() > 0) then
		return true
	end
	return false
end

function LM_LineWidth:IsRelevant(moho)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_LineWidth:OnMouseDown(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	self.draggingMode = -1 -- -1:undefined 0:width 1:opacity 2:colorDrift
	self.resizeFullPath = false

	if (MOHO.IsMohoPro()) then
		if (mouseEvent.shiftKey) then
			self.draggingMode = 1
			if (mouseEvent.altKey) then
				self.draggingMode = 2
			end
		end
	end

	if (self.draggingMode < 0) then
		self.selectMode = false
		if (mouseEvent.ctrlKey) then
			self.selectMode = true
			mouseEvent.ctrlKey = false
			LM_SelectPoints:OnMouseDown(moho, mouseEvent)
			return
		end

		if (mouseEvent.altKey and self.magnetMode) then
			self.dragResize = true
			self.startRadius = self.magnetRadius
			self.dragVec:Set(mouseEvent.drawingVec)
			mouseEvent.view:DrawMe()
			return
		end

		self.draggingMode = 0
	end

	self.dragging = true
	self.dragVec:Set(mouseEvent.drawingVec)
	
	moho.document:PrepUndo(moho.drawingLayer)
	moho.document:SetDirty()

	self.selID = -1
	self.selList = MOHO.SelectedPointList(mesh)
	self.numSel = #self.selList

	if (self.numSel < 2) then -- work with only the closest selection
		-- find the closest point here
		self.selID = mesh:ClosestPoint(mouseEvent.drawingStartVec)
		if (self.selID >= 0) then
			self.numSel = 1
			mesh:SelectNone()
			local pt = mesh:Point(self.selID)
			pt.fSelected = true
			pt.fTempWidth = pt.fWidth:GetValue(moho.drawingLayerFrame)
			if (pt.fTempWidth < 0.005) then
				pt.fTempWidth = 0.005
			end
			pt.fTempOpacity = pt.fOpacity:GetValue(moho.drawingLayerFrame)
			pt.fTempColorDrift = pt.fColorDrift:GetValue(moho.drawingLayerFrame)
			moho:UpdateSelectedChannels()
			
			if (self.magnetMode) then
				local selPt = mesh:Point(self.selID)
				for curveID = 0, selPt:CountCurves() - 1 do
					local curve = nil
					local ptPos = -1
					curve, ptPos = selPt:Curve(curveID, ptPos)
					for ptID = 0, curve:CountPoints() - 1 do
						if (ptID ~= ptPos) then
							local seg1 = ptID
							local seg2 = ptPos
							if (seg2 < seg1) then
								seg1 = ptPos
								seg2 = ptID
							end
							local distance = 0
							for segID = seg1, seg2 - 1 do
								distance = distance + curve:SegmentLength(segID)
							end
							if (distance < self.magnetRadius) then
								curve:Point(ptID).fSelected = true
							end
						end
					end -- for ptID
				end -- for curveID
			elseif (self.draggingMode == 0 and mouseEvent.altKey and pt:CountCurves() == 1) then
				local curve = nil
				local ptPos = -1
				curve, ptPos = pt:Curve(0, ptPos)
				-- if (not curve.fClosed and (ptPos == 0 or ptPos == curve:CountPoints() - 1)) then
				if (not curve.fClosed) then
					self.resizeFullPath = true
					pt.fSelected = false
					if (ptPos < curve:CountPoints() / 2) then
						ptPos = 0
					else
						ptPos = curve:CountPoints() - 1
					end
					pt = curve:Point(ptPos)
					self.selID = mesh:PointID(pt)
					pt.fSelected = true
					pt.fTempWidth = pt.fWidth:GetValue(moho.drawingLayerFrame)
					if (pt.fTempWidth < 0.005) then
						pt.fTempWidth = 0.005
					end
					pt.fTempOpacity = pt.fOpacity:GetValue(moho.drawingLayerFrame)
					pt.fTempColorDrift = pt.fColorDrift:GetValue(moho.drawingLayerFrame)
					moho:UpdateSelectedChannels()
				end
			end

		end
		self.selList = MOHO.SelectedPointList(mesh)
		self:UpdateWidgets(moho)
	end

	for i, pt in ipairs(self.selList) do
		pt.fTempWidth = pt.fWidth:GetValue(moho.drawingLayerFrame)
		pt.fTempOpacity = pt.fOpacity:GetValue(moho.drawingLayerFrame)
		pt.fTempColorDrift = pt.fColorDrift:GetValue(moho.drawingLayerFrame)
	end

	mouseEvent.view:DrawMe()
end

function LM_LineWidth:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (self.selectMode) then
		mouseEvent.ctrlKey = false
		LM_SelectPoints:OnMouseMoved(moho, mouseEvent)
		return
	end

	if (self.dragResize) then
		self.magnetRadius = self.startRadius + (mouseEvent.pt.x - mouseEvent.startPt.x) / 300
		if (self.magnetRadius < 0.01) then
			self.magnetRadius = 0.01
		end
		if (self.magnetRadius > 5.0) then
			self.magnetRadius = 5.0
		end
		mouseEvent.view:DrawMe()
		return
	end

	self.dragVec:Set(mouseEvent.drawingVec)

	if (not self.dragging) then
		mouseEvent.view:DrawMe()
		return
	end
	
	local minWidth = 0
	local maxWidth = 100
	local minOpacity = 0
	local maxOpacity = 1
	local minColorDrift = 0
	local maxColorDrift = 1
	local offset = (mouseEvent.pt.x - mouseEvent.startPt.x) / 50

	if (self.selID >= 0 and self.magnetMode) then
		local selPt = mesh:Point(self.selID)
		for curveID = 0, selPt:CountCurves() - 1 do
			local curve = nil
			local ptPos = -1
			curve, ptPos = selPt:Curve(curveID, ptPos)
			for ptID = 0, curve:CountPoints() - 1 do
				local distance = 0
				if (ptID == ptPos) then
					distance = 0
				else
					local seg1 = ptID
					local seg2 = ptPos
					if (seg2 < seg1) then
						seg1 = ptPos
						seg2 = ptID
					end
					distance = 0
					for segID = seg1, seg2 - 1 do
						distance = distance + curve:SegmentLength(segID)
					end
				end
				if (distance < self.magnetRadius) then
					local pt = curve:Point(ptID)
					distance = distance / self.magnetRadius
					if (self.draggingMode == 0) then
						pt.fWidth.value = pt.fTempWidth + LM.Slerp(distance, offset, 0)
						pt.fWidth.value = LM.Clamp(pt.fWidth.value, minWidth, maxWidth)
						pt.fWidth:SetValue(moho.drawingLayerFrame, pt.fWidth.value)
					elseif (self.draggingMode == 1) then
						pt.fOpacity.value = pt.fTempOpacity + LM.Slerp(distance, offset, 0)
						pt.fOpacity.value = LM.Clamp(pt.fOpacity.value, minOpacity, maxOpacity)
						pt.fOpacity:SetValue(moho.drawingLayerFrame, pt.fOpacity.value)
					elseif (self.draggingMode == 2) then
						pt.fColorDrift.value = pt.fTempColorDrift + LM.Slerp(distance, offset, 0)
						pt.fColorDrift.value = LM.Clamp(pt.fColorDrift.value, minColorDrift, maxColorDrift)
						pt.fColorDrift:SetValue(moho.drawingLayerFrame, pt.fColorDrift.value)
					end
				end
			end -- for ptID
		end -- for curveID
	elseif (self.numSel == 1) then
		local pt = mesh:Point(self.selID)
		if (self.draggingMode == 0) then
			pt.fWidth.value = pt.fTempWidth + offset
			pt.fWidth.value = LM.Clamp(pt.fWidth.value, minWidth, maxWidth)
			pt.fWidth:SetValue(moho.drawingLayerFrame, pt.fWidth.value)
			if (self.resizeFullPath) then
				-- Resize all points along the curve
				local curve = nil
				local ptPos = -1
				curve, ptPos = pt:Curve(0, ptPos)
				local startWidth = pt.fWidth.value
				local endWidth = pt.fWidth.value
				if (ptPos == 0) then
					endWidth = curve:Point(curve:CountPoints() - 1).fWidth.value
				else
					startWidth = curve:Point(0).fWidth.value
				end
				local ptPos = curve:SegmentLength(0)
				local curveLength = curve:CurveLength()
				for ptID = 1, curve:CountPoints() - 2 do
					local pt = curve:Point(ptID)
					pt.fWidth.value = LM.Lerp(ptPos / curveLength, startWidth, endWidth)
					pt.fWidth:SetValue(moho.drawingLayerFrame, pt.fWidth.value)
					ptPos = ptPos + curve:SegmentLength(ptID)
				end
			end
		elseif (self.draggingMode == 1) then
			pt.fOpacity.value = pt.fTempOpacity + offset
			pt.fOpacity.value = LM.Clamp(pt.fOpacity.value, minOpacity, maxOpacity)
			pt.fOpacity:SetValue(moho.drawingLayerFrame, pt.fOpacity.value)
		elseif (self.draggingMode == 2) then
			pt.fColorDrift.value = pt.fTempColorDrift + offset
			pt.fColorDrift.value = LM.Clamp(pt.fColorDrift.value, minColorDrift, maxColorDrift)
			pt.fColorDrift:SetValue(moho.drawingLayerFrame, pt.fColorDrift.value)
		end
	else
		if (self.draggingMode == 0) then
			for i, pt in ipairs(self.selList) do
				pt.fWidth.value = pt.fTempWidth + offset
				pt.fWidth.value = LM.Clamp(pt.fWidth.value, minWidth, maxWidth)
				pt.fWidth:SetValue(moho.drawingLayerFrame, pt.fWidth.value)
			end
		elseif (self.draggingMode == 1) then
			for i, pt in ipairs(self.selList) do
				pt.fOpacity.value = pt.fTempOpacity + offset
				pt.fOpacity.value = LM.Clamp(pt.fOpacity.value, minOpacity, maxOpacity)
				pt.fOpacity:SetValue(moho.drawingLayerFrame, pt.fOpacity.value)
			end
		elseif (self.draggingMode == 2) then
			for i, pt in ipairs(self.selList) do
				pt.fColorDrift.value = pt.fTempColorDrift + offset
				pt.fColorDrift.value = LM.Clamp(pt.fColorDrift.value, minColorDrift, maxColorDrift)
				pt.fColorDrift:SetValue(moho.drawingLayerFrame, pt.fColorDrift.value)
			end
		end
	end

	moho.drawingLayer:UpdateCurFrame()
	mouseEvent.view:DrawMe()
	self:UpdateWidgets(moho)
end

function LM_LineWidth:OnMouseUp(moho, mouseEvent)
	self.dragging = false

	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (self.selectMode) then
		mouseEvent.ctrlKey = false
		LM_SelectPoints:OnMouseUp(moho, mouseEvent)
		self.selectMode = false
		self.selList = nil
		self.dragging = false
		if (mouseEvent.pt.x == mouseEvent.startPt.x and mouseEvent.pt.y == mouseEvent.startPt.y) then
			mouseEvent.shiftKey = false
			mouseEvent.ctrlKey = false
			mouseEvent.altKey = false
			LM_SelectPoints:SingleClickSelect(moho, mouseEvent, false, true)
		end
		mouseEvent.view:DrawMe()
		return
	end

	if (self.dragResize) then
		self.dragResize = false
		return
	end
	
	if (self.numSel == 1) then
		-- update the selected list
		self.selList = MOHO.SelectedPointList(mesh)
	end

	self.selList = nil
	if (self.selID >= 0 and self.magnetMode) then
		mesh:SelectNone()
	end
	moho.drawingLayer:UpdateCurFrame()
	if (self.draggingMode == 0) then
		moho:NewKeyframe(CHANNEL_WIDTH)
	elseif (self.draggingMode == 1) then
		moho:NewKeyframe(CHANNEL_OPACITY)
	elseif (self.draggingMode == 2) then
		moho:NewKeyframe(CHANNEL_COLOR_DRIFT)
	end
	moho:UpdateSelectedChannels()
end

function LM_LineWidth:DrawMe(moho, view)
	if (self.selectMode) then
		LM_SelectPoints:DrawMe(moho, view)
	end

	if (self.dragging or not self.magnetMode) then
		return
	end

	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (moho:CountSelectedPoints() > 1) then
		return
	end

	local g = view:Graphics()
	local matrix = LM.Matrix:new_local()
	local v = LM.Vector2:new_local()
	local ptID = mesh:ClosestPoint(self.dragVec)
	
	v:Set(self.dragVec.x, self.dragVec.y)
	if (ptID >= 0) then
		v = mesh:Point(ptID).fPos
	end

	moho.drawingLayer:GetFullTransform(moho.frame, matrix, moho.document)
	g:Push()
	g:ApplyMatrix(matrix)

	g:SetColor(MOHO.MohoGlobals.SelCol.r, MOHO.MohoGlobals.SelCol.g, MOHO.MohoGlobals.SelCol.b, 64)
	g:SetSmoothing(true)
	g:SetBezierTolerance(2)
	g:FillCircle(v, self.magnetRadius)
	g:SetColor(MOHO.MohoGlobals.SelCol.r, MOHO.MohoGlobals.SelCol.g, MOHO.MohoGlobals.SelCol.b, 128)
	g:FillCirclePixelRadius(v, 8)
	g:SetSmoothing(false)

	g:Pop()
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_LineWidth.DUMMY = MOHO.MSG_BASE
LM_LineWidth.CHANGE_W = MOHO.MSG_BASE + 1
LM_LineWidth.CHANGE_O = MOHO.MSG_BASE + 2
LM_LineWidth.CHANGE_CD = MOHO.MSG_BASE + 3
LM_LineWidth.ENABLEMAGNET = MOHO.MSG_BASE + 4
LM_LineWidth.CHANGERADIUS = MOHO.MSG_BASE + 5
LM_LineWidth.SELECTITEM = MOHO.MSG_BASE + 6

function LM_LineWidth:DoLayout(moho, layout)
	self.menu = LM.GUI.Menu(MOHO.Localize("/Scripts/Tool/LineWidth/SelectGroup=Select Group"))

	self.popup = LM.GUI.PopupMenu(128, false)
	self.popup:SetMenu(self.menu)
	layout:AddChild(self.popup)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/LineWidth/Width=Width:")))
	self.textW = LM.GUI.TextControl(0, "00.0000", self.CHANGE_W, LM.GUI.FIELD_UFLOAT)
	self.textW:SetPercentageMode(true)
	self.textW:SetWheelInc(1)
	layout:AddChild(self.textW)
	
	if (MOHO.IsMohoPro()) then
		layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/LineWidth/Opacity=Opacity:")))
		self.textO = LM.GUI.TextControl(0, "00.0000", self.CHANGE_O, LM.GUI.FIELD_FLOAT)
		self.textO:SetPercentageMode(true)
		self.textO:SetWheelInc(1)
		layout:AddChild(self.textO)
		
		layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/LineWidth/ColorDrift=Color Drift:")))
		self.textCD = LM.GUI.TextControl(0, "00.0000", self.CHANGE_CD, LM.GUI.FIELD_FLOAT)
		self.textCD:SetPercentageMode(true)
		self.textCD:SetWheelInc(1)
		layout:AddChild(self.textCD)
	end

	self.enableMagnet = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/LineWidth/MagnetMode=Magnet mode"), LM_LineWidth.ENABLEMAGNET)
	layout:AddChild(self.enableMagnet)

	layout:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/LineWidth/MagnetRadius=Magnet radius")))
	self.radius = LM.GUI.TextControl(0, "00.0000", self.CHANGERADIUS, LM.GUI.FIELD_UFLOAT)
	self.radius:SetWheelInc(0.1)
	layout:AddChild(self.radius)
end

function LM_LineWidth:UpdateWidgets(moho)
	if (moho:CurrentTool() ~= "LM_LineWidth") then
		return -- this could get called when doing a double-tap on a multitouch Wacom device with a different active tool
	end

	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	MOHO.BuildGroupMenu(self.menu, mesh, self.SELECTITEM, self.DUMMY)

	local width = 0
	local opacity = 0
	local colorDrift = 0
	local deleteSelList = false
	if (self.selList == nil) then
		self.selList = MOHO.SelectedPointList(mesh)
		deleteSelList = true
	end
	for i, pt in ipairs(self.selList) do
		width = width + pt.fWidth.value
		opacity = opacity + pt.fOpacity.value
		colorDrift = colorDrift + pt.fColorDrift.value
	end
	if (#self.selList < 1) then
		self.textW:SetValue("")
		if (self.textO) then
			self.textO:SetValue("")
			self.textCD:SetValue("")
		end
	else
		width = width / #self.selList
		if (width < 0) then
			self.textW:SetValue("")
		else
			self.textW:SetValue(width)
		end
		
		if (self.textO) then
			opacity = opacity / #self.selList
			self.textO:SetValue(opacity)
			
			colorDrift = colorDrift / #self.selList
			self.textCD:SetValue(colorDrift)
		end
	end
	if (deleteSelList) then
		self.selList = nil
	end
	
	self.enableMagnet:SetValue(self.magnetMode)
	self.radius:SetValue(self.magnetRadius)
	self.radius:Enable(self.magnetMode)
end

function LM_LineWidth:HandleMessage(moho, view, msg)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	if (msg == self.CHANGE_W) then
		moho.document:PrepUndo(moho.drawingLayer)
		moho.document:SetDirty()

		local width = self.textW:FloatValue()
		local selList = MOHO.SelectedPointList(mesh)
		for i, pt in ipairs(selList) do
			pt.fWidth:SetValue(moho.drawingLayerFrame, width)
		end
	elseif (msg == self.CHANGE_O) then
		moho.document:PrepUndo(moho.drawingLayer)
		moho.document:SetDirty()

		local opacity = self.textO:FloatValue()
		local selList = MOHO.SelectedPointList(mesh)
		for i, pt in ipairs(selList) do
			pt.fOpacity:SetValue(moho.drawingLayerFrame, opacity)
		end
	elseif (msg == self.CHANGE_CD) then
		moho.document:PrepUndo(moho.drawingLayer)
		moho.document:SetDirty()

		local colorDrift = self.textCD:FloatValue()
		local selList = MOHO.SelectedPointList(mesh)
		for i, pt in ipairs(selList) do
			pt.fColorDrift:SetValue(moho.drawingLayerFrame, colorDrift)
		end
	elseif (msg == self.ENABLEMAGNET) then
		self.magnetMode = self.enableMagnet:Value()
		self.radius:Enable(self.magnetMode)
	elseif (msg == self.CHANGERADIUS) then
		self.magnetRadius = self.radius:FloatValue()
		if (self.magnetRadius < 0.001) then
			self.magnetRadius = 0.001
		end
	elseif (msg >= self.SELECTITEM) then
		mesh:SelectNone()
		local i = msg - self.SELECTITEM
		local name = mesh:Group(i):Name()
		mesh:SelectGroup(name)
		moho:UpdateUI()
	end
end
