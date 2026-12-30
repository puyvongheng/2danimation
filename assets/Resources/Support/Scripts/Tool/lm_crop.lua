-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_Crop"

-- **************************************************
-- General information about this script
-- **************************************************

LM_Crop = {}

LM_Crop.BASE_STR = 2360

function LM_Crop:Name()
	return "Crop"
end

function LM_Crop:Version()
	return "10.1"
end

function LM_Crop:Description()
	return MOHO.Localize("/Scripts/Tool/Crop/Description=Drag cropping handles to crop the selected image")
end

function LM_Crop:Creator()
	return "Lost Marble LLC"
end

function LM_Crop:UILabel()
	return(MOHO.Localize("/Scripts/Tool/Crop/Crop=Crop"))
end

function LM_Crop:NonDragMouseMove()
	return true -- Call MouseMoved() even if the mouse button is not down
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_Crop.dragging = false
LM_Crop.mode = 0 -- 0:Free Crop, 1:LeftTop, 2:Top, 3:RightTop, 4:Left, 5:Right, 6:LeftBottom, 7:Bottom, 8:RightBottom, 9:Translate

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_Crop:IsEnabled(moho)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer and (imageLayer:GetWarpLayer() == nil)) then
		return true
	end
	return false
end

function LM_Crop:IsRelevant(moho)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer) then
		return true
	end
	return false
end

function LM_Crop:LayerBounds(moho, layer, frame)
	local halfWidth = 0.5
	local bbox = nil
	bbox = layer:Bounds(frame)
	if (bbox.fMin.x > bbox.fMax.x or bbox.fMin.y > bbox.fMax.y or (bbox.fMax.x - bbox.fMin.x < 0.0001 and bbox.fMax.y - bbox.fMin.y < 0.0001)) then
		local origin = layer:Origin()
		bbox.fMin:Set(origin.x - halfWidth, origin.y - halfWidth, 0.0)
		bbox.fMax:Set(origin.x + halfWidth, origin.y + halfWidth, 0.0)
	end

	return bbox
end

function LM_Crop:TestMousePoint(moho, mouseEvent)
	-- Returns what mode the tool would be in if the user clicked at the current mouse location	
	local markerR = 8
	local bbox = self:LayerBounds(moho, moho.layer, moho.frame)
	local v = LM.Vector2:new_local()
	local pt = LM.Point:new_local()
	local m = LM.Matrix:new_local()

	moho.layer:GetFullTransform(moho.frame, m, moho.document)

	-- test for corner cropping
	v:Set(bbox.fMin.x, bbox.fMin.y)
	m:Transform(v)
	mouseEvent.view:Graphics():WorldToScreen(v, pt)
	if (math.abs(pt.x - mouseEvent.pt.x) < markerR and math.abs(pt.y - mouseEvent.pt.y) < markerR) then
		return 6
	end
	v:Set(bbox.fMin.x, bbox.fMax.y)
	m:Transform(v)
	mouseEvent.view:Graphics():WorldToScreen(v, pt)
	if (math.abs(pt.x - mouseEvent.pt.x) < markerR and math.abs(pt.y - mouseEvent.pt.y) < markerR) then
		return 1
	end
	v:Set(bbox.fMax.x, bbox.fMax.y)
	m:Transform(v)
	mouseEvent.view:Graphics():WorldToScreen(v, pt)
	if (math.abs(pt.x - mouseEvent.pt.x) < markerR and math.abs(pt.y - mouseEvent.pt.y) < markerR) then
		return 3
	end
	v:Set(bbox.fMax.x, bbox.fMin.y)
	m:Transform(v)
	mouseEvent.view:Graphics():WorldToScreen(v, pt)
	if (math.abs(pt.x - mouseEvent.pt.x) < markerR and math.abs(pt.y - mouseEvent.pt.y) < markerR) then
		return 8
	end

	-- test for X cropping
	v:Set(bbox.fMin.x, (bbox.fMin.y + bbox.fMax.y) * 0.5)
	m:Transform(v)
	mouseEvent.view:Graphics():WorldToScreen(v, pt)
	if (math.abs(pt.x - mouseEvent.pt.x) < markerR and math.abs(pt.y - mouseEvent.pt.y) < markerR) then
		return 4
	end
	v:Set(bbox.fMax.x, (bbox.fMin.y + bbox.fMax.y) * 0.5)
	m:Transform(v)
	mouseEvent.view:Graphics():WorldToScreen(v, pt)
	if (math.abs(pt.x - mouseEvent.pt.x) < markerR and math.abs(pt.y - mouseEvent.pt.y) < markerR) then
		return 5
	end
	
	-- test for Y cropping
	v:Set((bbox.fMin.x + bbox.fMax.x) * 0.5, bbox.fMin.y)
	m:Transform(v)
	mouseEvent.view:Graphics():WorldToScreen(v, pt)
	if (math.abs(pt.x - mouseEvent.pt.x) < markerR and math.abs(pt.y - mouseEvent.pt.y) < markerR) then
		return 7
	end
	v:Set((bbox.fMin.x + bbox.fMax.x) * 0.5, bbox.fMax.y)
	m:Transform(v)
	mouseEvent.view:Graphics():WorldToScreen(v, pt)
	if (math.abs(pt.x - mouseEvent.pt.x) < markerR and math.abs(pt.y - mouseEvent.pt.y) < markerR) then
		return 2
	end

	-- test for translation
	v:Set((bbox.fMin.x + bbox.fMax.x) * 0.5, (bbox.fMin.y + bbox.fMax.y) * 0.5)
	m:Transform(v)
	mouseEvent.view:Graphics():WorldToScreen(v, pt)
	if (math.abs(pt.x - mouseEvent.pt.x) < markerR and math.abs(pt.y - mouseEvent.pt.y) < markerR) then
		return 9
	end

	return 0 -- no handle was selected
