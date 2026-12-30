-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_RemoveSketchy"

-- **************************************************
-- General information about this script
-- **************************************************

LM_RemoveSketchy = {}

LM_RemoveSketchy.BASE_STR = 2480

function LM_RemoveSketchy:Name()
	return "RemoveSketchy"
end

function LM_RemoveSketchy:Version()
	return "6.0"
end

function LM_RemoveSketchy:Description()
	return MOHO.Localize("/Scripts/Menu/RemoveSketchy/Description=Remove the sketchy line style from all vector layers in the document.")
end

function LM_RemoveSketchy:Creator()
	return "Lost Marble LLC"
end

function LM_RemoveSketchy:UILabel()
	return(MOHO.Localize("/Scripts/Menu/RemoveSketchy/ApplySketchyEffect=Remove Sketchy Effect"))
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_RemoveSketchy:IsEnabled(moho)
	return true
end

function LM_RemoveSketchy:ConvertLayer(moho, layer)
	if (layer:LayerType() == MOHO.LT_VECTOR) then
		local vectorLayer = moho:LayerAsVector(layer)
		vectorLayer.fNoisyLines = false
		vectorLayer.fAnimatedNoise = false;
		vectorLayer.fExtraSketchy = false;
		vectorLayer.fExtraLines = 0;
		vectorLayer.fNoiseAmp = 6.0 / moho.document:Height();
		vectorLayer.fNoiseScale = 48.0 / moho.document:Height();
	elseif layer:IsGroupType() then
		local groupLayer = moho:LayerAsGroup(layer)
		for i = 1, groupLayer:CountLayers() do
			local subLayer = groupLayer:Layer(i - 1)
			self:ConvertLayer(moho, subLayer)
		end
	end
end

function LM_RemoveSketchy:Run(moho)
	for i = 1, moho.document:CountLayers() do
		moho.document:Layer(i - 1):SetSecondarySelection(true)
	end

	moho.document:PrepMultiUndo()
	moho.document:SetDirty()

	for i = 1, moho.document:CountLayers() do
		moho.document:Layer(i - 1):SetSecondarySelection(false)
	end

	for i = 1, moho.document:CountLayers() do
		local layer = moho.document:Layer(i - 1)
		self:ConvertLayer(moho, layer)
	end
end
