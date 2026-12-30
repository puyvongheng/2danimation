-- **************************************************
-- Provide Moho with the name of this script object
-- **************************************************

ScriptName = "LM_ParticleLayer"

-- **************************************************
-- General information about this script
-- **************************************************

LM_ParticleLayer = {}

LM_ParticleLayer.BASE_STR = 2175

function LM_ParticleLayer:Name()
	return "Particle Layer"
end

function LM_ParticleLayer:Version()
	return "6.0"
end

function LM_ParticleLayer:Description()
	return MOHO.Localize("/Scripts/Tool/ParticleLayer/Description=Turn a particle layer on or off")
end

function LM_ParticleLayer:Creator()
	return "Lost Marble LLC"
end

function LM_ParticleLayer:UILabel()
	return(MOHO.Localize("/Scripts/Tool/ParticleLayer/ParticleLayer=Particle Layer"))
end

-- **************************************************
-- The guts of this script
-- **************************************************

function LM_ParticleLayer:IsEnabled(moho)
	local particleLayer = moho:LayerAsParticle(moho.layer)
	if (particleLayer) then
		return true
	end
	return false
end

function LM_ParticleLayer:IsRelevant(moho)
	local particleLayer = moho:LayerAsParticle(moho.layer)
	if (particleLayer) then
		return true
	end
	return false
end

function LM_ParticleLayer:OnMouseDown(moho, mouseEvent)
end

function LM_ParticleLayer:OnMouseMoved(moho, mouseEvent)
end

function LM_ParticleLayer:OnMouseUp(moho, mouseEvent)
end

-- **************************************************
-- Particle dialog
-- **************************************************

local LM_ParticleDialog = {}