end

function LM_Crop:OnMouseDown(moho, mouseEvent)
	self.mode = self:TestMousePoint(moho, mouseEvent)

	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer == nil) then
		return
	end

	self.dragging = true

	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()

	self.startCrop = imageLayer:CroppingBounds()
	self.newCrop = LM.BBox:new_local()
	self.newCrop.fMin:Set(0, 0, 0)
	self.newCrop.fMax:Set(1, 1, 0)
	imageLayer:SetCroppingBounds(self.newCrop)
	self.newCrop.fMin:Set(self.startCrop.fMin)
	self.newCrop.fMax:Set(self.startCrop.fMax)

	mouseEvent.view:DrawMe()
end

function LM_Crop:OnMouseMoved(moho, mouseEvent)
	if (not self.dragging) then
		local mode = self:TestMousePoint(moho, mouseEvent)

		if (mode == 0) then
			mouseEvent.view:SetCursor(MOHO.crosshairCursor)
		elseif (mode == 9) then
			mouseEvent.view:SetCursor(MOHO.moveCursor)
		else
			mouseEvent.view:SetCursor(MOHO.scaleCursor)
		end
		mouseEvent.view:DrawMe()
		return
	end

	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer == nil) then
		return
	end

	local v = LM.Vector2:new_local()
	v.x = (mouseEvent.vec.x - mouseEvent.startVec.x) / imageLayer:Width()
	v.y = (mouseEvent.vec.y - mouseEvent.startVec.y) / imageLayer:Height()

	self.newCrop.fMin:Set(self.startCrop.fMin)
	self.newCrop.fMax:Set(self.startCrop.fMax)

	if (self.mode == 0) then
		v.x = 0.5 + mouseEvent.startVec.x / (imageLayer:Width() / 1.0)
		v.y = 0.5 - mouseEvent.startVec.y / (imageLayer:Height() / 1.0)
		local v2 = LM.Vector2:new_local()
		v2.x = 0.5 + mouseEvent.vec.x / (imageLayer:Width() / 1.0)
		v2.y = 0.5 - mouseEvent.vec.y / (imageLayer:Height() / 1.0)
		self.newCrop.fMin.x = math.min(v.x, v2.x)
		self.newCrop.fMin.y = math.min(v.y, v2.y)
		self.newCrop.fMax.x = math.max(v.x, v2.x)
		self.newCrop.fMax.y = math.max(v.y, v2.y)
	elseif (self.mode == 1) then
		self.newCrop.fMin.x = self.newCrop.fMin.x + v.x
		self.newCrop.fMin.y = self.newCrop.fMin.y - v.y
	elseif (self.mode == 2) then
		self.newCrop.fMin.y = self.newCrop.fMin.y - v.y
	elseif (self.mode == 3) then
		self.newCrop.fMax.x = self.newCrop.fMax.x + v.x
		self.newCrop.fMin.y = self.newCrop.fMin.y - v.y
	elseif (self.mode == 4) then
		self.newCrop.fMin.x = self.newCrop.fMin.x + v.x
	elseif (self.mode == 5) then
		self.newCrop.fMax.x = self.newCrop.fMax.x + v.x
	elseif (self.mode == 6) then
		self.newCrop.fMin.x = self.newCrop.fMin.x + v.x
		self.newCrop.fMax.y = self.newCrop.fMax.y - v.y
	elseif (self.mode == 7) then
		self.newCrop.fMax.y = self.newCrop.fMax.y - v.y
	elseif (self.mode == 8) then
		self.newCrop.fMax.x = self.newCrop.fMax.x + v.x
		self.newCrop.fMax.y = self.newCrop.fMax.y - v.y
	elseif (self.mode == 9) then
		self.newCrop.fMin.x = self.newCrop.fMin.x + v.x
		self.newCrop.fMin.y = self.newCrop.fMin.y - v.y
		self.newCrop.fMax.x = self.newCrop.fMax.x + v.x
		self.newCrop.fMax.y = self.newCrop.fMax.y - v.y
	end

	self.newCrop.fMin.x = LM.Clamp(self.newCrop.fMin.x, 0.0, 1.0)
	self.newCrop.fMin.y = LM.Clamp(self.newCrop.fMin.y, 0.0, 1.0)
	self.newCrop.fMax.x = LM.Clamp(self.newCrop.fMax.x, 0.0, 1.0)
	self.newCrop.fMax.y = LM.Clamp(self.newCrop.fMax.y, 0.0, 1.0)

	mouseEvent.view:DrawMe()
