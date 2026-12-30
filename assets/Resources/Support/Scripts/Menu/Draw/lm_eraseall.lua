-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_EraseAll"

-- **************************************************
-- General information about this script
-- **************************************************

LM_EraseAll = {}

LM_EraseAll.BASE_STR = 2460

function LM_EraseAll:Name()
	return "Erase All Vectors"
end

function LM_EraseAll:Version()
	return "11.2"
end

function LM_EraseAll:Description()
	return MOHO.Localize("/Scripts/Menu/EraseAll/Description=Deletes all vectors in the selected layer or group.")
end

function LM_EraseAll:Creator()
	return "Lost Marble LLC"
end

function LM_EraseAll:UILabel()
	return(MOHO.Localize("/Scripts/Menu/EraseAll/EraseAllVectorsInGroup=Erase All Vectors In Group"))
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_EraseAll:IsEnabled(moho)
	if (moho.layer:LayerType() ~= MOHO.LT_VECTOR and not moho.layer:IsGroupType()) then
		return false
	end
	if (moho.layer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	return true
end

function LM_EraseAll:EraseVectors(moho, vectorLayer)
	vectorLayer:Mesh():Clear()
	vectorLayer:FreeCachedImage()
end

function LM_EraseAll:Run(moho)
	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()

	if (moho.layer:LayerType() == MOHO.LT_VECTOR) then
		self:EraseVectors(moho, moho:LayerAsVector(moho.layer))
	elseif (moho.layer:IsGroupType()) then
		local groupLayer = moho:LayerAsGroup(moho.layer)
		for i = 0, groupLayer:CountLayers() - 1 do
			local childLayer = groupLayer:Layer(i)
			if (childLayer:LayerType() == MOHO.LT_VECTOR) then
				self:EraseVectors(moho, moho:LayerAsVector(childLayer))
			end
		end
	end
end
