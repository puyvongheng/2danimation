-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_MagicLines"

-- **************************************************
-- General information about this script
-- **************************************************

LM_MagicLines = {}

LM_MagicLines.BASE_STR = 2460

function LM_MagicLines:Name()
	return "Magic Lines"
end

function LM_MagicLines:Version()
	return "8.0"
end

function LM_MagicLines:Description()
	return MOHO.Localize("/Scripts/Menu/MagicLines/Description=Creates an animated \"magic line\" effect on selected curves.")
end

function LM_MagicLines:Creator()
	return "Lost Marble LLC"
end

function LM_MagicLines:UILabel()
	return(MOHO.Localize("/Scripts/Menu/MagicLines/MagicLines=Magic Lines..."))
end

-- **************************************************
-- Recurring values
-- **************************************************

LM_MagicLines.duration = 100
LM_MagicLines.startFrame = 0
LM_MagicLines.endFrame = LM_MagicLines.startFrame + LM_MagicLines.duration -- when the stroke first reaches the end of the curve
LM_MagicLines.terminationFrame = LM_MagicLines.endFrame + LM.Round(LM_MagicLines.duration * 0.6) -- when the following tail reaches the end of the curve
LM_MagicLines.lineWidthPercentage = 0.02
LM_MagicLines.lineWidthVariation = 3.0
LM_MagicLines.lineDriftPercentage = 0.3
LM_MagicLines.strokeCol = LM.ColorVector:new_local()
LM_MagicLines.strokeCol:Set(255 / 255, 255 / 255, 152 / 255, 1.0)
LM_MagicLines.useHalo = true
LM_MagicLines.haloCol = LM.ColorVector:new_local()
LM_MagicLines.haloCol:Set(250 / 255, 106 / 255, 0, 1.0)
LM_MagicLines.useGlow = true
LM_MagicLines.glowCol = LM.ColorVector:new_local()
LM_MagicLines.glowCol:Set(73 / 255, 163 / 255, 255 / 255, 128 / 255)
LM_MagicLines.strokeStyle = 0 -- 0:soft 1:plain 2:toon
LM_MagicLines.lumpiness = 1 -- 0:none 1:medium 2:high

-- **************************************************
-- Magic Lines dialog
-- **************************************************

local LM_MagicLinesDialog = {}

function LM_MagicLinesDialog:new(moho)
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Menu/MagicLines/Title=Magic Lines"), LM_MagicLinesDialog)
	local l = d:GetLayout()

	d.moho = moho

	l:PushH(LM.GUI.ALIGN_RIGHT)
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/MagicLines/Duration=Duration")))
		d.duration = LM.GUI.TextControl(0, "0000", 0, LM.GUI.FIELD_UINT)
		d.duration:SetUnits(LM.GUI.UNIT_FRAMES)
		l:AddChild(d.duration)
	l:Pop()
	l:PushH(LM.GUI.ALIGN_RIGHT)
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/MagicLines/StrokeColor=Stroke color")))
		d.strokeCol = LM.GUI.ColorSwatch(true)
		l:AddChild(d.strokeCol)
	l:Pop()
	l:PushH(LM.GUI.ALIGN_RIGHT)
		d.useHalo = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Menu/MagicLines/HaloColor=Halo color"))
		l:AddChild(d.useHalo)
		d.haloCol = LM.GUI.ColorSwatch(true)
		l:AddChild(d.haloCol)
	l:Pop()
	l:PushH(LM.GUI.ALIGN_RIGHT)
		d.useGlow = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Menu/MagicLines/GlowColor=Glow color"))
		l:AddChild(d.useGlow)
		d.glowCol = LM.GUI.ColorSwatch(true)
		l:AddChild(d.glowCol)
	l:Pop()
	l:PushH(LM.GUI.ALIGN_RIGHT)
		d.styleMenu = LM.GUI.Menu(MOHO.Localize("/Scripts/Menu/MagicLines/StrokeStyle=Stroke style"))
		d.styleMenu:AddItem(MOHO.Localize("/Scripts/Menu/MagicLines/Soft=Soft"), 0, MOHO.MSG_BASE + 0)
		d.styleMenu:AddItem(MOHO.Localize("/Scripts/Menu/MagicLines/Plain=Plain"), 0, MOHO.MSG_BASE + 1)
		d.styleMenu:AddItem(MOHO.Localize("/Scripts/Menu/MagicLines/Toon=Toon"), 0, MOHO.MSG_BASE + 2)
		d.styleMenu:SetChecked(MOHO.MSG_BASE + LM_MagicLines.strokeStyle, true)
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/MagicLines/StrokeStyle=Stroke style")))
		d.stylePopup = LM.GUI.PopupMenu(128, true)
		d.stylePopup:SetMenu(d.styleMenu)
		l:AddChild(d.stylePopup)
	l:Pop()
	l:PushH(LM.GUI.ALIGN_RIGHT)
		d.lumpinessMenu = LM.GUI.Menu(MOHO.Localize("/Scripts/Menu/MagicLines/Lumpiness=Lumpiness"))
		d.lumpinessMenu:AddItem(MOHO.Localize("/Scripts/Menu/MagicLines/None=None"), 0, MOHO.MSG_BASE + 0)
		d.lumpinessMenu:AddItem(MOHO.Localize("/Scripts/Menu/MagicLines/Medium=Medium"), 0, MOHO.MSG_BASE + 1)
		d.lumpinessMenu:AddItem(MOHO.Localize("/Scripts/Menu/MagicLines/High=High"), 0, MOHO.MSG_BASE + 2)
		d.lumpinessMenu:SetChecked(MOHO.MSG_BASE + LM_MagicLines.lumpiness, true)
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Menu/MagicLines/Lumpiness=Lumpiness")))
		d.lumpinessPopup = LM.GUI.PopupMenu(128, true)
		d.lumpinessPopup:SetMenu(d.lumpinessMenu)
		l:AddChild(d.lumpinessPopup)
	l:Pop()

	return d
