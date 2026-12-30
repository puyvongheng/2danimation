-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_LiquidShapeCorrection"

-- **************************************************
-- General information about this script
-- **************************************************

LM_LiquidShapeCorrection = {}

function LM_LiquidShapeCorrection:Name()
	return "Liquid Shape Correction"
end

function LM_LiquidShapeCorrection:Version()
	return "14.4"
end

function LM_LiquidShapeCorrection:Description()
	return MOHO.Localize("/Scripts/Menu/LiquidShapeCorrection/Description=Adjusts the scaling factor for liquid shapes.")
end

function LM_LiquidShapeCorrection:Creator()
	return "Lost Marble LLC"
end

function LM_LiquidShapeCorrection:UILabel()
	return(MOHO.Localize("/Scripts/Menu/LiquidShapeCorrection/LiquidShapeCorrection=Liquid Shape Correction..."))
end

-- **************************************************
-- Liquid Shape Correction dialog
-- **************************************************

local LM_LiquidShapeCorrectionDialog = {}

LM_LiquidShapeCorrectionDialog.USE_DEFAULT = MOHO.MSG_BASE
LM_LiquidShapeCorrectionDialog.USE_OVERRIDE = MOHO.MSG_BASE + 1

function LM_LiquidShapeCorrectionDialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/LiquidShapeCorrection/Title=Liquid Shape Correction"), LM_LiquidShapeCorrectionDialog)
	local l = d:GetLayout()

	d.moho = moho

	l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/LiquidShapeCorrection/Note1=If liquid shapes are appearing incorrectly,")), LM.GUI.ALIGN_LEFT)
	l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/LiquidShapeCorrection/Note2=try adjusting this scaling factor.")), LM.GUI.ALIGN_LEFT)
	l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/LiquidShapeCorrection/Note3=A value of 10 or 100 is a good starting value.")), LM.GUI.ALIGN_LEFT)
	l:PushV(LM.GUI.ALIGN_CENTER)
		d.useDefaultScaling = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/LiquidShapeCorrection/UseDefault=Use default"), LM_LiquidShapeCorrectionDialog.USE_DEFAULT)
		l:AddChild(d.useDefaultScaling, LM.GUI.ALIGN_LEFT)
		l:PushH(LM.GUI.ALIGN_LEFT)
			d.override = LM.GUI.RadioButton(MOHO.Localize("/Scripts/Menu/LiquidShapeCorrection/Override=Override"), LM_LiquidShapeCorrectionDialog.USE_OVERRIDE)
			l:AddChild(d.override)
			d.scalingFactor = LM.GUI.TextControl(0, "0000.0000", 0, LM.GUI.FIELD_UFLOAT)
			l:AddChild(d.scalingFactor)
		l:Pop()
	l:Pop()

	return d
end

function LM_LiquidShapeCorrectionDialog:UpdateWidgets()
	if (LM_LiquidShapeCorrection.scalingFactor > 0.001) then
		self.useDefaultScaling:SetValue(false)
		self.override:SetValue(true)
		self.scalingFactor:SetValue(LM_LiquidShapeCorrection.scalingFactor)
		self.scalingFactor:Enable(true)
	else
		self.useDefaultScaling:SetValue(true)
		self.override:SetValue(false)
		self.scalingFactor:SetValue("")
		self.scalingFactor:Enable(false)
	end
end

function LM_LiquidShapeCorrectionDialog:HandleMessage(what)
	if (what == self.USE_DEFAULT) then
		self.useDefaultScaling:SetValue(true)
		self.override:SetValue(false)
		self.scalingFactor:SetValue("")
		self.scalingFactor:Enable(false)
	elseif (what == self.USE_OVERRIDE) then
		self.useDefaultScaling:SetValue(false)
		self.override:SetValue(true)
		self.scalingFactor:SetValue(100)
		self.scalingFactor:Enable(true)
	end
end

function LM_LiquidShapeCorrectionDialog:OnOK()
	LM_LiquidShapeCorrection.scalingFactor = self.scalingFactor:FloatValue()
	if (LM_LiquidShapeCorrection.scalingFactor > 1000000) then
		LM_LiquidShapeCorrection.scalingFactor = 1000000
	end
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_LiquidShapeCorrection:IsEnabled(moho)
	if (moho.layer:LayerType() ~= MOHO.LT_VECTOR) then
		return false
	end
	return true
end

function LM_LiquidShapeCorrection:Run(moho)
	local mesh = moho:Mesh()
	if (mesh == nil) then
		return
	end

	self.scalingFactor = -1.0
	if (mesh:IsSkiaScaleFactorSet()) then
		self.scalingFactor = mesh:SkiaScaleFactor()
	end

	local dlog = LM_LiquidShapeCorrectionDialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end

	if (self.scalingFactor < 0.001) then
		self.scalingFactor = -1
	end

	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()

	mesh:SetSkiaScaleFactor(self.scalingFactor)
end
