-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_Eyedropper"

-- **************************************************
-- General information about this script
-- **************************************************

LM_Eyedropper = {}

function LM_Eyedropper:Name()
	return "Eyedropper"
end

function LM_Eyedropper:Version()
	return "6.0"
end

function LM_Eyedropper:Description()
	return MOHO.Localize("/Scripts/Tool/Eyedropper/Description=Click on a shape to copy its properties (hold <alt> to push current style, <shift> to pick fill color, <shift> + <alt> to pick stroke color, <cmd/ctrl> to copy a color to the clipboard)")
end

function LM_Eyedropper:Creator()
	return "Lost Marble LLC"
end

function LM_Eyedropper:UILabel()
	return(MOHO.Localize("/Scripts/Tool/Eyedropper/Eyedropper=Eyedropper"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_Eyedropper.dragMode = -1 -- 1:style picker, 2:style pusher, 3:color sampler (clipboard), 4:fill color picker, 5:stroke color picker
LM_Eyedropper.lastMousePt = LM.Point:new_local()
LM_Eyedropper.sampledColor = MOHO.MohoGlobals.FillCol

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_Eyedropper:IsEnabled(moho)
	return true
end

function LM_Eyedropper:IsRelevant(moho)
	return true
end

function LM_Eyedropper:HideConstructionCurves(moho)
	return true
end

function LM_Eyedropper:SupportsGPUMode(moho)
	return false
end

function LM_Eyedropper:OnMouseDown(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	self.dragMode = 1 -- style picker (default)
	if (mouseEvent.ctrlKey) then
		self.dragMode = 3 -- color picker (clipboard)
	elseif (mouseEvent.shiftKey) then
		if (mouseEvent.altKey) then
			self.dragMode = 5 -- stroke color picker
		else
			self.dragMode = 4 -- fill color picker
		end
	elseif (mouseEvent.altKey) then
		self.dragMode = 2 -- style pusher
	elseif (mesh == nil) then
		self.dragMode = 4 -- color picker
	end

	if (self.dragMode ~= 3) then
		moho.document:PrepUndo(moho.layer, true)
	end
	moho.document:SetDirty()

	self:OnMouseMoved(moho, mouseEvent)
end

function LM_Eyedropper:OnMouseMoved(moho, mouseEvent)
	self.lastMousePt:Set(mouseEvent.pt.x, mouseEvent.pt.y)
	if (self.dragMode == 1 or self.dragMode == 2) then
		local shape = mouseEvent.view:PickGlobalShape(mouseEvent.pt)
		if (self.dragMode == 2) then
			shape = nil
			local mesh = moho:DrawingMesh()
			if (mesh == nil) then
				return
			end
			local shapeID = mouseEvent.view:PickShape(mouseEvent.pt)
			if (shapeID >= 0) then
				shape = mesh:Shape(shapeID)
			end
		end

		if (shape ~= nil) then
			local skipFill = false
			local skipLine = false
			if (not shape.fHasFill) then
				skipFill = true
			end
			if (not shape.fHasOutline) then
				skipLine = true
			end
			if (self.dragMode == 1) then -- pick
				moho:PickStyleProperties(shape, skipFill, skipLine)
			elseif (self.dragMode == 2) then -- push
				moho:PushStyleProperties(shape, skipFill, skipLine)
			end
			mouseEvent.view:DrawMe()
			moho:UpdateUI()
		end
	elseif (self.dragMode == 3 or self.dragMode == 4 or self.dragMode == 5) then
		self.sampledColor = mouseEvent.view:SampleColor(mouseEvent.pt)
		if (self.dragMode == 3) then
			moho:CopyColor(self.sampledColor)
		elseif (self.dragMode == 4) then
			local style = moho:CurrentEditStyle()
			if (style ~= nil) then
				style.fFillCol:SetValue(moho.layerFrame, self.sampledColor)
			else
				MOHO.MohoGlobals.FillCol = self.sampledColor
			end
			local mesh = moho:DrawingMesh()
			if (mesh ~= nil) then
				for i = 0, mesh:CountShapes() - 1 do
					local shape = mesh:Shape(i)
					if (shape.fSelected) then
						shape.fMyStyle.fFillCol:SetValue(moho.layerFrame, self.sampledColor)
					end
				end
			end
		elseif (self.dragMode == 5) then
			local style = moho:CurrentEditStyle()
			if (style ~= nil) then
				style.fLineCol:SetValue(moho.layerFrame, self.sampledColor)
			else
				MOHO.MohoGlobals.LineCol = self.sampledColor
			end
			local mesh = moho:DrawingMesh()
			if (mesh ~= nil) then
				for i = 0, mesh:CountShapes() - 1 do
					local shape = mesh:Shape(i)
					if (shape.fSelected) then
						shape.fMyStyle.fLineCol:SetValue(moho.layerFrame, self.sampledColor)
					end
				end
			end
		end
	end

	mouseEvent.view:DrawMe()
end

function LM_Eyedropper:OnMouseUp(moho, mouseEvent)
	self.dragMode = 1
	mouseEvent.view:DrawMe()
end

function LM_Eyedropper:DrawMe(moho, view)
	if (self.dragMode == 3 or self.dragMode == 4 or self.dragMode == 5) then
		local g = view:Graphics()
		local vec = LM.Vector2:new_local()
		g:ScreenToWorld(self.lastMousePt, vec)
		g:SetSmoothing(true)
		g:SetColor(128, 128, 128)
		g:SetPenWidth(10)
		g:FrameCirclePixelRadius(vec, 74)
		g:SetColor(self.sampledColor)
		g:SetPenWidth(20)
		g:FrameCirclePixelRadius(vec, 64)
		g:SetSmoothing(false)
	end
end