function LM_ParticleDialog:new()
	local d = LM.GUI.SimpleDialog(MOHO.Localize("/Scripts/Tool/ParticleLayer/ParticleOptions=Particle Options"), LM_ParticleDialog)
	local l = d:GetLayout()

	l:PushH()

	l:PushH()
		l:PushV()
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/ParticleCount=Particle count")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/PreviewAmount=Preview amount")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/Lifetime=Lifetime")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/PlaybackDelay=Playback delay")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/SourceWidth=Source width")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/SourceHeight=Source height")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/SourceDepth=Source depth")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/Velocity=Velocity")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/VelocitySpread=Velocity spread")), LM.GUI.ALIGN_LEFT)
			l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/Damping=Damping")), LM.GUI.ALIGN_LEFT)
		l:Pop()
		l:PushV()
			d.count = LM.GUI.TextControl(0, "0000", LM_ParticleLayer.DLOG_CHANGE, LM.GUI.FIELD_UINT)
			l:AddChild(d.count, LM.GUI.ALIGN_LEFT)
			d.percentage = LM.GUI.TextControl(0, "00.0000", LM_ParticleLayer.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
			d.percentage:SetPercentageMode(true)
			d.percentage:SetWheelInc(1.0)
			l:AddChild(d.percentage, LM.GUI.ALIGN_LEFT)
			d.lifetime = LM.GUI.TextControl(0, "0000", LM_ParticleLayer.DLOG_CHANGE, LM.GUI.FIELD_UINT)
			d.lifetime:SetUnits(LM.GUI.UNIT_FRAMES)
			l:AddChild(d.lifetime, LM.GUI.ALIGN_LEFT)
			d.playDelay = LM.GUI.TextControl(0, "0000", LM_ParticleLayer.DLOG_CHANGE, LM.GUI.FIELD_UINT)
			d.playDelay:SetUnits(LM.GUI.UNIT_FRAMES)
			l:AddChild(d.playDelay, LM.GUI.ALIGN_LEFT)
			d.width = LM.GUI.TextControl(0, "0000", LM_ParticleLayer.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
			l:AddChild(d.width, LM.GUI.ALIGN_LEFT)
			d.height = LM.GUI.TextControl(0, "0000", LM_ParticleLayer.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
			l:AddChild(d.height, LM.GUI.ALIGN_LEFT)
			d.depth = LM.GUI.TextControl(0, "0000", LM_ParticleLayer.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
			l:AddChild(d.depth, LM.GUI.ALIGN_LEFT)
			d.velocity = LM.GUI.TextControl(0, "0000", LM_ParticleLayer.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
			l:AddChild(d.velocity, LM.GUI.ALIGN_LEFT)
			d.vSpread = LM.GUI.TextControl(0, "0000", LM_ParticleLayer.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
			l:AddChild(d.vSpread, LM.GUI.ALIGN_LEFT)
			d.damping = LM.GUI.TextControl(0, "0000", LM_ParticleLayer.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
			l:AddChild(d.damping, LM.GUI.ALIGN_LEFT)
		l:Pop()
	l:Pop()

	l:AddChild(LM.GUI.Divider(true), LM.GUI.ALIGN_FILL)

	l:PushV()
		d.onStart = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/ParticleLayer/OnAtStart=On at start"), LM_ParticleLayer.DLOG_CHANGE)
		l:AddChild(d.onStart, LM.GUI.ALIGN_LEFT)
		d.fullStart = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/ParticleLayer/FullSpeedStart=Full speed start"), LM_ParticleLayer.DLOG_CHANGE)
		l:AddChild(d.fullStart, LM.GUI.ALIGN_LEFT)
		d.orient = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/ParticleLayer/OrientParticles=Orient particles"), LM_ParticleLayer.DLOG_CHANGE)
		l:AddChild(d.orient, LM.GUI.ALIGN_LEFT)
		d.freeFloat = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/ParticleLayer/FreeFloating=Free floating"), LM_ParticleLayer.DLOG_CHANGE)
		l:AddChild(d.freeFloat, LM.GUI.ALIGN_LEFT)
		d.evenlySpaced = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/ParticleLayer/EvenlySpaced=Evenly spaced"), LM_ParticleLayer.DLOG_CHANGE)
		l:AddChild(d.evenlySpaced, LM.GUI.ALIGN_LEFT)
		d.randomPlay = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/ParticleLayer/RandomizePlayback=Randomize playback"), LM_ParticleLayer.DLOG_CHANGE)
		l:AddChild(d.randomPlay, LM.GUI.ALIGN_LEFT)
		d.emitInOrder = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/ParticleLayer/EmitParticlesInOrder=Emit particles in order"), LM_ParticleLayer.DLOG_CHANGE)
		l:AddChild(d.emitInOrder, LM.GUI.ALIGN_LEFT)
		d.useBaseLayerAsSource = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/ParticleLayer/UseBaseLayerAsSource=Use base layer as source"), LM_ParticleLayer.DLOG_CHANGE)
		l:AddChild(d.useBaseLayerAsSource, LM.GUI.ALIGN_LEFT)
	l:Pop()

	l:Pop()

	l:AddChild(LM.GUI.Divider(false), LM.GUI.ALIGN_FILL)

	l:PushH(LM.GUI.ALIGN_CENTER)
		d.dirAngle = LM.GUI.AngleWidget(LM_ParticleLayer.DLOG_CHANGE)
		l:AddChild(d.dirAngle, LM.GUI.ALIGN_CENTER)
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/Direction=Direction")), LM.GUI.ALIGN_CENTER)
		l:AddPadding()
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/Spread=Spread")), LM.GUI.ALIGN_CENTER)
		d.dirSpread = LM.GUI.TextControl(0, "0000", LM_ParticleLayer.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
		d.dirSpread:SetUnits(LM.GUI.UNIT_DEGREES)
		l:AddChild(d.dirSpread, LM.GUI.ALIGN_CENTER)
	l:Pop()

	l:PushH(LM.GUI.ALIGN_CENTER)
		d.accelAngle = LM.GUI.AngleWidget(LM_ParticleLayer.DLOG_CHANGE)
		l:AddChild(d.accelAngle, LM.GUI.ALIGN_CENTER)
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/Acceleration=Acceleration")), LM.GUI.ALIGN_CENTER)
		l:AddPadding()
		l:AddChild(LM.GUI.StaticText(MOHO.Localize("/Scripts/Tool/ParticleLayer/Rate=Rate")), LM.GUI.ALIGN_CENTER)
		d.accelRate = LM.GUI.TextControl(0, "0000", LM_ParticleLayer.DLOG_CHANGE, LM.GUI.FIELD_UFLOAT)
		l:AddChild(d.accelRate, LM.GUI.ALIGN_CENTER)
	l:Pop()

	l:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/ParticleLayer/Reset=Reset"), LM_ParticleLayer.RESET))

	return d
end

function LM_ParticleDialog:UpdateWidgets()
	if (self.layer == nil) then
		return
	end

	-- ************* Text Fields **************
	local a = 0
	local b = 0

	a, b = self.layer:GetNumParticles(a, b)
	self.count:SetValue(a)
	self.percentage:SetValue(self.layer:PreviewPercentage())

	self.lifetime:SetValue(self.layer:Lifetime())
	self.playDelay:SetValue(self.layer:PlaybackTimeShift())

	local dim = self.layer:SourceDimensions()
	self.width:SetValue(dim.x)
	self.height:SetValue(dim.y)
	self.depth:SetValue(dim.z)

	a, b = self.layer:GetVelocity(a, b)
	self.velocity:SetValue(a)
	self.vSpread:SetValue(b)
	self.damping:SetValue(self.layer:Damping())

	-- ************* Check Boxes **************
	self.onStart:SetValue(self.layer:RunningTrack():GetValue(0))
	self.fullStart:SetValue(self.layer:FullSpeedStart())
	self.orient:SetValue(self.layer:Orientation())
	self.freeFloat:SetValue(self.layer:FreeFloating())
	self.evenlySpaced:SetValue(self.layer:EvenlySpaced())
	self.randomPlay:SetValue(self.layer:RandomStartTime())
	self.emitInOrder:SetValue(self.layer:EmitInOrder())
	self.useBaseLayerAsSource:SetValue(self.layer:UseBaseLayerAsSource())
	local enabled = true
	if (self.layer:CountLayers() < 2) then
		enabled = false
	elseif (self.layer:Layer(0):LayerType() ~= MOHO.LT_VECTOR) then
		enabled = false
	end
	self.useBaseLayerAsSource:Enable(enabled)

	-- ************* Angle Controls **************
	a, b = self.layer:GetDirection(a, b)
	self.dirAngle:SetValue(a)
	self.dirSpread:SetValue(math.deg(b * 2.0))
	a, b = self.layer:GetAcceleration(a, b)
	self.accelAngle:SetValue(a)
	self.accelRate:SetValue(b)
end

function LM_ParticleDialog:OnOK()
	if (self.layer == nil) then
		return
	end

	self.document:PrepUndo(self.layer, true)
	self.document:SetDirty()

	-- ************* Text Fields **************
	self.layer:SetNumParticles(self.count:IntValue(), self.count:IntValue())
	self.layer:SetPreviewPercentage(self.percentage:FloatValue())
	self.layer:SetLifetime(self.lifetime:IntValue())
	self.layer:SetPlaybackTimeShift(self.playDelay:IntValue())

	local v = LM.Vector3:new_local()
	v:Set(self.width:FloatValue(), self.height:FloatValue(), self.depth:FloatValue())
	self.layer:SetSourceDimensions(v)

	self.layer:SetVelocity(self.velocity:FloatValue(), self.vSpread:FloatValue())
	self.layer:SetDamping(self.damping:FloatValue())

	-- ************* Check Boxes **************
	self.layer:RunningTrack():SetValue(0, self.onStart:Value())
	self.layer:SetFullSpeedStart(self.fullStart:Value())
	self.layer:SetOrientation(self.orient:Value())
	self.layer:SetFreeFloating(self.freeFloat:Value())
	self.layer:SetEvenlySpaced(self.evenlySpaced:Value())
	self.layer:SetRandomStartTime(self.randomPlay:Value())
	self.layer:SetEmitInOrder(self.emitInOrder:Value())
	self.layer:SetUseBaseLayerAsSource(self.useBaseLayerAsSource:Value())

	-- ************* Angle Controls **************
	self.layer:SetDirection(self.dirAngle:Value(), math.rad(self.dirSpread:FloatValue() / 2.0))
	self.layer:SetAcceleration(self.accelAngle:Value(), self.accelRate:FloatValue())

	-- ************* Finalize **************
	self.layer:FinalizeSettings()
	MOHO.Redraw()
end

function LM_ParticleDialog:HandleMessage(msg)
	if ((msg == LM_ParticleLayer.DLOG_CHANGE) or (msg == LM.GUI.MSG_CANCEL)) then
		self:OnOK()
	elseif (msg == LM_ParticleLayer.RESET) then
		if (self.layer ~= nil) then
			self.document:PrepUndo(self.layer, true)
			self.document:SetDirty()

			self.layer:SetPreviewPercentage(1.0)
			self.layer:SetNumParticles(50, 50)
			self.layer:SetLifetime(48)
			local v = LM.Vector3:new_local()
			v:Set(0.0, 0.0, 0.25)
			self.layer:SetSourceDimensions(v)
			self.layer:SetVelocity(0.75, 0.1)
			self.layer:SetDamping(0)
			self.layer:RunningTrack():SetValue(0, true)
			self.layer:SetFullSpeedStart(true)
			self.layer:SetOrientation(true)
			self.layer:SetFreeFloating(true)
			self.layer:SetEvenlySpaced(true)
			self.layer:SetRandomStartTime(false)
			self.layer:SetEmitInOrder(false)
			self.layer:SetPlaybackTimeShift(0)
			self.layer:SetDirection(math.rad(120), math.rad(0))
			self.layer:SetAcceleration(math.rad(270), 0.75)

			self:UpdateWidgets()
			self.layer:FinalizeSettings()
			MOHO.Redraw()
		end
	end
end

-- **************************************************
-- Tool options - create and respond to tool's UI
-- **************************************************

LM_ParticleLayer.CHANGE = MOHO.MSG_BASE
LM_ParticleLayer.DLOG_BEGIN = MOHO.MSG_BASE + 1
LM_ParticleLayer.DLOG_CHANGE = MOHO.MSG_BASE + 2
LM_ParticleLayer.RESEED = MOHO.MSG_BASE + 3
LM_ParticleLayer.RESET = MOHO.MSG_BASE + 4

function LM_ParticleLayer:DoLayout(moho, layout)
	self.onOffCheck = LM.GUI.CheckBox(MOHO.Localize("/Scripts/Tool/ParticleLayer/ParticlesOn=Particles on"), self.CHANGE)
	layout:AddChild(self.onOffCheck)

	self.dlog = LM_ParticleDialog:new()
	self.popup = LM.GUI.PopupDialog(MOHO.Localize("/Scripts/Tool/ParticleLayer/ParticleOptions=Particle Options"), false, self.DLOG_BEGIN)
	self.popup:SetDialog(self.dlog)
	layout:AddChild(self.popup)

	layout:AddChild(LM.GUI.Button(MOHO.Localize("/Scripts/Tool/ParticleLayer/Randomize=Randomize"), self.RESEED))
end

function LM_ParticleLayer:UpdateWidgets(moho)
	if (moho:CurrentTool() ~= "LM_ParticleLayer") then
		return
	end

	particleLayer = moho:LayerAsParticle(moho.layer)
	if (particleLayer == nil) then
		return
	end
	self.onOffCheck:SetValue(particleLayer:RunningTrack():GetValue(moho.layerFrame))
end

function LM_ParticleLayer:HandleMessage(moho, view, msg)
	local particleLayer = moho:LayerAsParticle(moho.layer)
	if (particleLayer == nil) then
		return
	end

	if (msg == self.CHANGE) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()
		particleLayer:RunningTrack():SetValue(moho.layerFrame, self.onOffCheck:Value())
		moho:SetCurFrame(moho.frame) -- force the particles to be recalculated
		moho:NewKeyframe(CHANNEL_PARTICLE)
	elseif (msg == self.DLOG_BEGIN) then
		self.dlog.document = moho.document
		self.dlog.layer = particleLayer
	elseif (msg == self.RESEED) then
		moho.document:PrepUndo(moho.layer, true)
		moho.document:SetDirty()
		particleLayer:SetRandomSeed(math.random(1, 16777216))
		moho:SetCurFrame(moho.frame) -- force the particles to be recalculated
	end
end
