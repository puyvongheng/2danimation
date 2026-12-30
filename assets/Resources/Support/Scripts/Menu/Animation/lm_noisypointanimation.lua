-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_NoisyPointAnimation"

-- **************************************************
-- General information about this script
-- **************************************************

LM_NoisyPointAnimation = {}

LM_NoisyPointAnimation.BASE_STR = 2480

function LM_NoisyPointAnimation:Name()
	return "NoisyPointAnimation"
end

function LM_NoisyPointAnimation:Version()
	return "13.5.2"
end

function LM_NoisyPointAnimation:Description()
	return MOHO.Localize("/Scripts/Menu/NoisyPointAnimation/Description=Sets selected points' animation to noisy interpolation.")
end

function LM_NoisyPointAnimation:Creator()
	return "Lost Marble LLC"
end

function LM_NoisyPointAnimation:UILabel()
	return(MOHO.Localize("/Scripts/Menu/NoisyPointAnimation/NoisyPointAnimation=Noisy Point Animation..."))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_NoisyPointAnimation.amplitude = 0.05
LM_NoisyPointAnimation.scale = 0.2
LM_NoisyPointAnimation.interval = 1

-- **************************************************
-- NoisyPointAnimation dialog
-- **************************************************

local LM_NoisyPointAnimationDialog = {}

function LM_NoisyPointAnimationDialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/NoisyPointAnimation/Title=Noisy Point Animation"), LM_NoisyPointAnimationDialog)
	local l = d:GetLayout()

	d.moho = moho

	l:PushH()
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/NoisyPointAnimation/Amplitude=Amplitude")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/NoisyPointAnimation/Scale=Scale")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/NoisyPointAnimation/Interval=Interval")), LM.GUI.ALIGN_LEFT)
		l:Pop()
		l:PushV()
			d.amplitude = LM.GUI.TextControl(0, "000000", 0, LM.GUI.FIELD_UFLOAT)
			l:AddChild(d.amplitude)
			d.scale = LM.GUI.TextControl(0, "000000", 0, LM.GUI.FIELD_UFLOAT)
			l:AddChild(d.scale)
			d.interval = LM.GUI.TextControl(0, "000000", 0, LM.GUI.FIELD_UINT)
			d.interval:SetUnits(LM.GUI.UNIT_FRAMES)
			l:AddChild(d.interval)
		l:Pop()
	l:Pop()

	return d
end

function LM_NoisyPointAnimationDialog:UpdateWidgets()
	self.amplitude:SetValue(LM_NoisyPointAnimation.amplitude)
	self.scale:SetValue(LM_NoisyPointAnimation.scale)
	self.interval:SetValue(LM_NoisyPointAnimation.interval)
end

function LM_NoisyPointAnimationDialog:OnValidate()
	local b = true
	if (not self:Validate(self.amplitude, 0.0001, 100)) then
		b = false
	end
	if (not self:Validate(self.scale, 0.0001, 30)) then
		b = false
	end
	if (not self:Validate(self.interval, 1, 60)) then
		b = false
	end
	return b
end

function LM_NoisyPointAnimationDialog:OnOK()
	LM_NoisyPointAnimation.amplitude = self.amplitude:FloatValue()
	LM_NoisyPointAnimation.scale = self.scale:FloatValue()
	LM_NoisyPointAnimation.interval = self.interval:Value()
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_NoisyPointAnimation:IsEnabled(moho)
	if (moho:CountSelectedPoints() > 0) then
		return true
	else
		return false
	end
end

function LM_NoisyPointAnimation:Run(moho)
	local mesh = moho:Mesh()
	if (mesh == nil) then
		return
	end

	local dlog = LM_NoisyPointAnimationDialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end

	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()

	local interp = MOHO.InterpSetting:new_local()

	for ptID = mesh:CountPoints() - 1, 0, -1 do
		local pt = mesh:Point(ptID)
		if (pt.fSelected) then
			for keyID = pt.fAnimPos:CountKeys() - 1, 0, -1 do
				pt.fAnimPos:GetKeyInterpByID(keyID, interp)
				interp.interpMode = MOHO.INTERP_NOISY
				interp.val1 = self.amplitude
				interp.val2 = 1.0 / self.scale
				interp.interval = self.interval
				pt.fAnimPos:SetKeyInterpByID(keyID, interp)
			end
		end
	end
end
