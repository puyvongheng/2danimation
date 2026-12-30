-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_BindLayer"

-- **************************************************
-- General information about this script
-- **************************************************

LM_BindLayer = {}

LM_BindLayer.BASE_STR = 2045
LM_BindLayer.STR_LABEL = LM_BindLayer.BASE_STR
LM_BindLayer.STR_DESC = LM_BindLayer.BASE_STR + 1

function LM_BindLayer:Name()
	return "Bind Layer"
end

function LM_BindLayer:Version()
	return "6.0"
end

function LM_BindLayer:Description()
	return MOHO.Localize("/Scripts/Tool/BindLayer/Description=Bind this layer to a bone in its parent layer")
end

function LM_BindLayer:Creator()
	return "Lost Marble LLC"
end

function LM_BindLayer:UILabel()
	return(MOHO.Localize("/Scripts/Tool/BindLayer/BindLayer=Bind Layer"))
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_BindLayer:IsEnabled(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	local skel = moho:ParentSkeleton()
	if (skel == nil) then
		return false
	end
	return true
end

function LM_BindLayer:IsRelevant(moho)
	if (moho:DisableDrawingTools()) then
		return false
	end
	local skel = moho:ParentSkeleton()
	if (skel == nil) then
		return false
	end
	return true
end

function LM_BindLayer:OnMouseDown(moho, mouseEvent)
	moho.document:PrepMultiUndo(true)
	moho.document:SetDirty()
	self:OnBind(moho, mouseEvent)
end

function LM_BindLayer:OnMouseMoved(moho, mouseEvent)
	self:OnBind(moho, mouseEvent)
end

function LM_BindLayer:OnBind(moho, mouseEvent)
	local skel = moho:ParentSkeleton()
	if (skel == nil) then
		return
	end

	local id = -1
	id = mouseEvent.view:PickBone(mouseEvent.pt, mouseEvent.vec, moho.layer:ControllingBoneLayer(), true)

	for i = 0, skel:CountBones() - 1 do
		skel:Bone(i).fSelected = (i == id)
	end

	local selCount = moho.document:CountSelectedLayers()
	for i = 0, selCount - 1 do
		local layer = moho.document:GetSelectedLayer(i)
		local layerSkel = layer:ControllingSkeleton()
		if (layerSkel ~= nil and layerSkel:CountBones() > id) then
			layer:SetLayerParentBone(id)
		end
	end

	moho:UpdateBonePointSelection()
	mouseEvent.view:DrawMe()
	moho:UpdateSelectedChannels()
end
