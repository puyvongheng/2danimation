-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_LegacyCurves"

-- **************************************************
-- General information about this script
-- **************************************************

LM_LegacyCurves = {}

LM_LegacyCurves.BASE_STR = 2480

function LM_LegacyCurves:Name()
	return "Legacy Curves"
end

function LM_LegacyCurves:Version()
	return "8.0"
end

function LM_LegacyCurves:Description()
	return MOHO.Localize("/Scripts/Menu/LegacyCurves/Description=Converts all vector layers in the document to modern or legacy curves.")
end

function LM_LegacyCurves:Creator()
	return "Lost Marble LLC"
end

function LM_LegacyCurves:UILabel()
	return(MOHO.Localize("/Scripts/Menu/LegacyCurves/ToggleLegacyCurves=Toggle Legacy Curves..."))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_LegacyCurves.modernCurves = true

-- **************************************************
-- Legacy Curves dialog
-- **************************************************

local LM_LegacyCurvesDialog = {}

function LM_LegacyCurvesDialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/LegacyCurves/Title=Legacy Curves"), LM_LegacyCurvesDialog)
	local l = d:GetLayout()

	d.moho = moho

	l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/LegacyCurves/ConvertAlVectorLayersTo=Convert all vector layers to:")), LM.GUI.ALIGN_LEFT)
	d.modernCurves = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/LegacyCurves/ModernCurves=Modern Curves"))
	l:AddChild(d.modernCurves, LM.GUI.ALIGN_LEFT)
	d.legacyCurves = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/LegacyCurves/LegacyCurves=Legacy Curves"))
	l:AddChild(d.legacyCurves, LM.GUI.ALIGN_LEFT)

	return d
end

function LM_LegacyCurvesDialog:UpdateWidgets()
	if (LM_LegacyCurves.modernCurves) then
		self.modernCurves:SetValue(true)
		self.legacyCurves:SetValue(false)
	else
		self.modernCurves:SetValue(false)
		self.legacyCurves:SetValue(true)
	end
end

function LM_LegacyCurvesDialog:OnOK()
	LM_LegacyCurves.modernCurves = self.modernCurves:Value()
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_LegacyCurves:IsEnabled(moho)
	return true
end

function LM_LegacyCurves:ConvertLayer(moho, layer)
	if (layer:LayerType() == MOHO.LT_VECTOR) then
		local vectorLayer = moho:LayerAsVector(layer)
			vectorLayer:Mesh():SetCurveInterpretation(MOHO.CURVE_INTERP_V7)
		if (self.modernCurves) then
		else
			vectorLayer:Mesh():SetCurveInterpretation(MOHO.CURVE_INTERP_LEGACY)
		end
	elseif layer:IsGroupType() then
		local groupLayer = moho:LayerAsGroup(layer)
		for i = 1, groupLayer:CountLayers() do
			local subLayer = groupLayer:Layer(i - 1)
			self:ConvertLayer(moho, subLayer)
		end
	end
end

function LM_LegacyCurves:Run(moho)
	local dlog = LM_LegacyCurvesDialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end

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
