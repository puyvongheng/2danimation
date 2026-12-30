-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_RandomizeSwitchLayer"

-- **************************************************
-- General information about this script
-- **************************************************

LM_RandomizeSwitchLayer = {}

LM_RandomizeSwitchLayer.BASE_STR = 2480

function LM_RandomizeSwitchLayer:Name()
	return "RandomizeSwitchLayer"
end

function LM_RandomizeSwitchLayer:Version()
	return "13.5.2"
end

function LM_RandomizeSwitchLayer:Description()
	return MOHO.Localize("/Scripts/Menu/RandomizeSwitchLayer/Description=Animate switch layer by randomly switching through its sub-layers.")
end

function LM_RandomizeSwitchLayer:Creator()
	return "Lost Marble LLC"
end

function LM_RandomizeSwitchLayer:UILabel()
	return(MOHO.Localize("/Scripts/Menu/RandomizeSwitchLayer/RandomizeSwitchLayer=Randomize Switch Layer..."))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_RandomizeSwitchLayer.duration = 72
LM_RandomizeSwitchLayer.interval = 1

-- **************************************************
-- RandomizeSwitchLayer dialog
-- **************************************************

local LM_RandomizeSwitchLayerDialog = {}

function LM_RandomizeSwitchLayerDialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/RandomizeSwitchLayer/Title=Randomize Switch Layer"), LM_RandomizeSwitchLayerDialog)
	local l = d:GetLayout()

	d.moho = moho

	l:PushH()
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/RandomizeSwitchLayer/Duration=Duration")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/RandomizeSwitchLayer/Interval=Interval")), LM.GUI.ALIGN_LEFT)
		l:Pop()
		l:PushV()
			d.duration = LM.GUI.TextControl(0, "0000", 0, LM.GUI.FIELD_UINT)
			d.duration:SetUnits(LM.GUI.UNIT_FRAMES)
			l:AddChild(d.duration)
			d.interval = LM.GUI.TextControl(0, "0000", 0, LM.GUI.FIELD_UINT)
			d.interval:SetUnits(LM.GUI.UNIT_FRAMES)
			l:AddChild(d.interval)
		l:Pop()
	l:Pop()

	return d
end

function LM_RandomizeSwitchLayerDialog:UpdateWidgets()
	self.duration:SetValue(LM_RandomizeSwitchLayer.duration)
	self.interval:SetValue(LM_RandomizeSwitchLayer.interval)
end

function LM_RandomizeSwitchLayerDialog:OnValidate()
	local b = true
	if (not self:Validate(self.duration, 4, 1000000)) then
		b = false
	end
	if (not self:Validate(self.interval, 1, 60)) then
		b = false
	end
	return b
end

function LM_RandomizeSwitchLayerDialog:OnOK()
	LM_RandomizeSwitchLayer.duration = self.duration:IntValue()
	LM_RandomizeSwitchLayer.interval = self.interval:IntValue()
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_RandomizeSwitchLayer:IsEnabled(moho)
	if (moho.layer:LayerType() == MOHO.LT_SWITCH) then
		return true
	else
		return false
	end
end

function LM_RandomizeSwitchLayer:Run(moho)
	if (moho.layer:LayerType() == MOHO.LT_SWITCH) then
		local dlog = LM_RandomizeSwitchLayerDialog:new(moho)
		if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
			return
		end

		moho.document:PrepUndo(moho.layer)
		moho.document:SetDirty()

		local switchLayer = moho:LayerAsSwitch(moho.layer)
		local sw = switchLayer:SwitchValues()

		local layerN = switchLayer:CountLayers()
		if (layerN < 2) then
			return
		end
		local lastFrame = moho.frame
		for frame = moho.frame, moho.frame + self.duration, self.interval do
			lastFrame = frame
			local child = switchLayer:Layer(MOHO.RandomInt(0, layerN - 1))
			local retry = 0
			while child:Name() == sw:GetValue(frame) and retry < 100 do
				child = switchLayer:Layer(MOHO.RandomInt(0, layerN - 1))
				retry = retry + 1
			end
			sw:SetValue(frame, child:Name())
		end
		-- I used to cycle at the end, but instead the user can either set the duration they want, or add cycling on their own.
		-- sw:SetKeyInterp(lastFrame, MOHO.INTERP_CYCLE, lastFrame - moho.frame, -1)
	end
end
