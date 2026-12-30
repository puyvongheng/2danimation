-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_ShapePicker"

-- **************************************************
-- General information about this script
-- **************************************************

LM_ShapePicker = {}

function LM_ShapePicker:Name()
	return "Layer Selector"
end

function LM_ShapePicker:Version()
	return "8.0"
end

function LM_ShapePicker:Description()
	return MOHO.Localize("/Scripts/Tool/ShapePicker/Description=Click on a shape in a layer to select that layer")
end

function LM_ShapePicker:Creator()
	return "Lost Marble LLC"
end

function LM_ShapePicker:UILabel()
	return(MOHO.Localize("/Scripts/Tool/ShapePicker/LayerSelector=Layer Selector"))
end

LM_ShapePicker.DRAG_MOUSE_THRESHOLD = 10

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_ShapePicker:OnInputDeviceEvent(moho, deviceEvent)
	return LM_TransformLayer:OnInputDeviceEvent(moho, deviceEvent)
end

function LM_ShapePicker:OnMouseDown(moho, mouseEvent)
	self.ignoreSelectedLayer = true
	self.brokeHysteresis = true
	self:OnMouseMoved(moho, mouseEvent)
	self.ignoreSelectedLayer = false
	self.brokeHysteresis = false
end

function LM_ShapePicker:OnMouseMoved(moho, mouseEvent)
	if (not self.brokeHysteresis) then
		local dPt = mouseEvent.startPt - mouseEvent.pt
		if (math.abs(dPt.x) >= self.DRAG_MOUSE_THRESHOLD or math.abs(dPt.y) >= self.DRAG_MOUSE_THRESHOLD) then
			self.brokeHysteresis = true
		end
		if (not self.brokeHysteresis) then
			return
		end
	end

	local ignoreLayer = nil
	if (self.ignoreSelectedLayer) then
		ignoreLayer = moho.layer
	end
	local layer = mouseEvent.view:PickGlobalLayer(mouseEvent.pt, 3, ignoreLayer)
	if (layer == nil or layer == moho.layer) then
		return
	end
	
	moho.document:ClearSecondarySelection()
	moho:SetSelLayer(layer)
	moho:ShowLayerInLayersPalette(layer)
	mouseEvent.view:DrawMe()
	moho:UpdateUI()
end