end

function LM_Crop:OnMouseUp(moho, mouseEvent)
	if (not self.dragging) then
		return
	end
	self.dragging = false
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer) then
		self.newCrop:Normalize()
		imageLayer:SetCroppingBounds(self.newCrop)
	end
	moho:UpdateUI()
end

function LM_Crop:DrawMe(moho, view)
	if (moho.layer == nil or moho:IsPlaying()) then
		return
	end
	local bbox = nil
	local g = view:Graphics()
	local markerR = 8
	local matrix = LM.Matrix:new_local()
	local originWidth = 0.05
	local v = LM.Vector2:new_local()
	local vc1 = LM.ColorVector:new_local()
	local vc2 = LM.ColorVector:new_local()
	local imageLayer = moho:LayerAsImage(moho.layer)
	
	vc1:Set(MOHO.MohoGlobals.SelCol)
	vc2:Set(MOHO.MohoGlobals.BackCol)
	--vc1 = (vc1 * 3 + vc2 * 4) / 7
	vc1 = (vc1 + vc2) / 2
	local col = vc1:AsColorStruct()

	bbox = self:LayerBounds(moho, moho.layer, moho.frame)

	moho.layer:GetFullTransform(moho.frame, matrix, moho.document)
	g:Push()
	g:ApplyMatrix(matrix)

	if (self.dragging and imageLayer) then
		local w = imageLayer:Width()
		local h = imageLayer:Height()
		bbox.fMin.x = -w / 2.0 + w * self.newCrop.fMin.x
		bbox.fMin.y = -h / 2.0 + h * (1.0 - self.newCrop.fMax.y)
		bbox.fMax.x = w / 2.0 - w * (1.0 - self.newCrop.fMax.x)
		bbox.fMax.y = h / 2.0 - h * self.newCrop.fMin.y
		bbox:Normalize()

		g:SetColor(MOHO.MohoGlobals.BackCol.r, MOHO.MohoGlobals.BackCol.g, MOHO.MohoGlobals.BackCol.b, 220)
		local v1 = LM.Vector2:new_local()
		local v2 = LM.Vector2:new_local()

		g:BeginShape()
		v1:Set(-w / 2.0, h / 2.0)
		v2:Set(w / 2.0, h / 2.0)
		g:AddLine(v1, v2)
		v1:Set(w / 2.0, h / 2.0)
		v2:Set(w / 2.0, bbox.fMax.y)
		g:AddLine(v1, v2)
		v1:Set(w / 2.0, bbox.fMax.y)
		v2:Set(-w / 2.0, bbox.fMax.y)
		g:AddLine(v1, v2)
		v1:Set(-w / 2.0, bbox.fMax.y)
		v2:Set(-w / 2.0, h / 2.0)
		g:AddLine(v1, v2)
		g:EndShape()

		g:BeginShape()
		v1:Set(-w / 2.0, -h / 2.0)
		v2:Set(w / 2.0, -h / 2.0)
		g:AddLine(v1, v2)
		v1:Set(w / 2.0, -h / 2.0)
		v2:Set(w / 2.0, bbox.fMin.y)
		g:AddLine(v1, v2)
		v1:Set(w / 2.0, bbox.fMin.y)
		v2:Set(-w / 2.0, bbox.fMin.y)
		g:AddLine(v1, v2)
		v1:Set(-w / 2.0, bbox.fMin.y)
		v2:Set(-w / 2.0, -h / 2.0)
		g:AddLine(v1, v2)
		g:EndShape()

		g:BeginShape()
		v1:Set(-w / 2.0, bbox.fMax.y)
		v2:Set(bbox.fMin.x, bbox.fMax.y)
		g:AddLine(v1, v2)
		v1:Set(bbox.fMin.x, bbox.fMax.y)
		v2:Set(bbox.fMin.x, bbox.fMin.y)
		g:AddLine(v1, v2)
		v1:Set(bbox.fMin.x, bbox.fMin.y)
		v2:Set(-w / 2.0, bbox.fMin.y)
		g:AddLine(v1, v2)
		v1:Set(-w / 2.0, bbox.fMin.y)
		v2:Set(-w / 2.0, bbox.fMax.y)
		g:AddLine(v1, v2)
		g:EndShape()

		g:BeginShape()
		v1:Set(w / 2.0, bbox.fMax.y)
		v2:Set(bbox.fMax.x, bbox.fMax.y)
		g:AddLine(v1, v2)
		v1:Set(bbox.fMax.x, bbox.fMax.y)
		v2:Set(bbox.fMax.x, bbox.fMin.y)
		g:AddLine(v1, v2)
		v1:Set(bbox.fMax.x, bbox.fMin.y)
		v2:Set(w / 2.0, bbox.fMin.y)
		g:AddLine(v1, v2)
		v1:Set(w / 2.0, bbox.fMin.y)
		v2:Set(w / 2.0, bbox.fMax.y)
		g:AddLine(v1, v2)
		g:EndShape()
	end

	g:SetSmoothing(true)

	g:SetColor(col)
	g:SetPenWidth(1)

	g:DrawLine(bbox.fMin.x, bbox.fMin.y, bbox.fMin.x, bbox.fMax.y)
	g:DrawLine(bbox.fMin.x, bbox.fMax.y, bbox.fMax.x, bbox.fMax.y)
	g:DrawLine(bbox.fMax.x, bbox.fMax.y, bbox.fMax.x, bbox.fMin.y)
	g:DrawLine(bbox.fMax.x, bbox.fMin.y, bbox.fMin.x, bbox.fMin.y)

	g:SetColor(col)
	g:SetPenWidth(2)
	local v = LM.Vector2:new_local()

	v:Set(bbox.fMin.x, bbox.fMin.y) g:FrameCirclePixelRadius(v, markerR)
	v:Set(bbox.fMin.x, bbox.fMax.y) g:FrameCirclePixelRadius(v, markerR)
	v:Set(bbox.fMax.x, bbox.fMax.y) g:FrameCirclePixelRadius(v, markerR)
	v:Set(bbox.fMax.x, bbox.fMin.y) g:FrameCirclePixelRadius(v, markerR)

	v:Set(bbox.fMin.x, (bbox.fMin.y + bbox.fMax.y) * 0.5) g:FrameCirclePixelRadius(v, markerR)
	v:Set(bbox.fMax.x, (bbox.fMin.y + bbox.fMax.y) * 0.5) g:FrameCirclePixelRadius(v, markerR)
	v:Set((bbox.fMin.x + bbox.fMax.x) * 0.5, bbox.fMin.y) g:FrameCirclePixelRadius(v, markerR)
	v:Set((bbox.fMin.x + bbox.fMax.x) * 0.5, bbox.fMax.y) g:FrameCirclePixelRadius(v, markerR)

	v:Set((bbox.fMin.x + bbox.fMax.x) * 0.5, (bbox.fMin.y + bbox.fMax.y) * 0.5) g:FrameCirclePixelRadius(v, markerR)

	g:SetSmoothing(false)
	g:SetPenWidth(1)

	g:Pop()
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_Crop.CHANGE = MOHO.MSG_BASE
LM_Crop.RESET = MOHO.MSG_BASE + 1
LM_Crop.CENTER = MOHO.MSG_BASE + 2

function LM_Crop:DoLayout(moho, layout)
	layout:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/Crop/ResetCrop=Reset Crop"), self.RESET))
	layout:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/Crop/CenterImage=Center Image"), self.CENTER))
end

function LM_Crop:HandleMessage(moho, view, msg)
	local newVal = LM.Vector3:new_local()

	if (msg == self.RESET) then
		local imageLayer = moho:LayerAsImage(moho.layer)
		if (imageLayer) then
			moho.document:PrepUndo(moho.layer)
			moho.document:SetDirty()
			imageLayer:ClearCroppingBounds()
		end
	elseif (msg == self.CENTER) then
		moho.document:PrepUndo(moho.layer)
		moho.document:SetDirty()
		moho.layer:AlignWithCamera(moho.frame, moho.document, true)
	end
end
