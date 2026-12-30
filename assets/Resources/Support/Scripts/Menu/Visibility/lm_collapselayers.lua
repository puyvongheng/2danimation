-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_CollapseLayers"

-- **************************************************
-- General information about this script
-- **************************************************

LM_CollapseLayers = {}

LM_CollapseLayers.BASE_STR = 2550

function LM_CollapseLayers:Name()
	return "Collapse Layers"
end

function LM_CollapseLayers:Version()
	return "10.0"
end

function LM_CollapseLayers:Description()
	return MOHO.Localize("/Scripts/Menu/CollapseLayers/Description=Expand or collapse the layers in a group.")
end

function LM_CollapseLayers:Creator()
	return "Lost Marble LLC"
end

function LM_CollapseLayers:UILabel()
	return(MOHO.Localize("/Scripts/Menu/CollapseLayers/CollapseLayers=Collapse Layers..."))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_CollapseLayers.duration = 24
LM_CollapseLayers.reverse = false

-- **************************************************
-- Collapse Layers dialog
-- **************************************************

local LM_CollapseLayersDialog = {}

function LM_CollapseLayersDialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/CollapseLayers/Title=Collapse Layers"), LM_CollapseLayersDialog)
	local l = d:GetLayout()

	d.moho = moho

	l:PushH()
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/CollapseLayers/LayerTransition=Layer transition")), LM.GUI.ALIGN_LEFT)
		l:Pop()
		l:PushV()
			d.duration = LM.GUI.TextControl(0, "00.0000", 0, LM.GUI.FIELD_UINT)
			d.duration:SetUnits(LM.GUI.UNIT_FRAMES)
			l:AddChild(d.duration)
		l:Pop()
	l:Pop()

	l:PushV()
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/CollapseLayers/ShowHide=Show / Hide")), LM.GUI.ALIGN_LEFT)
		l:Indent()
		d.showShapes = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/CollapseLayers/ShowLayers=Show layers"))
		l:AddChild(d.showShapes, LM.GUI.ALIGN_LEFT)
		d.hideShapes = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/CollapseLayers/HideLayers=Hide layers"))
		l:AddChild(d.hideShapes, LM.GUI.ALIGN_LEFT)
		l:Unindent()
	l:Pop()

	return d
end

function LM_CollapseLayersDialog:UpdateWidgets()
	self.duration:SetValue(LM_CollapseLayers.duration)
	self.showShapes:SetValue(not LM_CollapseLayers.reverse)
	self.hideShapes:SetValue(LM_CollapseLayers.reverse)
end

function LM_CollapseLayersDialog:OnValidate()
	local b = true
	if (not self:Validate(self.duration, 1, 1000000)) then
		b = false
	end
	return b
end

function LM_CollapseLayersDialog:OnOK()
	LM_CollapseLayers.duration = self.duration:IntValue()
	LM_CollapseLayers.reverse = self.hideShapes:Value()
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_CollapseLayers:IsEnabled(moho)
	if (moho.layer:LayerType() == MOHO.LT_GROUP or moho.layer:LayerType() == MOHO.LT_BONE) then
		return true
	end
	return false
end

function LM_CollapseLayers:Run(moho)
	local group = moho:LayerAsGroup(moho.layer)
	if (group == nil) then
		return
	end
	if (group:CountLayers() < 1) then
		return
	end

	local dlog = LM_CollapseLayersDialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end

	moho.document:SetDirty()
	moho.document:PrepUndo(group)

	local bounds = group:Bounds(moho.frame)
	local groupArea = (bounds.fMax.x - bounds.fMin.x) * (bounds.fMax.y - bounds.fMin.y) / 4
	local groupOrigin = group:Origin()
	local groupOriginGlobal = LM.Vector2:new_local()
	local matrix = LM.Matrix:new_local()
	local zeroScale = LM.Vector3:new_local()
	local startFrame = moho.layerFrame
	local transitionDuration = self.duration
	local frameInc = LM.Round(transitionDuration / 4)
	if (frameInc < 1) then
		frameInc = 1
	end

	group:GetFullTransform(moho.frame, matrix, moho.document)
	groupOriginGlobal:Set(groupOrigin)
	matrix:Transform(groupOriginGlobal)

	local startID = 0
	local endID = group:CountLayers() - 1
	local incID = 1
	if (self.reverse) then
		startID = group:CountLayers() - 1
		endID = 0
		incID = -1
	end

	for layerID = startID, endID, incID do
		local layer = group:Layer(layerID)

		bounds = layer:Bounds(moho.frame)
		local layerArea = (bounds.fMax.x - bounds.fMin.x) * (bounds.fMax.y - bounds.fMin.y)
		transitionDuration = self.duration * layerArea / groupArea
		transitionDuration = LM.Clamp(transitionDuration, self.duration / 4, self.duration * 1.5)
		transitionDuration = LM.Round(transitionDuration)
		if (transitionDuration < 1) then
			transitionDuration = 1
		end
		local frameInc = LM.Round(transitionDuration / 4)
		if (frameInc < 1) then
			frameInc = 1
		end

		local layerOrigin = layer:Origin()
		layer:GetFullTransform(moho.frame, matrix, moho.document)
		matrix:Transform(layerOrigin)
		local angleOffset = math.pi / 2
		if (layerOrigin.x < groupOriginGlobal.x) then
			angleOffset = -angleOffset
		end

		if (self.reverse) then
			layer.fScale:SetValue(moho.layerFrame, layer.fScale.value)
			layer.fScale:SetValue(startFrame, layer.fScale.value)
			layer.fScale:SetValue(startFrame + transitionDuration, zeroScale)
			layer.fScale:SetKeyInterp(startFrame, MOHO.INTERP_ELASTIC, 10001, 2)

			local angle = layer.fRotationZ.value
			layer.fRotationZ:SetValue(moho.layerFrame, angle)
			layer.fRotationZ:SetValue(startFrame, angle)
			layer.fRotationZ:SetValue(startFrame + transitionDuration, angle + angleOffset)
			layer.fRotationZ:SetKeyInterp(startFrame, MOHO.INTERP_ELASTIC, 10001, 2)
		else
			layer.fScale:SetValue(startFrame + transitionDuration, layer.fScale.value)
			layer.fScale:SetValue(moho.layerFrame, zeroScale)
			layer.fScale:SetValue(startFrame, zeroScale)
			layer.fScale:SetKeyInterp(startFrame, MOHO.INTERP_ELASTIC, 4, 0.5)

			local angle = layer.fRotationZ.value
			layer.fRotationZ:SetValue(startFrame + transitionDuration, angle)
			layer.fRotationZ:SetValue(moho.layerFrame, angle + angleOffset)
			layer.fRotationZ:SetValue(startFrame, angle + angleOffset)
			layer.fRotationZ:SetKeyInterp(startFrame, MOHO.INTERP_ELASTIC, 4, 0.5)
		end

		startFrame = startFrame + frameInc
	end
end