end

function LM_MagicLinesDialog:UpdateWidgets()
	self.duration:SetValue(LM_MagicLines.duration)
	self.strokeCol:SetValue(LM_MagicLines.strokeCol:AsColorStruct())
	self.useHalo:SetValue(LM_MagicLines.useHalo)
	self.haloCol:SetValue(LM_MagicLines.haloCol:AsColorStruct())
	self.useGlow:SetValue(LM_MagicLines.useGlow)
	self.glowCol:SetValue(LM_MagicLines.glowCol:AsColorStruct())
end

function LM_MagicLinesDialog:OnValidate()
	local b = true
	if (not self:Validate(self.duration, 10, 10000)) then
		b = false
	end
	return b
end

function LM_MagicLinesDialog:OnOK()
	LM_MagicLines.duration = self.duration:IntValue()
	LM_MagicLines.strokeCol:Set(self.strokeCol:Value())
	LM_MagicLines.useHalo = self.useHalo:Value()
	LM_MagicLines.haloCol:Set(self.haloCol:Value())
	LM_MagicLines.useGlow = self.useGlow:Value()
	LM_MagicLines.glowCol:Set(self.glowCol:Value())
	LM_MagicLines.strokeStyle = self.styleMenu:FirstChecked()
	LM_MagicLines.lumpiness = self.lumpinessMenu:FirstChecked()
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_MagicLines:IsEnabled(moho)
	if (moho.layer:LayerType() ~= MOHO.LT_VECTOR) then
		return false
	end
	if (moho.layer:CurrentAction() ~= "") then
		return false -- creating new objects in the middle of an action can lead to unexpected results
	end
	return true
end

