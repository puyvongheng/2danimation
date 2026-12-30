-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_AnimatedStrokes"

-- **************************************************
-- General information about this script
-- **************************************************

LM_AnimatedStrokes = {}

LM_AnimatedStrokes.BASE_STR = 2460

function LM_AnimatedStrokes:Name()
	return "Animated Strokes"
end

function LM_AnimatedStrokes:Version()
	return "11.2"
end

function LM_AnimatedStrokes:Description()
	return MOHO.Localize("/Scripts/Menu/AnimatedStrokes/Description=Animates the stroke exposure of selected curves.")
end

function LM_AnimatedStrokes:Creator()
	return "Lost Marble LLC"
end

function LM_AnimatedStrokes:UILabel()
	return(MOHO.Localize("/Scripts/Menu/AnimatedStrokes/AnimatedStrokes=Animated Strokes..."))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_AnimatedStrokes.duration = 96
LM_AnimatedStrokes.layerDelay = 0

-- **************************************************
-- Animated Strokes dialog
-- **************************************************

local LM_AnimatedStrokesDialog = {}

function LM_AnimatedStrokesDialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/AnimatedStrokes/Title=Animated Strokes"), LM_AnimatedStrokesDialog)
	local l = d:GetLayout()

	d.moho = moho

	l:PushH(LM.GUI.ALIGN_RIGHT)
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/AnimatedStrokes/Duration=Duration")))
		d.duration = LM.GUI.TextControl(0, "0000", 0, LM.GUI.FIELD_UINT)
		d.duration:SetUnits(LM.GUI.UNIT_FRAMES)
		l:AddChild(d.duration)
	l:Pop()

	if (moho.layer:LayerType() == MOHO.LT_SWITCH) then
		l:PushH(LM.GUI.ALIGN_RIGHT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/AnimatedStrokes/Delay=Delay")))
			d.layerDelay = LM.GUI.TextControl(0, "0000", 0, LM.GUI.FIELD_UINT)
			d.layerDelay:SetUnits(LM.GUI.UNIT_FRAMES)
			l:AddChild(d.layerDelay)
		l:Pop()
	else
		d.layerDelay = nil
	end

	return d
end

function LM_AnimatedStrokesDialog:UpdateWidgets()
	self.duration:SetValue(LM_AnimatedStrokes.duration)
	if (self.layerDelay) then
		self.layerDelay:SetValue(LM_AnimatedStrokes.layerDelay)
	end
end

function LM_AnimatedStrokesDialog:OnValidate()
	local b = true
	if (not self:Validate(self.duration, 1, 100000)) then
		b = false
	end
	if (self.layerDelay) then
		if (not self:Validate(self.layerDelay, 0, 100000)) then
			b = false
		end
	end
	return b
end

function LM_AnimatedStrokesDialog:OnOK()
	LM_AnimatedStrokes.duration = self.duration:IntValue()
	if (self.layerDelay) then
		LM_AnimatedStrokes.layerDelay = self.layerDelay:IntValue()
	end
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_AnimatedStrokes:IsEnabled(moho)
	if (moho.layer:LayerType() == MOHO.LT_SWITCH) then
		local switchLayer = moho:LayerAsSwitch(moho.layer)
		if (not switchLayer:IsFBFLayer()) then
			return false
		end
	elseif (moho.layer:LayerType() ~= MOHO.LT_VECTOR) then
		return false
	end
	return true
end

function LM_AnimatedStrokes:Run(moho)
	local dlog = LM_AnimatedStrokesDialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end

	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()

	self.totalCurveLength = 0
	self.curveList = {}
	self.switchLayer = nil
	self.childLayerList = {}

	if (moho.layer:LayerType() == MOHO.LT_SWITCH) then
		local switchLayer = moho:LayerAsSwitch(moho.layer)
		if (switchLayer:IsFBFLayer()) then
			self.switchLayer = switchLayer
			switchLayer:SwitchValues():Clear(0)
			for i = 0, switchLayer:CountLayers() - 1 do
				local childLayer = switchLayer:Layer(i)
				if (childLayer:LayerType() == MOHO.LT_VECTOR) then
					self:AddVectorLayerCurves(moho:LayerAsVector(childLayer), false)
				end
			end
		end
	elseif (moho.layer:LayerType() == MOHO.LT_VECTOR) then
		self:AddVectorLayerCurves(moho:LayerAsVector(moho.layer), true)
	end

	local startFrame = moho.layerFrame
	if (startFrame == 0) then
		startFrame = 1
	end
	local prevChildLayer = nil
	for i, curve in ipairs(self.curveList) do
		if (self.switchLayer) then
			if (self.childLayerList[i] ~= prevChildLayer) then
				if (i > 1) then
					startFrame = startFrame + self.layerDelay
				end
				self.switchLayer:SwitchValues():SetValue(startFrame + 1, self.childLayerList[i]:Name())
				prevChildLayer = self.childLayerList[i]
				startFrame = startFrame + 1
			end
		end

		local curveDuration = LM.Round(self.duration * curve:CurveLength() / self.totalCurveLength)
		if (curveDuration < 1) then
			curveDuration = 1
		end

		curve.fStartPercent:Clear(0)
		curve.fStartPercent:SetValue(0, 0)

		curve.fEndPercent:Clear(0)
		curve.fEndPercent:SetValue(0, 1)
		curve.fEndPercent:SetKeyInterp(0, MOHO.INTERP_EASE, -1, -1)
		curve.fEndPercent:SetValue(1, 0)
		curve.fEndPercent:SetKeyInterp(1, MOHO.INTERP_EASE, -1, -1)
		curve.fEndPercent:SetValue(startFrame, 0)
		curve.fEndPercent:SetKeyInterp(startFrame, MOHO.INTERP_EASE, -1, -1)
		curve.fEndPercent:SetValue(startFrame + curveDuration, 1)
		curve.fEndPercent:SetKeyInterp(startFrame + curveDuration, MOHO.INTERP_EASE, -1, -1)

		startFrame = startFrame + curveDuration
	end

	self.totalCurveLength = 0
	self.curveList = {}
	self.switchLayer = nil
	self.childLayerList = {}
end

function LM_AnimatedStrokes:AddVectorLayerCurves(vecLayer, selectedOnly)
	local mesh = vecLayer:Mesh()
	if (mesh == nil) then
		return
	end

	for curveID = 0, mesh:CountCurves() - 1 do
		local curve = mesh:Curve(curveID)
		if (not selectedOnly or curve:IsSelected()) then
			table.insert(self.curveList, curve)
			table.insert(self.childLayerList, vecLayer)
			self.totalCurveLength = self.totalCurveLength + curve:CurveLength()
		end
	end
end
