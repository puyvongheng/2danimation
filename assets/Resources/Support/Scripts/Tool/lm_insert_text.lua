-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_InsertText"

-- **************************************************
-- General information about this script
-- **************************************************

LM_InsertText = {}

function LM_InsertText:Name()
	return "Insert Text"
end

function LM_InsertText:Version()
	return "6.0"
end

function LM_InsertText:Description()
	return MOHO.Localize("/Scripts/Tool/InsertText/Description=Insert text into a vector layer or create a text layer")
end

function LM_InsertText:Creator()
	return "Lost Marble LLC"
end

function LM_InsertText:UILabel()
	return(MOHO.Localize("/Scripts/Tool/InsertText/InsertText=Insert Text"))
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_InsertText:IsEnabled(moho)
	--if (moho:DisableDrawingTools()) then
	--	return false
	--end
	if (moho.layer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	return true
end

function LM_InsertText:IsRelevant(moho)
	--if (moho:DisableDrawingTools()) then
	--	return false
	--end
	--local mesh = moho:Mesh()
	--if (mesh == nil) then
	--	return false
	--end
	return true
end

function LM_InsertText:Run(moho)
	--local mesh = moho:Mesh()
	--if (mesh == nil) then
	--	return
	--end

	moho:CreateTextObject()
end
