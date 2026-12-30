-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_ImageMasking"

-- **************************************************
-- General information about this script
-- **************************************************

LM_ImageMasking = {}

function LM_ImageMasking:Name()
	return "Image Masking"
end

function LM_ImageMasking:Version()
	return "7.0"
end

function LM_ImageMasking:Description()
	return MOHO.Localize("/Scripts/Tool/ImageMasking/Description=Click and drag to mask out regions of an image layer (hold alt to re-expose hidden parts of the image)")
end

function LM_ImageMasking:Creator()
	return "Lost Marble LLC"
end

function LM_ImageMasking:UILabel()
	return(MOHO.Localize("/Scripts/Tool/ImageMasking/ImageMasking=Image Masking"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_ImageMasking.dragging = false
LM_ImageMasking.selPoint = nil
LM_ImageMasking.prevVec = nil
LM_ImageMasking.movedPt = false
LM_ImageMasking.limitMsg = false

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_ImageMasking:IsEnabled(moho)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer) then
		if ((imageLayer:IsMovieLayer()) or (imageLayer:IsImageSequenceLayer())) then
			return false
		else
			return true
		end
	end
	return false
end

function LM_ImageMasking:IsRelevant(moho)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer) then
		if ((imageLayer:IsMovieLayer()) or (imageLayer:IsImageSequenceLayer())) then
			return false
		else
			return true
		end
	end
	return false
end

function LM_ImageMasking:OnMouseDown(moho, mouseEvent)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer == nil) then
		return
	end

	self.limitMsg = false
	self.selPoint = nil
	self.movedPt = false

	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()

	imageLayer:AddMaskingPoint(mouseEvent.vec, 16, mouseEvent.altKey)

	mouseEvent.view:DrawMe()
end

function LM_ImageMasking:OnMouseMoved(moho, mouseEvent)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer == nil) then
		return
	end

	local tolerance = 16 + (mouseEvent.pt.x - mouseEvent.startPt.x) / 5
	tolerance = LM.Clamp(tolerance, 0, 255)
	imageLayer:AdjustMaskingPointTolerance(tolerance)

	mouseEvent.view:DrawMe()
end

function LM_ImageMasking:OnMouseUp(moho, mouseEvent)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer == nil) then
		return
	end

	imageLayer:FinalizeMaskingPoint()
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_ImageMasking.CLEAR = MOHO.MSG_BASE

function LM_ImageMasking:DoLayout(moho, layout)
	self.clearButton = LM.GUI.Button(MOHO.Localize("/Scripts/Tool/ImageMasking/ClearMask=Clear Mask"), self.CLEAR)
	layout:AddChild(self.clearButton)
end

function LM_ImageMasking:UpdateWidgets(moho)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer == nil) then
		return
	end
end

function LM_ImageMasking:HandleMessage(moho, view, msg)
	local imageLayer = moho:LayerAsImage(moho.layer)
	if (imageLayer == nil) then
		return
	end

	if (msg == self.CLEAR) then
		moho.document:PrepUndo(moho.layer)
		moho.document:SetDirty()
		imageLayer:ClearMaskingPoints()
	end
end
