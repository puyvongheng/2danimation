-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_RenderLayerImage"

-- **************************************************
-- General information about this script
-- **************************************************

LM_RenderLayerImage = {}

function LM_RenderLayerImage:Name()
	return "Print Test"
end

function LM_RenderLayerImage:Version()
	return "14.0"
end

function LM_RenderLayerImage:Description()
	return MOHO.Localize("/Scripts/Menu/RenderLayer/Description=Render layer test script")
end

function LM_RenderLayerImage:Creator()
	return "Lost Marble LLC"
end

function LM_RenderLayerImage:UILabel()
	return(MOHO.Localize("/Scripts/Menu/RenderLayer/RenderLayer=Render Layer"))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_RenderLayerImage.runCount = 0

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_RenderLayerImage:Run(moho)
	LM.GUI.Alert(LM.GUI.ALERT_INFO,
		MOHO.Localize("/Scripts/Menu/LM_RenderLayerImage/Alert1=This script shows how to render a single layer to an image file."),
		MOHO.Localize("/Scripts/Menu/LM_RenderLayerImage/Alert2=This can be very useful when exporting Moho content to another format."),
		nil,
		MOHO.Localize("/Scripts/OK=OK"),
		nil,
		nil)

	local options = MOHO.MohoLayerRenderOptions:new_local()
	options.frame = moho.frame
	options.minDimension = 512
	options.maxDimension = 512
	options.polyCountX = 512
	options.polyCountY = 512
	options.imageExtension:Set("png")
	options.embedColorProfile = false
	options.debugResult = true

	if (moho.layer:RenderLayerImage(options)) then
		print("File saved to: " .. options.imagePath)
		print("Layer bounds: " .. options.layerBounds.fMin.x .. ' ' .. options.layerBounds.fMax.x .. ' ' .. options.layerBounds.fMin.y .. ' ' .. options.layerBounds.fMax.y)
	else
		print("RenderLayerImage Failed!!!")
	end
end
