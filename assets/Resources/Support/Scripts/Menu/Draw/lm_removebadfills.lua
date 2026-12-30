-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_RemoveBadFills"

-- **************************************************
-- General information about this script
-- **************************************************

LM_RemoveBadFills = {}

LM_RemoveBadFills.BASE_STR = 2480

function LM_RemoveBadFills:Name()
	return "RemoveBadFills"
end

function LM_RemoveBadFills:Version()
	return "9.2"
end

function LM_RemoveBadFills:Description()
	return MOHO.Localize("/Scripts/Menu/RemoveBadFills/Description=Removes bad fill shapes from the current vector layer.")
end

function LM_RemoveBadFills:Creator()
	return "Lost Marble LLC"
end

function LM_RemoveBadFills:UILabel()
	return(MOHO.Localize("/Scripts/Menu/RemoveBadFills/RemoveBadFills=Remove Bad Fills"))
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_RemoveBadFills:IsEnabled(moho)
	if (moho.layer:LayerType() ~= MOHO.LT_VECTOR) then
		return false
	end
	if (moho.layer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	local mesh = moho:Mesh()
	if (mesh == nil) then
		return false
	end
	if (mesh:CountShapes() < 1) then
		return false
	end
	return true
end

function LM_RemoveBadFills:Run(moho)
	local mesh = moho:Mesh()
	if (mesh == nil) then
		return
	end
	if (mesh:CountShapes() < 1) then
		return false
	end

	local vectorLayer = moho:LayerAsVector(moho.layer)
	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()

	for shapeID = mesh:CountShapes() - 1, 0, -1 do
		local shape = mesh:Shape(shapeID)
		if (shape.fHasFill) then
			if (not vectorLayer:IsShapeClosed(shape)) then
				if (shape.fHasOutline) then
					shape.fHasFill = false
					shape.fFillAllowed = false
				else
					mesh:DeleteShape(shapeID)
				end
			end
		end
	end
end
