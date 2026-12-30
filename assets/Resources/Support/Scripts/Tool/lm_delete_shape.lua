-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_DeleteShape"

-- **************************************************
-- General information about this script
-- **************************************************

LM_DeleteShape = {}

LM_DeleteShape.BASE_STR = 2080

function LM_DeleteShape:Name()
	return "Delete Shape"
end

function LM_DeleteShape:Version()
	return "6.0"
end

function LM_DeleteShape:Description()
	return MOHO.Localize("/Scripts/Tool/DeleteShape/Description=Click on a shape to delete it")
end

function LM_DeleteShape:Creator()
	return "Lost Marble LLC"
end

function LM_DeleteShape:UILabel()
	return(MOHO.Localize("/Scripts/Tool/DeleteShape/DeleteShape=Delete Shape"))
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_DeleteShape:IsEnabled(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	if (moho:CountShapes() > 0) then
		return true
	end
	return false
end

function LM_DeleteShape:IsRelevant(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return false
	end
	return true
end

function LM_DeleteShape:HideConstructionCurves(moho)
	return true
end

function LM_DeleteShape:OnMouseDown(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	moho.document:PrepUndo(moho.drawingLayer)
	moho.document:SetDirty()

	local id = mouseEvent.view:PickShape(mouseEvent.pt)
	if (id >= 0) then
		mesh:DeleteShape(id)
	end
	mouseEvent.view:DrawMe()
	moho:UpdateUI()
end

function LM_DeleteShape:OnMouseMoved(moho, mouseEvent)
	local mesh = moho:DrawingMesh()
	if (mesh == nil) then
		return
	end

	local id = mouseEvent.view:PickShape(mouseEvent.pt)
	if (id >= 0) then
		mesh:DeleteShape(id)
	end
	mouseEvent.view:DrawMe()
	moho:UpdateUI()
end