function LM_MagicLines:ProcessCurve(moho, mesh, curve)
	local min = LM.Vector2:new_local()
	local max = LM.Vector2:new_local()
	mesh:SelectNone()
	for i = 0, curve:CountPoints() - 1 do
		local point = curve:Point(i)
		point.fSelected = true
		local v = point.fAnimPos:GetValue(self.startFrame)
		min.x = math.min(min.x, v.x)
		min.y = math.min(min.y, v.y)
		max.x = math.max(max.x, v.x)
		max.y = math.max(max.y, v.y)
	end
	local shapeSize = ((max.x - min.x) + (max.y - min.y)) / 2
	local freqScale = 2 / shapeSize
	local noiseSampleVec = LM.Vector3:new_local()
	local segRange1 = 0
	local segRange2 = 0
	local strokeWidth = shapeSize * self.lineWidthPercentage
	for i = 0, curve:CountPoints() - 1 do
		local point = curve:Point(i)
		-- animate the point drifting around
		local v = point.fAnimPos:GetValue(self.terminationFrame)
		segRange1, segRange2 = curve:GetSegmentRange(i, segRange1, segRange2)
		if (i == curve:CountPoints() - 1) then
			segRange1 = 1.0
		end
		noiseSampleVec:Set(v.x, v.y, segRange1 * shapeSize)
		local noiseVec = moho:NoiseVector(noiseSampleVec, shapeSize * self.lineDriftPercentage, freqScale)
		v:Set(v.x + noiseVec.x, v.y + noiseVec.y)
		point.fAnimPos:SetValue(self.startFrame, point.fAnimPos:GetValue(self.startFrame))
		point.fAnimPos:SetKeyInterp(self.startFrame, MOHO.INTERP_LINEAR, -1, -1)
		point.fAnimPos:SetValue(self.terminationFrame, v)
		point.fAnimPos:SetKeyInterp(self.terminationFrame, MOHO.INTERP_LINEAR, -1, -1)
		-- animate the stroke width through the point
		noiseVec = moho:NoiseVector(noiseSampleVec, 1.0, 20 / shapeSize)
		noiseVec.z = (noiseVec.z + 1.0) / 2.0
		local width = 1.0
		if (self.lumpiness > 0) then
			local lumpinessAmount = self.lineWidthVariation
			if (self.lumpiness == 2) then
				lumpinessAmount = lumpinessAmount * 2
			end
			width = width * LM.Lerp(noiseVec.z, lumpinessAmount, 1 / lumpinessAmount) -- some local consistency in line widths
			--width = width * LM.Lerp(math.random(), lumpinessAmount, 1 / lumpinessAmount) -- totally random line widths
		end
		point.fWidth:SetValue(self.startFrame, width)
		point.fWidth:SetKeyInterp(self.startFrame, MOHO.INTERP_LINEAR, -1, -1)
		local frontFrame = self.startFrame + segRange1 * (self.endFrame - self.startFrame)
		point.fWidth:SetValue(frontFrame, width)
		point.fWidth:SetKeyInterp(frontFrame, MOHO.INTERP_LINEAR, -1, -1)
		local backFrame = frontFrame + (self.terminationFrame - self.endFrame)
		point.fWidth:SetValue(backFrame, 0)
		point.fWidth:SetKeyInterp(backFrame, MOHO.INTERP_LINEAR, -1, -1)
	end
	local shapeID = moho:CreateShape(false, false, -1000000, true, true)
	if (shapeID >= 0) then
		local shape = mesh:Shape(shapeID)
		shape.fMyStyle.fLineWidth = strokeWidth
		shape.fMyStyle.fLineCol:SetValue(0, self.strokeCol)
		shape.fMyStyle.fLineCol:SetValue(self.startFrame, self.strokeCol)
		if (self.useHalo) then
			shape.fMyStyle:SetStrokeHalo(2 / 486, 4 / 486, self.haloCol:AsColorStruct(), false)
		end
		if (self.strokeStyle == 0) then -- fade the stroke out to nothing
			local strokeColor = self.strokeCol:AsColorStruct()
			shape.fMyStyle.fLineCol:SetValue(self.endFrame, strokeColor)
			strokeColor.a = 0
			shape.fMyStyle.fLineCol:SetValue(self.terminationFrame, strokeColor)
		end
		
		curve.fStartPercent:SetValue(0, 0)
		curve.fStartPercent:SetValue(self.startFrame, 0)
		curve.fStartPercent:SetKeyInterp(self.startFrame, MOHO.INTERP_LINEAR, -1, -1)
		curve.fStartPercent:SetValue(self.startFrame + (self.terminationFrame - self.endFrame), 0)
		curve.fStartPercent:SetKeyInterp(self.startFrame + (self.terminationFrame - self.endFrame), MOHO.INTERP_LINEAR, -1, -1)
		curve.fStartPercent:SetValue(self.terminationFrame, 1)
		curve.fStartPercent:SetKeyInterp(self.terminationFrame, MOHO.INTERP_LINEAR, -1, -1)
		
		curve.fEndPercent:SetValue(0, 0)
		curve.fEndPercent:SetValue(self.startFrame, 0)
		curve.fEndPercent:SetKeyInterp(self.startFrame, MOHO.INTERP_LINEAR, -1, -1)
		curve.fEndPercent:SetValue(self.endFrame, 1)
		curve.fEndPercent:SetKeyInterp(self.endFrame, MOHO.INTERP_LINEAR, -1, -1)
	end
end

function LM_MagicLines:Run(moho)
	local dlog = LM_MagicLinesDialog:new(moho)
	if (dlog:DoModal() == LM.GUI.MSG_CANCEL) then
		return
	end

	local mesh = moho:Mesh()
	if (mesh == nil) then
		return
	end

	moho.document:PrepUndo(moho.layer)
	moho.document:SetDirty()

	self.startFrame = moho.layerFrame
	self.endFrame = self.startFrame + self.duration
	self.terminationFrame = self.endFrame + LM.Round(self.duration * 0.6)
	local curveList = {}
	for curveID = 0, mesh:CountCurves() - 1 do
		local curve = mesh:Curve(curveID)
		if (curve:IsSelected()) then
			table.insert(curveList, curve)
		end
	end
	for i, curve in ipairs(curveList) do
		self:ProcessCurve(moho, mesh, curve)
		self.startFrame = moho.layerFrame + LM.Lerp(math.random(), 0, self.duration * 0.25)
		self.endFrame = self.startFrame + self.duration
		self.terminationFrame = self.endFrame + LM.Round(self.duration * 0.6)
	end
	mesh:SelectNone()
	
	-- layer effects
	if (self.strokeStyle == 0) then
		moho.layer.fBlur:SetValue(0, 8.0 / 486.0)
	end
	if (self.strokeStyle == 2) then
		moho.layer.fLayerOutline:SetValue(0, true)
		moho.layer.fOutlineWidth:SetValue(0, 1.0 / 486.0)
		local col = LM.ColorVector:new_local()
		col:Set(0, 0, 0, 1)
		moho.layer.fOutlineColor:SetValue(0, col)
	end
	if (self.useGlow) then
		moho.layer.fLayerShadow:SetValue(0, true)
		moho.layer.fShadowOffset:SetValue(0, 0.0)
		moho.layer.fShadowBlur:SetValue(0, 16.0 / 486.0)
		moho.layer.fShadowExpansion:SetValue(0, 4.0 / 486.0)
		moho.layer.fShadowColor:SetValue(0, self.glowCol)
	end
end
